"""Interactive Supabase test for a fresh team-owned mailbox. No persisted tokens."""

import secrets
import sys
import time
from getpass import getpass
from uuid import UUID

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from migrate_supabase import connect, require, target
from researchrag.core.config import Settings
from researchrag.modules.identity.router import verify

ISSUER = "https://anxxbgbsbftrmpxxthho.supabase.co/auth/v1"


def run(auth, db, email, code, *, phase="all", password=None):
    def post(path, **body):
        return auth.post(path, json=body).raise_for_status().json()

    def session(data):
        token = data["access_token"]
        kid = jwt.get_unverified_header(token)["kid"]
        keys = auth.get("/.well-known/jwks.json").raise_for_status().json()["keys"]
        (key,) = [k for k in keys if k["kid"] == kid and k["alg"] == "ES256"]
        pem = jwt.PyJWK.from_dict(key).key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        settings = Settings(
            environment="production",
            jwt_issuer=ISSUER,
            jwt_algorithm="ES256",
            jwt_public_key=pem.decode(),
        )
        sub, sid = verify(token, settings)
        require(sub == subject, "Unexpected user")
        headers = {"Authorization": "Bearer " + token}
        user = auth.get("/user", headers=headers).raise_for_status().json()
        require(
            user.get("email_confirmed_at") and UUID(user["id"]) == subject,
            "Unverified user",
        )
        require(active(sid), "Active session failed database validation")
        return headers, sid

    def active(sid):
        try:
            return (
                db.execute("SELECT rr.resolve_actor(%s,%s)", (subject, sid)).fetchone()[
                    0
                ]
                is not None
            )
        finally:
            db.rollback()

    def logout(headers, sid):
        auth.post("/logout?scope=global", headers=headers).raise_for_status()
        require(not active(sid), "Revoked session still accepted")

    login = "/token?grant_type=password"
    password = password or secrets.token_urlsafe(36) + "Aa1!"
    if phase in ("all", "signup"):
        created = post("/signup", email=email, password=password)
        require(
            "access_token" not in created and created.get("identities"),
            "Use a fresh mailbox with confirmation enabled",
        )
        subject = UUID(created["id"])
        if phase == "signup":
            return
    if phase in ("all", "confirm"):
        confirmed = post(
            "/verify", email=email, type="signup", token=code("Signup OTP: ")
        )
        if phase == "confirm":
            subject = UUID(confirmed["user"]["id"])
        headers, sid = session(confirmed)
        try:
            refreshed = post(
                "/token?grant_type=refresh_token",
                refresh_token=confirmed["refresh_token"],
            )
            require(session(refreshed)[1] == sid, "Session changed on refresh")
            headers = {"Authorization": "Bearer " + refreshed["access_token"]}
        finally:
            logout(headers, sid)
        print("Confirmation, JWT validation, refresh and revocation passed.")
        logout(*session(post(login, email=email, password=password)))
        time.sleep(61)
        auth.post("/recover", json={"email": email}).raise_for_status()
        if phase == "confirm":
            return
    if phase == "reset":
        previous = post(login, email=email, password=password)
        subject = UUID(previous["user"]["id"])
        logout(*session(previous))
    recovery = post(
        "/verify", email=email, type="recovery", token=code("Recovery OTP: ")
    )
    headers, sid = session(recovery)
    new = secrets.token_urlsafe(36) + "Aa1!"
    try:
        auth.put("/user", headers=headers, json={"password": new}).raise_for_status()
    finally:
        logout(headers, sid)
    old = auth.post(login, json={"email": email, "password": password})
    require(
        old.status_code == 400
        and old.json().get("error_code") == "invalid_credentials",
        "Old password rejection unconfirmed",
    )
    logout(*session(post(login, email=email, password=new)))
    print(
        "Recovery, password replacement and logout passed. Remove the test account from Supabase Auth."
    )


if __name__ == "__main__":
    import os

    require(sys.stdin.isatty(), "Run in a private interactive terminal")
    key = getpass("Supabase publishable key: ").strip()
    require(key.startswith("sb_publishable_"), "Expected a publishable key")
    os.environ["RR_RUNTIME_PASSWORD"] = getpass("Runtime database password: ")
    email = input("Unused team test email (two messages will be sent): ").strip()
    try:
        with (
            connect(target("researchrag", "RR_RUNTIME_PASSWORD")) as db,
            httpx.Client(
                base_url=ISSUER, headers={"apikey": key}, timeout=15, trust_env=False
            ) as client,
        ):
            run(client, db, email, getpass)
    except Exception as exc:
        sys.exit(
            f"Live verification stopped ({type(exc).__name__}). Check Auth logs and remove test user."
        )
