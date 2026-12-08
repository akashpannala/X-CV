import httpx
from backend.config import settings

BASE_URL = f"{settings.supabase_url.rstrip('/')}/rest/v1"

HEADERS = {
    "apikey": settings.supabase_service_key,
    "Authorization": f"Bearer {settings.supabase_service_key}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def _record_db_error(operation: str):
    try:
        from backend.observability import DB_ERRORS
        DB_ERRORS.labels(operation=operation).inc()
    except Exception:
        pass


def _handle_response(response: httpx.Response):
    if response.status_code >= 400:
        raise Exception(f"Supabase Error [{response.status_code}]: {response.text}")
    if response.text:
        return response.json()
    return []


def select(table: str, params: dict | None = None):
    try:
        response = httpx.get(
            f"{BASE_URL}/{table}",
            headers=HEADERS,
            params=params or {},
            timeout=15,
        )
        return _handle_response(response)
    except Exception:
        _record_db_error("select")
        raise


def insert(table: str, data: dict | list[dict], returning: bool = True):
    headers = {**HEADERS}
    if returning:
        headers["Prefer"] = "return=representation"
    try:
        response = httpx.post(
            f"{BASE_URL}/{table}",
            headers=headers,
            json=data,
            timeout=15,
        )
        return _handle_response(response)
    except Exception:
        _record_db_error("insert")
        raise


def update(table: str, data: dict, field: str, value, returning: bool = True):
    headers = {**HEADERS}
    if returning:
        headers["Prefer"] = "return=representation"
    try:
        response = httpx.patch(
            f"{BASE_URL}/{table}",
            headers=headers,
            params={field: f"eq.{value}"},
            json=data,
            timeout=15,
        )
        return _handle_response(response)
    except Exception:
        _record_db_error("update")
        raise


def delete(table: str, field: str, value):
    try:
        response = httpx.delete(
            f"{BASE_URL}/{table}",
            headers=HEADERS,
            params={field: f"eq.{value}"},
            timeout=15,
        )
        return _handle_response(response)
    except Exception:
        _record_db_error("delete")
        raise
