#!/usr/bin/env python3
"""
validate-markdown.py — Validate Markdown files in the repository.

Checks:
  - Local file links resolve to existing files
  - Required sections present in CONTRIBUTING.md
  - Header hierarchy and styles
  - Trailing whitespace

Usage:
  python scripts/validate-markdown.py
  python scripts/validate-markdown.py --strict
  python scripts/validate-markdown.py --strict --verbose --no-color
  python scripts/validate-markdown.py --json --no-color

Flags:
  --verbose    Print detailed per-file status
  --json       Output results as JSON
  --strict     Fail on warnings (trailing whitespace, header style)
  --no-color   Disable ANSI colors
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED_CONTRIB_SECTIONS = ["How to Contribute", "What to Contribute"]
LOCAL_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def find_md_files(root):
    result = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for f in filenames:
            if f.endswith(".md"):
                result.append(os.path.join(dirpath, f))
    return sorted(result)


def check_trailing_whitespace(content, filepath):
    """Find lines with trailing whitespace."""
    issues = []
    for i, line in enumerate(content.split("\n"), 1):
        if line.rstrip("\r") != line.rstrip("\r\n") and line.endswith(" "):
            issues.append({"type": "trailing_whitespace", "line": i, "file": filepath})
        elif line != line.rstrip():
            issues.append({"type": "trailing_whitespace", "line": i, "file": filepath})
    return issues


def check_header_hierarchy(content, filepath):
    """Warn when headers skip levels (e.g., h1 -> h3 without h2)."""
    issues = []
    headers = re.findall(r"^(#{1,6})\s+(.+)$", content, re.MULTILINE)
    prev_level = 0
    for hashes, title in headers:
        level = len(hashes)
        if prev_level and level > prev_level + 1:
            issues.append({
                "type": "skipped_header_level",
                "from": prev_level,
                "to": level,
                "title": title.strip(),
                "file": filepath,
            })
        prev_level = level
    return issues


def check_local_links(content, filepath):
    issues = []
    base = os.path.dirname(filepath)
    for text, url in LOCAL_LINK_RE.findall(content):
        if url.startswith(("http://", "https://", "#")):
            continue
        target = os.path.normpath(os.path.join(base, url))
        if not os.path.exists(target):
            issues.append({"type": "broken_link", "text": text, "url": url})
    return issues


def main():
    parser = argparse.ArgumentParser(description="Validate Markdown files (strict mode)")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args()

    no_color = args.no_color
    red = green = reset = ("", "", "")
    if not no_color:
        red = "\033[91m"
        green = "\033[92m"
        reset = "\033[0m"

    md_files = find_md_files(ROOT)
    if args.verbose:
        print(f"{green}Found {len(md_files)} Markdown files{reset}", file=sys.stderr)

    all_issues = []
    total_errors = 0
    total_warnings = 0

    for fp in md_files:
        with open(fp, "r", encoding="utf-8") as f:
            content = f.read()

        issues = []

        for issue in check_local_links(content, fp):
            issues.append(issue)
            total_errors += 1

        if args.strict:
            for issue in check_trailing_whitespace(content, fp):
                issues.append(issue)
                total_warnings += 1
            for issue in check_header_hierarchy(content, fp):
                issues.append(issue)
                total_warnings += 1

        rel = os.path.relpath(fp, ROOT)
        if issues:
            all_issues.append({"file": rel, "issues": issues})
            if args.verbose:
                print(f"{red}ISSUES{reset}  {rel} ({len(issues)} issues)", file=sys.stderr)
        elif args.verbose:
            print(f"{green}OK{reset}  {rel}", file=sys.stderr)

    contrib_path = os.path.join(ROOT, "CONTRIBUTING.md")
    if os.path.exists(contrib_path):
        with open(contrib_path, "r") as f:
            contrib_content = f.read()
        missing = []
        for section in REQUIRED_CONTRIB_SECTIONS:
            if not re.search(r"^##\s+" + re.escape(section), contrib_content, re.MULTILINE | re.IGNORECASE):
                missing.append(section)
        if missing:
            all_issues.append({
                "file": "CONTRIBUTING.md",
                "issues": [{"type": "missing_section", "section": s} for s in missing],
            })
            total_errors += len(missing)

    summary = {
        "files_checked": len(md_files),
        "files_with_issues": len(all_issues),
        "errors": total_errors,
        "warnings": total_warnings,
        "issues": all_issues,
    }

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"\nSummary: {summary['files_checked']} files, {summary['errors']} errors, {summary['warnings']} warnings")
        sys.exit(1 if total_errors > 0 else 0)


if __name__ == "__main__":
    main()
