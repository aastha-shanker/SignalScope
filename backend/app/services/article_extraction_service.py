"""Small, SSRF-resistant HTML article fetcher used only by article analysis."""

from __future__ import annotations

import http.client
import ipaddress
import logging
import socket
import ssl
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


MAX_RESPONSE_BYTES = 1_000_000
MAX_TEXT_CHARS = 50_000
CONNECT_TIMEOUT_SECONDS = 5
READ_TIMEOUT_SECONDS = 10
MAX_REDIRECTS = 3
logger = logging.getLogger(__name__)


class ArticleExtractionError(RuntimeError):
    

    def __init__(self, message: str = "Unable to retrieve a readable article from that URL."):
        super().__init__(message)


@dataclass(frozen=True)
class ExtractedArticle:
    title: str
    text: str
    source_url: str
    partial: bool = False


def _public_addresses(hostname: str, port: int) -> list[str]:
    if hostname.lower() == "localhost":
        raise ArticleExtractionError()
    try:
        results = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ArticleExtractionError() from exc
    addresses = []
    for result in results:
        address = result[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError as exc:
            raise ArticleExtractionError() from exc
        
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise ArticleExtractionError()
        addresses.append(str(ip))
    if not addresses:
        raise ArticleExtractionError()
    return list(dict.fromkeys(addresses))


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    
    def __init__(self, hostname: str, destination: str, port: int):
        super().__init__(hostname, port=port, timeout=CONNECT_TIMEOUT_SECONDS, context=ssl.create_default_context())
        self.destination = destination

    def connect(self):
        raw_socket = socket.create_connection((self.destination, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw_socket, server_hostname=self.host)
        self.sock.settimeout(READ_TIMEOUT_SECONDS)


class _PinnedHTTPConnection(http.client.HTTPConnection):
    

    def __init__(self, hostname: str, destination: str, port: int):
        super().__init__(hostname, port=port, timeout=CONNECT_TIMEOUT_SECONDS)
        self.destination = destination

    def connect(self):
        self.sock = socket.create_connection((self.destination, self.port), self.timeout)
        self.sock.settimeout(READ_TIMEOUT_SECONDS)


class _ReadableText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self._skipped_tags: list[str] = []
        self._in_title = False
        self._semantic_tags: list[str] = []
        self.semantic_parts: list[str] = []

    @staticmethod
    def _semantic(tag, attrs) -> bool:
        attributes = {key.lower(): (value or "").lower() for key, value in attrs}
        marker = " ".join((attributes.get("class", ""), attributes.get("id", "")))
        return tag in {"article", "main"} or attributes.get("role") == "main" or any(
            value in marker for value in ("entry-content", "post-content", "article-content", "article-body", "post-body")
        )

    @staticmethod
    def _skip(tag, attrs) -> bool:
        attributes = {key.lower(): (value or "").lower() for key, value in attrs}
        marker = " ".join((attributes.get("class", ""), attributes.get("id", "")))
        return tag in {"script", "style", "noscript", "svg", "template", "nav", "footer", "aside", "form", "menu", "header"} or any(
            value in marker for value in ("comment", "advert", "sidebar", "related", "cookie", "share")
        )

    def handle_starttag(self, tag, attrs):
        if self._skip(tag, attrs):
            self._skipped_tags.append(tag)
        if self._semantic(tag, attrs):
            self._semantic_tags.append(tag)
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if self._skipped_tags and tag == self._skipped_tags[-1]:
            self._skipped_tags.pop()
        if self._semantic_tags and tag == self._semantic_tags[-1]:
            self._semantic_tags.pop()
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skipped_tags:
            return
        clean = " ".join(data.split())
        if clean:
            self.text_parts.append(clean)
            if self._semantic_tags:
                self.semantic_parts.append(clean)
            if self._in_title:
                self.title_parts.append(clean)


def _validate_url(value: str):
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except (TypeError, ValueError) as exc:
        raise ArticleExtractionError("Enter a valid HTTP or HTTPS article URL.") from exc
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ArticleExtractionError("Enter a valid HTTP or HTTPS article URL.")
    default_port = 443 if scheme == "https" else 80
    if port not in (None, default_port):
        raise ArticleExtractionError("Enter a valid HTTP or HTTPS article URL.")
    return parsed, port or default_port


def _fetch_html(url: str):
    
    parsed, port = _validate_url(url)
    hostname = parsed.hostname
    assert hostname is not None
    destinations = _public_addresses(hostname, port)
    path = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
    connection_type = _PinnedHTTPSConnection if parsed.scheme.lower() == "https" else _PinnedHTTPConnection
    connection = connection_type(hostname, destinations[0], port)
    try:
        host_header = hostname if parsed.port is None else f"{hostname}:{port}"
        connection.request("GET", path, headers={"Host": host_header, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.8", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"})
        response = connection.getresponse()
        logger.info("Article extraction response status=%s hostname=%s content_type=%s", response.status, hostname, response.getheader("Content-Type", "").split(";", 1)[0])
        if 300 <= response.status < 400:
            location = response.getheader("Location")
            if not location:
                raise ArticleExtractionError()
            return None, urljoin(url, location)
        if response.status == 403:
            raise ArticleExtractionError("This publisher blocked automated article retrieval. Please paste the article text instead.")
        if response.status != 200:
            raise ArticleExtractionError()
        content_type = response.getheader("Content-Type", "").lower()
        if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
            raise ArticleExtractionError("The URL did not return an HTML article.")
        content_length = response.getheader("Content-Length")
        if content_length and (not content_length.isdigit() or int(content_length) > MAX_RESPONSE_BYTES):
            raise ArticleExtractionError()
        chunks, total = [], 0
        while True:
            chunk = response.read(min(64 * 1024, MAX_RESPONSE_BYTES + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES:
                raise ArticleExtractionError()
            chunks.append(chunk)
    except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
        logger.info("Article extraction request failed hostname=%s category=%s", hostname, type(exc).__name__)
        raise ArticleExtractionError() from exc
    finally:
        connection.close()

    return b"".join(chunks), None


def extract_article(url: str) -> ExtractedArticle:
    current_url = url
    for _ in range(MAX_REDIRECTS + 1):
        payload, redirect = _fetch_html(current_url)
        if redirect is None:
            break
        current_url = redirect
    else:
        raise ArticleExtractionError("The article redirected too many times.")

    if payload is None:
        raise ArticleExtractionError()
    parser = _ReadableText()
    try:
        parser.feed(payload.decode("utf-8", errors="replace"))
        parser.close()
    except Exception as exc:
        raise ArticleExtractionError() from exc
    semantic_text = " ".join(parser.semantic_parts)
    generic_text = " ".join(parser.text_parts)
    # WordPress and other publishers usually expose article/main or an
    # entry-content container. Fall back only when that semantic region is too
    # short, avoiding an all-page failure for unconventional but readable HTML.
    strategy, text = ("semantic", semantic_text) if len(semantic_text) >= 200 else ("readability_fallback", generic_text)
    logger.info("Article extraction completed hostname=%s strategy=%s extracted_characters=%s", urlsplit(current_url).hostname, strategy, len(text))
    if len(text) < 20:
        raise ArticleExtractionError()
    partial = len(text) > MAX_TEXT_CHARS
    return ExtractedArticle(" ".join(parser.title_parts) or urlsplit(current_url).hostname or "Article", text[:MAX_TEXT_CHARS], current_url, partial)
