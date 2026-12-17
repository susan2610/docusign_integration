import unittest
from unittest.mock import Mock, patch

import frappe

from .webhooks import (
    get_contract_status_for_event,
    receive_documenso_webhook,
    update_contract_status_for_event,
)


class TestContractStatusMapping(unittest.TestCase):
    def test_document_sent(self):
        self.assertEqual(
            get_contract_status_for_event("DOCUMENT_SENT"),
            "Sent for Signature",
        )

    def test_document_signed(self):
        self.assertEqual(
            get_contract_status_for_event("DOCUMENT_SIGNED"),
            "Partially Signed",
        )

    def test_document_completed_uses_completion_service(self):
        self.assertIsNone(
            get_contract_status_for_event("DOCUMENT_COMPLETED")
        )

    def test_document_rejected(self):
        self.assertEqual(
            get_contract_status_for_event("DOCUMENT_REJECTED"),
            "Rejected",
        )

    def test_document_cancelled(self):
        self.assertEqual(
            get_contract_status_for_event("DOCUMENT_CANCELLED"),
            "Cancelled",
        )

    def test_non_signing_events_do_not_change_contract_status(self):
        self.assertIsNone(
            get_contract_status_for_event("DOCUMENT_OPENED")
        )
        self.assertIsNone(
            get_contract_status_for_event("DOCUMENT_RECIPIENT_COMPLETED")
        )

    def test_unknown_event_does_not_change_contract_status(self):
        self.assertIsNone(
            get_contract_status_for_event("UNKNOWN_EVENT")
        )


class TestContractStatusSynchronization(unittest.TestCase):
    def setUp(self):
        self.signature_request = Mock(contract="CON-001")
        self.signature_request.contract_amendment = None
        self.contract = Mock()
        self.contract.contract_status = "Sent for Signature"

        self.get_doc_patcher = patch(
            "docusign_integration.services.webhooks.frappe.get_doc",
            return_value=self.contract,
        )
        self.get_doc = self.get_doc_patcher.start()
        self.addCleanup(self.get_doc_patcher.stop)

    def test_signed_event_updates_contract(self):
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_SIGNED"
        )

        self.assertEqual(
            self.contract.contract_status, "Partially Signed"
        )
        self.contract.save.assert_called_once_with(
            ignore_permissions=True
        )

    def test_completed_event_does_not_directly_update_contract(self):
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_COMPLETED"
        )

        self.assertEqual(
            self.contract.contract_status, "Sent for Signature"
        )
        self.contract.save.assert_not_called()

    def test_active_contract_is_not_changed(self):
        self.contract.contract_status = "Active"
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_SIGNED"
        )
        self.assertEqual(self.contract.contract_status, "Active")
        self.contract.save.assert_not_called()

    def test_expired_contract_is_not_changed(self):
        self.contract.contract_status = "Expired"
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_SIGNED"
        )
        self.assertEqual(self.contract.contract_status, "Expired")
        self.contract.save.assert_not_called()

    def test_terminated_contract_is_not_changed(self):
        self.contract.contract_status = "Terminated"
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_SIGNED"
        )
        self.assertEqual(self.contract.contract_status, "Terminated")
        self.contract.save.assert_not_called()

    def test_non_signing_event_does_not_load_contract(self):
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_OPENED"
        )
        self.get_doc.assert_not_called()

    def test_draft_contract_is_not_changed(self):
        self.contract.contract_status = "Draft"
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_SIGNED"
        )
        self.assertEqual(self.contract.contract_status, "Draft")
        self.contract.save.assert_not_called()

    def test_approved_contract_can_be_sent_for_signature(self):
        self.contract.contract_status = "Approved"
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_SENT"
        )
        self.assertEqual(
            self.contract.contract_status, "Sent for Signature"
        )
        self.contract.save.assert_called_once_with(
            ignore_permissions=True
        )


class TestCompletedWebhook(unittest.TestCase):
    def setUp(self):
        self.request = Mock()
        self.request.headers = {
            "X-Documenso-Secret": "test-secret"
        }
        self.request.get_data.return_value = (
            '{"event": "DOCUMENT_COMPLETED", '
            '"payload": {"envelopeId": "ENV-001"}}'
        )
        frappe.local.request = self.request

        self.settings = Mock()
        self.settings.get_password.return_value = "test-secret"

        self.request_row = Mock()
        self.request_row.name = "SR-001"

        self.signature_request = Mock()
        self.signature_request.status = "In Progress"
        self.signature_request.contract = "CON-001"

        self.get_single = patch(
            "docusign_integration.services.webhooks.frappe.get_single",
            return_value=self.settings,
        ).start()
        self.addCleanup(
            patch.stopall
        )

        self.get_all = patch(
            "docusign_integration.services.webhooks.frappe.get_all",
            return_value=[self.request_row],
        ).start()

        self.get_doc = patch(
            "docusign_integration.services.webhooks.frappe.get_doc",
            return_value=self.signature_request,
        ).start()

        self.complete_request = patch(
            "docusign_integration.services.webhooks.complete_signature_request",
            return_value={
                "success": True,
                "signature_request_status": "Completed",
                "contract_status": "Active",
                "signed_document": "/private/files/SR-001-signed.pdf",
            },
        ).start()

    def test_completed_event_uses_completion_service(self):
        result = receive_documenso_webhook()

        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "Completed")
        self.assertEqual(result["contract_status"], "Active")

        self.complete_request.assert_called_once_with(
            self.signature_request
        )

    def test_duplicate_completed_event_uses_idempotent_service(self):
        self.signature_request.status = "Completed"
        self.signature_request.signed_document = (
            "/private/files/SR-001-signed.pdf"
        )

        result = receive_documenso_webhook()

        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "Completed")
        self.complete_request.assert_called_once_with(
            self.signature_request
        )
