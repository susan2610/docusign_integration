import unittest
from unittest.mock import Mock, patch

import frappe

from docusign_integration.services.completion import (
    complete_signature_request,
)


class TestCompleteSignatureRequest(unittest.TestCase):
    def setUp(self):
        self.signature_request = Mock()
        self.signature_request.name = "SR-001"
        self.signature_request.contract_amendment = None
        self.signature_request.document_id = "ENV-001"
        self.signature_request.contract = "CON-001"
        self.signature_request.version = "CV-001"
        self.signature_request.status = "In Progress"
        self.signature_request.signed_document = None

        self.contract = Mock()
        self.current_version = Mock()
        self.current_version.name = "CV-001"
        self.current_version.document = "/files/contract-v1.pdf"
        self.current_version.is_current_version = True
        self.contract.version_history = [self.current_version]

        self.amendment = Mock()
        self.amendment.status = "Sent for Signature"
        self.contract.contract_status = "Sent for Signature"

        get_doc_patcher = patch(
            "docusign_integration.services.completion.frappe.get_doc",
            side_effect=self.get_document,
        )
        self.get_doc = get_doc_patcher.start()
        self.addCleanup(get_doc_patcher.stop)

        get_envelope_patcher = patch(
            "docusign_integration.services.completion.send_get_request",
            return_value={
                "id": "ENV-001",
                "status": "COMPLETED",
            },
        )
        self.get_envelope = get_envelope_patcher.start()
        self.addCleanup(get_envelope_patcher.stop)

        retrieve_pdf_patcher = patch(
            "docusign_integration.services.completion.retrieve_signed_pdf",
            side_effect=self.attach_signed_pdf,
        )
        self.retrieve_pdf = retrieve_pdf_patcher.start()
        self.addCleanup(retrieve_pdf_patcher.stop)

        apply_workflow_patcher = patch(
            "docusign_integration.services.completion.apply_workflow",
            side_effect=self.apply_workflow_action,
        )
        self.apply_workflow = apply_workflow_patcher.start()
        self.addCleanup(apply_workflow_patcher.stop)

        get_time_patcher = patch(
            "docusign_integration.services.completion.now_datetime",
            return_value="2026-12-04 12:00:00",
        )
        self.get_time = get_time_patcher.start()
        self.addCleanup(get_time_patcher.stop)

    def get_document(self, doctype, name):
        if doctype == "Signature Request":
            return self.signature_request
        if doctype == "Contract":
            return self.contract
        if doctype == "Contract Amendment":
            return self.amendment
        raise AssertionError(f"Unexpected DocType: {doctype}")

    def attach_signed_pdf(self, signature_request):
        signature_request.signed_document = "/private/files/SR-001-signed.pdf"
        return signature_request.signed_document

    def apply_workflow_action(self, contract, action):
        if action == "Send for Signature":
            contract.contract_status = "Sent for Signature"
        elif action == "Complete Signing":
            if contract is self.amendment:
                contract.status = "Executed"
            else:
                contract.contract_status = "Executed"
        elif action == "Activate Contract":
            contract.contract_status = "Active"

    def test_successfully_completes_signature_request_and_contract(self):
        result = complete_signature_request(self.signature_request)

        self.assertTrue(result["success"])
        self.assertEqual(result["signature_request_status"], "Completed")
        self.assertEqual(result["contract_status"], "Active")
        self.assertEqual(
            result["signed_document"],
            "/private/files/SR-001-signed.pdf",
        )
        self.assertEqual(
            self.current_version.document,
            "/private/files/SR-001-signed.pdf",
        )
        self.contract.save.assert_called_once_with(ignore_permissions=True)

        self.retrieve_pdf.assert_called_once_with(self.signature_request)
        self.assertEqual(self.signature_request.save.call_count, 2)
        self.signature_request.save.assert_any_call(ignore_permissions=True)
        self.signature_request.save.assert_any_call()
        self.assertEqual(
            self.signature_request.completed_on,
            "2026-12-04 12:00:00",
        )

        self.assertEqual(
            [call.args[1] for call in self.apply_workflow.call_args_list],
            ["Complete Signing", "Activate Contract"],
        )

    def test_completes_contract_from_approved_status(self):
        self.contract.contract_status = "Approved"

        result = complete_signature_request(self.signature_request)

        self.assertTrue(result["success"])
        self.assertEqual(result["contract_status"], "Active")

        self.assertEqual(
            [call.args[1] for call in self.apply_workflow.call_args_list],
            [
                "Send for Signature",
                "Complete Signing",
                "Activate Contract",
            ],
        )

    def test_rejects_incorrect_envelope_id(self):
        self.get_envelope.return_value = {
            "id": "DIFFERENT-ENV",
            "status": "COMPLETED",
        }

        with self.assertRaises(Exception):
            complete_signature_request(self.signature_request)

        self.retrieve_pdf.assert_not_called()
        self.signature_request.save.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_rejects_missing_envelope_id(self):
        self.signature_request.document_id = None

        with self.assertRaises(frappe.ValidationError):
            complete_signature_request(self.signature_request)

        self.get_envelope.assert_not_called()
        self.retrieve_pdf.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_rejects_incomplete_envelope(self):
        self.get_envelope.return_value = {
            "id": "ENV-001",
            "status": "SENT",
        }

        with self.assertRaises(Exception):
            complete_signature_request(self.signature_request)

        self.retrieve_pdf.assert_not_called()
        self.signature_request.save.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_pdf_failure_does_not_complete_request(self):
        self.retrieve_pdf.side_effect = Exception("PDF download failed")

        with self.assertRaises(Exception):
            complete_signature_request(self.signature_request)

        self.signature_request.save.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_duplicate_completion_does_not_repeat_workflow(self):
        self.signature_request.status = "Completed"
        self.signature_request.signed_document = (
            "/private/files/SR-001-signed.pdf"
        )
        self.current_version.document = self.signature_request.signed_document
        self.contract.contract_status = "Active"

        result = complete_signature_request(self.signature_request)

        self.assertTrue(result["success"])
        self.assertEqual(result["contract_status"], "Active")
        self.signature_request.save.assert_not_called()
        self.contract.save.assert_not_called()
        self.apply_workflow.assert_not_called()

    def test_rejects_non_current_contract_version(self):
        self.current_version.is_current_version = False

        with self.assertRaises(frappe.ValidationError):
            complete_signature_request(self.signature_request)

        self.apply_workflow.assert_not_called()

    def test_rejects_missing_contract_version(self):
        self.signature_request.version = "CV-MISSING"

        with self.assertRaises(frappe.ValidationError):
            complete_signature_request(self.signature_request)

        self.apply_workflow.assert_not_called()

    def test_successfully_completes_amendment(self):
        self.signature_request.contract_amendment = "CA-001"

        result = complete_signature_request(self.signature_request)

        self.assertTrue(result["success"])
        self.assertEqual(result["signature_request_status"], "Completed")
        self.assertEqual(result["amendment_status"], "Executed")
        self.assertEqual(
            result["signed_document"],
            "/private/files/SR-001-signed.pdf",
        )

        self.assertEqual(
            self.amendment.document,
            "/private/files/SR-001-signed.pdf",
        )
        self.amendment.save.assert_called_once()
        self.apply_workflow.assert_called_once_with(
            self.amendment, "Complete Signing"
        )

    def test_duplicate_amendment_completion_does_not_repeat_workflow(self):
        self.signature_request.contract_amendment = "CA-001"
        self.signature_request.status = "Completed"
        self.signature_request.signed_document = (
            "/private/files/SR-001-signed.pdf"
        )
        self.amendment.status = "Executed"

        result = complete_signature_request(self.signature_request)

        self.assertTrue(result["success"])
        self.assertEqual(result["amendment_status"], "Executed")
        self.assertEqual(result["signature_request_status"], "Completed")

        self.signature_request.save.assert_not_called()
        self.amendment.save.assert_not_called()
        self.apply_workflow.assert_not_called()

if __name__ == "__main__":
    unittest.main()
