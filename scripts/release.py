"""Roll out one verified Git commit without forwarding credentials on redirects."""

import json
import os
import re
import sys
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def call(url, token=None, body=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if body:
        headers["Content-Type"] = "application/json"
    request = Request(url, json.dumps(body).encode() if body else None, headers)
    with build_opener(NoRedirect).open(request, timeout=75) as response:
        return (
            json.load(response)
            if token or url.endswith("/health/ready")
            else response.read()
        )


def check():
    for name in (
        "RENDER_TOKEN",
        "VERCEL_TOKEN",
        "VERCEL_PROJECT_ID",
        "VERCEL_TEAM_ID",
        "RENDER_SERVICE_ID",
    ):
        if not re.fullmatch(r"[\w.-]+", os.environ[name]):
            raise ValueError(name)
    for name in ("API_URL", "APP_ORIGIN"):
        if not re.fullmatch(r"https://[a-z0-9.-]+", os.environ[name]):
            raise ValueError(name)
    db = urlsplit(os.environ["MIGRATION_DATABASE_URL"])
    if (
        db.scheme != "postgresql+psycopg"
        or not db.hostname
        or not db.password
        or (db.username or "").split(".")[0] != "rr_release"
        or parse_qs(db.query) != {"sslmode": ["verify-full"], "sslrootcert": ["system"]}
    ):
        raise ValueError("Migration connection")


def wait(url, token, field, pending, success):
    for _ in range(80):
        status = call(url, token)[field]
        if status == success:
            return
        if status not in pending:
            raise RuntimeError("Deployment rejected")
        time.sleep(10)
    raise TimeoutError


def deploy(target):
    sha = os.environ["GITHUB_SHA"]
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Invalid commit")
    if target == "api":
        root = (
            "https://api.render.com/v1/services/"
            + os.environ["RENDER_SERVICE_ID"]
            + "/deploys"
        )
        token = os.environ["RENDER_TOKEN"]
        release = call(root, token, {"commitId": sha})
        if release["commit"]["id"] != sha:
            raise ValueError("Unexpected Render commit")
        wait(
            root + "/" + release["id"],
            token,
            "status",
            {
                "created",
                "queued",
                "build_in_progress",
                "pre_deploy_in_progress",
                "update_in_progress",
            },
            "live",
        )
        if call(os.environ["API_URL"] + "/health/ready") != {"status": "ready"}:
            raise RuntimeError("API unavailable")
    elif target == "web":
        token = os.environ["VERCEL_TOKEN"]
        team = "?teamId=" + os.environ["VERCEL_TEAM_ID"]
        root = "https://api.vercel.com/v13/deployments"
        release = call(
            root + team,
            token,
            {
                "name": "researchrag",
                "project": os.environ["VERCEL_PROJECT_ID"],
                "target": "production",
                "gitSource": {
                    "type": "github",
                    "repoId": int(os.environ["GITHUB_REPOSITORY_ID"]),
                    "ref": "main",
                    "sha": sha,
                },
            },
        )
        wait(
            root + "/" + release["id"] + team,
            token,
            "readyState",
            {"INITIALIZING", "QUEUED", "BUILDING"},
            "READY",
        )
        if b"ResearchRAG" not in call(os.environ["APP_ORIGIN"] + "/"):
            raise RuntimeError("Web unavailable")
    else:
        raise ValueError("Invalid service")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "check":
            check()
        else:
            deploy(sys.argv[1])
    except Exception as exc:
        raise SystemExit(
            f"Release stopped ({type(exc).__name__}). Check protected configuration and provider status."
        ) from None
