// QA60 isolated review prototype. No network, publishing, scheduling or production writes.
// Finances One documents 15 fields but no notice_status; numeric dataset ID is not an OP ID.
// Exact OP URL is intentionally strict; unknown URL/date formats remain HOLD until sampled.
// Execute: node --input-type=module -e "import {selfTest} from './tools/wb_alt_review.mjs'; console.log(selfTest())"

function sidFromUrl(value) {
  if(typeof value!=="string") return null;
  const m=value.trim().match(/^https:\/\/projects\.worldbank\.org\/en\/projects-operations\/procurement-detail\/(OP[0-9]{8,12})\/?$/);
  return m?m[1]:null;
}

function normal(value) {
  return typeof value==="string"?value.trim().replace(/\s+/g," ").toLowerCase():"";
}

function isoDay(value) {
  if(typeof value!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(value))return null;
  const d=new Date(value+"T00:00:00Z");
  return !Number.isNaN(d.valueOf())&&d.toISOString().slice(0,10)===value?value:null;
}

function compareAlternative(primary, alternative, asOf) {
  if(!isoDay(asOf)) throw new Error("invalid explicit audit date");
  if(!Array.isArray(primary)||!Array.isArray(alternative))throw new Error("invalid input arrays");
  const idx=new Map(), ai=new Map();
  for(const p of primary){
    if(p?.source!=="World Bank"||typeof p.sid!=="string"||sidFromUrl(p.url)!==p.sid)continue;
    const list=idx.get(p.sid)||[];list.push(p);idx.set(p.sid,list);
  }
  for(const a of alternative){const s=sidFromUrl(a?.url);if(s)ai.set(s,(ai.get(s)||0)+1);}
  return alternative.map(a=>{
    const sid=sidFromUrl(a?.url), matches=idx.get(sid)||[], p=matches[0];
    const evidence={sid,alternative_source:"World Bank Finances One DS00979/RS00909",primary_source:"World Bank procurement search",as_of:asOf,production_import:false,open_verified:false,fields:{}};
    const hold=reason=>({...evidence,disposition:"HOLD",reason});
    if(!sid)return hold("missing-exact-notice-url");
    if(ai.get(sid)!==1||matches.length>1)return hold("ambiguous-duplicate");
    if(!p)return hold("no-primary-match");
    const deadline=isoDay(a.deadline_date),published=isoDay(a.publication_date);
    if(!deadline||!published||published>asOf||deadline<published)return hold("missing-or-invalid-date");
    const typ=normal(a.notice_type);
    if(!["invitation for bids","request for expression of interest","invitation for prequalification"].includes(typ))return hold("non-solicitation-or-unknown");
    if(!normal(a.country_code)||!normal(a.bid_description)||!normal(p.title)||!isoDay(p.deadline))return hold("missing-comparison-field");
    const fields={country:{primary:p.iso,alternative:a.country_code,match:normal(p.iso)===normal(a.country_code)},title:{primary:p.title,alternative:a.bid_description,match:normal(p.title)===normal(a.bid_description)},deadline:{primary:p.deadline,alternative:deadline,match:p.deadline===deadline},type:{primary:p.type,alternative:a.notice_type,match:normal(p.type)===typ}};
    evidence.fields=fields;
    if(Object.values(fields).some(f=>!f.match))return hold("field-conflict");
    if(deadline<=asOf)return hold("deadline-not-proven-open");
    return {...evidence,disposition:"REVIEW_MATCH",reason:"status-and-individual-original-not-verified"};
  });
}

function selfTest(){
  const url="https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00471777", day="2026-12-16";
  const p={source:"World Bank",sid:"OP00471777",url,iso:"BD",title:"Example tender",deadline:"2026-12-20",type:"Invitation for Bids"};
  const a={url,country_code:"BD",bid_description:"Example tender",deadline_date:"2026-12-20",publication_date:"2026-12-15",notice_type:"Invitation for Bids"};
  let n=0;const check=(ok,label)=>{if(!ok)throw new Error(label);n++;};
  const one=(primary,alt)=>compareAlternative(primary,alt,day)[0];
  const base=one([p],[a]);check(base.disposition==="REVIEW_MATCH","exact");check(base.production_import===false&&!base.open_verified,"no promotion");
  for(const [alt,reason] of [[{...a,url:"https://evil.test/OP00471777"},"missing-exact-notice-url"],[{...a,url:url+"?x=1"},"missing-exact-notice-url"],[{...a,deadline_date:"2026-02-30"},"missing-or-invalid-date"],[{...a,publication_date:"2026-12-17"},"missing-or-invalid-date"],[{...a,notice_type:"Contract Award"},"non-solicitation-or-unknown"],[{...a,country_code:""},"missing-comparison-field"],[{...a,country_code:"IN"},"field-conflict"],[{...a,bid_description:"Other"},"field-conflict"],[{...a,deadline_date:"2026-12-19"},"field-conflict"]]){
    const v=one([p],[alt]);check(v.disposition==="HOLD"&&v.reason===reason&&!v.production_import,reason);
  }
  check(one([], [a]).reason==="no-primary-match","no match");
  check(one([p,p],[a]).reason==="ambiguous-duplicate","duplicate primary");
  check(one([p],[a,a]).reason==="ambiguous-duplicate","duplicate alternative");
  check(one([{...p,deadline:day}],[{...a,deadline_date:day}]).reason==="deadline-not-proven-open","same day");
  check(one([{...p,deadline:"2026-12-15"}],[{...a,deadline_date:"2026-12-15"}]).reason==="deadline-not-proven-open","past day");
  check(one([{...p,source:"EU TED"}],[a]).reason==="no-primary-match","wrong source");
  let threw=false;try{compareAlternative([p],[a],"bad")}catch{threw=true}check(threw,"audit date required");
  return {passed:n,failed:0};
}

export { compareAlternative, selfTest };
