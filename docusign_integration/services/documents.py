import json
import os
from urllib.parse import quote

from requests.exceptions import HTTPError

import frappe
from frappe.utils import get_request_session
from frappe.utils.data import parse_json
from frappe.utils.file_manager import save_file

from .api import get_documenso_settings, send_get_request


def get_completed_envelope_item(envelope_id: str) -> dict:
    response = send_get_request(f"envelope/{quote(envelope_id, safe='')}")

    if response.get("status") != "COMPLETED":
        frappe.throw("The Documenso envelope is not fully completed.")

    envelope_items = response.get("envelopeItems") or []

    if len(envelope_items) != 1:
        frappe.throw(
            "The envelope must contain exactly one document for signed PDF retrieval."
        )

    item_id = envelope_items[0].get("id")

    if not item_id:
        frappe.throw("The completed envelope does not contain a document ID.")

    return envelope_items[0]


def download_signed_pdf(item_id: str) -> bytes:
    settings = get_documenso_settings()
    url = (
        f"{settings['api_base_url']}/envelope/item/"
        f"{quote(item_id, safe='')}/download?version=signed"
    )

    session = get_request_session()
    response = session.request(
        "GET",
        url,
        headers={"Authorization": settings["api_key"]},
        timeout=60,
    )
    response.raise_for_status()

    pdf_content = response.content

    if not pdf_content or not pdf_content.startswith(b"%PDF-"):
        frappe.throw("Documenso did not return a valid signed PDF.")

    return pdf_content

def save_signed_pdf(signature_request, pdf_content: bytes) -> str:
    if signature_request.signed_document:
        file_name = frappe.db.get_value(
            "File",
            {"file_url": signature_request.signed_document},
            "name",
        )

        if file_name:
            file_doc = frappe.get_doc("File", file_name)

            if os.path.isfile(file_doc.get_full_path()):
                return file_doc.file_url

            file_doc.flags.new_file = True
            file_doc.save_file(
                content=pdf_content,
                ignore_existing_file_check=True,
                overwrite=True,
            )

            return file_doc.file_url

    file_doc = save_file(
        fname=f"{signature_request.name}-signed.pdf",
        content=pdf_content,
        dt="Signature Request",
        dn=signature_request.name,
        df="signed_document",
        is_private=1,
    )

    signature_request.signed_document = file_doc.file_url
    return file_doc.file_url


def retrieve_signed_pdf(signature_request) -> str:
    if signature_request.signed_document:
        file_name = frappe.db.get_value(
            "File",
            {"file_url": signature_request.signed_document},
            "name",
        )

        if file_name:
            file_doc = frappe.get_doc("File", file_name)

            if os.path.isfile(file_doc.get_full_path()):
                return file_doc.file_url

    if not signature_request.document_id:
        frappe.throw("The Signature Request does not have a Documenso envelope ID.")

    envelope_item = get_completed_envelope_item(signature_request.document_id)
    item_id = envelope_item["id"]

    pdf_content = download_signed_pdf(item_id)

    return save_signed_pdf(signature_request, pdf_content)


def get_pdf_file_path(file_url: str) -> str:
    if not file_url:
        frappe.throw("Please attach a PDF document.")

    file_doc = frappe.get_doc("File", {"file_url": file_url})
    file_path = file_doc.get_full_path()

    if not os.path.isfile(file_path):
        frappe.throw("The attached file could not be found.")

    if not file_path.lower().endswith(".pdf"):
        frappe.throw("Only PDF documents can be sent for signing.")

    return file_path


def upload_pdf_for_signing(file_url: str, payload: dict) -> dict:
    settings = get_documenso_settings()
    file_path = get_pdf_file_path(file_url)
    url = f"{settings['api_base_url']}/envelope/create"

    with open(file_path, "rb") as pdf_file:
        session = get_request_session()
        response = session.request(
            "POST",
            url,
            headers={"Authorization": settings["api_key"]},
            data={"payload": json.dumps(payload)},
            files={
                "files": (
                    os.path.basename(file_path),
                    pdf_file,
                    "application/pdf",
                )
            },
            timeout=60,
        )

    try:
        response.raise_for_status()
    except HTTPError:
        error_response = parse_json(response.text)
        frappe.throw(
            error_response.get("message", "Documenso API request failed.")
        )

    return parse_json(response.text)


def build_two_signer_payload(
    document_title: str,
    signer_one_name: str,
    signer_one_email: str,
    signer_two_name: str,
    signer_two_email: str,
    signer_one_signature_position: dict,
    signer_one_date_position: dict,
    signer_two_signature_position: dict,
    signer_two_date_position: dict,
) -> dict:
    def build_field(field_type: str, position: dict) -> dict:
        return {
            "identifier": 0,
            "type": field_type,
            "page": position["page"],
            "positionX": position["x"],
            "positionY": position["y"],
            "width": position["width"],
            "height": position["height"],
        }

    return {
        "type": "DOCUMENT",
        "title": document_title,
        "meta": {
            "signingOrder": "SEQUENTIAL",
            "distributionMethod": "EMAIL",
            "timezone": "Asia/Kolkata",
            "dateFormat": "yyyy-MM-dd hh:mm a",
        },
        "recipients": [
            {
                "name": signer_one_name,
                "email": signer_one_email,
                "role": "SIGNER",
                "signingOrder": 1,
                "fields": [
                    build_field("SIGNATURE", signer_one_signature_position),
                    build_field("DATE", signer_one_date_position),
                ],
            },
            {
                "name": signer_two_name,
                "email": signer_two_email,
                "role": "SIGNER",
                "signingOrder": 2,
                "fields": [
                    build_field("SIGNATURE", signer_two_signature_position),
                    build_field("DATE", signer_two_date_position),
                ],
            },
        ],
    }
