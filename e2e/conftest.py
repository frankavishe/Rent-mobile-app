"""End-to-end helpers: drive the running Docker Compose stack over HTTP.

Needs the stack up (`docker compose up -d`), migrated and seeded (`seed_demo`). OTP codes and
mobile-money request ids are read from `docker compose logs api`, where the console backends write
them; payments are settled through the real signed `/api/v1/payments/callback/`.
"""

import hashlib
import hmac
import json
import os
import random
import re
import subprocess
import time
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:8000").rstrip("/")
API = f"{BASE_URL}/api/v1"
DEMO_TENANT = "+255700000097"


def _env_file() -> dict[str, str]:
    values = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


CALLBACK_SECRET = os.environ.get("PAYMENT_CALLBACK_SECRET") or _env_file().get(
    "PAYMENT_CALLBACK_SECRET", "dev-secret"
)


def compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True
    )
    return result.stdout + result.stderr


def manage_shell(code: str) -> str:
    """Run Python in the api container (Django shell) and return its stdout, stripped."""
    return compose("exec", "-T", "api", "python", "manage.py", "shell", "-c", code).strip()


def _wait_for_log(pattern: str, timeout: float = 15.0) -> str:
    regex = re.compile(pattern)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        matches = regex.findall(compose("logs", "api", "--no-color"))
        if matches:
            return matches[-1]
        time.sleep(0.5)
    raise AssertionError(f"No log line matching {pattern!r} within {timeout}s")


def latest_otp(phone: str) -> str:
    return _wait_for_log(rf"\[SMS to {re.escape(phone)}\] Dalali: msimbo wako ni (\d{{6}})")


def latest_collect_request(phone: str) -> str:
    return _wait_for_log(rf"\[MobileMoney collect TSh [\d,]+ from {re.escape(phone)} via \w+ request=([0-9a-f-]+)\]")


def random_phone() -> str:
    return f"+25571{random.randint(0, 9_999_999):07d}"


@pytest.fixture
def client() -> requests.Session:
    session = requests.Session()
    session.headers["Accept"] = "application/json"
    return session


def login(session: requests.Session, phone: str) -> dict:
    """Phone + OTP login; sets the bearer header on the session and returns the verify response."""
    r = session.post(f"{API}/auth/otp/request/", json={"phone": phone})
    assert r.status_code == 200, r.text
    code = latest_otp(phone)
    r = session.post(f"{API}/auth/otp/verify/", json={"phone": phone, "code": code})
    assert r.status_code == 200, r.text
    body = r.json()
    session.headers["Authorization"] = f"Bearer {body['access']}"
    return body


def post_callback(session: requests.Session, payload: dict, secret: str = CALLBACK_SECRET) -> requests.Response:
    raw = json.dumps(payload).encode()
    signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return session.post(
        f"{API}/payments/callback/",
        data=raw,
        headers={"Content-Type": "application/json", "X-Dalali-Signature": signature},
    )


def settle(session: requests.Session, request_id: str, amount_tsh: int, ok: bool = True) -> requests.Response:
    return post_callback(session, {
        "request_id": request_id,
        "provider_ref": f"E2E{request_id[:8].upper()}",
        "status": "succeeded" if ok else "failed",
        "amount_tsh": amount_tsh,
        "error": "" if ok else "declined",
    })
