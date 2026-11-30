
import frappe
from frappe.utils.data import parse_json

from .documents import (
    build_two_signer_payload,
    upload_pdf_for_signing,
)
from .signing import validate_signing_fields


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


@frappe.whitelist()
def create_envelope_from_signature_request(signature_request_name: str) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if request.status != "Draft":
        frappe.throw("Only Draft signature requests can create envelopes.")

    if request.document_id:
        frappe.throw("An envelope already exists for this signature request.")

    if not request.signing_fields:
        frappe.throw("Please save the signing layout before creating the envelope.")

    contract = frappe.get_doc("Contract", request.contract)
    version = frappe.get_doc("Contract Version", request.version)

    if version.contract != contract.name:
        frappe.throw("The selected version does not belong to this contract.")

    if not version.document:
        frappe.throw("Please upload a PDF in the selected Contract Version.")

    if not contract.contract_owner:
        frappe.throw("Please assign a Contract Owner.")

    if not contract.counterparty:
        frappe.throw("Please select a Counterparty.")

    owner = frappe.db.get_value(
        "User",
        contract.contract_owner,
        ["full_name", "email"],
        as_dict=True,
    )

    if not owner or not owner.email or"@" not in owner.email:
        frappe.throw("The Contract Owner must have a valid email address.")

    counterparty = frappe.db.get_value(
        "Counterparty",
        contract.counterparty,
        ["party_name", "contact_person", "email"],
        as_dict=True,
    )

    if not counterparty or not counterparty.email:
        frappe.throw("Please provide the Counterparty email address.")

    signing_fields = validate_signing_fields(
        parse_json(request.signing_fields)
        if isinstance(request.signing_fields, str)
        else request.signing_fields
    )

    positions = {
        (field["signer"], field["type"]): {
            "page": field["page"],
            "x": field["x"],
            "y": field["y"],
            "width": field["width"],
            "height": field["height"],
        }
        for field in signing_fields
    }

    payload = build_two_signer_payload(
        document_title=contract.contract_title,
        signer_one_name=owner.full_name or contract.contract_owner,
        signer_one_email=owner.email,
        signer_two_name=counterparty.contact_person or counterparty.party_name,
        signer_two_email=counterparty.email,
        signer_one_signature_position=positions[(1, "SIGNATURE")],
        signer_one_date_position=positions[(1, "DATE")],
        signer_two_signature_position=positions[(2, "SIGNATURE")],
        signer_two_date_position=positions[(2, "DATE")],
    )

    result = create_envelope_for_signature_request(
        signature_request_name=request.name,
        file_url=version.document,
        payload=payload,
    )

    result["recipients"] = [
        {
            "name": owner.full_name or contract.contract_owner,
            "email": owner.email,
            "signing_order": 1,
        },
        {
            "name": counterparty.contact_person or counterparty.party_name,
            "email": counterparty.email,
            "signing_order": 2,
        },
    ]

    return result
