"""Regression tests for public portal retrieval and observed notices."""
import unittest
from unittest.mock import patch

import requests
import monitor

SOURCE = {"oem": "GM", "name": "ACDelco TDS", "url": "https://www.acdelcotds.com/", "kind": "html", "browser": True}
URL = SOURCE["url"]
HTML = b"""<html><head><title>ACDelco TDS</title></head><body>
<main><div role="alert">SPS2 programming service is temporarily unavailable. Our technical support team is investigating the issue. Please check this public announcement for further information.</div></main>
</body></html>"""

class BrowserFallbackTests(unittest.TestCase):
    @patch("monitor.render_public_portal", return_value=(URL, HTML))
    @patch("monitor.fetch", return_value=(URL, b"<html><title>ACDelco</title></html>"))
    def test_shell_falls_back(self, fetch, browser):
        notices, evidence, retrieved, errors = monitor.check_source(SOURCE)
        browser.assert_called_once()
        self.assertTrue(notices)
        self.assertTrue(notices[0].observed)
        self.assertFalse(notices[0].published)
        self.assertIsNone(evidence)
        self.assertTrue(retrieved)

    @patch("monitor.render_public_portal", return_value=(URL, HTML))
    @patch("monitor.fetch")
    def test_503_falls_back(self, fetch, browser):
        response = requests.Response()
        response.status_code = 503
        fetch.side_effect = requests.HTTPError(response=response)
        notices, _, _, _ = monitor.check_source(SOURCE)
        browser.assert_called_once()
        self.assertTrue(notices)

    @patch("monitor.render_public_portal")
    @patch("monitor.fetch")
    def test_access_denial_not_bypassed(self, fetch, browser):
        response = requests.Response()
        response.status_code = 403
        fetch.side_effect = requests.HTTPError(response=response)
        notices, evidence, _, errors = monitor.check_source(SOURCE)
        browser.assert_not_called()
        self.assertFalse(notices)
        self.assertIsNone(evidence)
        self.assertTrue(errors)

    @patch("monitor.render_public_portal", side_effect=monitor.SourceError("browser failed"))
    @patch("monitor.fetch", return_value=(URL, b"<html><title>ACDelco</title></html>"))
    def test_failed_fallback_is_not_operational(self, fetch, browser):
        notices, evidence, retrieved, errors = monitor.check_source(SOURCE)
        self.assertFalse(notices)
        self.assertIsNone(evidence)
        self.assertFalse(retrieved)
        self.assertTrue(errors)

if __name__ == "__main__":
    unittest.main()
