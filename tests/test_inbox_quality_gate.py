import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import inbox_check as IC  # noqa: E402

REAL = {"summary": "2026-11-28 재무부가 2027년 예산안(세입 3.3조)을 의회에 제출했다.", "agenda": ["전자조달 확대", "세제 개편"],
        "needs": ["회계 시스템"], "watch": ["예산 통과 일정"], "biz": [{"why": "예산안에 전자조달 항목"}, {"why": "세제 개편 컨설팅 수요"}],
        "sources": [{"title": "Ministry of Finance — 2027 budget", "url": "https://x.gov/a"}]}
TPL = {"summary": "Federal e-procurement remains the official entry point.", "agenda": ["Monitor the Tender Bulletin"],
       "needs": ["Local eligibility review"], "watch": ["Deadline and addenda"],
       "biz": [{"why": "Official procurement signal verified."}, {"why": "Official procurement signal verified."}],
       "sources": [{"title": "Official source 1", "url": "https://x.gov/a"}]}


class Gate(unittest.TestCase):
    def test_real_research_passes(self):
        self.assertEqual(IC.quality(REAL), [])

    def test_template_fails_every_rule(self):
        self.assertEqual(len(IC.quality(TPL)), 3)

    def test_cross_country_repeat(self):
        self.assertEqual(IC.template_repeats({"BE": TPL, "EG": dict(TPL), "CO": dict(TPL), "AR": REAL}), {"BE", "EG", "CO"})
        self.assertEqual(IC.template_repeats({"BE": TPL, "EG": dict(TPL), "AR": REAL}), set())


if __name__ == "__main__":
    unittest.main()
