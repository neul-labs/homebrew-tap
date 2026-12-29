"""Offline tests for check_formulae.py. Run: python3 -m unittest discover -s scripts"""

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import check_formulae as cf

BODY = b"release artifact"
DIGEST = hashlib.sha256(BODY).hexdigest()
BASE = "https://github.com/owner/tool/releases/download/v1.0.0"


def formula_text(sha_a=DIGEST, sha_b=DIGEST):
    return f'''class Tool < Formula
  homepage "https://github.com/owner/tool"
  version "1.0.0"
  # url "https://example.com/commented-out"
  on_macos do
    if Hardware::CPU.intel?
      url "{BASE}/a.tar.gz"
      sha256 "{sha_a}"
    else
      url "{BASE}/b.tar.gz"
      sha256 "{sha_b}"
    end
  end
end
'''


class CheckFormulaeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.tag = "v1.0.0"
        self.failures = {}
        self.requests = []
        for patcher in (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self.fake_urlopen),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def fake_urlopen(self, request, timeout=None):
        self.assertTrue(timeout)
        self.requests.append(request)
        url = request.full_url
        if url in self.failures:
            raise urllib.error.HTTPError(url, self.failures[url], "Nope", None, None)
        if url == "https://api.github.com/repos/owner/tool/releases/latest":
            return io.BytesIO(json.dumps({"tag_name": self.tag}).encode())
        return io.BytesIO(BODY)

    def run_main(self, text, *args):
        path = self.tmp / "tool.rb"
        path.write_text(text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cf.main([str(path), *args])
        return code, out.getvalue()

    def test_parse(self):
        formula = cf.parse_formula("Formula/tool.rb", formula_text())
        self.assertEqual(formula.version, "1.0.0")
        self.assertEqual(formula.homepage, "https://github.com/owner/tool")
        self.assertEqual(
            formula.downloads, [(f"{BASE}/a.tar.gz", DIGEST), (f"{BASE}/b.tar.gz", DIGEST)]
        )

    def test_ok(self):
        code, out = self.run_main(formula_text())
        self.assertEqual(code, 0)
        self.assertIn("OK:", out)
        self.assertNotIn("WARNING", out)

    def test_failures(self):
        cases = {
            "placeholder": formula_text(sha_a="PLACEHOLDER_SHA256"),
            "mismatch": formula_text(sha_b="0" * 64),
            "missing sha256": formula_text().replace(f'sha256 "{DIGEST}"', "", 1),
            "no url found": 'version "1.0.0"\n',
        }
        for expected, text in cases.items():
            with self.subTest(expected):
                code, out = self.run_main(text)
                self.assertEqual(code, 1)
                self.assertIn(expected, out)

    def test_http_error(self):
        self.failures[f"{BASE}/a.tar.gz"] = 404
        code, out = self.run_main(formula_text())
        self.assertEqual(code, 1)
        self.assertIn("HTTP 404", out)

    def test_lag_warns_only(self):
        self.tag = "v1.2.0"
        code, out = self.run_main(formula_text())
        self.assertEqual(code, 0)
        self.assertIn("WARNING", out)
        self.assertIn("1.2.0", out)

    def test_lag_api_error_warns_only(self):
        self.failures["https://api.github.com/repos/owner/tool/releases/latest"] = 403
        code, out = self.run_main(formula_text())
        self.assertEqual(code, 0)
        self.assertIn("cannot fetch latest release", out)

    def test_no_lag(self):
        self.tag = "v1.2.0"
        code, out = self.run_main(formula_text(), "--no-lag")
        self.assertEqual(code, 0)
        self.assertNotIn("WARNING", out)
        self.assertEqual(len(self.requests), 2)

    def test_token_only_sent_to_api(self):
        self.run_main(formula_text())
        self.assertFalse(any(r.has_header("Authorization") for r in self.requests))
        self.requests.clear()
        os.environ["GITHUB_TOKEN"] = "test-token"
        self.run_main(formula_text())
        authed = [r for r in self.requests if r.has_header("Authorization")]
        self.assertEqual(len(authed), 1)
        self.assertEqual(authed[0].host, "api.github.com")
        self.assertEqual(authed[0].get_header("Authorization"), "Bearer test-token")

    def test_actions_output(self):
        summary = self.tmp / "summary.md"
        summary.write_text("existing\n")
        os.environ.update(GITHUB_ACTIONS="true", GITHUB_STEP_SUMMARY=str(summary))
        self.tag = "v2.0.0"
        code, out = self.run_main(formula_text(sha_a="TODO"))
        self.assertEqual(code, 1)
        self.assertIn(f"::error file={self.tmp / 'tool.rb'}::", out)
        self.assertIn(f"::warning file={self.tmp / 'tool.rb'}::", out)
        content = summary.read_text()
        self.assertTrue(content.startswith("existing\n"))
        self.assertIn("| tool | 1.0.0 | 2.0.0 (differs) | FAIL (1 error(s)) |", content)


if __name__ == "__main__":
    unittest.main()
