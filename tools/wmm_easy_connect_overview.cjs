#!/usr/bin/env node
"use strict";
// Internal review only. Read existing source/data snapshots; never publish or enable payments.
function buildOverview(d){
 const count=(x)=>Array.isArray(x)?x.length:x&&typeof x==="object"?Object.keys(x).length:0;
 const tally=(xs,field)=>xs.reduce((a,x)=>(a[String(x[field]??"UNKNOWN")]=(a[String(x[field]??"UNKNOWN")]||0)+1,a),{});
 if(!Array.isArray(d.meta)||new Set(d.meta.map(x=>x.iso)).size!==193||!Array.isArray(d.reg)||!Array.isArray(d.tenders.items))throw Error("invalid core data");
 const countries=d.meta.map(c=>({iso:c.iso,publisher_links:count(d.news.countries?.[c.iso]),live_news_verified:false}));
 const keys=new Set();for(const r of d.reg){if(!r.id||keys.has(r.id))throw Error("invalid registry id");keys.add(r.id);}
 const registry=tally(d.reg,"collect"),grades=tally(d.tenders.items,"verify");
 const rows=Object.entries(d.official.sources??{}).map(([id,x])=>({id,reported_ok:x.ok===true,checked_at:x.last_ok??null,records:x.n??null}));
 const sourceTime=(s)=>s?.source_health?.last_ok??null;
 return {schema:"wmm.easy-connect.overview.v1",mode:"review_candidate",site_readback:{result:d.site.result??"UNKNOWN",checked:d.site.checked??null,scope:Object.keys(d.site.feeds??{})},scope:{sovereign_countries:193,news_target_links:579,news_links: countries.reduce((s,x)=>s+x.publisher_links,0),news_countries_three:countries.filter(x=>x.publisher_links>=3).length,news_gaps:countries.filter(x=>x.publisher_links<3),news_live_verified:false,procurement_registry:d.reg.length,registry_status:registry},public_overview:{tenders:{count:d.tenders.items.length,updated:d.tenders.updated,individual_verification:grades},pipeline:{count:d.pipeline.count,updated:d.pipeline.updated},active:{count:d.active.count,updated:d.active.updated},awards:{count:d.awards.count,display_records:count(d.awards.items),updated:d.awards.updated},economy:{coverage:count(d.economy.c),updated:d.economy.updated},sanctions:{coverage:count(d.sanctions.c),updated:d.sanctions.updated},hazards:{reported_sources:rows,disaster_records:count(d.hazards.disasters),country_risk:count(d.hazards.countries),checked:d.hazards.disasters_checked??d.hazards.checked},weather:{coverage:"United States only",records:count(d.nws.items),checked:sourceTime(d.nws)},cyber:{coverage:"CISA KEV catalog, not incident feed",records:count(d.cisa.items),checked:sourceTime(d.cisa)},foresight:{archived_records:Object.values(d.archive.D??{}).reduce((s,x)=>s+count(x),0),archived_speakers:count(d.archive.D),incremental_records:count(d.foresight.records),incremental_updates:count(d.foresight.updates),updated:d.foresight.updated,scenario_catalog:count(d.scenarios.items),scenario_overrides:count(d.foresight.scenarios),religious_claims_not_official_alerts:true}},paid_analysis:{products:["bid_eligibility_and_deadline","country_entry_and_regulatory_risk","industry_and_supply_chain","partner_due_diligence","custom_evidence_report"],requires:["customer_scope","verified_original_source","observation_and_publication_dates","evidence_grade","limitations","human_review_for_high_stakes"],guarantees_outcome:false,payment_enabled:false},publication:false,live_verified_all:false};
}
const fs=require("node:fs"),path=require("node:path");
function main(){
 const [src,data]=process.argv.slice(2);if(!src||!data)throw Error("usage: node tools/wmm_easy_connect_overview.cjs SRC_ROOT DATA_ROOT");
 const json=(root,p)=>JSON.parse(fs.readFileSync(path.join(root,p),"utf8"));
 const archive=JSON.parse(fs.readFileSync(path.join(src,"cf/extra/signals/p7d.js"),"utf8").trim().replace(/^window\.P7D=/,"").replace(/;$/,""));
 const d={reg:json(data,"feeds/sources_registry.json"),news:json(src,"src/country_news_sources.json"),meta:json(src,"src/countries_meta.json"),tenders:json(data,"feeds/tenders.json"),official:json(data,"hz/official.json"),foresight:json(data,"hz/foresight.json"),hazards:json(data,"hz/hazards.json"),economy:json(data,"feeds/econ.json"),sanctions:json(data,"feeds/sanctions.json"),pipeline:json(data,"feeds/pipeline.json"),active:json(data,"feeds/active.json"),awards:json(data,"feeds/awards.json"),nws:json(data,"hz/nws_active.json"),cisa:json(data,"hz/cisa_kev.json"),scenarios:json(src,"src/scenarios.json"),site:json(data,"feeds/site_check.json"),archive};
 console.log(JSON.stringify(buildOverview(d),null,2));
}
if(require.main===module)main();
module.exports={buildOverview};
