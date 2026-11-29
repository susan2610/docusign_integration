import frappe
from frappe.utils import now_datetime
from .api import send_post_request

@frappe.whitelist(methods=["POST"])
def distribute_envelope_for_signature_request(signature_request_name: str) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if request.status != "Draft":
        frappe.throw("Only Draft signature requests can be distributed.")

    if not request.document_id:
        frappe.throw("Create a Documenso envelope before distributing it.")

    response = send_post_request(
        "envelope/distribute",
        {"envelopeId": request.document_id},
    )

    request.status = "Sent"
    request.sent_on = now_datetime()
    request.save()

    return {
        "success": True,
        "envelope_id": request.document_id,
        "status": request.status,
        "sent_on": request.sent_on,
        "response": response,
    }