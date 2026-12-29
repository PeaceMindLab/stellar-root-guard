"""Static markup and network-boundary checks for the public workbench page."""
from __future__ import annotations

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "workbench" / "index.html"
APP = ROOT / "docs" / "workbench" / "app.js"
ENGINE = ROOT / "docs" / "workbench" / "engine.js"
HOME = ROOT / "docs" / "index.html"


class Markup(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.labels = set()
        self.inputs = []
        self.scripts = []
        self.resource_urls = []
        self.links = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "label" and attrs.get("for"):
            self.labels.add(attrs["for"])
        if tag == "input":
            self.inputs.append(attrs)
        if tag == "script":
            self.scripts.append(attrs.get("src"))
            if attrs.get("src"):
                self.resource_urls.append(attrs["src"])
        if tag in ("img", "iframe", "audio", "video", "source") and attrs.get("src"):
            self.resource_urls.append(attrs["src"])
        if tag == "link" and attrs.get("href"):
            self.resource_urls.append(attrs["href"])
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_data(self, data):
        self.text.append(data)


class TestWorkbenchPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")
        cls.app = APP.read_text(encoding="utf-8")
        cls.engine = ENGINE.read_text(encoding="utf-8")
        cls.parser = Markup()
        cls.parser.feed(cls.html)
        cls.page_text = " ".join(cls.parser.text)

    def test_runtime_assets_are_same_origin_and_no_remote_fonts_or_media(self):
        self.assertEqual(set(self.parser.scripts), {"engine.js", "app.js"})
        for url in self.parser.resource_urls:
            self.assertFalse(url.lower().startswith(("http://", "https://", "//", "data:")), url)
        self.assertNotRegex(self.html.lower(), r"@import\s+url|fonts\.googleapis|fonts\.gstatic|https?://[^\s\"']+\.(?:js|css|woff2?|ttf)(?:[?#\"']|$)")
        self.assertIn("connect-src 'none'", self.html)
        self.assertIn("script-src 'self'", self.html)

    def test_application_does_not_use_network_or_persistent_browser_storage_apis(self):
        forbidden = re.compile(r"\b(fetch|XMLHttpRequest|WebSocket|EventSource|localStorage|sessionStorage|indexedDB|sendBeacon)\b")
        self.assertIsNone(forbidden.search(self.app))
        self.assertIsNone(forbidden.search(self.engine))
        self.assertNotIn("console.", self.app)
        self.assertNotIn("console.", self.engine)
        self.assertIn("URL.createObjectURL", self.app)  # explicit local JSON download only

    def test_controls_have_accessible_names_and_key_states_are_present(self):
        for field in self.parser.inputs:
            input_id = field.get("id")
            if field.get("type") == "range":
                self.assertTrue(field.get("aria-label"), input_id)
            elif field.get("type") != "checkbox":
                self.assertIn(input_id, self.parser.labels, input_id)
        self.assertIn("role=\"tablist\"", self.html)
        self.assertIn("aria-live=\"polite\"", self.html)
        self.assertIn("role=\"status\"", self.html)
        self.assertIn("role=\"alert\"", self.html)
        self.assertIn("prefers-reduced-motion:reduce", self.html)
        self.assertIn(".empty-state[hidden]{display:none}", self.html)
        self.assertIn("ArrowRight", self.app)
        self.assertIn("Home", self.app)

    def test_synthetic_boundaries_and_executable_ctas_are_visible(self):
        for phrase in ("Use made-up values only", "does not retrieve a vendor’s past payments", "not recipient grouping", "does not stop a bank transfer", "Human review and authorization remain required"):
            self.assertIn(phrase.lower(), self.page_text.lower())
        home = HOME.read_text(encoding="utf-8")
        self.assertIn('href="workbench/"', home)
        self.assertIn("Explore the live sandbox", home)
        self.assertIn("View the readiness review", home)

    def test_internal_workbench_navigation_targets_exist(self):
        for href in self.parser.links:
            if href.startswith(("http://", "https://", "mailto:", "tel:")) or href.startswith("#"):
                continue
            path_part, _, fragment = href.partition("#")
            target = (PAGE.parent / path_part).resolve()
            if target.is_dir():
                target = target / "index.html"
            self.assertTrue(target.is_file(), href)
            if fragment and target == PAGE:
                self.assertIn(fragment, self.parser.ids, href)
        home_parser = Markup()
        home_parser.feed(HOME.read_text(encoding="utf-8"))
        self.assertTrue((HOME.parent / "workbench" / "index.html").is_file())
        self.assertIn("workbench/", home_parser.links)

    def test_amount_engine_uses_exact_integer_cents_and_refuses_unsafe_precision(self):
        self.assertIn("BigInt", self.engine)
        self.assertIn("MAX_MINOR", self.engine)
        self.assertIn("100_000_000", self.engine)
        self.assertIn("padEnd(2", self.engine)
        self.assertIn("normalized record IDs across the supplied synthetic batch", self.engine)


if __name__ == "__main__":
    unittest.main()
