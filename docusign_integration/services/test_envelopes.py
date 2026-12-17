import unittest
from unittest.mock import patch

from .documents import build_two_signer_payload
from .envelopes import create_envelope_from_signature_request


class TestEnvelopeCreation(unittest.TestCase):
    def setUp(self):
        self.request = unittest.mock.Mock()
        self.request.status = "Draft"
        self.request.document_id = "existing-envelope-001"
        self.request.signing_fields = None
        self.request.contract = "CON-001"
        self.request.version = "CV-001"
        self.request.name = "SR-001"

    @patch("docusign_integration.services.envelopes.frappe.throw")
    @patch("docusign_integration.services.envelopes.frappe.get_doc")
    @patch("docusign_integration.services.envelopes.upload_pdf_for_signing")
    def test_existing_envelope_is_not_reused(
        self, upload_pdf, get_doc, frappe_throw
    ):
        get_doc.return_value = self.request
        frappe_throw.side_effect = ValueError("Existing envelope")

        with self.assertRaises(ValueError):
            create_envelope_from_signature_request("SR-001")

        upload_pdf.assert_not_called()
        frappe_throw.assert_called_once()

    @patch("docusign_integration.services.envelopes.frappe.throw")
    @patch("docusign_integration.services.envelopes.frappe.get_doc")
    @patch("docusign_integration.services.envelopes.upload_pdf_for_signing")
    def test_missing_signing_fields_block_creation(
        self, upload_pdf, get_doc, frappe_throw
    ):
        self.request.document_id = None
        get_doc.return_value = self.request
        frappe_throw.side_effect = ValueError("Missing signing fields")

        with self.assertRaises(ValueError):
            create_envelope_from_signature_request("SR-001")

        upload_pdf.assert_not_called()
        frappe_throw.assert_called_once()


class TestTwoSignerPayload(unittest.TestCase):
    def test_builds_two_sequential_signers_with_four_fields(self):
        fields = [
            {"type": "SIGNATURE", "signer": 1, "page": 1, "x": 10, "y": 20, "width": 25, "height": 5},
            {"type": "DATE", "signer": 1, "page": 1, "x": 10, "y": 26, "width": 25, "height": 5},
            {"type": "SIGNATURE", "signer": 2, "page": 1, "x": 10, "y": 50, "width": 25, "height": 5},
            {"type": "DATE", "signer": 2, "page": 1, "x": 10, "y": 56, "width": 25, "height": 5},
        ]

        payload = build_two_signer_payload(
            "Test Agreement",
            "Susanna",
            "susanna@example.com",
            "Apex Technologies",
            "apex@example.com",
            fields,
        )

        self.assertEqual(len(payload["recipients"]), 2)
        self.assertEqual(payload["recipients"][0]["signingOrder"], 1)
        self.assertEqual(payload["recipients"][1]["signingOrder"], 2)
        self.assertEqual(len(payload["recipients"][0]["fields"]), 2)
        self.assertEqual(len(payload["recipients"][1]["fields"]), 2)
        self.assertEqual(payload["meta"]["signingOrder"], "SEQUENTIAL")

        first_field = payload["recipients"][0]["fields"][0]
        self.assertEqual(first_field["positionX"], 10)
        self.assertEqual(first_field["positionY"], 20)
        self.assertNotIn("x", first_field)
        self.assertNotIn("y", first_field)


if __name__ == "__main__":
    unittest.main()
