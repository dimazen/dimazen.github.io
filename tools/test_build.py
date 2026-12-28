import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

import build


VOID = {"meta", "link", "img", "br"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.open, self.links, self.errors = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.open.append(tag)
        self.links += [value for name, value in attrs if name in ("href", "src")]

    def handle_endtag(self, tag):
        if not self.open or self.open.pop() != tag:
            self.errors.append(f"unexpected </{tag}> at {self.getpos()}")


class PageTests(unittest.TestCase):
    def setUp(self):
        self.text = build.load_text("en")

    def test_page_paths(self):
        self.assertEqual(build.page_path("en", "index"), "/")
        self.assertEqual(build.page_path("en", "privacy"), "/privacy.html")
        self.assertEqual(build.page_path("de", "index"), "/de/")
        self.assertEqual(build.page_path("pt-BR", "privacy"), "/pt-BR/privacy.html")

    def test_missing_or_extra_key_fails(self):
        missing = {k: v for k, v in self.text.items() if k != "hero.tagline"}
        with self.assertRaisesRegex(ValueError, "hero.tagline"):
            build.render("de", "index", missing)
        with self.assertRaisesRegex(ValueError, "hero.typo"):
            build.render("de", "index", self.text | {"hero.typo": "x"})

    def test_text_is_escaped(self):
        for key in ("hero.tagline", "icon.alt"):
            html = build.render("en", "index", self.text | {key: 'A & "B" <c>'})
            self.assertNotIn('A & "B" <c>', html)
            self.assertIn("A &amp; &quot;B&quot; &lt;c&gt;", html)

    def test_menu_keeps_the_page(self):
        self.assertRegex(build.render("en", "privacy", self.text), r'<a href="/de/privacy\.html"[^>]*data-language="de"')
        self.assertRegex(build.render("en", "index", self.text), r'<a href="/de/"[^>]*data-language="de"')

    def test_head_links(self):
        for code in ("en", "pt-BR"):
            for page in ("index", "privacy"):
                html = build.render(code, page, self.text)
                self.assertIn(f'<html lang="{code}"', html)
                self.assertIn(f'<link rel="canonical" href="{build.SITE_URL}{build.page_path(code, page)}">', html)
                found = dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', html))
                expected = {c: build.SITE_URL + build.page_path(c, page) for c in build.LANGUAGES}
                expected["x-default"] = build.SITE_URL + build.page_path("en", page)
                self.assertEqual(len(expected), 14)
                self.assertEqual(found, expected)

    def test_korean_breaks_lines_between_words(self):
        for page in build.PAGES:
            self.assertIn(":lang(ko) { word-break: keep-all; }", build.render("ko", page, self.text))

    def test_background_images_exist(self):
        for page in build.PAGES:
            for link in re.findall(r'url\("([^"]+)"\)', build.render("en", page, self.text)):
                self.assertTrue((build.TOOLS.parent / link.lstrip("/")).is_file(), link)

    def test_galaxy_continues_mirrored_and_blurred_below_the_hero(self):
        html = build.render("en", "index", self.text)
        self.assertIn('<div class="sky" aria-hidden="true"><i></i><i></i><i></i><i></i></div>', html)
        self.assertIn(".sky i:nth-child(even) { transform: scaleY(-1); }", html)

    def test_blurred_copy_shows_while_the_sharp_galaxy_loads(self):
        html = build.render("en", "index", self.text)
        self.assertIn("background-image: var(--galaxy), var(--galaxy-blur);", html)

    def test_wide_windows_get_the_wide_galaxy_and_its_own_blur(self):
        html = build.render("en", "index", self.text)
        self.assertIn('--galaxy: url("/galaxy.avif"); --galaxy-blur: url("/galaxy-blur.webp");', html)
        wide = html.split("@media (min-width: 1700px) {")[1].split("@media")[0]
        self.assertIn('--galaxy: url("/galaxy-wide.avif"); --galaxy-blur: url("/galaxy-wide-blur.webp");', wide)

    def test_download_button_is_highlighted_for_mouse_and_keyboard(self):
        self.assertIn(".download:is(:hover, :focus-visible) { background: #ffe3ad;", build.render("en", "index", self.text))

    def test_highlighted_download_button_moves_down(self):
        rule = re.search(r"\.download:is\(:hover, :focus-visible\) \{ background[^}]*\}", build.render("en", "index", self.text))[0]
        self.assertIn("transform: translateY(1px);", rule)

    def test_language_script_is_inlined(self):
        script = (build.TOOLS / "language.js").read_text("utf-8")
        for page in build.PAGES:
            html = build.render("de", page, self.text)
            self.assertIn(f"<script>\n{script}</script>\n</head>", html)
            self.assertIn(f'data-languages="{" ".join(build.LANGUAGES)}"', html)

    def test_support_email_and_no_placeholders(self):
        index = build.render("en", "index", self.text)
        privacy = build.render("en", "privacy", self.text)
        for html in (index, privacy):
            self.assertIn('href="mailto:spacepaperapp@gmail.com"', html)
            self.assertNotIn("[SUPPORT EMAIL]", html)
            self.assertNotRegex(html, r"\{\{|\{email\}")
            self.assertNotIn('href="#"', html)

    def test_no_download_link_until_there_is_a_url(self):
        with patch.object(build, "DOWNLOAD_URL", ""):
            html = build.render("en", "index", self.text)
        self.assertIn('<span class="soon">Coming soon</span>', html)
        self.assertNotIn('<a class="download"', html)

    def test_download_link_replaces_coming_soon(self):
        with patch.object(build, "DOWNLOAD_URL", "https://example.com/?a=1&b=2"):
            html = build.render("en", "index", self.text)
        self.assertIn('<a class="download" href="https://example.com/?a=1&amp;b=2">Download</a>', html)
        self.assertNotIn('<span class="soon">', html)


class LanguageTests(unittest.TestCase):
    def test_every_language_has_the_same_keys(self):
        english = build.load_text("en").keys()
        for code in build.LANGUAGES:
            with self.subTest(code):
                text = build.load_text(code)
                self.assertEqual(text.keys(), english)
                self.assertTrue(all(value.strip() for value in text.values()))
                self.assertEqual(text["privacy.p4"].count("{email}"), 1)

    def test_privacy_names_the_host_and_its_ip_log(self):
        for code in build.LANGUAGES:
            with self.subTest(code):
                paragraph = build.load_text(code)["privacy.p2"]
                self.assertIn("GitHub Pages", paragraph)
                self.assertIn("IP", paragraph)

    def test_nothing_left_in_english(self):
        english = build.load_text("en")
        for code in build.LANGUAGES.keys() - {"en"}:
            text = build.load_text(code)
            for key in english:
                if key.endswith(".body") or key == "hero.tagline" or key.startswith("privacy."):
                    with self.subTest(code=code, key=key):
                        self.assertNotEqual(text[key], english[key])

    def test_generated_pages(self):
        root = build.TOOLS.parent
        with tempfile.TemporaryDirectory() as folder:
            fresh = Path(folder)
            build.build(fresh)
            pages = sorted(fresh.rglob("*.html"))
            self.assertEqual(len(pages), 26)
            for page in [*pages, fresh / "sitemap.xml"]:
                name = page.relative_to(fresh)
                self.assertEqual(page.read_text("utf-8"), (root / name).read_text("utf-8"), f"{name} is out of date")
            for page in pages:
                with self.subTest(page.relative_to(fresh)):
                    parser = PageParser()
                    parser.feed(page.read_text("utf-8"))
                    self.assertEqual((parser.errors, parser.open), ([], []))
                    for link in parser.links:
                        path = link.removeprefix(build.SITE_URL)
                        if path.startswith("/"):
                            target = root / (path + "index.html" if path.endswith("/") else path).lstrip("/")
                            self.assertTrue(target.is_file(), link)


if __name__ == "__main__":
    unittest.main()
