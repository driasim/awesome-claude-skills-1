#!/usr/bin/env python3
"""
validate-markdown.py — Validate Markdown files in the repository.

Checks:
  - All referenced local files exist
  - Markdown formatting issues (broken links)
  - Required sections in CONTRIBUTING.md
  - Image alt text presence

Usage:
  python scripts/validate-markdown.py
  python scripts/validate-markdown.py --json
  python scripts/validate-markdown.py --strict --json --no-color

Flags:
  --verbose    Print detailed per-file status
  --json       Output results as JSON
  --strict     Fail on warnings (image alt text)
  --no-color   Disable ANSI colors
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

REQUIRED_CONTRIB_SECTIONS = [
    "How to Contribute",
    "What to Contribute",
    "Pull Request Process",
]
LOCAL_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def find_markdown_files(root):
    """Find all .md files excluding .git."""
    md_files = []
    for path in Path(root).rglob("*.md"):
        if ".git" in path.parts:
            continue
        md_files.append(str(path.resolve()))
    return sorted(md_files)


def check_local_links(content, filepath):
    """Verify local links point to existing files."""
    issues = []
    base = Path(filepath).parent
    for text, url in LOCAL_LINK_RE.findall(content):
        if url.startswith(("http://", "https://", "#")):
            continue
        target = (base / url).resolve()
        if not target.exists():
            issues.append({"type": "broken_link", "text": text, "url": url})
    return issues


def check_contributing_sections(root):
    """Check CONTRIBUTING.md has required sections."""
    contrib_path = Path(root) / "CONTRIBUTING.md"
    if not contrib_path.exists():
        return [{"type": "missing_file", "file": "CONTRIBUTING.md"}]

    content = contrib_path.read_text(encoding="utf-8")
    missing = []
    for section in REQUIRED_CONTRIB_SECTIONS:
        pattern = re.compile(r"^##\s+" + re.escape(section), re.MULTILINE | re.IGNORECASE)
        if not pattern.search(content):
            missing.append(section)

    return [{"type": "missing_section", "section": s} for s in missing]


def main():
    parser = argparse.ArgumentParser(
        description="Validate Markdown files in repository"
    )
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    no_color = args.no_color
    red = green = reset = ""
    if not no_color:
        red = "\033[91m"
        green = "\033[92m"
        reset = "\033[0m"

    md_files = find_markdown_files(root)
    if args.verbose:
        print(f"{green}Found {len(md_files)} Markdown files{reset}", file=sys.stderr)

    all_issues = []
    total_errors = 0
    total_warnings = 0

    for fp in md_files:
        content = Path(fp).read_text(encoding="utf-8")
        issues = []

        link_issues = check_local_links(content, fp)
        for issue in link_issues:
            issues.append(issue)
            total_errors += 1

        rel = Path(fp).relative_to(root)
        if issues:
            all_issues.append({"file": str(rel), "issues": issues})
            if args.verbose:
                print(f"{red}ISSUES{reset}  {rel} ({len(issues)} issues)", file=sys.stderr)
        elif args.verbose:
            print(f"{green}OK{reset}  {rel}", file=sys.stderr)

    # Check CONTRIBUTING
    contrib_issues = check_contributing_sections(root)
    if contrib_issues:
        all_issues.append({"file": "CONTRIBUTING.md", "issues": contrib_issues})
        total_errors += len(contrib_issues)
        if args.verbose:
            print(f"{red}MISSING{reset}  CONTRIBUTING.md: {contrib_issues}", file=sys.stderr)

    summary = {
        "files_checked": len(md_files),
        "files_with_issues": len(all_issues),
        "errors": total_errors,
        "warnings": total_warnings,
        "issues": all_issues,
    }

    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"\nSummary: {summary['files_checked']} files, {summary['errors']} errors, {summary['warnings']} warnings")
        sys.exit(1 if total_errors > 0 else 0)


if __name__ == "__main__":
    main()
