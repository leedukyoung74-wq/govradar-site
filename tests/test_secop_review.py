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

    def raw(self,**kw):
        return {"id_del_proceso":"CO1.REQ.123","estado_del_procedimiento":"Publicado",
                "estado_de_apertura_del_proceso":"Abierto","adjudicado":"No",
                "fase":"Presentación de oferta","modalidad_de_contratacion":"Licitación pública",
                "fecha_de_recepcion_de":"2026-12-18T12:00:00.000",
                "urlproceso":{"url":self.row()["notice_url"],"description":"ignored"},
                "unrelated_contact":"not exported",**kw}
    def test_live_evidenced_api_columns_and_nested_url(self):
        raw=self.raw(fecha_de_recepcion_de="2026-12-18T12:00:00-05:00")
        result=S.review_api_rows([raw],self.NOW)
        self.assertEqual(result["records"][0]["decision"],"REVIEW_CANDIDATE")
        self.assertFalse(result["production_import"])
        self.assertFalse(result["open_verified"])
        self.assertNotIn("unrelated_contact",str(result))
    def test_floating_api_time_remains_hold(self):
        result=S.review_api_rows([self.raw()],self.NOW)["records"][0]
        self.assertEqual(result["decision"],"HOLD")
        self.assertEqual(result["reason"],"api_clock_requires_original_notice_match")
        self.assertEqual(result["tentative_deadline_at"],"2026-12-18T12:00:00.000-05:00")
        self.assertNotIn("deadline_at",result)
        self.assertFalse(result["open_verified"])
    def test_missing_phase_or_wrong_url_blocks_tentative(self):
        for raw in (self.raw(fase=None),self.raw(urlproceso=self.row()["notice_url"]),
                    self.raw(estado_de_apertura_del_proceso=None),
                    self.raw(fecha_de_recepcion_de="2026-02-30T12:00:00")):
            result=S.review_api_rows([raw],self.NOW)["records"][0]
            self.assertEqual(result["decision"],"HOLD")
            self.assertNotIn("tentative_deadline_at",result)
    def test_conflicting_api_versions_and_bad_identity(self):
        result=S.review_api_rows([self.raw(),self.raw(fecha_de_recepcion_de="2026-12-19T12:00:00"),{}],self.NOW)
        self.assertEqual(result["invalid_identity_rows"],1)
        self.assertEqual(result["records"][0]["reason"],"conflicting_process_versions")
        self.assertNotIn("tentative_deadline_at",result["records"][0])

if __name__=="__main__":
    unittest.main()
