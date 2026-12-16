"""SECOP review uses normalized fields; fixtures are not live API samples."""
import datetime as dt
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import secop_review as S

class SecopReviewTests(unittest.TestCase):
    NOW=dt.datetime(2026,12,17,0,tzinfo=dt.timezone.utc)
    def row(self,**kw):
        return {"process_id":"CO1.REQ.123","status":"Publicado","opening":"Abierto","awarded":"No",
                "phase":"Presentación de oferta","modality":"Licitación pública",
                "deadline_at":"2026-12-18T12:00:00-05:00",
                "notice_url":"https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.456",**kw}
    def test_candidate_is_not_verified_or_publishable(self):
        r=S.review_record(self.row(),self.NOW)
        self.assertEqual(r["decision"],"REVIEW_CANDIDATE")
        self.assertFalse(r["open_verified"])
        self.assertFalse(r["production_import"])
    def test_open_label_and_phase_are_insufficient(self):
        for row in (self.row(status="Seleccionado"),self.row(awarded="Sí"),
                    self.row(modality="Contratación directa"),self.row(opening="Cerrado"),
                    self.row(phase="Borrador"),self.row(status="")):
            self.assertEqual(S.review_record(row,self.NOW)["decision"],"HOLD")
    def test_deadline_must_be_explicit_and_future(self):
        for stamp in ("2026-12-18","2026-12-18T12:00:00","2026-12-16T12:00:00-05:00","2026-02-30T12:00:00Z"):
            self.assertEqual(S.review_record(self.row(deadline_at=stamp),self.NOW)["decision"],"HOLD")
    def test_notice_identity_and_conflicting_versions(self):
        for url in ("https://example.org","https://name@community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.456",
                    "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.456&noticeUID=CO1.NTC.789"):
            self.assertEqual(S.review_record(self.row(notice_url=url),self.NOW)["decision"],"HOLD")
        r=S.review_rows([self.row(),self.row(status="Seleccionado")],self.NOW)
        self.assertEqual(r["records"][0]["reason"],"conflicting_process_versions")
        self.assertEqual(r["network_requests"],0)
        self.assertFalse(r["production_import"])

if __name__=="__main__":
    unittest.main()
