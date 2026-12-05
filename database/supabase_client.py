"""Create a cached Supabase client using server-only credentials."""

from flask import current_app
from httpx import HTTPError
from supabase import Client, SupabaseException, create_client


class SupabaseConfigurationError(RuntimeError):
    """A missing or invalid Supabase configuration."""

    def __init__(
        self,
        message: str,
        code: str = "supabase_not_configured",
        status_code: int = 503,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def get_supabase_client() -> Client:
    """Return the app-scoped Supabase client or report missing configuration."""
    client = current_app.extensions.get("supabase_client")
    if client is not None:
        return client

    supabase_url = current_app.config.get("SUPABASE_URL")
    service_role_key = current_app.config.get("SUPABASE_SERVICE_ROLE_KEY")
    if isinstance(supabase_url, str):
        supabase_url = supabase_url.strip()
    if isinstance(service_role_key, str):
        service_role_key = service_role_key.strip()
    if not supabase_url or not service_role_key:
        raise SupabaseConfigurationError(
            "Supabase is not configured. Set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY in your .env file."
        )

    try:
        client = create_client(supabase_url, service_role_key)
    except (HTTPError, SupabaseException, ValueError) as error:
        raise SupabaseConfigurationError(
            "The Supabase client could not be configured.",
            "supabase_configuration_error",
        ) from error

    current_app.extensions["supabase_client"] = client
    return client
