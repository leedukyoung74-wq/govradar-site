import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import cf_beacon  # noqa: E402


class CfBeacon(unittest.TestCase):
    def test_insert_once_replace_old_and_idempotent(self):
        old = ("<html><head><title>x</title><!-- Cloudflare Web Analytics --><script type='module' "
               "src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{\"token\": \"OLD\"}'>"
               "</script><!-- End Cloudflare Web Analytics --></head><body>a</body></html>")
        t = cf_beacon.fix(old)
        self.assertEqual(t.count("cloudflareinsights.com/beacon"), 1)
        self.assertNotIn("OLD", t)
        self.assertIn(cf_beacon.TOKEN, t)
        self.assertEqual(cf_beacon.fix(t), t)

    def test_page_without_head_and_csp(self):
        s = ('<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
             'content="default-src \'none\'; script-src \'self\'; connect-src \'none\'"><body>x</body>')
        t = cf_beacon.fix(s)
        self.assertEqual(t.count("cloudflareinsights.com/beacon"), 1)
        self.assertIn("script-src 'self' https://static.cloudflareinsights.com", t)
        self.assertIn("connect-src https://cloudflareinsights.com", t)
        self.assertEqual(cf_beacon.fix(t), t)

    def test_fragment_untouched(self):
        self.assertEqual(cf_beacon.fix("<div>part</div>"), "<div>part</div>")

    def test_main_walks_tree(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "ko", "kenya"))
            p = os.path.join(d, "ko", "kenya", "index.html")
            open(p, "w").write("<html><head></head><body></body></html>")
            cf_beacon.main(d)
            self.assertEqual(open(p).read().count(cf_beacon.TOKEN), 1)


if __name__ == "__main__":
    unittest.main()
