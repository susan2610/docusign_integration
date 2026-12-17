import unittest
from unittest.mock import Mock, call, patch

from docusign_integration.services.distribution import (
    sync_signature_request_status,
    start_documenso_signing,
)


class TestSyncSignatureRequestStatus(unittest.TestCase):
    def setUp(self):
        self.request = Mock()
        self.request.name = "SR-001"
        self.request.document_id = "ENV-001"
        self.request.status = "Sent"

        get_doc_patcher = patch(
            "docusign_integration.services.distribution.frappe.get_doc",
            return_value=self.request,
        )
        self.get_doc = get_doc_patcher.start()
        self.addCleanup(get_doc_patcher.stop)

        send_get_patcher = patch(
            "docusign_integration.services.distribution.send_get_request",
            return_value={"id": "ENV-001", "status": "IN_PROGRESS"},
        )
        self.send_get = send_get_patcher.start()
        self.addCleanup(send_get_patcher.stop)

        complete_patcher = patch(
            "docusign_integration.services.distribution.complete_signature_request",
            return_value={
                "success": True,
                "signature_request_status": "Completed",
                "contract_status": "Active",
                "signed_document": "/private/files/SR-001-signed.pdf",
            },
        )
        self.complete = complete_patcher.start()
        self.addCleanup(complete_patcher.stop)

    def test_incomplete_envelope_returns_status_without_completing(self):
        result = sync_signature_request_status("SR-001")

        self.assertTrue(result["success"])
        self.assertEqual(result["envelope_status"], "IN_PROGRESS")
        self.assertEqual(result["signature_request_status"], "Sent")
        self.complete.assert_not_called()

    def test_completed_envelope_uses_completion_service(self):
        self.send_get.return_value = {
            "id": "ENV-001",
            "status": "COMPLETED",
        }

        result = sync_signature_request_status("SR-001")

        self.assertTrue(result["success"])
        self.assertEqual(result["envelope_status"], "COMPLETED")
        self.assertEqual(result["contract_status"], "Active")
        self.complete.assert_called_once_with(self.request)

    def test_rejects_mismatched_envelope_id(self):
        self.send_get.return_value = {
            "id": "OTHER-ENV",
            "status": "COMPLETED",
        }

        with self.assertRaises(Exception):
            sync_signature_request_status("SR-001")

        self.complete.assert_not_called()

    def test_rejects_missing_envelope_id(self):
        self.request.document_id = None

        with self.assertRaises(Exception):
            sync_signature_request_status("SR-001")

        self.send_get.assert_not_called()


class TestStartDocumensoSigning(unittest.TestCase):
    def setUp(self):
        self.contract = Mock()
        self.contract.name = "CON-001"
        self.contract.contract_status = "Approved"
        self.contract.contract_version = "CV-001"

        self.request = Mock()
        self.request.name = "SR-001"
        self.request.contract = "CON-001"
        self.request.version = "CV-001"
        self.request.status = "Draft"
        self.request.document_id = None
        self.request.sent_on = None

        get_all_patcher = patch(
            "docusign_integration.services.distribution.frappe.get_all",
            return_value=[{"name": "SR-001"}],
        )
        self.get_all = get_all_patcher.start()
        self.addCleanup(get_all_patcher.stop)

        get_doc_patcher = patch(
            "docusign_integration.services.distribution.frappe.get_doc",
            return_value=self.request,
        )
        self.get_doc = get_doc_patcher.start()
        self.addCleanup(get_doc_patcher.stop)

        create_patcher = patch(
            "docusign_integration.services.distribution.create_envelope_from_signature_request",
            return_value={
                "success": True,
                "envelope_id": "ENV-001",
            },
        )
        self.create_envelope = create_patcher.start()
        self.addCleanup(create_patcher.stop)

        get_patcher = patch(
            "docusign_integration.services.distribution.send_get_request",
            side_effect=[
                {"id": "ENV-001", "status": "DRAFT"},
                {"id": "ENV-001", "status": "PENDING"},
            ],
        )
        self.send_get = get_patcher.start()
        self.addCleanup(get_patcher.stop)

        post_patcher = patch(
            "docusign_integration.services.distribution.send_post_request",
            return_value={"success": True},
        )
        self.send_post = post_patcher.start()
        self.addCleanup(post_patcher.stop)

        workflow_patcher = patch(
            "docusign_integration.services.distribution.apply_workflow",
        )
        self.apply_workflow = workflow_patcher.start()
        self.addCleanup(workflow_patcher.stop)

        datetime_patcher = patch(
            "docusign_integration.services.distribution.now_datetime",
            return_value="2026-12-05 23:50:00",
        )
        self.now_datetime = datetime_patcher.start()
        self.addCleanup(datetime_patcher.stop)

    def test_creates_and_distributes_draft_envelope(self):
        result = start_documenso_signing(self.contract)

        self.assertTrue(result["success"])
        self.create_envelope.assert_called_once_with("SR-001")
        self.send_post.assert_called_once_with(
            "envelope/distribute",
            {"envelopeId": "ENV-001"},
        )
        self.assertEqual(self.request.document_id, "ENV-001")
        self.assertEqual(self.request.status, "Sent")
        self.request.save.assert_called_once()
        self.apply_workflow.assert_called_once_with(
            self.contract,
            "Send for Signature",
        )

    def test_reuses_pending_envelope_without_redistributing(self):
        self.request.document_id = "ENV-001"
        self.send_get.side_effect = [
            {"id": "ENV-001", "status": "PENDING"},
        ]

        result = start_documenso_signing(self.contract)

        self.assertTrue(result["success"])
        self.create_envelope.assert_not_called()
        self.send_post.assert_not_called()
        self.assertEqual(self.request.status, "Sent")
        self.apply_workflow.assert_called_once_with(
            self.contract,
            "Send for Signature",
        )

    def test_stops_when_no_draft_request_exists(self):
        self.get_all.return_value = []

        with self.assertRaises(Exception):
            start_documenso_signing(self.contract)

        self.create_envelope.assert_not_called()
        self.send_post.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_stops_when_multiple_draft_requests_exist(self):
        self.get_all.return_value = [
            {"name": "SR-001"},
            {"name": "SR-002"},
        ]

        with self.assertRaises(Exception):
            start_documenso_signing(self.contract)

        self.create_envelope.assert_not_called()
        self.send_post.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_stops_when_documenso_status_is_unexpected(self):
        self.send_get.side_effect = [
            {"id": "ENV-001", "status": "COMPLETED"},
        ]

        with self.assertRaises(Exception):
            start_documenso_signing(self.contract)

        self.send_post.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_does_not_advance_if_distribution_is_not_confirmed(self):
        self.send_get.side_effect = [
            {"id": "ENV-001", "status": "DRAFT"},
            {"id": "ENV-001", "status": "DRAFT"},
        ]

        with self.assertRaises(Exception):
            start_documenso_signing(self.contract)

        self.send_post.assert_called_once()
        self.apply_workflow.assert_not_called()


if __name__ == "__main__":
    unittest.main()
