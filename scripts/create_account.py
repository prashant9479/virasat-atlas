"""Create an account on the live site (or another address), typing the password yourself.

    python scripts/create_account.py                       # the live site
    python scripts/create_account.py http://127.0.0.1:8002 # a local server

The password is asked for without showing it and is sent only to the site's own sign-up endpoint over HTTPS.
New accounts are contributors. To make one a researcher (Preserve, reviewing facts), run this in Supabase's
SQL Editor, with your email:

    update users set role = 'researcher' where lower(email) = lower('you@example.com');
"""
import getpass
import sys

import httpx

SITE = (sys.argv[1] if len(sys.argv) > 1 else "https://virasat-atlas.onrender.com").rstrip("/")

name = input("Your name: ").strip()
email = input("Email (this is your sign-in id): ").strip()
password = getpass.getpass("Choose a password (at least 8 characters, hidden): ")
if password != getpass.getpass("Type it again: "):
    sys.exit("The two passwords differ. Nothing was created.")

response = httpx.post(f"{SITE}/api/v1/auth/register", json={"name": name, "email": email, "password": password}, timeout=90)
if response.status_code == 201:
    print(f"\nAccount created on {SITE} for {email}.")
    print("Now make it a researcher: open Supabase > SQL Editor and run")
    print(f"    update users set role = 'researcher' where lower(email) = lower('{email}');")
else:
    try:
        message = response.json().get("error", {}).get("message") or response.text
    except ValueError:
        message = response.text
    sys.exit(f"Not created ({response.status_code}): {message}")
