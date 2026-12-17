import frappe

from .documents import build_two_signer_payload, upload_pdf_for_signing
from .signing import validate_signing_fields


@frappe.whitelist()
def create_envelope_from_signature_request(signature_request_name: str) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if request.status != "Draft":
        frappe.throw("Only Draft signature requests can create envelopes.")

    if request.document_id:
        frappe.throw(
            "This Signature Request already has a Documenso envelope. "
            "Create a new Draft Signature Request to use the saved signing layout."
        )

    if not request.signing_fields:
        frappe.throw("Please save the signing field positions before creating an envelope.")

    signing_fields = validate_signing_fields(request.signing_fields)

    contract = frappe.get_doc("Contract", request.contract)
    version = next(
        (row for row in contract.version_history if row.name == request.version),
        None,
    )

    if not version:
        frappe.throw("The selected version does not belong to this contract.")

    if request.version != contract.contract_version:
        frappe.throw(
            "The Signature Request must use the Contract's current version."
        )

    if not version.document:
        frappe.throw("Please upload a PDF in the selected Contract Version.")

    if not contract.contract_owner:
        frappe.throw("Please assign a Contract Owner.")

    if not contract.counterparty:
        frappe.throw("Please select a Counterparty.")

    owner_record = frappe.db.get_value(
        "User",
        contract.contract_owner,
        ["full_name", "email"],
        as_dict=True,
    )

    if (
        not owner_record
        or not owner_record.email
        or "@" not in owner_record.email
    ):
        frappe.throw("The Contract Owner must have a valid email address.")

    counterparty_record = frappe.db.get_value(
        "Counterparty",
        contract.counterparty,
        ["party_name", "contact_person", "email"],
        as_dict=True,
    )

    if (
        not counterparty_record
        or not counterparty_record.email
        or "@" not in counterparty_record.email
    ):
        frappe.throw("Please provide a valid Counterparty email address.")

    owner = {
        "name": owner_record.full_name or contract.contract_owner,
        "email": owner_record.email,
    }

    counterparty = {
        "name": (
            counterparty_record.contact_person
            or counterparty_record.party_name
        ),
        "email": counterparty_record.email,
    }

    payload = build_two_signer_payload(
        document_title=contract.contract_title,
        signer_one_name=owner["name"],
        signer_one_email=owner["email"],
        signer_two_name=counterparty["name"],
        signer_two_email=counterparty["email"],
        signing_fields=signing_fields,
    )
    payload["externalId"] = request.name

    response = upload_pdf_for_signing(version.document, payload)
    envelope_id = response.get("id")

    if not envelope_id:
        frappe.throw("Documenso did not return an envelope ID.")

    request.document_id = envelope_id
    request.save()

    # Persist the ID so a retry cannot create a duplicate envelope.
    frappe.db.commit()

    return {
        "success": True,
        "envelope_id": envelope_id,
        "status": request.status,
        "recipients": [
            {
                "name": owner["name"],
                "email": owner["email"],
                "signing_order": 1,
            },
            {
                "name": counterparty["name"],
                "email": counterparty["email"],
                "signing_order": 2,
            },
        ],
    }


@frappe.whitelist()
def create_envelope_from_amendment_signature_request(
    signature_request_name: str,
) -> dict:
    request = frappe.get_doc("Signature Request", signature_request_name)
    request.check_permission("write")

    if not request.contract_amendment:
        frappe.throw("Please select a Contract Amendment.")

    if request.contract:
        frappe.throw(
            "An amendment signing request must not have a Contract linked directly."
        )

    if request.status != "Draft":
        frappe.throw("Only Draft signature requests can create envelopes.")

    if request.document_id:
        frappe.throw(
            "This Signature Request already has a Documenso envelope."
        )

    if not request.signing_fields:
        frappe.throw(
            "Please save the signing field positions before creating an envelope."
        )

    signing_fields = validate_signing_fields(request.signing_fields)

    amendment = frappe.get_doc(
        "Contract Amendment", request.contract_amendment
    )

    if amendment.status not in ("Approved", "Sent for Signature"):
        frappe.throw(
            "The Contract Amendment must be Approved before creating an envelope."
        )

    if not amendment.document:
        frappe.throw(
            "Please upload the complete amended contract PDF."
        )

    contract = frappe.get_doc(
        "Contract", amendment.original_contract
    )

    if not contract.contract_owner:
        frappe.throw("Please assign a Contract Owner.")

    if not contract.counterparty:
        frappe.throw("Please select a Counterparty.")

    owner_record = frappe.db.get_value(
        "User",
        contract.contract_owner,
        ["full_name", "email"],
        as_dict=True,
    )

    if (
        not owner_record
        or not owner_record.email
        or "@" not in owner_record.email
    ):
        frappe.throw("The Contract Owner must have a valid email address.")

    counterparty_record = frappe.db.get_value(
        "Counterparty",
        contract.counterparty,
        ["party_name", "contact_person", "email"],
        as_dict=True,
    )

    if (
        not counterparty_record
        or not counterparty_record.email
        or "@" not in counterparty_record.email
    ):
        frappe.throw("Please provide a valid Counterparty email address.")

    owner = {
        "name": owner_record.full_name or contract.contract_owner,
        "email": owner_record.email,
    }

    counterparty = {
        "name": (
            counterparty_record.contact_person
            or counterparty_record.party_name
        ),
        "email": counterparty_record.email,
    }

    payload = build_two_signer_payload(
        document_title=amendment.amendment_title,
        signer_one_name=owner["name"],
        signer_one_email=owner["email"],
        signer_two_name=counterparty["name"],
        signer_two_email=counterparty["email"],
        signing_fields=signing_fields,
    )

    payload["externalId"] = request.name

    response = upload_pdf_for_signing(
        amendment.document,
        payload,
    )

    envelope_id = response.get("id")

    if not envelope_id:
        frappe.throw("Documenso did not return an envelope ID.")

    request.document_id = envelope_id
    request.save()

    # Persist the ID so a retry cannot create a duplicate envelope.
    frappe.db.commit()

    return {
        "success": True,
        "envelope_id": envelope_id,
        "status": request.status,
        "recipients": [
            {
                "name": owner["name"],
                "email": owner["email"],
                "signing_order": 1,
            },
            {
                "name": counterparty["name"],
                "email": counterparty["email"],
                "signing_order": 2,
            },
        ],
    }
