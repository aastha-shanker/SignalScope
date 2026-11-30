import os
import unittest
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")
from app.services.article_extraction_service import ArticleExtractionError, extract_article  # noqa: E402


class FakeResponse:
    status = 200
    def __init__(self, body=b"<html><title>Market report</title><body>Revenue rose 12%. Earnings beat estimates.</body></html>", content_type="text/html", headers=None):
        self.body, self.offset, self.content_type, self.headers = body, 0, content_type, headers or {}
    def getheader(self, name, default=None):
        if name.lower() == "content-type": return self.content_type
        return self.headers.get(name, default)
    def read(self, size):
        value = self.body[self.offset:self.offset + size]
        self.offset += len(value)
        return value


class FakeConnection:
    response = FakeResponse()
    responses = []
    destinations = []
    def __init__(self, hostname, destination, port): self.destinations.append((hostname, destination, port))
    def request(self, *args, **kwargs): pass
    def getresponse(self): return self.responses.pop(0) if self.responses else self.response
    def close(self): pass


class ArticleExtractionTests(unittest.TestCase):
    def setUp(self): FakeConnection.destinations.clear(); FakeConnection.response = FakeResponse(); FakeConnection.responses = []

    def _extract(self, addresses, url="https://example.com/report"):
        dns = [(None, None, None, None, (address, 443)) for address in addresses]
        with patch("app.services.article_extraction_service.socket.getaddrinfo", return_value=dns), patch("app.services.article_extraction_service._PinnedHTTPSConnection", FakeConnection), patch("app.services.article_extraction_service._PinnedHTTPConnection", FakeConnection):
            return extract_article(url)

    def test_financefeeds_fixture_is_extracted_using_validated_destination(self):
        article = self._extract(["8.8.8.8"])
        self.assertEqual(FakeConnection.destinations, [("example.com", "8.8.8.8", 443)])
        self.assertEqual(article.title, "Market report")
        self.assertIn("Revenue rose", article.text)

    def test_johnquiggin_wordpress_fixture_excludes_navigation_and_comments(self):
        FakeConnection.response = FakeResponse(b"""<html><title>Blog title</title><body><nav>Navigation links</nav><article class='post'><h1>Blog title</h1><div class='entry-content'><p>This is a readable WordPress article body with enough useful context for analysis.</p><p>It includes a second paragraph about economic policy and market effects.</p></div></article><section id='comments'>Comment spam and unrelated discussion.</section><footer>Footer</footer></body></html>""")
        article = self._extract(["8.8.8.8"])
        self.assertEqual(article.title, "Blog title")
        self.assertIn("economic policy", article.text)
        self.assertNotIn("Navigation links", article.text)
        self.assertNotIn("Comment spam", article.text)

    def test_public_http_and_private_ipv4_and_ipv6(self):
        article = self._extract(["8.8.8.8"], "http://example.com/report")
        self.assertIn("Revenue rose", article.text)
        self.assertEqual(FakeConnection.destinations, [("example.com", "8.8.8.8", 80)])
        FakeConnection.destinations.clear()
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "fe80::1", "ff00::1"):
            with self.subTest(address=address), self.assertRaises(ArticleExtractionError): self._extract([address])
        self.assertEqual(FakeConnection.destinations, [])

    def test_mixed_dns_answers_block_rebinding_and_connection(self):
        with self.assertRaises(ArticleExtractionError): self._extract(["8.8.8.8", "127.0.0.1"])
        self.assertEqual(FakeConnection.destinations, [])

    def test_redirect_to_private_address_is_revalidated_and_rejected(self):
        redirect = FakeResponse(headers={"Location": "http://metadata.internal/latest"}); redirect.status = 302
        FakeConnection.responses = [redirect]
        def dns(hostname, port, type):
            address = "8.8.8.8" if hostname == "example.com" else "169.254.169.254"
            return [(None, None, None, None, (address, port))]
        with patch("app.services.article_extraction_service.socket.getaddrinfo", side_effect=dns), patch("app.services.article_extraction_service._PinnedHTTPSConnection", FakeConnection), patch("app.services.article_extraction_service._PinnedHTTPConnection", FakeConnection):
            with self.assertRaises(ArticleExtractionError): extract_article("https://example.com/report")
        self.assertEqual(FakeConnection.destinations, [("example.com", "8.8.8.8", 443)])

    def test_redirect_non_html_oversize_and_parse_failure_are_rejected(self):
        FakeConnection.response = FakeResponse(); FakeConnection.response.status = 302
        with self.assertRaises(ArticleExtractionError): self._extract(["8.8.8.8"])
        FakeConnection.response = FakeResponse(content_type="application/json")
        with self.assertRaises(ArticleExtractionError): self._extract(["8.8.8.8"])
        FakeConnection.response = FakeResponse(headers={"Content-Length": "1000001"})
        with self.assertRaises(ArticleExtractionError): self._extract(["8.8.8.8"])
        FakeConnection.response = FakeResponse(b"<html><body>tiny</body></html>")
        with self.assertRaises(ArticleExtractionError): self._extract(["8.8.8.8"])

    def test_publisher_access_denial_returns_safe_paste_text_message(self):
        FakeConnection.response = FakeResponse(); FakeConnection.response.status = 403
        with self.assertRaisesRegex(ArticleExtractionError, "This publisher blocked automated article retrieval. Please paste the article text instead."):
            self._extract(["8.8.8.8"])
