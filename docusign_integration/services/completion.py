import frappe
from frappe.utils import now_datetime
from frappe.model.workflow import apply_workflow

from .api import send_get_request
from .documents import retrieve_signed_pdf


def complete_signature_request(signature_request):
    original_user = frappe.session.user

    try:
        # Use Administrator only while processing completion.
        if original_user != "Administrator":
            frappe.set_user("Administrator")

        signature_request = frappe.get_doc(
            "Signature Request", signature_request.name
        )

        if not signature_request.document_id:
            frappe.throw("No Documenso envelope is linked to this request.")

        # Verify the actual Documenso envelope.
        response = send_get_request(
            f"envelope/{signature_request.document_id}"
        )

        if response.get("id") != signature_request.document_id:
            frappe.throw("The Documenso envelope ID does not match.")

        if response.get("status") != "COMPLETED":
            frappe.throw("The Documenso envelope is not fully completed.")

        # Retrieve the signed PDF before changing completion status.
        retrieve_signed_pdf(signature_request)

        if not signature_request.signed_document:
            frappe.throw("The signed PDF could not be attached.")

        # Mark the Signature Request completed.
        if signature_request.status != "Completed":
            signature_request.status = "Completed"
            signature_request.completed_on = now_datetime()
            signature_request.save()

        # Apply the actual Frappe workflow actions.
        contract = frappe.get_doc("Contract", signature_request.contract)

        if contract.contract_status in ("Sent for Signature", "Partially Signed"):
            apply_workflow(contract, "Complete Signing")
            contract.reload()

        if contract.contract_status == "Executed":
            apply_workflow(contract, "Activate Contract")
            contract.reload()

        if contract.contract_status != "Active":
            frappe.throw(
                "The contract could not be advanced to Active through the workflow."
            )

        return {
            "success": True,
            "signature_request_status": signature_request.status,
            "contract_status": contract.contract_status,
            "signed_document": signature_request.signed_document,
        }

    finally:
        # Restore the original user, including Guest for webhook requests.
        if frappe.session.user != original_user:
            frappe.set_user(original_user)
