"""Set a new password for the three demo accounts and save it to a git-ignored file.

    python scripts/reset_demo_login.py                 # generates a password
    DEMO_PASSWORD=your-own-password python scripts/reset_demo_login.py

The seed script prints the original random password only once. Run this if it was lost. The password is
written to .runtime/demo-login.txt (ignored by Git) and is never printed. Only the demo accounts change.
"""
import asyncio
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password, verify_password  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.user import User  # noqa: E402

ACCOUNTS = ["researcher@virasat.local", "admin@virasat.local", "contributor@virasat.local"]
OUT = Path(__file__).resolve().parent.parent / ".runtime" / "demo-login.txt"


async def main() -> None:
    password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(12)
    if len(password) < 8:
        raise SystemExit("DEMO_PASSWORD must be at least 8 characters.")
    changed = []
    async with AsyncSessionLocal() as db:
        for email in ACCOUNTS:
            user = await db.scalar(select(User).where(User.email == email))
            if user is None:
                continue
            user.hashed_password = hash_password(password)
            changed.append((email, user.role))
        await db.commit()
        for email, _ in changed:  # prove the new password works before reporting success
            user = await db.scalar(select(User).where(User.email == email))
            assert verify_password(password, user.hashed_password)
    await engine.dispose()
    if not changed:
        raise SystemExit("No demo accounts found. Run scripts/seed.py first.")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("Virasat Atlas demo logins (all three share this password)\n\n"
                   + "".join(f"{email}   ({role})\n" for email, role in changed)
                   + f"\npassword: {password}\n", encoding="utf-8")
    print(f"Reset {len(changed)} demo account(s): {', '.join(email for email, _ in changed)}")
    print(f"Saved to {OUT} (git-ignored). The password is not printed here.")


if __name__ == "__main__":
    asyncio.run(main())
