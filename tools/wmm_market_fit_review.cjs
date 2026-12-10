"use strict";
// Review-only country/product fit scoring. Inputs must be independently verified.
// No network, personal data, ad purchase, or outbound communication.
function assess(x){
 const hold=[];
 const valid=n=>typeof n==="number"&&Number.isFinite(n)&&n>=0&&n<=100;
 const keys=["need","product_fit","reach","affordability","evidence_quality"];
 if(!x||typeof x!=="object"||!keys.every(k=>valid(x[k])))return {status:"HOLD",score:null,reasons:["INVALID_SCORE_INPUT"]};
 if(!/^[A-Z]{2}$/.test(x.country||""))hold.push("COUNTRY_REQUIRED");
 if(!Array.isArray(x.evidence)||!x.evidence.length||x.evidence.some(e=>!e||typeof e.url!=="string"||!/^https:\/\/[^\/?#\s]+(?:\/[^?#\s]*)?(?:\?[^#\s]*)?(?:#[^\s]*)?$/.test(e.url)||!/^\d{4}-\d{2}-\d{2}$/.test(e.as_of||"")))hold.push("DATED_PUBLIC_EVIDENCE_REQUIRED");
 if(x.verified!==true)hold.push("DEMAND_NOT_VERIFIED");
 if(x.product_ready!==true)hold.push("PRODUCT_NOT_READY");
 if(x.rights_cleared!==true)hold.push("RIGHTS_REVIEW");
 if(x.channel_permitted!==true)hold.push("CHANNEL_REVIEW");
 if(x.audience==="minor_direct"||x.sensitive_personal_targeting===true||x.crisis_exploitation===true)hold.push("PROHIBITED_TARGET");
 if(!["adult_general","educator_parent","institution","business"].includes(x.audience))hold.push("AUDIENCE_REVIEW");
 const score=Math.round(x.need*.30+x.product_fit*.25+x.evidence_quality*.20+x.reach*.15+x.affordability*.10);
 return {status:hold.length?"HOLD":score>=75?"DRAFT_PRIORITY":score>=55?"RESEARCH_MORE":"DEFER",score,reasons:hold,external_send:false,paid_ads:false};
}
module.exports={assess};
if(require.main===module){const assert=require("node:assert/strict");const base={"country":"KR","evidence":[{"url":"https://example.org/fixture","as_of":"2026-12-10"}],"verified":true,"product_ready":true,"rights_cleared":true,"channel_permitted":true,"audience":"educator_parent","need":90,"product_fit":80,"evidence_quality":90,"reach":70,"affordability":60};const cases=[[base,"DRAFT_PRIORITY"],[{...base,product_ready:false},"HOLD"],[{...base,audience:"minor_direct"},"HOLD"],[{...base,crisis_exploitation:true},"HOLD"],[{...base,evidence:[]},"HOLD"],[{...base,need:NaN},"HOLD"],[{...base,need:0,product_fit:0,evidence_quality:0,reach:0,affordability:0},"DEFER"],[{...base,rights_cleared:false},"HOLD"]];for(const [x,s] of cases){const a=assess(x);assert.equal(a.status,s);assert.notEqual(a.external_send,true);assert.notEqual(a.paid_ads,true);}console.log("PASS: 8 synthetic review cases");}
