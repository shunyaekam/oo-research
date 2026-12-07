#!/usr/bin/env python3
"""Check the study publication's HTML, CSP, and repository-relative links."""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
URL_ATTRS = {"action", "cite", "data", "formaction", "href", "poster", "src", "xlink:href"}


class Page(HTMLParser):
    def __init__(self, strict=False):
        super().__init__(convert_charrefs=True)
        self.strict = strict
        self.ids = set()
        self.links = []
        self.errors = []
        self.stack = []
        self.policies = []

    def start(self, tag, attrs, closed=False):
        attributes = dict(attrs)
        if self.strict and len(attributes) != len(attrs):
            self.errors.append(f"Duplicate attribute on <{tag}>")
        if tag == "meta" and attributes.get("http-equiv", "").lower() == "content-security-policy":
            self.policies.append(attributes.get("content", ""))
        if self.strict:
            if tag in {"base", "embed", "iframe", "object", "style"} or (tag == "script" and not attributes.get("src")):
                self.errors.append(f"Disallowed <{tag}>")
            if tag == "meta" and attributes.get("http-equiv", "").lower() == "refresh":
                self.errors.append("Disallowed meta refresh")
            if (not self.policies and
                (tag == "script" or tag == "link" and attributes.get("rel") == "stylesheet")):
                self.errors.append(f"CSP must precede <{tag}>")
            for attr in attributes:
                if attr == "style" or attr.startswith("on") or attr in {"srcdoc", "srcset"}:
                    self.errors.append(f"Disallowed attribute {attr} on <{tag}>")
        if anchor := attributes.get("id"):
            if self.strict and anchor in self.ids:
                self.errors.append(f"Duplicate id {anchor}")
            self.ids.add(anchor)
        for attr, value in attrs:
            if attr in URL_ATTRS and value:
                self.links.append((tag, attr, value))
        if self.strict and not closed and tag not in VOID:
            self.stack.append(tag)

    def handle_starttag(self, tag, attrs):
        self.start(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self.start(tag, attrs, closed=True)

    def handle_endtag(self, tag):
        if not self.strict:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"Unexpected </{tag}>")
        else:
            self.stack.pop()

    def handle_data(self, data):
        if self.strict and self.stack and self.stack[-1] == "script" and data.strip():
            self.errors.append("Inline script content")

    def close(self):
        super().close()
        if self.strict:
            if self.stack:
                self.errors.append(f"Unclosed elements: {', '.join(self.stack)}")
            if (len(self.policies) != 1 or "default-src 'none'" not in self.policies[0]
                or "'unsafe-" in self.policies[0]):
                self.errors.append("Expected one restrictive content security policy")


def parse(markup, strict):
    page = Page(strict)
    page.feed(markup)
    page.close()
    return page


def verify_pages(pages, strict):
    parsed = {path: parse(markup, path in strict) for path, markup in pages.items()}
    issues = []
    for path, page in parsed.items():
        errors = page.errors.copy()
        for tag, attr, value in page.links:
            url = urlsplit(value)
            if url.scheme or url.netloc:
                if path in strict and (
                    url.scheme not in {"http", "https", "mailto"} or (tag, attr) in {("script", "src"), ("img", "src")}
                ):
                    errors.append(f"Disallowed URL on <{tag}>: {value}")
                continue
            name = unquote(url.path)
            if name.startswith("/"):
                target = (ROOT / name.lstrip("/")).resolve()
            else:
                target = (path.parent / name).resolve() if name else path
            if target.is_dir() or name.endswith("/"):
                target /= "index.html"
            if not target.is_relative_to(ROOT) or (target not in pages and not target.is_file()):
                errors.append(f"Broken link: {value}")
                continue
            fragment = unquote(url.fragment)
            if not fragment or target.suffix != ".html":
                continue
            destination = parsed.get(target)
            if destination is None:
                destination = parse(target.read_text(encoding="utf-8"), False)
            if fragment not in destination.ids:
                # The map recognizes virtual research-note targets from its indexed records.
                if target == ROOT / "catalogue.html" and fragment.startswith("research-note/"):
                    slug = fragment.removeprefix("research-note/")
                    if slug in destination.ids:
                        continue
                errors.append(f"Missing anchor: {value}")
        issues.extend(f"{path.relative_to(ROOT)}: {error}" for error in errors)
    if issues:
        raise ValueError("\n".join(issues))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        manifest = json.loads((ROOT / "papers/index.json").read_text(encoding="utf-8"))
        paths = [ROOT / "index.html", ROOT / "papers/empirical/index.html"]
        for row in manifest:
            paths.append(ROOT / row["url"] / "index.html")
        strict = set(paths)
        paths.append(ROOT / "toorus/index.html")
        verify_pages({p: p.read_text(encoding="utf-8") for p in paths}, strict)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Checked links in {len(paths)} pages and CSP in {len(strict)} pages.")


if __name__ == "__main__":
    main()
