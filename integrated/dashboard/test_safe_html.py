"""Tests for safe_html. Run from the dashboard folder:  python -m unittest test_safe_html"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe_html as sh  # noqa: E402


class TextTests(unittest.TestCase):
    def test_script_tag_is_inert(self):
        out = sh.text("<script>alert(1)</script>")
        self.assertNotIn("<", out)
        self.assertIn("&lt;script&gt;", out)

    def test_image_with_error_handler_is_inert(self):
        out = sh.text("<img src=x onerror=alert(1)>")
        self.assertNotIn("<img", out)

    def test_quotes_are_escaped(self):
        out = sh.text("a'b\"c")
        self.assertNotIn("'", out)
        self.assertNotIn('"', out)

    def test_blank_lines_are_collapsed(self):
        # A blank line would end the HTML block and let the rest be read as markdown.
        self.assertEqual(sh.text("a\n\n  b\r\n\tc"), "a b c")

    def test_ampersand_round_trips(self):
        self.assertEqual(sh.text("R&D"), "R&amp;D")


class UrlTests(unittest.TestCase):
    def test_http_and_https_pass(self):
        self.assertEqual(sh.safe_url("https://jobs.example/1"), "https://jobs.example/1")
        self.assertEqual(sh.safe_url(" http://jobs.example/1 "), "http://jobs.example/1")

    def test_other_schemes_fail(self):
        for bad in ["javascript:alert(1)", "JaVaScRiPt:alert(1)", " javascript:alert(1)",
                    "java\tscript:alert(1)", "\x01javascript:alert(1)", "data:text/html,<script>alert(1)</script>",
                    "vbscript:msgbox(1)", "file:///C:/Windows/win.ini", "//evil.example/x", "/relative",
                    "https:/no-host", "https://exa mple.com/", "", None, float("nan"), 42]:
            self.assertIsNone(sh.safe_url(bad), repr(bad))


class CardHeadTests(unittest.TestCase):
    def test_javascript_link_is_text_only(self):
        out = sh.card_head("Acme", "javascript:alert(1)")
        self.assertNotIn("<a ", out)
        self.assertNotIn("href", out)
        self.assertIn("javascript:alert(1)", out)

    def test_attribute_break_out_is_escaped(self):
        out = sh.card_head("Acme", "https://jobs.example/x' onmouseover='alert(1)")
        # The URL has a space, so it is refused as a link outright.
        self.assertNotIn("<a ", out)
        out = sh.card_head("Acme", "https://jobs.example/x'onmouseover='alert(1)")
        self.assertIn("<a ", out)
        self.assertNotIn("x'onmouseover", out)
        self.assertIn("x&#x27;onmouseover=&#x27;alert(1)", out)

    def test_good_link_has_rel_and_escaped_ampersand(self):
        out = sh.card_head("Acme & Co", "https://jobs.example/a?b=1&c=2")
        self.assertIn("href='https://jobs.example/a?b=1&amp;c=2'", out)
        self.assertIn("rel='noopener noreferrer'", out)
        self.assertIn("Acme &amp; Co", out)

    def test_company_markup_is_inert(self):
        out = sh.card_head("<img src=x onerror=alert(1)>", None)
        self.assertNotIn("<img", out)
        self.assertTrue(out.startswith("<h4>") and out.endswith("</h4>"))

    def test_missing_url_adds_nothing(self):
        for url in [None, "", "   ", float("nan")]:
            self.assertEqual(sh.card_head("Acme", url), "<h4>Acme</h4>")


class ChipTests(unittest.TestCase):
    def test_label_is_escaped(self):
        self.assertNotIn("<b>", sh.chip("<b>x</b>"))

    def test_colour_must_be_hex(self):
        self.assertIn("color:#3b82f6", sh.chip("New", "#3b82f6"))
        out = sh.chip("x", "red' onclick='alert(1)")
        self.assertNotIn("onclick", out)
        self.assertEqual(out, "<span class='chip'>x</span>")


if __name__ == "__main__":
    unittest.main()
