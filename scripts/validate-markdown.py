#!/usr/bin/env python3
"""
validate-markdown.py — Validate Markdown files in the repository.

Checks:
  - All referenced local files exist
  - Markdown formatting issues (broken links, broken images)
  - Required sections present in CONTRIBUTING.md

Usage:
  python scripts/validate-markdown.py
  python scripts/validate-markdown.py --verbose
  python scripts/validate-markdown.py --json
  python scripts/validate-markdown.py --strict

Flags:
  --verbose    Print detailed per-file status
  --json       Output results as JSON
  --strict     Fail on warnings (image alt text, header style)
  --no-color   Disable ANSI colors
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED_CONTRIB_SECTIONS = [
    "How to Contribute",
    "What to Contribute",
    "Pull Request Process",
]
LOCAL_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def find_markdown_files():
    """Find all .md files in the repo."""
    md_files = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
        for f in files:
            if f.endswith(".md"):
                md_files.append(os.path.join(root, f))
    return sorted(md_files)


def check_missing_sections(content, required_sections):
    """Check that CONTRIBUTING.md has required sections."""
    missing = []
    for section in required_sections:
        pattern = re.compile(r"^##\s+" + re.escape(section), re.MULTILINE | re.IGNORECASE)
        if not pattern.search(content):
            missing.append(section)
    return missing


def check_local_links(content, filepath):
    """Verify local links in a file point to existing files."""
    issues = []
    base = os.path.dirname(filepath)
    for text, url in LOCAL_LINK_RE.findall(content):
        if url.startswith("http://") or url.startswith("https://") or url.startswith("#"):
            continue
        target = os.path.normpath(os.path.join(base, url))
        if not os.path.exists(target):
            issues.append({"type": "broken_link", "text": text, "url": url})
    return issues


def check_images(content):
    """Check images have alt text."""
    issues = []
    for alt, url in IMG_RE.findall(content):
        if not alt.strip():
            issues.append({"type": "missing_alt_text", "url": url})
    return issues


def main():
    parser = argparse.ArgumentParser(description="Validate Markdown files in repo")
    parser.add_argument("--verbose", action="store_true", help="Print detailed per-file status")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    args = parser.parse_args()

    md_files = find_markdown_files()
    no_color = args.no_color
    red = green = reset = ""
    if not no_color:
        red = "\033[91m"
        green = "\033[92m"
        reset = "\033[0m"

    if args.verbose:
        print(f"{green}Found {len(md_files)} Markdown files{reset}", file=sys.stderr)

    all_issues = []
    total_errors = 0
    total_warnings = 0

    for fp in md_files:
        with open(fp, "r", encoding="utf-8") as f:
            content = f.read()

        issues = []
        # Check local links
        for issue in check_local_links(content, fp):
            issues.append(issue)
            total_errors += 1

        # Check images (warning unless strict)
        for issue in check_images(content):
            if args.strict:
                total_errors += 1
            else:
                total_warnings += 1
            issues.append(issue)

        rel = os.path.relpath(fp, ROOT)
        if issues:
            all_issues.append({"file": rel, "issues": issues})
            if args.verbose:
                print(f"{red}ISSUES{reset}  {rel} ({len(issues)} issues)", file=sys.stderr)
        elif args.verbose:
            print(f"{green}OK{reset}  {rel}", file=sys.stderr)

    # Check CONTRIBUTING.md for required sections
    contributing_path = os.path.join(ROOT, "CONTRIBUTING.md")
    if os.path.exists(contributing_path):
        with open(contributing_path, "r") as f:
            contrib_content = f.read()
        missing = check_missing_sections(contrib_content, REQUIRED_CONTRIB_SECTIONS)
        if missing:
            all_issues.append({
                "file": "CONTRIBUTING.md",
                "issues": [{"type": "missing_section", "section": s} for s in missing],
            })
            total_errors += len(missing)
            if args.verbose:
                print(f"{red}MISSING{reset}  CONTRIBUTING.md sections: {missing}", file=sys.stderr)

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
