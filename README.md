## Project Demo

Watch the demonstration of the Documenso integration within the Contract Lifecycle Management application:

[**View CLM Project Demo on Google Drive**](https://drive.google.com/drive/folders/1s5wD5Ai_gyHXCnEG7eJGt0ocyg4Ny2kt?usp=drive_link)

The demo covers the contract management workflow, document and version management, review and approval processes, and electronic signature integration.

# Docusign Integration

A Frappe application that integrates Documenso with a Contract Lifecycle Management (CLM) system to support electronic signatures and document workflows.

## Features

- Documenso API integration and authentication.
- Centralized API request helpers.
- PDF document preparation and upload.
- Two-signer sequential signing workflow.
- Signing field validation and positioning.
- Documenso envelope creation.
- Separate envelope distribution for signing.
- Manual signature status synchronization.
- Webhook event handling.
- Retrieval of completed signed documents.

## Integration Workflow

1. Configure the Documenso API URL and API key in Documenso Settings.
2. Create a Contract and Contract Version in the Contract Management app.
3. Create a Signature Request.
4. Open the signing editor and place the signature and date fields.
5. Save the signing layout.
6. Click **Create Documenso Envelope**.
7. Review the envelope and recipient details.
8. Click **Distribute for Signing** to send invitations.
9. Use **Sync Status** to manually retrieve the latest envelope status.
10. Once webhook configuration is complete, Documenso events can automatically update the Signature Request and retrieve the signed document.

## Two-Signer Workflow

The current implementation supports two sequential signers:

1. Contract Owner
2. Counterparty

Each signer has a signature field and a date field.

The current signing layout validation supports the four required fields on page 1.

## Configuration

Open the **Documenso Settings** DocType in Frappe Desk and configure:

- Documenso API URL
- API Key
- Integration enabled status
- Webhook Secret

Store credentials securely using Frappe password fields. Never hard-code API keys or webhook secrets in the source code.

## Webhook Configuration

The application includes a webhook receiver for processing Documenso events.

Webhook setup is not yet fully configured or verified in the development environment.

The remaining steps are:

1. Configure a public HTTPS endpoint for the local Frappe site.
2. Configure the webhook URL in Documenso.
3. Configure the matching webhook secret.
4. Subscribe to the required completion event.
5. Test automatic status updates and signed PDF retrieval.

## Main Application Structure

```text
docusign_integration/
├── docusign_integration/
│   ├── doctype/
│   │   └── documenso_settings/
│   ├── page/
│   │   └── signing_editor/
│   └── services/
│       ├── api.py
│       ├── distribution.py
│       ├── documents.py
│       ├── envelopes.py
│       ├── signing.py
│       └── webhooks.py
└── ...
```

## Installation

From an existing Frappe bench:

```bash
bench get-app <repository-url>
bench --site <site-name> install-app docusign_integration
```

After pulling code changes:

```bash
bench --site <site-name> migrate
bench build
```

## Development Notes

- Keep Documenso API operations in focused service modules.
- Use Frappe-supported request and JSON parsing helpers.
- Validate permissions before modifying Signature Requests.
- Keep credentials out of Git.
- Test envelope creation, distribution, manual synchronization, and webhook handling when changing the integration.

## Related Application

This app works with the `contract_management` Frappe application.

Both applications should be installed on the same Frappe site to use the complete contract-signing workflow.

## License

MIT
