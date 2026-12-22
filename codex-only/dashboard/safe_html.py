"""Escaping for the few places the dashboard builds HTML from scraped job data.

Company names, role titles, links and tags come from scraped postings, so a
crafted posting must not be able to add markup or script to the page (the
page shares the AppShipping sign-in with every other app). Everything that
goes into st.markdown(..., unsafe_allow_html=True) is built here.
"""
import html
import re
from urllib.parse import urlsplit

_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_CTRL_OR_SPACE = re.compile(r"[\x00-\x20\x7f]")


def text(value):
    """Plain text for HTML: whitespace collapsed (so a blank line cannot end the
    HTML block and turn the rest into markdown), then every markup character escaped."""
    return html.escape(" ".join(str(value).split()), quote=True)


def safe_url(value):
    """The URL if it is an absolute http or https link with a host, else None."""
    if not isinstance(value, str):
        return None
    url = value.strip()
    if not url or _CTRL_OR_SPACE.search(url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return None
    return url


def card_head(company, url):
    """Card title: the company name, then an 'open' link when the URL is safe.
    A URL that is not http or https is shown as text, never as a link."""
    out = "<h4>" + text(company)
    if isinstance(url, str) and url.strip():
        good = safe_url(url)
        if good:
            out += (" &nbsp;<a href='%s' target='_blank' rel='noopener noreferrer' "
                    "style='font-size:13px;font-weight:400'>open ↗</a>" % html.escape(good, quote=True))
        else:
            out += " &nbsp;<span style='font-size:13px;font-weight:400'>%s</span>" % text(url)
    return out + "</h4>"


def chip(label, color=None):
    """A tag chip. The colour is used only when it is a plain #rrggbb value."""
    if color and _COLOR.fullmatch(str(color)):
        return "<span class='chip' style='background:%s22;border-color:%s66;color:%s'>%s</span>" % (
            color, color, color, text(label))
    return "<span class='chip'>%s</span>" % text(label)
