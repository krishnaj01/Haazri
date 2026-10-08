"""Create backend/.env with fresh secrets (keeps any existing file untouched).

uv run python scripts/gen_secrets.py [--host attendance.local]
"""

import argparse
import secrets
from pathlib import Path

from cryptography.fernet import Fernet

from common.security.jwt import generate_rsa_private_key_pem

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="attendance.local")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    target = ROOT / ".env"
    if target.exists() and not args.force:
        raise SystemExit(f"{target} already exists (use --force to overwrite)")

    values = {
        "PUBLIC_HOST": args.host,
        "PUBLIC_URL": f"https://{args.host}",
        "POSTGRES_PASSWORD": secrets.token_urlsafe(24),
        "AUTH_DB_PASSWORD": secrets.token_urlsafe(24),
        "SESSION_DB_PASSWORD": secrets.token_urlsafe(24),
        "ATTENDANCE_DB_PASSWORD": secrets.token_urlsafe(24),
        "ACADEMIC_DB_PASSWORD": secrets.token_urlsafe(24),
        "INTERNAL_TOKEN": secrets.token_urlsafe(48),
        "JWT_PRIVATE_KEY": generate_rsa_private_key_pem().replace("\n", "\\n"),
        "QR_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    }
    lines = []
    for line in (ROOT / ".env.example").read_text().splitlines():
        key = line.split("=", 1)[0]
        lines.append(f'{key}="{values[key]}"' if key in values else line)
    target.write_text("\n".join(lines) + "\n")
    target.chmod(0o600)
    print(f"Wrote {target}.")
    print("Now fill in GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and BOOTSTRAP_ADMIN_EMAILS.")


if __name__ == "__main__":
    main()
