
# Documenso Integration

A Frappe application that integrates Documenso with the Contract Management application to provide electronic signature capabilities for contracts and contract amendments.

The application connects to the Documenso API v2 to create and distribute signing envelopes, track signature progress, retrieve signed documents, and synchronize signing completion with Frappe records.

## Demo

[View CLM Project Demo](https://drive.google.com/drive/folders/1s5wD5Ai_gyHXCnEG7eJGt0ocyg4Ny2kt?usp=drive_link)

The demonstration includes:

Signature Request Creation → Envelope Distribution → Two-Party Signing → Signed PDF Retrieval → Contract Execution → Amendment Signing

## Project Highlights

- Documenso API v2 integration.
- Centralized Documenso configuration.
- Signature request management from Frappe Desk.
- Envelope creation and distribution.
- Multi-party electronic signing.
- Signed PDF retrieval and attachment.
- Contract and amendment workflow synchronization.
- Webhook event handling.
- Manual signature status synchronization.

## Project Overview

Electronic signatures are an important part of the contract lifecycle. Managing signing requests separately from the contract system can make it difficult to track signing progress and maintain completed documents.

This application integrates Documenso directly with Frappe so that contract managers can initiate and monitor signing requests from the Contract Management application.

## Features

### Documenso API Integration

- Integrates with the Documenso API v2.
- Supports API connection verification.
- Centralizes API configuration through Documenso Settings.
- Handles communication with the Documenso service.
- Supports envelope retrieval and status checking.

### Signature Request Management

- Creates Signature Requests from Frappe Desk.
- Supports contract and contract amendment signing.
- Stores signing request information.
- Configures signer details and signature field positions.
- Supports multiple signers.
- Tracks envelope identifiers and signing status.

### Envelope Creation and Distribution

- Creates Documenso signing envelopes.
- Configures recipients and signing order.
- Distributes envelopes to the required signers.
- Tracks envelope distribution and signing progress.
- Prevents invalid signing requests based on document and workflow status.

### Electronic Signing

- Supports two-party electronic signing.
- Tracks individual signer information.
- Records signing progress and timestamps.
- Retrieves the completed signed PDF from Documenso.
- Attaches the signed document to the corresponding Frappe records.

### Contract Lifecycle Synchronization

For regular contract signing:

- Updates the Signature Request after completion.
- Attaches the signed PDF to the current contract version.
- Updates the Contract workflow.
- Advances the contract through its signing and execution lifecycle.

For amendment signing:

- Links the Signature Request to the Contract Amendment.
- Retrieves the completed signed amendment document.
- Updates the amendment document.
- Marks the amendment as Executed after successful completion.
- Triggers the creation of a new version-history entry in the original Contract.

### Webhook Integration

- Provides a whitelisted webhook endpoint for Documenso events.
- Validates incoming requests using the configured webhook secret.
- Handles completed-document events.
- Invokes the signing completion service.
- Supports safe handling of repeated completion processing.

Webhook endpoint:

```text
/api/method/docusign_integration.services.webhooks.receive_documenso_webhook
```

### Manual Synchronization

The application also supports manual synchronization of Signature Requests.

Manual synchronization:

- Retrieves the latest envelope information from Documenso.
- Checks the envelope completion status.
- Retrieves the signed PDF when signing is completed.
- Updates the corresponding Contract or Contract Amendment.
- Synchronizes the signing status with Frappe.

This provides an alternative synchronization mechanism when webhook delivery is unavailable.

## Technology Stack

| Layer | Technology |
|---|---|
| Framework | Frappe Framework |
| Language | Python |
| HTTP Communication | Python Requests |
| Electronic Signature Provider | Documenso |
| API | Documenso API v2 |
| Integration | Frappe application |

## Application Architecture

The application is organized around Documenso configuration, signing requests, envelope services, and completion handling.

Main components include:

| Component | Responsibility |
|---|---|
| Documenso Settings | API credentials and integration configuration |
| Signature Request | Stores signing request information |
| Envelope Service | Creates and distributes envelopes |
| Document Service | Retrieves and handles signed documents |
| Completion Service | Synchronizes completed signing requests |
| Webhook Service | Receives and processes Documenso events |

## Installation

### Requirements

- Frappe Framework and Frappe Bench.
- Python.
- MariaDB.
- Redis.
- Documenso account with API access.
- Contract Management application for the integrated contract lifecycle.

### Get the Application

From your Frappe Bench directory:

```bash
bench get-app https://github.com/susan2610/docusign_integration.git --branch develop
```

Install it on your site:

```bash
bench --site your-site-name install-app docusign_integration
```

The Contract Management application should also be installed for the complete contract signing workflow.

## Configuration

### Documenso Settings

Open Documenso Settings in Frappe Desk and configure:

| Setting | Description |
|---|---|
| API Base URL | Documenso API endpoint |
| API Token | Authentication token for API requests |
| Webhook Secret | Secret used to validate incoming webhook requests |
| Signing Configuration | Signing order and related options |
| Date Format | Format used for signing dates |
| Timezone | Timezone used for signing timestamps |
| Signature Fields | Signature and date field positions |

Hosted Documenso API v2 endpoint:

```text
https://app.documenso.com/api/v2
```

API tokens and webhook secrets must be stored securely and must not be committed to version control.

### Webhook Setup

Configure the following endpoint in your Documenso webhook settings:

```text
https://your-domain/api/method/docusign_integration.services.webhooks.receive_documenso_webhook
```

Replace `your-domain` with the publicly accessible URL of your Frappe site.

Configure the same webhook secret in Documenso and Frappe Documenso Settings.

The webhook endpoint validates incoming requests before processing supported events.

## Signing Workflow

### Contract Signing

1. Create a contract in the Contract Management application.
2. Prepare the contract document.
3. Create a Signature Request linked to the contract.
4. Configure the required signers and signature fields.
5. Create the Documenso envelope.
6. Distribute the envelope.
7. Signers complete their signing actions through Documenso.
8. Retrieve the completed signed PDF.
9. Update the Signature Request and current contract version.
10. Advance the Contract workflow to Executed and Active.

### Amendment Signing

1. Create an amendment linked to an existing contract.
2. Complete the internal amendment approval process.
3. Move the amendment to Sent for Signature.
4. Create a Signature Request linked to the amendment.
5. Create and distribute the Documenso envelope.
6. Obtain signatures from the required parties.
7. Retrieve the signed amendment PDF.
8. Update the Signature Request and amendment records.
9. Mark the amendment as Executed.
10. Add the signed amendment document to the original contract's version history.

## Webhook Processing

Documenso sends webhook events to the configured Frappe endpoint.

The webhook service:

1. Receives the incoming event.
2. Validates the configured webhook secret.
3. Identifies the relevant Documenso envelope.
4. Processes supported completion events.
5. Invokes the completion service.
6. Retrieves the signed document and updates the related Frappe records.

The completion service checks the envelope's completion status before applying the corresponding workflow updates.

## Synchronization and Error Handling

The application supports manual synchronization through the Signature Request workflow.

This allows the latest Documenso envelope status and completed signed document to be retrieved directly from Documenso.

Completion processing also includes checks to avoid applying the same completed workflow transition repeatedly.

## Testing and Verification

The following scenarios have been manually tested:

- Documenso API connection.
- Envelope creation.
- Envelope distribution.
- Two-party electronic signing.
- Signed PDF retrieval.
- Contract completion through manual synchronization.
- Amendment completion through manual synchronization.
- Contract version-history updates after amendment execution.
- Webhook endpoint reachability.
- Documenso test-event delivery.

Note: Full automatic webhook completion for an actual completed signing envelope still requires end-to-end verification.

## Dependencies

This application is designed to integrate with:

- Frappe Framework.
- Contract Management application.
- Documenso API v2.

## Repositories

- [Documenso Integration](https://github.com/susan2610/docusign_integration)
- [Contract Management](https://github.com/susan2610/contract_management)

## Demo

[View CLM Project Demonstration](https://drive.google.com/drive/folders/1s5wD5Ai_gyHXCnEG7eJGt0ocyg4Ny2kt?usp=drive_link)
