
import unittest

from .webhooks import get_contract_status_for_event
from unittest.mock import Mock, patch
from .webhooks import update_contract_status_for_event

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

    def test_document_completed(self):
        self.assertEqual(
            get_contract_status_for_event("DOCUMENT_COMPLETED"),
            "Executed",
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

    def test_completed_event_updates_contract(self):
        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_COMPLETED"
        )

        self.assertEqual(self.contract.contract_status, "Executed")
        self.contract.save.assert_called_once_with(
            ignore_permissions=True
        )

    def test_active_contract_is_not_changed(self):
        self.contract.contract_status = "Active"

        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_COMPLETED"
        )

        self.assertEqual(self.contract.contract_status, "Active")
        self.contract.save.assert_not_called()

    def test_expired_contract_is_not_changed(self):
        self.contract.contract_status = "Expired"

        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_COMPLETED"
        )

        self.assertEqual(self.contract.contract_status, "Expired")
        self.contract.save.assert_not_called()

    def test_terminated_contract_is_not_changed(self):
        self.contract.contract_status = "Terminated"

        update_contract_status_for_event(
            self.signature_request, "DOCUMENT_COMPLETED"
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
            self.signature_request, "DOCUMENT_COMPLETED"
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