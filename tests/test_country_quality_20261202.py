"""Offline country-specific Q/A; no source APIs, tokens or publication."""
import copy
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import inbox_check as ic

def example():
    v={
        "asof":"2026-12-02",
        "summary":"2026년 11월 27일 정부기관이 지역 사이버 보안장비 조달사업 35만 유로 발주를 발표했다.",
        "leader":"행정부 수장 공식 확인",
        "agenda":["11월 보안장비 사업 절차 확인","기관별 공급자 인증 요건 검토","전자조달 등록 일정 확인"],
        "needs":["현지 국가표준 시험성적서 필요","정부기관 재정지원 확인","전자입찰 시스템 서류 준비"],
        "watch":["보안장비 공고 마감일 연기 여부","국가예산 승인과 신규 계약 시점 구별"],
        "biz":[
            {"title":"사이버 사업 진입 검토","why":"11월 27일 전자보안 구매는 현장 설치 역량을 요구한다.","target":"지역 보안 조달기관","basis":"https://gov.example/agency-1","fit":"medium"},
            {"title":"기술 사양 대응표","why":"공식 사업에는 보안 성능 검수자료 제출이 명시돼 있다.","target":"인증시험 및 조달 담당","basis":"https://gov.example/agency-2","fit":"low"},
            {"title":"입찰 일정 검토","why":"지역사업 운영예산과 공개입찰 일정이 서로 다른 시점이다.","target":"공고 담당 집행기관","basis":"https://gov.example/agency-1","fit":"low"}
        ],
        "risk":{"level":"medium"},
        "sources":[
            {"title":"Government procurement notice 27 November 2026","url":"https://gov.example/agency-1"},
            {"title":"Official budget decision 26 November 2026","url":"https://gov.example/agency-2"}
        ],
        "_change":"11월 27일 보안 조달 예산과 지역 사업 마감일의 실제 신규 사실을 추가",
        "_change_en":"Added 27 November project and sourcing evidence.",
        "en":{
            "asof":"2026-12-02","summary":"Government procurement of security equipment on 27 November 2026.",
            "leader":"Executive leader officially confirmed",
            "agenda":["Review security procurement","Check supplier accreditation","Track electronic registration"],
            "needs":["Local test certificates","Agency funding proof","Electronic-bid forms"],
            "watch":["Amended close date","Funding versus award"],
            "biz":[
                {"title":"Cyber fit","why":"The notice requires installations.","target":"Security buyer","basis":"https://gov.example/agency-1"},
                {"title":"Technical compliance","why":"Evidence is required.","target":"Testing team","basis":"https://gov.example/agency-2"},
                {"title":"Timetable tracking","why":"Publication dates differ.","target":"Procurement authority","basis":"https://gov.example/agency-1"}
            ]
        }
    }
    tr={}
    for lang in ic.LANGS:
        tr[lang]={"KE":{
            "s":"Government awarded a new security notice.",
            "l":"Current executive leader",
            "a":["Procurement review","Supplier eligibility","Deadline"],
            "n":["Certificate","Budget","Application"],
            "b":["Cyber partner","Technical qualification","Deadline review"],
            "w":["November procurement needs field setup.","Official testing documentation is required.","Procurement timing differs from funding."],
            "t":["Local buyer","Testing authority","Purchasing authority"]
        }}
    return v,tr

class CountryQuality(unittest.TestCase):
    def test_factual_distinct_two_sources_passes_structure(self):
        v,tr=example()
        self.assertEqual(ic.submission_quality("KE",v,tr),[])
        self.assertEqual(ic.check_country("KE",v,tr,net=False),[])
        self.assertEqual(ic.quality(v),[])

    def test_w_is_biz_why_not_watch(self):
        v,tr=example()
        for lang in ic.LANGS:
            tr[lang]["KE"]["w"]=tr[lang]["KE"]["a"].copy()
        errs=ic.submission_quality("KE",v,tr)
        self.assertTrue(any(".w watch/" in s for s in errs),errs)

    def test_w_cannot_reuse_same_generic_why(self):
        v,tr=example()
        for lang in ic.LANGS:
            tr[lang]["KE"]["w"]=["Official public signal"]*3
        errs=ic.submission_quality("KE",v,tr)
        self.assertTrue(any("근거 번역 반복" in s for s in errs),errs)

    def test_watch_and_english_business_lengths_are_independent(self):
        v,tr=example()
        v["en"]["watch"].pop()
        v["en"]["biz"].pop()
        errs=ic.submission_quality("KE",v,tr)
        self.assertIn("en.watch 한국어 개수와 불일치",errs)
        self.assertIn("en.biz 한국어 개수와 불일치",errs)

    def test_en_and_tr_exclude_hangul(self):
        v,tr=example()
        tr["fr"]["KE"]["w"][0]="한글 번역 오류"
        errs=ic.submission_quality("KE",v,tr)
        self.assertTrue(any("fr.w 번역 길이/언어 오류" in s for s in errs),errs)

    def test_english_korean_country_sections_block(self):
        v,tr=example()
        v["agenda"][1]="Check portal"
        v["biz"][0]["why"]="Monitor the Tender Bulletin"
        errs=ic.submission_quality("KE",v,tr)
        self.assertTrue(any("agenda 한국어" in s for s in errs),errs)
        self.assertTrue(any("biz[0].why 한국어" in s for s in errs),errs)

    def test_date_only_change_and_old_story_block(self):
        v,tr=example()
        v["_change"]="2026-12-02 공식 원문 기반 조달·정책 진입점 점검"
        self.assertTrue(any("_change" in s for s in ic.submission_quality("KE",v,tr)))
        v,tr=example()
        v["summary"]="2025년 9월 27일 정부기관이 과거 조달사업을 발표했다."
        self.assertTrue(any("최근 90일" in s for s in ic.submission_quality("KE",v,tr)))

    def test_distinct_official_documents_and_each_basis_required(self):
        v,tr=example()
        v["biz"][1]["basis"]="https://unrelated.example/offsite"
        self.assertTrue(any("basis" in s for s in ic.submission_quality("KE",v,tr)))
        v,tr=example()
        v["sources"][1]["url"]=v["sources"][0]["url"]
        self.assertTrue(any("서로 다른" in s for s in ic.submission_quality("KE",v,tr)))

    def test_two_country_identical_sentence_rejected_before_publication(self):
        v,tr=example()
        another=copy.deepcopy(v)
        another["agenda"]=["다른 나라 예산 계획","기관별 공급자 인증 요건 검토","완전히 새로운 발주 프로세스"]
        self.assertEqual(ic.sentence_repeats({"KE":v,"TZ":another}),{"KE","TZ"})
        another["agenda"][1]="별도 시장별 인증요건 확정"
        self.assertEqual(ic.sentence_repeats({"KE":v,"TZ":another}),{"KE","TZ"}) # needs/watch/biz why still repeated
        another["needs"]=["다른 자격자료","지원금 결정서","현지 조달 등록"]
        another["watch"]=["현지 우선협상 일정","별도 대금 승인 조건"]
        for b in another["biz"]:b["why"]="이 나라 고유 번호의 데이터 공급 요구와 해당 조건"
        self.assertEqual(ic.sentence_repeats({"KE":v,"TZ":another}),set())

    def test_prior_2026_11_legacy_schema_not_retroactively_rejected(self):
        v,tr=example()
        v["asof"]="2026-11-21"
        self.assertEqual(ic.submission_quality("KE",v,tr),[])

if __name__=="__main__":
    unittest.main()
