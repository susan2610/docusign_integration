import frappe
from frappe.utils import now_datetime
from frappe.model.workflow import apply_workflow
from .api import send_get_request
from .documents import retrieve_signed_pdf


def complete_signature_request(signature_request):
    original_user = frappe.session.user

    try:
        if original_user != "Administrator":
            frappe.set_user("Administrator")

        signature_request = frappe.get_doc(
            "Signature Request", signature_request.name
        )

        if not signature_request.document_id:
            frappe.throw("No Documenso envelope is linked to this request.")

        response = send_get_request(
            f"envelope/{signature_request.document_id}"
        )

        if response.get("id") != signature_request.document_id:
            frappe.throw("The Documenso envelope ID does not match.")

        if response.get("status") != "COMPLETED":
            frappe.throw("The Documenso envelope is not fully completed.")

        existing_signed_document = signature_request.signed_document
        signed_document = retrieve_signed_pdf(signature_request)

        signature_request.signed_document = signed_document

        if signed_document != existing_signed_document:
            signature_request.save(ignore_permissions=True)

        signature_request.reload()

        if not signature_request.signed_document:
            frappe.throw("The signed PDF could not be attached.")

        if signature_request.status != "Completed":
            signature_request.status = "Completed"
            signature_request.completed_on = now_datetime()
            signature_request.save()

        # Amendment signing completion
        if signature_request.contract_amendment:
            amendment = frappe.get_doc(
                "Contract Amendment",
                signature_request.contract_amendment,
            )

            if amendment.status == "Executed":
                return {
                    "success": True,
                    "signature_request_status": signature_request.status,
                    "amendment_status": amendment.status,
                    "signed_document": signature_request.signed_document,
                }

            if amendment.status != "Sent for Signature":
                frappe.throw(
                    "The Contract Amendment must be Sent for Signature "
                    "before completing signing."
                )

            amendment.document = signature_request.signed_document
            amendment.save()

            try:
                apply_workflow(amendment, "Complete Signing")
                amendment.reload()
            except Exception:
                frappe.log_error(
                    title="Documenso Amendment Completion Workflow Error",
                    message=frappe.get_traceback(),
                )
                raise

            if amendment.status != "Executed":
                frappe.throw(
                    "The amendment could not be marked as Executed."
                )

            return {
                "success": True,
                "signature_request_status": signature_request.status,
                "amendment_status": amendment.status,
                "signed_document": signature_request.signed_document,
            }

        contract = frappe.get_doc("Contract", signature_request.contract)
        current_version = next(
            (
                row for row in contract.version_history
                if row.name == signature_request.version
                and row.is_current_version
            ),
            None,
        )

        if not current_version:
            frappe.throw(
                "The Signature Request version is not the current "
                "version of this Contract."
            )

        if current_version.document != signature_request.signed_document:
            frappe.db.set_value(
                "Contract Version",
                current_version.name,
                "document",
                signature_request.signed_document,
                update_modified=False,
            )
        if contract.contract_status == "Approved":
            try:
                apply_workflow(contract, "Send for Signature")
                contract.reload()
            except Exception:
                frappe.log_error(
                    title="Documenso Send for Signature Workflow Error",
                    message=frappe.get_traceback(),
                )
                raise

        if contract.contract_status in ("Sent for Signature", "Partially Signed"):
            try:
                apply_workflow(contract, "Complete Signing")
                contract.reload()
            except Exception:
                frappe.log_error(
                    title="Documenso Complete Signing Workflow Error",
                    message=frappe.get_traceback(),
                )
                raise

        if contract.contract_status == "Executed":
            try:
                apply_workflow(contract, "Activate Contract")
                contract.reload()
            except Exception:
                frappe.log_error(
                    title="Documenso Activate Contract Workflow Error",
                    message=frappe.get_traceback(),
                )
                raise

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
        if frappe.session.user != original_user:
            frappe.set_user(original_user)
