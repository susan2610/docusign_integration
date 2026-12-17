import frappe
from frappe.utils import now_datetime
from frappe.model.workflow import apply_workflow

from .api import send_get_request, send_post_request
from .completion import complete_signature_request
from .envelopes import create_envelope_from_signature_request


@frappe.whitelist(methods=["POST"])
def distribute_envelope_for_signature_request(signature_request_name: str) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if request.status != "Draft":
        frappe.throw("Only Draft signature requests can be distributed.")

    if not request.document_id:
        frappe.throw("Create a Documenso envelope before distributing it.")

    amendment = None

    if request.contract_amendment:
        amendment = frappe.get_doc(
            "Contract Amendment",
            request.contract_amendment,
        )

        if amendment.status not in ("Approved", "Sent for Signature"):
            frappe.throw(
                "The Contract Amendment must be Approved before distribution."
            )

    response = send_post_request(
        "envelope/distribute",
        {"envelopeId": request.document_id},
    )

    request.status = "Sent"
    request.sent_on = now_datetime()
    request.save()

    if amendment and amendment.status == "Approved":
        apply_workflow(amendment, "Send for Signature")
        amendment.reload()

    return {
        "success": True,
        "envelope_id": request.document_id,
        "status": request.status,
        "sent_on": request.sent_on,
        "amendment_status": amendment.status if amendment else None,
        "response": response,
    }


@frappe.whitelist(methods=["POST"])
def sync_signature_request_status(signature_request_name: str) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if not request.document_id:
        frappe.throw("No Documenso envelope is linked to this signature request.")

    response = send_get_request(
        f"envelope/{request.document_id}"
    )

    if response.get("id") != request.document_id:
        frappe.throw("The Documenso envelope ID does not match.")

    envelope_status = response.get("status")

    if envelope_status == "COMPLETED":
        result = complete_signature_request(request)
        return {
            "success": True,
            "envelope_status": envelope_status,
            **result,
        }

    return {
        "success": True,
        "envelope_status": envelope_status,
        "signature_request_status": request.status,
    }


def start_documenso_signing(doc) -> dict:
    """Create and distribute the current contract version after approval."""
    if doc.contract_status != "Approved":
        frappe.throw("Documenso signing can start only for an Approved contract.")

    if not doc.contract_version:
        frappe.throw("Select a current Contract Version before starting signing.")

    requests = frappe.get_all(
        "Signature Request",
        filters={
            "contract": doc.name,
            "version": doc.contract_version,
            "status": "Draft",
        },
        fields=["name"],
        limit_page_length=2,
    )

    if len(requests) != 1:
        frappe.throw(
            "Expected exactly one Draft Signature Request for the current contract version. "
            f"Found {len(requests)}. Contract remains Approved."
        )

    request = frappe.get_doc("Signature Request", requests[0]["name"])
    request.check_permission("write")

    if request.contract != doc.name or request.version != doc.contract_version:
        frappe.throw("The Signature Request does not match the contract's current version.")

    if request.status != "Draft":
        frappe.throw("The selected Signature Request is no longer in Draft status.")

    if not request.document_id:
        result = create_envelope_from_signature_request(request.name)
        envelope_id = result.get("envelope_id")
        if not envelope_id:
            frappe.throw("Documenso did not return an envelope ID.")
        request.document_id = envelope_id

    envelope_id = request.document_id
    response = send_get_request(f"envelope/{envelope_id}")

    if response.get("id") != envelope_id:
        frappe.throw("The Documenso envelope ID does not match the Signature Request.")

    envelope_status = response.get("status")

    if envelope_status == "DRAFT":
        send_post_request(
            "envelope/distribute",
            {"envelopeId": envelope_id},
        )
        response = send_get_request(f"envelope/{envelope_id}")

        if response.get("id") != envelope_id:
            frappe.throw("The Documenso envelope ID did not match after distribution.")

        envelope_status = response.get("status")

    if envelope_status != "PENDING":
        frappe.throw(
            "Documenso distribution could not be confirmed. "
            f"Current envelope status: {envelope_status or 'Unknown'}. "
            "The contract remains Approved."
        )

    request.status = "Sent"
    if not request.sent_on:
        request.sent_on = now_datetime()
    request.save()

    apply_workflow(doc, "Send for Signature")

    return {
        "success": True,
        "signature_request": request.name,
        "envelope_id": envelope_id,
        "envelope_status": envelope_status,
        "contract_status": doc.contract_status,
    }
