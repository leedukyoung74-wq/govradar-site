#!/usr/bin/env node
"use strict";
// WMM Easy Connect: read-only registry triage and reuse of existing official public-source adapters.
// No arbitrary URL fetch, no credentials, no production writes, no scheduler. Review candidate.
function classify(r){
 if(!r||typeof r!=="object")return "INVALID";
 if(r.robots==="disallowed")return "ACCESS_RESTRICTED";
 if(r.collect==="PASS")return "EXISTING_COLLECTOR_REUSE";
 if(r.collect==="FAIL")return "FAILED_REVIEW";
 if(!r.url)return "MISSING_URL";
 if(typeof r.url!=="string"||!/^(https:\/\/)([a-z0-9-]+\.)+[a-z0-9-]+(?:[/?][^\s\\#]*)?$/i.test(r.url))return "URL_REVIEW";
 if(r.auth&&r.auth!=="none")return "AUTH_REVIEW";
 if(String(r.url_status)!=="200")return "REACHABILITY_REVIEW";
 if(r.official!==true||r.reuse==="UNKNOWN"||!r.reuse||!["allowed","no-robots-file"].includes(r.robots))return "SOURCE_AND_RIGHTS_REVIEW";
 if(["api","api-ocds","rss","csv","atom"].includes(r.access))return "FORMAT_ADAPTER_REVIEW";
 return "FEED_DISCOVERY_REVIEW";
}
function plan(reg){
 if(!Array.isArray(reg))throw Error("registry must be an array");
 const ids=new Set(),counts={},rows=[];
 for(const r of reg){if(!r||typeof r.id!=="string"||!r.id||ids.has(r.id))throw Error("invalid or duplicate registry id");ids.add(r.id);const state=classify(r);counts[state]=(counts[state]||0)+1;rows.push({id:r.id,kind:r.kind||"",country:r.country||"",state,collection_evidence:r.collect||"UNKNOWN",http_status:String(r.url_status||""),robots:r.robots||"unknown"});}
 return {schema:"wmm.easy-connect.review.v1",registered:rows.length,counts,rows,live_connection_claimed:false,published_to_site:false};
}
const fs=require("node:fs"),os=require("node:os"),path=require("node:path"),cp=require("node:child_process");
const adapters=["official_regional_feeds.py","official_hk_nz_feeds.py","official_uk_ca_feeds.py","official_eu_au_cyber_rss.py"];
function regional(){
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),"wmm-easy-connect-"));
 try{
 return adapters.map((name,i)=>{
  const env={PATH:process.env.PATH||"/usr/bin:/bin",LANG:"C.UTF-8",HOME:dir,PYTHONIOENCODING:"utf-8"};
  const r=cp.spawnSync("python3",[path.join(__dirname,name),"--out",path.join(dir,String(i)+".json")],{encoding:"utf8",timeout:120000,maxBuffer:1048576,env,stdio:["ignore","pipe","pipe"]});
  let report=null;
  try{report=JSON.parse(r.stdout.trim().split("\n").pop());}catch{}
  return {adapter:name,exit_code:r.status,state:r.status===0&&report?"READ_ONLY_SUCCESS":"REVIEW_REQUIRED",report,published_to_site:false};
 });
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
}
function main(){
 const args=process.argv.slice(2);
 if(args.length<1||args.length>2||(args[1]&&args[1]!=="--probe-regional"))throw Error("usage: node tools/wmm_easy_connect_review.cjs REGISTRY_JSON [--probe-regional]");
 const result=plan(JSON.parse(fs.readFileSync(args[0],"utf8")));
 if(args[1])result.regional=regional();
 console.log(JSON.stringify(result,null,2));
 if(result.regional?.some(x=>x.state!=="READ_ONLY_SUCCESS"))process.exitCode=1;
}
if(require.main===module)main();
module.exports={classify,plan};
