"""Append-only audit trail of staff actions (research R5)."""

import datetime
import re
import uuid
from decimal import Decimal

from django.contrib.gis.geos import GEOSGeometry
from django.db import models

from .models import StaffAction

SENSITIVE_MARKERS = ("phone", "nida")
# A repr must never carry a phone or NIDA number: mask any long run of digits.
_LONG_NUMBER = re.compile(r"\+?\d[\d ]{7,}\d")


def _sensitive(field: str) -> bool:
    name = field.lower()
    return any(marker in name for marker in SENSITIVE_MARKERS)


def safe_repr(obj) -> str:
    from accounts.models import User

    if isinstance(obj, User):
        text = obj.full_name or f"User #{obj.pk}"
    else:
        text = str(obj)
    return _LONG_NUMBER.sub("•••", text)[:200]


def json_safe(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else str(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, models.Model):
        return value.pk
    if isinstance(value, GEOSGeometry):
        return {"lat": round(value.y, 6), "lng": round(value.x, 6)}
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(v) for v in value]
    if hasattr(value, "name"):  # files
        return value.name or ""
    return str(value)


def _clean_changes(changes):
    cleaned = {}
    for field, pair in (changes or {}).items():
        if _sensitive(field):
            cleaned[field] = "changed"
        else:
            cleaned[field] = json_safe(pair)
    return cleaned


def snapshot(instance, fields):
    """The current values of `fields`, for a later `diff`."""
    values = {}
    for field in fields:
        attr = field
        try:
            model_field = instance._meta.get_field(field)
            if model_field.is_relation and model_field.many_to_one:
                attr = model_field.attname
        except Exception:  # noqa: BLE001 - not a model field (e.g. a property)
            pass
        values[field] = getattr(instance, attr, None)
    return values


def diff(before, after, fields=None):
    """`{field: [old, new]}` for the fields whose values differ.

    `before`/`after` are model instances or dicts from `snapshot`.
    """
    if not isinstance(before, dict):
        before = snapshot(before, fields)
    if not isinstance(after, dict):
        after = snapshot(after, fields or list(before))
    keys = fields or list(before)
    return {
        key: [json_safe(before.get(key)), json_safe(after.get(key))]
        for key in keys
        if json_safe(before.get(key)) != json_safe(after.get(key))
    }


def record(request, action, obj, *, reason="", changes=None):
    """Write one `StaffAction` for `obj`. Call inside the action's transaction."""
    return StaffAction.objects.create(
        actor=request.user,
        action=action,
        object_type=f"{obj._meta.app_label}.{obj._meta.model_name}",
        object_id=str(obj.pk),
        object_repr=safe_repr(obj),
        reason=reason or "",
        changes=_clean_changes(changes),
    )
