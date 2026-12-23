"use strict";
// Evidence checklist, not independent verification. Review only; no network or external release.
const requirements={
  "common": [
    "dated_demand",
    "customer_validation",
    "benchmarks",
    "rights",
    "feasibility",
    "cost_model",
    "quality_review",
    "channel_terms",
    "owner_release"
  ],
  "physical": [
    "engineering_design",
    "bom_supplier_quotes",
    "prototype_test",
    "safety_compliance",
    "manufacturing_support"
  ],
  "software": [
    "working_build",
    "runtime_test",
    "privacy_security",
    "support_recovery"
  ],
  "publication": [
    "original_manuscript",
    "fact_editorial_review",
    "layout_accessibility",
    "distribution_files"
  ],
  "service": [
    "delivery_scope",
    "qualified_people",
    "delivery_trial",
    "contract_review"
  ],
  "project": [
    "site_requirements",
    "technical_feasibility",
    "partner_due_diligence",
    "funding_path",
    "project_risk"
  ],
  "licensing": [
    "technical_evidence",
    "ownership",
    "independent_ip_review",
    "license_terms"
  ]
};
function assessBusiness(x,requirements){
 const hold=(reason)=>({status:"HOLD",readiness:null,missing:[reason],external_release:false});
 if(!x||typeof x!=="object"||typeof x.id!=="string"||!x.id.trim()||!["physical","software","publication","service","project","licensing"].includes(x.type)||!x.checks||typeof x.checks!=="object")return hold("INVALID_INPUT");
 const keys=[...requirements.common,...requirements[x.type]];
 const accepted=k=>{const y=x.checks[k];return !!y&&y.state==="VERIFIED"&&typeof y.evidence_id==="string"&&y.evidence_id.trim().length>0&&typeof y.reviewed_by==="string"&&y.reviewed_by.trim().length>0&&typeof y.reviewed_at==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(y.reviewed_at)&&Number.isFinite(Date.parse(y.reviewed_at))&&new Date(y.reviewed_at).toISOString().slice(0,10)===y.reviewed_at;};
 const missing=keys.filter(k=>!accepted(k));
 const blockers=keys.filter(k=>x.checks[k]?.state==="BLOCKED");
 const demand=accepted("dated_demand");
 const status=blockers.length?"HOLD_BLOCKED":!demand?"RESEARCH_DEMAND":missing.length?"PREPARE":"REVIEW_FOR_RELEASE";
 return {id:x.id,type:x.type,status,readiness:{verified:keys.length-missing.length,required:keys.length},missing,blockers,external_release:false,paid_execution:false};
}
module.exports={requirements,assess:x=>assessBusiness(x,requirements)};
if(require.main===module){const assert=require("node:assert/strict");const cases=[[{"id":"test","type":"physical","checks":{"dated_demand":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"customer_validation":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"benchmarks":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"rights":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"feasibility":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"cost_model":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"quality_review":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"channel_terms":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"owner_release":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"engineering_design":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"bom_supplier_quotes":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"prototype_test":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"safety_compliance":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"manufacturing_support":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"}}},"REVIEW_FOR_RELEASE"],[{"id":"test","type":"physical","checks":{}},"RESEARCH_DEMAND"],[{"id":"test","type":"physical","checks":{"dated_demand":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"customer_validation":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"benchmarks":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"rights":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"feasibility":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"cost_model":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"quality_review":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"channel_terms":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"owner_release":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"engineering_design":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"bom_supplier_quotes":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"prototype_test":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"safety_compliance":{"state":"BLOCKED"},"manufacturing_support":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"}}},"HOLD_BLOCKED"],[{"id":"test","type":"physical","checks":{"dated_demand":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"customer_validation":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"benchmarks":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"rights":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"feasibility":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"cost_model":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"quality_review":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"channel_terms":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"owner_release":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"engineering_design":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"bom_supplier_quotes":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"prototype_test":{"state":"VERIFIED"},"safety_compliance":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"manufacturing_support":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"}}},"PREPARE"],[{"id":"test","type":"physical","checks":{"dated_demand":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-02-30"},"customer_validation":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"benchmarks":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"rights":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"feasibility":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"cost_model":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"quality_review":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"channel_terms":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"owner_release":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"engineering_design":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"bom_supplier_quotes":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"prototype_test":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"safety_compliance":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"manufacturing_support":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"}}},"RESEARCH_DEMAND"],[{"id":"test","type":"publication","checks":{"dated_demand":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"customer_validation":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"benchmarks":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"rights":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"feasibility":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"cost_model":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"quality_review":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"channel_terms":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"owner_release":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"engineering_design":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"bom_supplier_quotes":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"prototype_test":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"safety_compliance":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"},"manufacturing_support":{"state":"VERIFIED","evidence_id":"fixture:only","reviewed_by":"fixture","reviewed_at":"2026-12-11"}}},"PREPARE"],[{"id":"test","type":"unsupported","checks":{}},"HOLD"]];for(const [x,w] of cases){const r=assessBusiness(x,requirements);assert.equal(r.status,w);assert.equal(r.external_release,false)}console.log("PASS: 7 synthetic readiness cases");}
