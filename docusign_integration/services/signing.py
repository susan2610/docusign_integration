import json

import frappe
from frappe.utils.data import parse_json


def validate_signing_fields(signing_fields):
    if isinstance(signing_fields, str):
        signing_fields = parse_json(signing_fields)

    if not isinstance(signing_fields, list) or len(signing_fields) != 4:
        frappe.throw("Exactly four signing fields are required.")

    expected_fields = {
        (1, "SIGNATURE"),
        (1, "DATE"),
        (2, "SIGNATURE"),
        (2, "DATE"),
    }
    actual_fields = set()

    for field in signing_fields:
        if not isinstance(field, dict):
            frappe.throw("Invalid signing field data.")

        field_type = field.get("type")
        signer = field.get("signer")

        if (signer, field_type) not in expected_fields:
            frappe.throw("Each signer must have one signature and one date field.")

        actual_fields.add((signer, field_type))

        if field.get("page") != 1:
            frappe.throw("Signing fields must be on page 1.")

        for key in ("x", "y", "width", "height"):
            value = field.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                frappe.throw(f"Invalid {key} position.")

        if not (0 <= field["x"] <= 100 and 0 <= field["y"] <= 100):
            frappe.throw("Signing field position is outside the page.")

        if not (0 < field["width"] <= 100 and 0 < field["height"] <= 100):
            frappe.throw("Invalid signing field dimensions.")

        if field["x"] + field["width"] > 100:
            frappe.throw("Signing field exceeds the page width.")

        if field["y"] + field["height"] > 100:
            frappe.throw("Signing field exceeds the page height.")

    if actual_fields != expected_fields:
        frappe.throw("Each signer must have exactly one signature and one date field.")

    return signing_fields


@frappe.whitelist()
def save_signing_fields(signature_request: str, signing_fields: str) -> dict:
    if "System Manager" not in frappe.get_roles():
        frappe.throw(
            "You are not permitted to save signing layouts.",
            frappe.PermissionError,
        )

    request = frappe.get_doc("Signature Request", signature_request)
    request.check_permission("write")

    if request.status != "Draft":
        frappe.throw("Signing fields can only be changed while the request is in Draft.")

    validated_fields = validate_signing_fields(signing_fields)
    request.signing_fields = json.dumps(validated_fields)
    request.save()

    return {"success": True}
