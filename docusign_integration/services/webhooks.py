
import hmac

import frappe
from frappe.utils import now_datetime
from frappe.utils.data import parse_json

from .completion import complete_signature_request


EVENT_STATUSES = {
    "DOCUMENT_SENT": "Sent",
    "DOCUMENT_OPENED": "In Progress",
    "DOCUMENT_SIGNED": "In Progress",
    "DOCUMENT_RECIPIENT_COMPLETED": "In Progress",
    "DOCUMENT_REJECTED": "Rejected",
    "DOCUMENT_CANCELLED": "Cancelled",
}

CONTRACT_EVENT_STATUSES = {
    "DOCUMENT_SENT": "Sent for Signature",
    "DOCUMENT_SIGNED": "Partially Signed",
    "DOCUMENT_REJECTED": "Rejected",
    "DOCUMENT_CANCELLED": "Cancelled",
}


def get_contract_status_for_event(event: str) -> str | None:
    return CONTRACT_EVENT_STATUSES.get(event)


STATUS_ORDER = {
    "Draft": 0,
    "Sent": 1,
    "In Progress": 2,
    "Completed": 3,
}


def update_contract_status_for_event(signature_request, event: str) -> None:
    if signature_request.contract_amendment:
        return

    target_status = get_contract_status_for_event(event)

    if not target_status:
        return

    allowed_statuses = {
        "DOCUMENT_SENT": ("Approved", "Sent for Signature"),
        "DOCUMENT_SIGNED": ("Approved", "Sent for Signature", "Partially Signed"),
        "DOCUMENT_REJECTED": ("Approved", "Sent for Signature", "Partially Signed"),
        "DOCUMENT_CANCELLED": ("Approved", "Sent for Signature", "Partially Signed"),
    }

    contract = frappe.get_doc("Contract", signature_request.contract)

    if contract.contract_status not in allowed_statuses[event]:
        return

    contract.contract_status = target_status
    contract.save(ignore_permissions=True)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def receive_documenso_webhook() -> dict:
    request = frappe.local.request
    provided_secret = request.headers.get("X-Documenso-Secret", "")

    settings = frappe.get_single("Documenso Settings")
    expected_secret = settings.get_password("webhook_secret")

    if not expected_secret or not hmac.compare_digest(
        provided_secret, expected_secret
    ):
        frappe.throw(
            "Invalid Documenso webhook secret.",
            frappe.PermissionError,
        )

    body = parse_json(request.get_data(as_text=True))

    if not isinstance(body, dict):
        frappe.throw("Invalid webhook payload.")

    event = body.get("event")
    payload = body.get("payload")

    if not isinstance(payload, dict):
        frappe.throw("Invalid webhook payload.")

    envelope_id = payload.get("envelopeId")

    if event not in EVENT_STATUSES and event != "DOCUMENT_COMPLETED":
        return {"success": True, "ignored": True}

    if not envelope_id:
        frappe.throw("Webhook payload is missing the envelope ID.")

    requests = frappe.get_all(
        "Signature Request",
        filters={"document_id": envelope_id},
        fields=["name"],
        limit_page_length=2,
    )

    if len(requests) != 1:
        return {"success": True, "ignored": True}

    signature_request = frappe.get_doc(
        "Signature Request", requests[0].name
    )

    if event == "DOCUMENT_COMPLETED":
        result = complete_signature_request(signature_request)

        return {
            "success": True,
            "status": result["signature_request_status"],
            "contract_status": result.get("contract_status"),
            "amendment_status": result.get("amendment_status"),
        }

    if signature_request.status in (
        "Completed",
        "Rejected",
        "Cancelled",
        "Failed",
    ):
        return {"success": True, "ignored": True}

    target_status = EVENT_STATUSES[event]

    current_order = STATUS_ORDER.get(signature_request.status, -1)
    target_order = STATUS_ORDER.get(target_status, -1)

    if target_order < current_order:
        return {"success": True, "ignored": True}

    signature_request.status = target_status

    if event == "DOCUMENT_SENT" and not signature_request.sent_on:
        signature_request.sent_on = now_datetime()

    signature_request.save(ignore_permissions=True)
    update_contract_status_for_event(signature_request, event)

    return {
        "success": True,
        "status": signature_request.status,
    }
