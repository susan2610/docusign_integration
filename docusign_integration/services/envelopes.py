import frappe
from .documents import upload_pdf_for_signing


def create_envelope_for_signature_request(
    signature_request_name: str,
    file_url: str,
    payload: dict,
) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if request.status != "Draft":
        frappe.throw("Only Draft signature requests can create envelopes.")

    if request.document_id:
        frappe.throw("An envelope already exists for this signature request.")

    payload["externalId"] = signature_request_name

    response = upload_pdf_for_signing(file_url, payload)
    envelope_id = response.get("id")

    if not envelope_id:
        frappe.throw("Documenso did not return an envelope ID.")

    request.document_id = envelope_id
    request.save()

    return {
        "success": True,
        "envelope_id": envelope_id,
        "status": request.status,
    }
    