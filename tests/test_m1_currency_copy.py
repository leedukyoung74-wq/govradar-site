"""Read-only regression: global USD membership and Korean KRW prices are distinct."""
from pathlib import Path
import unittest

TEXT = (Path(__file__).resolve().parents[1] / "pages3.py").read_text(encoding="utf-8")

class MembershipCurrencyCopyTests(unittest.TestCase):
    def test_primary_prices_preserved(self):
        self.assertIn('("member", "분석 회원 (M1)", "Analysis member (M1)", "월 20,000원", "US$20/mo")', TEXT)
        self.assertIn('월 20,000원 · 연 200,000원 (VAT 별도, 자동갱신 없음)', TEXT)
        self.assertIn('US$20/month · US$200/year (no auto-renewal)', TEXT)

    def test_korean_amount_not_mislabeled_as_usd(self):
        self.assertNotIn('in Korea it is US$20 a month plus VAT', TEXT)
        self.assertNotIn('in Korea US$20 plus VAT', TEXT)
        self.assertIn('KRW 20,000/month (KRW 200,000/year), VAT excluded', TEXT)
        self.assertIn('US$20/month outside Korea, or KRW 20,000/month in Korea', TEXT)

    def test_checkout_and_payment_not_activated_by_copy(self):
        self.assertNotIn('checkout_enabled = True', TEXT)
        self.assertNotIn('auto_renew = True', TEXT)

if __name__ == "__main__":
    unittest.main()
