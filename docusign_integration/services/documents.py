import os
import frappe
import json
from .api import get_documenso_settings
from frappe.utils import get_request_session
from frappe.utils.data import parse_json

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
            files={"files": (os.path.basename(file_path), pdf_file, "application/pdf")},
            timeout=60,
        )
    response.raise_for_status()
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
    return {
        "type": "DOCUMENT",
        "title": document_title,
        "recipients": [
            {
                "name": signer_one_name,
                "email": signer_one_email,
                "role": "SIGNER",
                "signingOrder": 1,
                "fields": [
                    {
                        "identifier": 0,
                        "type": "SIGNATURE",
                        **signer_one_signature_position,
                    },
                    {
                        "identifier": 0,
                        "type": "DATE",
                        **signer_one_date_position,
                    },
                ],
            },
            {
                "name": signer_two_name,
                "email": signer_two_email,
                "role": "SIGNER",
                "signingOrder": 2,
                "fields": [
                    {
                        "identifier": 0,
                        "type": "SIGNATURE",
                        **signer_two_signature_position,
                    },
                    {
                        "identifier": 0,
                        "type": "DATE",
                        **signer_two_date_position,
                    },
                ],
            },
        ],
        "meta": {
            "signingOrder": "SEQUENTIAL",
        },
    }