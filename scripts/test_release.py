import os
import unittest
from unittest.mock import patch

import release

SHA = "a" * 40
ENV = dict(
    RENDER_SERVICE_ID="srv-fixture",
    RENDER_TOKEN="fixture",
    VERCEL_TEAM_ID="team_fixture",
    VERCEL_TOKEN="fixture",
    VERCEL_PROJECT_ID="prj_fixture",
    API_URL="https://api.example",
    APP_ORIGIN="https://web.example",
    GITHUB_SHA=SHA,
    GITHUB_REPOSITORY_ID="123",
    MIGRATION_DATABASE_URL="postgresql+psycopg://rr_release:fixture@db.example/db?sslmode=verify-full&sslrootcert=system",
)


@patch.dict(os.environ, ENV, clear=True)
class ReleaseTests(unittest.TestCase):
    def test_fail_closed(self):
        release.check()
        for key in (
            "RENDER_TOKEN",
            "VERCEL_TOKEN",
            "MIGRATION_DATABASE_URL",
            "APP_ORIGIN",
        ):
            with patch.dict(os.environ, {key: ""}), self.assertRaises(ValueError):
                release.check()

    @patch("release.call")
    def test_api(self, call):
        call.side_effect = [
            {"id": "d", "commit": {"id": SHA}},
            {"status": "live"},
            {"status": "ready"},
        ]
        release.deploy("api")
        self.assertEqual(call.call_args_list[0].args[2], {"commitId": SHA})
        self.assertEqual(call.call_args.args, ("https://api.example/health/ready",))

    @patch("release.call")
    def test_failed_rollout(self, call):
        call.side_effect = [
            {"id": "d", "commit": {"id": SHA}},
            {"status": "build_failed"},
        ]
        with self.assertRaises(RuntimeError):
            release.deploy("api")
        self.assertEqual(call.call_count, 2)

    @patch("release.call")
    def test_web(self, call):
        call.side_effect = [{"id": "d"}, {"readyState": "READY"}, b"ResearchRAG"]
        release.deploy("web")
        self.assertEqual(call.call_args_list[0].args[2]["gitSource"]["sha"], SHA)
        self.assertEqual(call.call_args.args, ("https://web.example/",))
