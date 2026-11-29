
import unittest
from unittest.mock import Mock, patch

from .documents import (
    download_signed_pdf,
    get_completed_envelope_item,
    retrieve_signed_pdf,
    save_signed_pdf,
)


class TestCompletedEnvelopeItem(unittest.TestCase):
    @patch("docusign_integration.services.documents.send_get_request")
    def test_returns_single_completed_envelope_item(self, send_get_request):
        expected_item = {"id": "ITEM-001"}
        send_get_request.return_value = {
            "status": "COMPLETED",
            "envelopeItems": [expected_item],
        }

        result = get_completed_envelope_item("ENV-001")

        self.assertEqual(result, expected_item)
        send_get_request.assert_called_once()

    @patch("docusign_integration.services.documents.frappe.throw")
    @patch("docusign_integration.services.documents.send_get_request")
    def test_rejects_incomplete_envelope(
        self, send_get_request, frappe_throw
    ):
        send_get_request.return_value = {
            "status": "PENDING",
            "envelopeItems": [{"id": "ITEM-001"}],
        }
        frappe_throw.side_effect = Exception("Envelope is not completed")

        with self.assertRaises(Exception):
            get_completed_envelope_item("ENV-001")

        frappe_throw.assert_called_once()


class TestSignedPdfDownload(unittest.TestCase):
    @patch("docusign_integration.services.documents.get_request_session")
    @patch("docusign_integration.services.documents.get_documenso_settings")
    def test_downloads_valid_signed_pdf(
        self, get_settings, get_session
    ):
        pdf_content = b"%PDF-1.7 test signed document"

        get_settings.return_value = {
            "api_base_url": "https://example.test/api/v2",
            "api_key": "test-key",
        }

        response = Mock()
        response.content = pdf_content
        session = Mock()
        session.request.return_value = response
        get_session.return_value = session

        result = download_signed_pdf("ITEM-001")

        self.assertEqual(result, pdf_content)
        session.request.assert_called_once()
        response.raise_for_status.assert_called_once()

    @patch("docusign_integration.services.documents.frappe.throw")
    @patch("docusign_integration.services.documents.get_request_session")
    @patch("docusign_integration.services.documents.get_documenso_settings")
    def test_rejects_invalid_pdf(
        self, get_settings, get_session, frappe_throw
    ):
        get_settings.return_value = {
            "api_base_url": "https://example.test/api/v2",
            "api_key": "test-key",
        }

        response = Mock()
        response.content = b"not a PDF"
        session = Mock()
        session.request.return_value = response
        get_session.return_value = session
        frappe_throw.side_effect = Exception("Invalid PDF")

        with self.assertRaises(Exception):
            download_signed_pdf("ITEM-001")

        frappe_throw.assert_called_once()


class TestSignedPdfStorage(unittest.TestCase):
    @patch("docusign_integration.services.documents.save_file")
    def test_saves_signed_pdf_as_private_file(self, save_file_mock):
        signature_request = Mock()
        signature_request.name = "SR-001"
        signature_request.signed_document = None
        file_doc = Mock(file_url="/private/files/SR-001-signed.pdf")
        save_file_mock.return_value = file_doc

        result = save_signed_pdf(
            signature_request,
            b"%PDF-1.7 test signed document",
        )

        self.assertEqual(
            result, "/private/files/SR-001-signed.pdf"
        )
        self.assertEqual(
            signature_request.signed_document,
            "/private/files/SR-001-signed.pdf",
        )
        save_file_mock.assert_called_once_with(
            fname="SR-001-signed.pdf",
            content=b"%PDF-1.7 test signed document",
            dt="Signature Request",
            dn="SR-001",
            df="signed_document",
            is_private=1,
        )

    @patch("docusign_integration.services.documents.save_file")
    def test_does_not_duplicate_existing_signed_document(self, save_file_mock):
        signature_request = Mock()
        signature_request.name = "SR-001"
        signature_request.signed_document = "/private/files/existing.pdf"

        result = save_signed_pdf(signature_request, b"%PDF-1.7")

        self.assertEqual(result, "/private/files/existing.pdf")
        save_file_mock.assert_not_called()


class TestSignedPdfRetrieval(unittest.TestCase):
    @patch(
        "docusign_integration.services.documents.download_signed_pdf"
    )
    @patch(
        "docusign_integration.services.documents.get_completed_envelope_item"
    )
    def test_returns_existing_signed_document(
        self, get_envelope_item, download_pdf
    ):
        signature_request = Mock()
        signature_request.signed_document = "/private/files/existing.pdf"

        result = retrieve_signed_pdf(signature_request)

        self.assertEqual(result, "/private/files/existing.pdf")
        get_envelope_item.assert_not_called()
        download_pdf.assert_not_called()

    @patch("docusign_integration.services.documents.frappe.throw")
    @patch(
        "docusign_integration.services.documents.get_completed_envelope_item"
    )
    def test_rejects_missing_envelope_id(
        self, get_envelope_item, frappe_throw
    ):
        signature_request = Mock()
        signature_request.signed_document = None
        signature_request.document_id = None
        frappe_throw.side_effect = Exception("Missing envelope ID")

        with self.assertRaises(Exception):
            retrieve_signed_pdf(signature_request)

        frappe_throw.assert_called_once()
        get_envelope_item.assert_not_called()

    @patch("docusign_integration.services.documents.save_signed_pdf")
    @patch("docusign_integration.services.documents.download_signed_pdf")
    @patch(
        "docusign_integration.services.documents.get_completed_envelope_item"
    )
    def test_retrieves_and_saves_signed_pdf(
        self, get_envelope_item, download_pdf, save_pdf
    ):
        signature_request = Mock()
        signature_request.signed_document = None
        signature_request.document_id = "ENV-001"

        get_envelope_item.return_value = {"id": "ITEM-001"}
        download_pdf.return_value = b"%PDF-1.7 signed document"
        save_pdf.return_value = "/private/files/SR-001-signed.pdf"

        result = retrieve_signed_pdf(signature_request)

        self.assertEqual(result, "/private/files/SR-001-signed.pdf")
        get_envelope_item.assert_called_once_with("ENV-001")
        download_pdf.assert_called_once_with("ITEM-001")
        save_pdf.assert_called_once_with(
            signature_request, b"%PDF-1.7 signed document"
        )
