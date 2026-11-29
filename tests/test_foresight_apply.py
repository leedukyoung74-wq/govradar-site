import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPLY = os.path.join(ROOT, "tools", "foresight_apply.py")

DOC = """GPT_FORESIGHT_20261129
===JSON START===
{"records":[
 {"i":"JZ","date":"2026.11.20","ko":"에너지 가격 불안이 커질 수 있다는 전망","en":"Said energy prices could become unstable","grade":"B","check_ko":"미래","check_en":"Future","st":"fut","src":[{"t":"Interview","u":"https://example.org/a"}]},
 {"i":"XX","date":"2026.11.20","ko":"x","en":"x","grade":"B","check_ko":"x","check_en":"x","st":"fut","src":[{"t":"t","u":"https://example.org/b"}]},
 {"i":"TA","date":"2026.11.21","ko":"예언 포함","en":"x","grade":"B","check_ko":"x","check_en":"x","st":"fut","src":[{"t":"t","u":"https://example.org/c"}]},
 {"i":"TA","date":"2099.01.01","ko":"미래 날짜","en":"x","grade":"B","check_ko":"x","check_en":"x","st":"fut","src":[{"t":"t","u":"https://example.org/d"}]},
 {"i":"NJ","date":"2026.11.10","ko":"영어에 한글","en":"한글 섞임","grade":"B","check_ko":"x","check_en":"x","st":"fut","src":[{"t":"t","u":"https://example.org/e"}]}
],
 "scenarios":[
  {"key":"mideast","now_ko":"통항 정상","now_en":"Transit normal","v":"ok","src":[{"t":"A","u":"https://a.org/1"},{"t":"B","u":"https://b.org/2"}]},
  {"key":"kp","now_ko":"한 곳","now_en":"one","v":"ok","src":[{"t":"A","u":"https://a.org/1"}]}
 ]}
===JSON END===
"""


def run(tmp, today="2026-11-29"):
    doc = os.path.join(tmp, "d.txt"); open(doc, "w", encoding="utf-8").write(DOC)
    out = os.path.join(tmp, "f.json"); rep = os.path.join(tmp, "r.json")
    p = subprocess.run([sys.executable, APPLY, doc, out, "--report", rep, "--today", today], capture_output=True, text=True)
    return p.returncode, out, json.load(open(rep, encoding="utf-8"))


def test_only_valid_items_are_applied_and_rerun_is_idempotent():
    with tempfile.TemporaryDirectory() as tmp:
        code, out, rep = run(tmp)
        assert code == 0
        ok = [r["i"] for r in rep["records"] if r["ok"]]
        assert ok == ["JZ"]
        assert [s["key"] for s in rep["scenarios"] if s["ok"]] == ["mideast"]
        data = json.load(open(out, encoding="utf-8"))
        assert data["scenarios"]["mideast"]["date"] == "2026-11-29"
        assert "kp" not in data["scenarios"]
        code2, _, rep2 = run(tmp)
        assert code2 == 3 and rep2["applied"] == 0


def test_bad_json_is_schema_fail():
    with tempfile.TemporaryDirectory() as tmp:
        doc = os.path.join(tmp, "d.txt"); open(doc, "w").write("no markers")
        p = subprocess.run([sys.executable, APPLY, doc, os.path.join(tmp, "f.json")], capture_output=True, text=True)
        assert p.returncode == 2 and "SCHEMA_FAIL" in p.stdout


def test_google_docs_markdown_escapes_are_tolerated():
    with tempfile.TemporaryDirectory() as tmp:
        doc = os.path.join(tmp, "d.txt")
        open(doc, "w", encoding="utf-8").write('GPT\\_FORESIGHT\\_20261129\n\n\\===JSON START===\n\n{"date":"2026-11-29","records":\\[\\],"updates":\\[\\],"scenarios":\\[\\]}\n\n\\===JSON END===\n')
        p = subprocess.run([sys.executable, APPLY, doc, os.path.join(tmp, "f.json")], capture_output=True, text=True)
        assert p.returncode == 3 and "NOTHING" in p.stdout


def test_deceased_speaker_new_dates_rejected_and_extras_kept():
    with tempfile.TemporaryDirectory() as tmp:
        doc = os.path.join(tmp, "d.txt")
        open(doc, "w", encoding="utf-8").write('===JSON START===\n{"records":[{"i":"NJ","date":"2026.11.20","ko":"재게시 영상","en":"Re-upload","grade":"B","check_ko":"보류","check_en":"Pending","st":"na","src":[{"t":"t","u":"https://example.org/a"}]},{"i":"JZ","date":"2026.11.21","ko":"에너지 가격 전망","en":"Energy price outlook","grade":"B","check_ko":"미래","check_en":"Future","st":"fut","theme":["energy","finance"],"country":["KR"],"first_published":"2026-11-21","src":[{"t":"t","u":"https://example.org/b"}]}]}\n===JSON END===')
        out = os.path.join(tmp, "f.json")
        p = subprocess.run([sys.executable, APPLY, doc, out, "--today", "2026-11-29"], capture_output=True, text=True)
        assert p.returncode == 0
        d = json.load(open(out, encoding="utf-8"))
        assert [r["i"] for r in d["records"]] == ["JZ"]
        assert d["records"][0]["theme"] == ["energy", "finance"] and d["records"][0]["country"] == ["KR"]
