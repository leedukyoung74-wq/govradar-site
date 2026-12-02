"""Generated liveboard copy must not invent a verified AI review schedule.
Offline source and optional built HTML checks. No network or production writes.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "build.py"
LANGS = ("ko", "en", "es", "fr", "ar", "vi", "id")
TEXT = {
    "ko": "공식 기관 자료는 정기적으로 수집하지만 기관별 성공 시각은 다릅니다",
    "en": "Official agency feeds are collected on schedules",
    "es": "Las fuentes oficiales se consultan según su programación",
    "fr": "Les sources officielles sont consultées selon des calendriers distincts",
    "ar": "تُجمع بيانات الجهات الرسمية وفق جداول مختلفة",
    "vi": "Nguồn chính thức được thu thập theo lịch",
    "id": "Sumber resmi dikumpulkan sesuai jadwal",
}


class LiveboardVerifiedClockTests(unittest.TestCase):
    def test_no_unverifiable_daily_ai_time_claim_in_generator(self):
        body = CODE.read_text(encoding="utf-8")
        for forbidden in (
            "ChatGPT 조사 08:00", "Claude 확인 09:47",
            "summary updated daily (research 08:00",
            "resumen actualizado a diario", "résumé mis à jour chaque jour",
            "يُحدَّث الملخص يوميًا", "tóm tắt cập nhật hằng ngày",
            "ringkasan diperbarui setiap hari",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, body)

    def test_all_seven_languages_have_non_sla_and_source_qa_notice(self):
        body = CODE.read_text(encoding="utf-8")
        for language in LANGS:
            with self.subTest(language=language):
                self.assertIn(TEXT[language], body)
        for note in (
            "화면 시각은 모든 자료의 실시간 검증을 보장하지 않습니다",
            "A displayed timestamp is not proof that every item is current",
            "Una fecha visible no certifica que todos los datos estén al día",
            "L'heure affichée ne garantit pas que toutes les données soient à jour",
            "الوقت المعروض لا يثبت حداثة جميع البيانات",
            "Thời gian hiển thị không đảm bảo mọi mục đều mới nhất",
            "Waktu yang ditampilkan tidak menjamin semua data terbaru",
        ):
            with self.subTest(note=note[:20]):
                self.assertIn(note, body)

    def test_preview_home_contains_new_copy_when_built(self):
        dist = ROOT / "dist"
        if not dist.is_dir():
            self.skipTest("Generated preview not available; source checks ran")
        for lang in LANGS:
            file = dist / lang / "index.html"
            with self.subTest(lang=lang):
                self.assertTrue(file.is_file(), "missing generated "+str(file))
                html = file.read_text(encoding="utf-8")
                self.assertIn(TEXT[lang], html)
                self.assertNotIn("Claude 확인 09:47", html)


if __name__ == "__main__":
    unittest.main()
