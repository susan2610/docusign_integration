import unittest
from unittest.mock import Mock, patch

from docusign_integration.services.distribution import (
    sync_signature_request_status,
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


if __name__ == "__main__":
    unittest.main()
