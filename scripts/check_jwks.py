"""Inspect only public signing material at the configured project."""

import json
import os
from urllib.request import urlopen

import jwt
from cryptography.hazmat.primitives import serialization

issuer = "https://anxxbgbsbftrmpxxthho.supabase.co/auth/v1"
with urlopen(issuer + "/.well-known/jwks.json", timeout=10) as response:
    keys = json.load(response)["keys"]
if not keys:
    raise SystemExit("No asymmetric signing keys found")
for item in keys:
    if item.get("alg") not in {"ES256", "RS256"} or "d" in item:
        raise SystemExit("Unexpected signing key")
    key = jwt.PyJWK.from_dict(item)
    pem = key.key.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    print("::notice::Validated public signing key " + key.algorithm_name)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
        out.write(
            f"Verified {key.algorithm_name} public key for {issuer}\n\n```\n{pem.decode()}```\n"
        )
