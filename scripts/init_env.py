"""Ensure .env exists and has a JWT_SECRET. Existing values are never changed."""

import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    target = ROOT / ".env"
    current = target.read_text(encoding="utf-8-sig") if target.exists() else ""
    if re.search(r"^JWT_SECRET=[ \t]*\S", current, flags=re.MULTILINE):
        print(".env already configured - left untouched.")
        return
    content = current if current.strip() else (ROOT / ".env.example").read_text(encoding="utf-8")
    line = f"JWT_SECRET={secrets.token_urlsafe(48)}"
    content, replaced = re.subn(r"^JWT_SECRET=[ \t]*$", lambda _: line, content, flags=re.MULTILINE)
    if not replaced:
        content = f"{content.rstrip()}\n{line}\n"
    target.write_text(content, encoding="utf-8")
    print("Wrote a freshly generated JWT_SECRET to .env.")


if __name__ == "__main__":
    main()
