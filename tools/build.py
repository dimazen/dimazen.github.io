"""Builds the site: python3 tools/build.py"""

import json
import re
from html import escape
from pathlib import Path

SITE_URL = "https://dimazen.github.io"

# Placeholder: replace it, then run the build again.
SUPPORT_EMAIL = "support@example.com"
# Empty until the app is in the App Store: the page then says "Coming soon" instead of linking.
DOWNLOAD_URL = ""

LANGUAGES = {
    "en": "English",
    "cs": "Čeština",
    "de": "Deutsch",
    "es": "Español",
    "fr": "Français",
    "it": "Italiano",
    "ja": "日本語",
    "ko": "한국어",
    "pl": "Polski",
    "pt-BR": "Português (Brasil)",
    "ru": "Русский",
    "uk": "Українська",
    "zh-Hans": "简体中文",
}

PAGES = ("index", "privacy")
TOOLS = Path(__file__).resolve().parent
TEMPLATES = {page: (TOOLS / "templates" / f"{page}.html").read_text("utf-8") for page in PAGES}
LANGUAGE_SCRIPT = (TOOLS / "language.js").read_text("utf-8")

# {{key}} is a text from tools/text, {{@name}} is a value made here.
SLOT = re.compile(r"\{\{(@?[\w.]+)\}\}")
TEXT_KEYS = {key for html in TEMPLATES.values() for key in SLOT.findall(html) if not key.startswith("@")}
TEXT_KEYS |= {"hero.download", "hero.soon"}  # used by download()


def page_path(code: str, page: str) -> str:
    folder = "/" if code == "en" else f"/{code}/"
    return folder if page == "index" else f"{folder}{page}.html"


def load_text(code: str) -> dict[str, str]:
    return json.loads((TOOLS / "text" / f"{code}.json").read_text("utf-8"))


def alternates(page: str) -> str:
    links = [(code, page_path(code, page)) for code in LANGUAGES] + [("x-default", page_path("en", page))]
    return "\n  ".join(f'<link rel="alternate" hreflang="{code}" href="{SITE_URL}{path}">' for code, path in links)


def menu(current: str, page: str) -> str:
    links = []
    for code, name in LANGUAGES.items():
        mark = ' aria-current="page"' if code == current else ""
        links.append(f'<a href="{page_path(code, page)}" lang="{code}" data-language="{code}"{mark}>{name}</a>')
    return "\n      ".join(links)


def download(label: str, soon: str) -> str:
    if not DOWNLOAD_URL:
        return f'<span class="soon">{soon}</span>'
    return f'<a class="download" href="{escape(DOWNLOAD_URL)}">{label}</a>'


def render(code: str, page: str, text: dict[str, str]) -> str:
    wrong = TEXT_KEYS ^ text.keys()
    if wrong:
        raise ValueError(f"{code}: missing or unknown text keys: {', '.join(sorted(wrong))}")
    mail_url = f"mailto:{SUPPORT_EMAIL}"
    values = {key: escape(value) for key, value in text.items()}
    values["privacy.p4"] = values["privacy.p4"].replace("{email}", f'<a href="{mail_url}">{SUPPORT_EMAIL}</a>')
    values |= {
        "@lang": code,
        "@languages": " ".join(LANGUAGES),
        "@script": LANGUAGE_SCRIPT,
        "@canonical": SITE_URL + page_path(code, page),
        "@alternates": alternates(page),
        "@menu": menu(code, page),
        "@home": page_path(code, "index"),
        "@privacy": page_path(code, "privacy"),
        "@mail": mail_url,
        "@download": download(values["hero.download"], values["hero.soon"]),
    }
    return SLOT.sub(lambda match: values[match[1]], TEMPLATES[page])


def build(out: Path) -> None:
    for code in LANGUAGES:
        text = load_text(code)
        for page in PAGES:
            path = page_path(code, page)
            file = out / (path + "index.html" if path.endswith("/") else path).lstrip("/")
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(render(code, page, text), "utf-8")
    urls = "".join(
        f"  <url><loc>{SITE_URL}{page_path(code, page)}</loc></url>\n" for code in LANGUAGES for page in PAGES
    )
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
        "utf-8",
    )


if __name__ == "__main__":
    build(TOOLS.parent)
