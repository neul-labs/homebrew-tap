#!/usr/bin/env python3
"""Verify formula download URLs and sha256 checksums, and flag version lag.

Exits 1 if any URL or checksum check fails. Version lag only produces warnings.
"""

import argparse
import hashlib
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

TIMEOUT = 60
USER_AGENT = "homebrew-tap-formula-checks"

STANZA_RE = re.compile(r'^\s*(version|homepage|url|sha256)\s+"([^"]*)"', re.MULTILINE)
SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
RELEASE_URL_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+)/releases/download/")

FETCH_ERRORS = (OSError, ValueError, http.client.HTTPException)


@dataclass
class Formula:
    path: str
    version: str = ""
    homepage: str = ""
    # (url, expected sha256 or None if missing)
    downloads: list = field(default_factory=list)


@dataclass
class Result:
    formula: Formula
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    latest: str = "-"


def parse_formula(path, text):
    formula = Formula(path=path)
    for key, value in STANZA_RE.findall(text):
        if key == "url":
            formula.downloads.append((value, None))
        elif key == "sha256":
            if formula.downloads and formula.downloads[-1][1] is None:
                formula.downloads[-1] = (formula.downloads[-1][0], value)
        elif not getattr(formula, key):
            setattr(formula, key, value)
    return formula


def describe(exc):
    if isinstance(exc, urllib.error.HTTPError):
        exc.close()
        return f"HTTP {exc.code} {exc.reason}"
    return str(exc) or type(exc).__name__


def fetch_sha256(url):
    """Stream the body at url (following redirects) and return its sha256."""
    if not url.startswith(("https://", "http://")):
        raise ValueError("unsupported URL scheme")
    digest = hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        for chunk in iter(lambda: response.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def github_repo(formula):
    for url, _ in formula.downloads:
        match = RELEASE_URL_RE.match(url)
        if match:
            return f"{match[1]}/{match[2]}"
    return None


def latest_release(repo):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        tag = json.load(response)["tag_name"]
    if not isinstance(tag, str) or not tag:
        raise ValueError("release has no tag_name")
    return tag.removeprefix("v")


def check_download(download):
    url, expected = download
    errors = []
    valid = expected is not None and SHA256_RE.fullmatch(expected)
    if expected is None:
        errors.append(f"missing sha256 for {url}")
    elif not valid:
        errors.append(f'placeholder or invalid sha256 "{expected}" for {url}')
    try:
        actual = fetch_sha256(url)
    except FETCH_ERRORS as exc:
        errors.append(f"failed to fetch {url}: {describe(exc)}")
        return errors
    if valid and actual != expected.lower():
        errors.append(f"sha256 mismatch for {url}: expected {expected}, got {actual}")
    return errors


def check_downloads(result):
    if not result.formula.downloads:
        result.errors.append("no url found")
        return
    with ThreadPoolExecutor(max_workers=4) as pool:
        for errors in pool.map(check_download, result.formula.downloads):
            result.errors.extend(errors)


def check_lag(result):
    formula = result.formula
    repo = github_repo(formula)
    result.latest = "unknown"
    if not repo or not formula.version:
        result.warnings.append("cannot check version lag: no version or GitHub release url")
        return
    try:
        result.latest = latest_release(repo)
    except FETCH_ERRORS + (KeyError, TypeError) as exc:
        result.warnings.append(f"cannot fetch latest release of {repo}: {describe(exc)}")
        return
    if result.latest != formula.version:
        result.warnings.append(
            f"version lag: formula is {formula.version}, latest {repo} release is {result.latest}"
        )


def emit(level, path, message):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        message = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::{level} file={path}::{message}")
    else:
        print(f"{level.upper()}: {path}: {message}")


def report(result):
    path = result.formula.path
    for message in result.errors:
        emit("error", path, message)
    for message in result.warnings:
        emit("warning", path, message)
    if not result.errors:
        print(f"OK: {path}: {len(result.formula.downloads)} checksum(s) verified")
    sys.stdout.flush()


def write_summary(path, results):
    lines = [
        "## Formula checks",
        "",
        "| Formula | Version | Latest release | Checksums |",
        "| --- | --- | --- | --- |",
    ]
    for result in results:
        formula = result.formula
        status = f"FAIL ({len(result.errors)} error(s))" if result.errors else "OK"
        latest = result.latest
        if latest not in ("-", "unknown", formula.version):
            latest += " (differs)"
        cells = [Path(formula.path).stem, formula.version or "-", latest, status]
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    with open(path, "a", encoding="utf-8") as summary:
        summary.write("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("formulae", nargs="*", help="formula files to check (default: Formula/*.rb)")
    parser.add_argument("--no-lag", action="store_true", help="skip the latest release check")
    args = parser.parse_args(argv)

    paths = args.formulae or [p.as_posix() for p in sorted(Path("Formula").glob("*.rb"))]
    if not paths:
        print("ERROR: no formulae found in Formula/", file=sys.stderr)
        return 1

    results = []
    for path in paths:
        result = Result(Formula(path=path))
        try:
            result.formula = parse_formula(path, Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            result.errors.append(f"cannot read formula: {exc}")
        else:
            check_downloads(result)
            if not args.no_lag:
                check_lag(result)
        report(result)
        results.append(result)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        write_summary(summary, results)

    failed = sum(1 for r in results if r.errors)
    warned = sum(1 for r in results if r.warnings)
    print(f"Checked {len(results)} formula(e): {failed} failed, {warned} with warnings")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
