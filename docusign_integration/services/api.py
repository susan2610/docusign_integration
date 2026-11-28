import frappe
from frappe.integrations.utils import make_get_request, make_post_request

def get_documenso_settings() -> dict:
    settings = frappe.get_single("Documenso Settings")

    if not settings.enable_integration:
        frappe.throw("Please enable the Documenso integration in Documenso Settings.")

    api_base_url = (settings.api_base_url or "").strip().rstrip("/")
    api_key = settings.get_password("api_key")

    if not api_base_url:
        frappe.throw("Please enter the Documenso API Base URL.")

    if not api_key:
        frappe.throw("Please enter the Documenso API Key.")

    return {
        "api_base_url": api_base_url,
        "api_key": api_key,
    }

def get_auth_headers(settings: dict | None = None) -> dict:
    """Get authentication headers for Documenso API requests."""

    if settings is None:
        settings = get_documenso_settings()

    return {
        "Authorization": settings["api_key"],
        "Content-Type": "application/json",
    }

def send_get_request(endpoint: str, params: dict | None = None) -> dict:
    """Send a GET request to the Documenso API."""

    settings = get_documenso_settings()
    url = f"{settings['api_base_url']}/{endpoint.lstrip('/')}"

    return make_get_request(
        url,
        headers=get_auth_headers(settings),
        params=params,
    )

def send_post_request(endpoint: str, payload: dict) -> dict:
    """Send a POST request to the Documenso API."""

    settings = get_documenso_settings()
    url = f"{settings['api_base_url']}/{endpoint.lstrip('/')}"

    return make_post_request(
        url,
        headers=get_auth_headers(settings),
        json=payload,
    )

def check_documenso_connection() -> dict:
    """Check the connection to the Documenso API."""

    response = send_get_request("envelope")

    return {
        "connected": True,
        "message": "Successfully connected to Documenso.",
        "envelope_count": response.get("count", 0),
    }