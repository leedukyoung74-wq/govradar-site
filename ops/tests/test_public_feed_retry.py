"""Temporary trouble is retried; a real fault still fails. No network."""
import http.client
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import govradar_daily as daily  # noqa: E402

GOOD = b'<rss><channel><item><link>https://example.org/a</link><title>t</title></item></channel></rss>'
SOURCE = ("media", "Example", "example", "https://example.org/rss", "feed")


class Reply(io.BytesIO):
    status, url = 200, "https://example.org/rss"


def http(code):
    return urllib.error.HTTPError("https://example.org/rss", code, "x", {}, None)


class Retry(unittest.TestCase):
    def run_with(self, replies):
        with mock.patch.object(daily.urllib.request, "urlopen", side_effect=replies) as opened, \
                mock.patch.object(daily.time, "sleep") as slept:
            return daily.collect(SOURCE), opened.call_count, slept.call_count

    def test_temporary_trouble_then_good(self):
        for trouble in (http(503), http(429), urllib.error.URLError("dns"), TimeoutError("slow")):
            result, calls, _ = self.run_with([trouble, Reply(GOOD)])
            self.assertEqual((result["status"], calls, result["attempts"]), ("ok", 2, 2))

    def test_lasting_trouble_still_fails(self):
        result, calls, slept = self.run_with([http(503)] * 5)
        self.assertEqual((result["status"], calls, slept), ("http_error", 3, 2))

    def test_cut_off_response_is_retried_then_recorded(self):
        cut = http.client.IncompleteRead(b"partial", 100)
        broken = Reply(GOOD)
        broken.read = mock.Mock(side_effect=cut)
        for trouble in (cut, broken):
            result, calls, _ = self.run_with([trouble, Reply(GOOD)])
            self.assertEqual((result["status"], calls), ("ok", 2))
        result, calls, _ = self.run_with([cut] * 3)
        self.assertEqual((result["status"], calls, result["attempts"]), ("failed", 3, 3))

    def test_retry_after_is_respected(self):
        def limited(value):
            return urllib.error.HTTPError(SOURCE[3], 429, "x", {"Retry-After": value}, None)

        for value in ("120", "Fri, 31 Dec 2100 00:00:00 GMT"):
            result, calls, slept = self.run_with([limited(value), Reply(GOOD)])
            self.assertEqual((result["status"], result["retry_after"], calls, slept), ("http_error", value, 1, 0))
        for value, wait in (("30", 30), ("1", daily.RETRY_SECONDS), ("soon", daily.RETRY_SECONDS),
                            ("Sat, 01 Jan 2000 00:00:00 GMT", daily.RETRY_SECONDS)):
            with mock.patch.object(daily.urllib.request, "urlopen", side_effect=[limited(value), Reply(GOOD)]), \
                    mock.patch.object(daily.time, "sleep") as slept:
                self.assertEqual(daily.collect(SOURCE)["status"], "ok")
            slept.assert_called_once_with(wait)

    def test_real_fault_is_not_retried(self):
        for reply in (http(404), http(403), Reply(b"<html></html>"), Reply(b"not xml"), Reply(b"<!DOCTYPE x><rss/>")):
            result, calls, _ = self.run_with([reply])
            self.assertNotEqual(result["status"], "ok")
            self.assertEqual(calls, 1)

    def test_exit_code_and_reason_in_log(self):
        with mock.patch.object(daily, "SOURCES", (SOURCE,)), mock.patch.object(daily.time, "sleep"), \
                tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(daily, "__file__", str(pathlib.Path(folder) / "x.py")):
            for replies, code in (([http(503)] * 3, 1), ([http(503), Reply(GOOD)], 0)):
                with mock.patch.object(daily.urllib.request, "urlopen", side_effect=replies), \
                        mock.patch("sys.stdout", new=io.StringIO()) as out:
                    self.assertEqual(daily.main(), code)
                self.assertIn("Example |", out.getvalue())


class WorkflowLoop(unittest.TestCase):
    """The shell loop from the workflow, with the reader replaced by a counter."""

    def loop(self, good_on):
        text = (ROOT / ".github/workflows/wmm_official_ea_jma_daily_readonly.yml").read_text(encoding="utf-8")
        start = text.index("          for attempt in 1 2 3; do\n            python uk_ca/")
        body = text[start:text.index("          done\n", start) + len("          done\n")]
        with tempfile.TemporaryDirectory() as folder:
            count = pathlib.Path(folder) / "n"
            stub = f'sleep(){{ :; }}\npython(){{ echo x >> "{count}"; [ "$(wc -l < "{count}")" -ge {good_on} ]; }}\n'
            run = subprocess.run(["bash", "-c", "set -Eeuo pipefail\nRUNNER_TEMP=/tmp\n" + stub + body + "echo PASSED"],
                                 capture_output=True, text=True)
            return run.returncode, "PASSED" in run.stdout, len(count.read_text().split())

    def test_loop(self):
        self.assertEqual(self.loop(1), (0, True, 1))
        self.assertEqual(self.loop(3), (0, True, 3))
        self.assertEqual(self.loop(9), (1, False, 3))


if __name__ == "__main__":
    unittest.main()
