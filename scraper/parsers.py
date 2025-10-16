from __future__ import annotations

import json
from typing import Any, List, Optional

from bs4 import BeautifulSoup
from selectolax.parser import HTMLParser, Node

Selectable = HTMLParser | Node


def _to_html_string(source: Any) -> str:
    if source is None:
        return ""
    if isinstance(source, (bytes, bytearray)):
        return source.decode("utf-8", errors="ignore")
    if isinstance(source, str):
        return source
    if hasattr(source, "text") and isinstance(source.text, str):
        return source.text
    if hasattr(source, "content"):
        raw = source.content
        if isinstance(raw, (bytes, bytearray)):
            return raw.decode("utf-8", errors="ignore")
    return str(source)


def ensure_html_parser(source: Any) -> HTMLParser:
    """Return a Selectolax parser for the provided HTML source."""

    if isinstance(source, HTMLParser):
        return source
    return HTMLParser(_to_html_string(source))


def _ensure_selectable(source: Any) -> Selectable:
    if isinstance(source, (HTMLParser, Node)):
        return source
    return ensure_html_parser(source)


def ensure_soup(source: Any, parser: str = "html.parser") -> BeautifulSoup:
    """Return a BeautifulSoup instance for the provided HTML source."""

    if isinstance(source, BeautifulSoup):
        return source
    return BeautifulSoup(_to_html_string(source), parser)


def extract_text(source: Any, selector: str, *, default: str = "") -> str:
    """Extract text content using a CSS selector."""

    selectable = _ensure_selectable(source)
    node = selectable.css_first(selector)
    if not node:
        return default
    return _clean_text(node.text(separator=" "))


def extract_text_list(source: Any, selector: str) -> List[str]:
    """Extract multiple text values for a selector."""

    selectable = _ensure_selectable(source)
    values = []
    for node in selectable.css(selector) or []:
        values.append(_clean_text(node.text(separator=" ")))
    return values


def extract_links(source: Any, selector: str = "a", attribute: str = "href") -> List[str]:
    """Extract attribute values (defaults to hyperlinks)."""

    selectable = _ensure_selectable(source)
    links: List[str] = []
    for node in selectable.css(selector) or []:
        value = node.attributes.get(attribute)
        if value:
            links.append(value)
    return links


def extract_structured_data(source: Any) -> List[Any]:
    """Parse JSON-LD structured data blocks from a document."""

    soup = ensure_soup(source)
    payloads: List[Any] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        text = script.string or script.get_text()
        if not text:
            continue
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, list):
            payloads.extend(parsed)
        else:
            payloads.append(parsed)
    return payloads


def _clean_text(text: Optional[str]) -> str:
    if not text:
        return ""
    return " ".join(text.split())


__all__ = [
    "ensure_html_parser",
    "ensure_soup",
    "extract_text",
    "extract_text_list",
    "extract_links",
    "extract_structured_data",
]
