from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Add a machine-readable `code` next to `detail` (contracts/api.md)."""
    response = exception_handler(exc, context)
    if response is not None and isinstance(exc, APIException) and isinstance(response.data, dict):
        if "detail" in response.data and "code" not in response.data:
            codes = exc.get_codes()
            response.data["code"] = codes if isinstance(codes, str) else "error"
        # Staff API errors carry extra keys (`status` on a 409, `field_errors` on a 400).
        for key, value in getattr(exc, "extra", {}).items():
            response.data.setdefault(key, value)
    return response
