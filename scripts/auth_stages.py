"""Manual Actions stages. Never log request data or exception text."""

import os
import sys

import httpx
from live_auth import ISSUER, run
from migrate_supabase import connect, require, target


def main():
    phase = os.environ["PHASE"]
    require(phase in {"check", "signup", "confirm", "reset"}, "Unknown stage")
    key = os.environ.pop("SUPABASE_PUBLISHABLE_KEY", "").strip()
    require(key.startswith("sb_publishable_"), "Missing publishable key")
    email = os.environ.pop("RR_TEST_EMAIL", "").strip()
    password = os.environ.pop("RR_TEST_PASSWORD", "")
    otp = os.environ.pop("RR_TEST_OTP", "").strip()
    with httpx.Client(
        base_url=ISSUER, headers={"apikey": key}, timeout=15, trust_env=False
    ) as auth:
        settings = auth.get("/settings").raise_for_status().json()
        require(
            settings["external"]["email"]
            and not settings["mailer_autoconfirm"]
            and not settings["disable_signup"],
            "Enable email signup and confirmation",
        )
        require(
            email.count("@") == 1 and len(password) >= 24,
            "Check test email and password configuration",
        )
        if phase == "check":
            return
        if phase in {"confirm", "reset"}:
            require(
                otp.isascii() and otp.isdigit() and 6 <= len(otp) <= 10,
                "Missing or malformed OTP",
            )
        with connect(target("researchrag", "RR_RUNTIME_PASSWORD")) as db:
            run(auth, db, email, lambda _: otp, phase=phase, password=password)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as exc:
        sys.exit(f"::error::{exc}")
    except httpx.HTTPStatusError as exc:
        sys.exit(f"::error::Supabase Auth returned HTTP {exc.response.status_code}")
    except Exception as exc:
        sys.exit(f"::error::Verification stopped ({type(exc).__name__})")
