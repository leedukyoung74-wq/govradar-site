import importlib, json, os, sys, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
P = os.path.join(ROOT, "data_branch", "hz", "cyber_add.json")


class CyberOverlay(unittest.TestCase):
    def setUp(self):
        self.had = os.path.exists(P)
        if self.had:
            self.skipTest("real data_branch present")
        os.makedirs(os.path.dirname(P), exist_ok=True)

    def tearDown(self):
        if not self.had and os.path.exists(P):
            os.remove(P)

    def load(self, items, upd="2099-01-02"):
        json.dump({"updated": upd, "items": items}, open(P, "w", encoding="utf-8"), ensure_ascii=False)
        import cyber_data
        return importlib.reload(cyber_data)

    def good(self, **kw):
        x = {"date": "2099-01-01", "place_ko": "한국", "place_en": "Korea", "iso": ["KR"], "v": "atk", "type": "",
             "title_ko": "시험 사건", "title_en": "Test incident", "desc_ko": "설명", "desc_en": "Description",
             "note_ko": "실제 침해", "note_en": "Confirmed", "pts": [[127.0, 37.5, "서울", "Seoul"]],
             "src": [["Official", "https://example.org/a"]]}
        x.update(kw)
        return x

    def test_valid_item_reaches_shared_list(self):
        C = self.load([self.good()])
        self.assertEqual(C.OVERLAY_ADDED, 1)
        self.assertEqual(C.REC[0][5][0], "시험 사건")
        self.assertEqual(len(C.REC), len(C.REC_PTS)); self.assertEqual(len(C.REC), len(C.REC_PH))
        self.assertTrue(C.SRC[C.REC[0][8][0]][1].startswith("https://"))
        self.assertEqual(C.UPDATED, "2099-01-02")

    def test_invalid_items_rejected(self):
        C = self.load([self.good(v="maybe"), self.good(title_en="한글 제목"), self.good(src=[["x", "http://no"]]),
                       self.good(pts=[]), self.good(date="soon")])
        self.assertEqual(C.OVERLAY_ADDED, 0)

    def test_duplicate_title_skipped(self):
        C = self.load([self.good(), self.good()])
        self.assertEqual(C.OVERLAY_ADDED, 1)


if __name__ == "__main__":
    unittest.main()
