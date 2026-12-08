"""Sign codes and QR images (research R1, R5)."""
import secrets

import segno

# No 0/O or 1/I, so a code read off a weathered sign can be typed back in.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LENGTH = 8


def random_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def new_code(exists=None, attempts: int = 5) -> str:
    """A code not yet used; ``exists(code)`` defaults to a GateSign lookup."""
    if exists is None:
        from .models import GateSign

        def exists(code):
            return GateSign.objects.filter(code=code).exists()

    for _ in range(attempts):
        code = random_code()
        if not exists(code):
            return code
    raise RuntimeError("Could not generate a unique sign code.")


def qr_svg(link: str, scale: int = 10) -> str:
    """An inline SVG QR code with error-correction level Q (survives dirt and weather)."""
    return segno.make(link, error="q").svg_inline(scale=scale, border=4, dark="#111")
