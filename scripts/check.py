#!/usr/bin/env python3
"""Local site checks. Run: python scripts/check.py

Checks, per the build spec:
  1. every page has a non-empty <title> and meta description
  2. HTML passes a structural validator pass (balanced tags, duplicate ids,
     lang attribute, exactly one h1 and one main, alt text on images)
  3. every internal link and asset reference resolves (including #fragments)
  4. the GitHub Actions workflow YAML parses (PyYAML if available, with a
     structural fallback so the check never silently passes on nothing)
  5. the waitlist fallback is present in the static HTML whenever the
     Supabase config is empty, and site/config.js matches site.config.json
  6. no unexpanded {{TOKENS}} left in the built output

Exit code 0 = all green. Any failure prints a file-and-line diagnosis.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

EXPECTED_PAGES = [
    SITE / "index.html",
    SITE / "how-it-works" / "index.html",
    SITE / "principles" / "index.html",
    SITE / "privacy" / "index.html",
    SITE / "open-source" / "index.html",
    SITE / "waitlist" / "index.html",
]

VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

problems: list[str] = []


def problem(msg: str) -> None:
    problems.append(msg)


class PageAudit(HTMLParser):
    """Structural validator: tag balance, ids, title/description, links."""

    def __init__(self, path: Path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.stack: list[tuple[str, int]] = []
        self.ids: dict[str, int] = {}
        self.links: list[tuple[str, int]] = []
        self.title_text = ""
        self.meta_description = None
        self.lang = None
        self.h1_count = 0
        self.main_count = 0
        self.in_title = False

    def rel(self) -> str:
        return str(self.path.relative_to(ROOT))

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag == "title":
            self.in_title = True
        if tag == "h1":
            self.h1_count += 1
        if tag == "main":
            self.main_count += 1
        if tag == "meta" and attrs.get("name") == "description":
            self.meta_description = (attrs.get("content") or "").strip()
        if "id" in attrs:
            key = attrs["id"]
            if key in self.ids:
                problem(f"{self.rel()}:{line}: duplicate id \"{key}\" (first at line {self.ids[key]})")
            else:
                self.ids[key] = line
        for attr in ("href", "src"):
            if attr in attrs and attrs[attr] is not None:
                self.links.append((attrs[attr], line))
        if tag == "img" and not (attrs.get("alt") or "").strip() and attrs.get("role") != "presentation":
            problem(f"{self.rel()}:{line}: <img> without alt text")
        if tag not in VOID_ELEMENTS:
            self.stack.append((tag, line))

    def handle_startendtag(self, tag, attrs):
        # self-closing (SVG etc.) — audit attributes, never push on the stack
        stack_before = list(self.stack)
        self.handle_starttag(tag, attrs)
        if tag not in VOID_ELEMENTS:
            self.stack = stack_before

    def handle_endtag(self, tag):
        line = self.getpos()[0]
        if tag in VOID_ELEMENTS:
            return
        if tag == "title":
            self.in_title = False
        if not self.stack:
            problem(f"{self.rel()}:{line}: closing </{tag}> with no open tag")
            return
        open_tag, open_line = self.stack.pop()
        if open_tag != tag:
            problem(
                f"{self.rel()}:{line}: closing </{tag}> but innermost open tag is "
                f"<{open_tag}> from line {open_line}"
            )
            # resync: unwind to the matching open tag if it exists
            while self.stack and self.stack[-1][0] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()

    def handle_data(self, data):
        if self.in_title:
            self.title_text += data

    def finish(self):
        for tag, line in self.stack:
            problem(f"{self.rel()}: <{tag}> opened at line {line} never closed")
        if not self.title_text.strip():
            problem(f"{self.rel()}: missing or empty <title>")
        if self.meta_description is None:
            problem(f"{self.rel()}: missing meta description")
        elif not self.meta_description:
            problem(f"{self.rel()}: empty meta description")
        if not (self.lang or "").strip():
            problem(f"{self.rel()}: <html> missing lang attribute")
        if self.h1_count != 1:
            problem(f"{self.rel()}: expected exactly one <h1>, found {self.h1_count}")
        if self.main_count != 1:
            problem(f"{self.rel()}: expected exactly one <main>, found {self.main_count}")


def audit_pages() -> dict[Path, PageAudit]:
    audits: dict[Path, PageAudit] = {}
    for page in EXPECTED_PAGES:
        if not page.exists():
            problem(f"expected page missing: {page.relative_to(ROOT)} (run: node build.mjs)")
            continue
        text = page.read_text(encoding="utf-8")
        for match in re.finditer(r"\{\{[A-Z_]+\}\}", text):
            line = text[: match.start()].count("\n") + 1
            problem(f"{page.relative_to(ROOT)}:{line}: unexpanded template token {match.group()}")
        audit = PageAudit(page)
        audit.feed(text)
        audit.finish()
        audits[page] = audit
    return audits


def check_links(audits: dict[Path, PageAudit]) -> int:
    checked = 0
    for page, audit in audits.items():
        for raw, line in audit.links:
            parts = urlsplit(raw)
            if parts.scheme or raw.startswith("//"):
                continue  # external: mailto:, https:, protocol-relative
            checked += 1
            rel = str(page.relative_to(ROOT))
            path_part, fragment = unquote(parts.path), parts.fragment
            if not path_part:
                target = page
            else:
                base = SITE if path_part.startswith("/") else page.parent
                target = (base / path_part.lstrip("/")).resolve()
                if target.is_dir() or path_part.endswith("/"):
                    target = target / "index.html" if not target.name == "index.html" else target
            if not target.exists():
                problem(f"{rel}:{line}: broken internal link \"{raw}\"")
                continue
            if fragment and target.suffix == ".html":
                target_audit = audits.get(target)
                ids = target_audit.ids if target_audit else set(
                    re.findall(r'id="([^"]+)"', target.read_text(encoding="utf-8"))
                )
                if fragment not in ids:
                    problem(f"{rel}:{line}: link \"{raw}\" points at missing #{fragment}")
    return checked


def check_workflow() -> None:
    workflow = ROOT / ".github" / "workflows" / "deploy.yml"
    if not workflow.exists():
        problem(".github/workflows/deploy.yml missing")
        return
    text = workflow.read_text(encoding="utf-8")
    if "\t" in text:
        problem("deploy.yml: contains tab characters (YAML forbids tabs in indentation)")
    try:
        import yaml  # type: ignore
    except ImportError:
        # structural fallback: required keys at column zero, balanced-looking doc
        print("  note: PyYAML not installed; using structural fallback for YAML check")
        for key in ("name:", "on:", "permissions:", "jobs:"):
            if not re.search(rf"^{re.escape(key)}", text, re.M):
                problem(f"deploy.yml: missing top-level key \"{key.rstrip(':')}\"")
        return
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        problem(f"deploy.yml: YAML parse error: {exc}")
        return
    if not isinstance(doc, dict) or "jobs" not in doc:
        problem("deploy.yml: parsed but has no jobs key")
    # "on" parses as boolean True in YAML 1.1
    if not (doc.get("on") or doc.get(True)):
        problem("deploy.yml: no trigger (on:) defined")


def check_waitlist_fallback() -> None:
    config_js = SITE / "config.js"
    config_json = ROOT / "site.config.json"
    if not config_js.exists():
        problem("site/config.js missing (run: node build.mjs)")
        return
    js_text = config_js.read_text(encoding="utf-8")
    match = re.search(r"window\.SITE_CONFIG = (\{.*\});", js_text, re.S)
    if not match:
        problem("site/config.js: could not find window.SITE_CONFIG object")
        return
    runtime = json.loads(match.group(1))
    source = json.loads(config_json.read_text(encoding="utf-8"))
    for key in ("productName", "waitlistEmail", "repoUrl", "supabaseUrl", "supabaseAnonKey"):
        if runtime.get(key) != source.get(key):
            problem(
                f"site/config.js is stale: {key} differs from site.config.json (run: node build.mjs)"
            )
    supabase_configured = bool(source.get("supabaseUrl") and source.get("supabaseAnonKey"))
    mailto_configured = bool(source.get("waitlistEmail"))
    waitlist = SITE / "waitlist" / "index.html"
    if not waitlist.exists():
        return  # already reported by audit_pages
    html = waitlist.read_text(encoding="utf-8")
    if 'id="waitlist-form"' not in html:
        problem("waitlist page: form markup missing")
    if "data-enable-on-js" not in html:
        problem("waitlist page: submit button is not JS-gated (no-JS GET would leak fields into the URL)")
    mode = re.search(r'id="form-mode"[^>]*>([^<]+)<', html)
    if not mode:
        problem("waitlist page: mode note missing")
        return
    note = mode.group(1)
    if supabase_configured:
        expected = "waitlist table"
    elif mailto_configured:
        expected = "mail app"
    else:
        expected = "no waitlist backend configured"
    if expected not in note:
        problem(
            f"waitlist page: static mode note does not match config "
            f"(expected it to mention \"{expected}\"; run: node build.mjs)"
        )


def main() -> int:
    audits = audit_pages()
    links = check_links(audits)
    check_workflow()
    check_waitlist_fallback()

    print(f"pages checked: {len(audits)}/{len(EXPECTED_PAGES)}")
    print(f"internal references resolved: {links}")
    if problems:
        print(f"\nFAIL — {len(problems)} problem(s):")
        for item in problems:
            print(f"  {item}")
        return 1
    print("\nOK — all checks green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
