#!/usr/bin/env node
"use strict";
// Standalone bounded review probe; no network or writes on import.
// Only explicit public research query; never send confidential invention/customer data.
function normalizeCrossref(payload) {
  if (!payload || payload.status !== "ok" || !Array.isArray(payload.message?.items)) throw new Error("Unexpected Crossref response");
  const result=[], seen=new Set();
  for(const item of payload.message.items.slice(0,20)){
    const doi=typeof item.DOI==="string"?item.DOI.trim().toLowerCase():"";
    if(!/^10\.\d{4,9}\/[^\s<>?#\\]{1,300}$/u.test(doi)||seen.has(doi))continue;
    const title=Array.isArray(item.title)&&typeof item.title[0]==="string"?item.title[0].replace(/<[^>]*>/g,"").replace(/[\u0000-\u001f\u007f]/g," ").trim().slice(0,500):"";
    if(!title)continue;
    seen.add(doi);
    const date=item.published?.["date-parts"]?.[0];
    const year=Array.isArray(date)&&Number.isInteger(date[0])&&date[0]>=1500&&date[0]<=2100?date[0]:null;
    result.push({id:"doi:"+doi,kind:"paper",title,year,source_id:"PAPER-CROSSREF",doi,source_url:"https://doi.org/"+encodeURIComponent(doi).replace(/%2F/g,"/"),evidence:"bibliographic_metadata_only",full_text_license:"UNKNOWN",public_republish:false,technical_claims_verified:false});
  }
  return result;
}
const fixture={"status":"ok","message":{"items":[{"DOI":"10.1234/test","title":["Test <i>paper</i>"],"published":{"date-parts":[[2025]]},"abstract":"DO NOT COPY"},{"DOI":"10.1234/TEST","title":["duplicate"]},{"DOI":"javascript:bad","title":["bad"]},{"DOI":"10.1234/no-title"}]}};
async function main(){
  const args=process.argv.slice(2);
  if(args.length===1&&args[0]==="--self-test"){
    const n=normalizeCrossref(fixture);
    require("node:assert/strict").equal(n.length,1);
    require("node:assert/strict").equal(n[0].title,"Test paper");
    require("node:assert/strict").equal(n[0].year,2025);
    require("node:assert/strict").equal(n[0].public_republish,false);
    require("node:assert/strict").equal("abstract" in n[0],false);
    require("node:assert/strict").throws(()=>normalizeCrossref({status:"error"}));
    console.log("PASS: offline normalization fixture only");return;
  }
  if(args.length!==2||args[0]!=="--public-query"||!args[1].trim()||args[1].length>150)throw Error("Use --self-test or --public-query <non-confidential public topic>");
  const u=new URL("https://api.crossref.org/works");
  u.searchParams.set("query.bibliographic",args[1]);
  u.searchParams.set("rows","10");
  u.searchParams.set("select","DOI,title,published");
  const response=await fetch(u,{redirect:"error",signal:AbortSignal.timeout(15000),headers:{Accept:"application/json","User-Agent":"WMM-Technology-Review/0.1"}});
  if(!response.ok)throw Error("Crossref HTTP "+response.status);
  const reader=response.body.getReader();let size=0;const chunks=[];
  for(;;){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>1000000){await reader.cancel();throw Error("response exceeds cap");}chunks.push(Buffer.from(value));}
  const rows=normalizeCrossref(JSON.parse(Buffer.concat(chunks).toString("utf8")));
  if(!rows.length)throw Error("No usable metadata; do not overwrite prior data");
  console.log(JSON.stringify({schema:"wmm.technology.paper_probe.v1",checked_at:new Date().toISOString(),mode:"REVIEW_ONLY",source:"Crossref",rows},null,2));
}
if(require.main===module)main().catch(e=>{console.error("HOLD: "+e.message);process.exitCode=1});
module.exports={normalizeCrossref};
