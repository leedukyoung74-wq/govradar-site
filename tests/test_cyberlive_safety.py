"""Exercise the real cyber endpoint with local synthetic upstream responses."""
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class CyberEndpointSafety(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js unavailable")
    def test_mocked_endpoint(self):
        code = r"""
const fs = require('node:fs');
const assert = require('node:assert/strict');
(async () => {
  const path = 'cf/functions/api/cyberlive.js';
  const src = fs.readFileSync(path, 'utf8').replace('import { CENT } from "./_cent.js";', 'const CENT = {};');
  const {onRequestGet} = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
  const store = new Map();
  globalThis.caches = {default: {
    match: async req => store.get(req.url)?.clone(),
    put: async (req,res) => {store.set(req.url,res.clone());}
  }};
  let calls = 0, urlStatus = 200, tfStatus = 'ok', tlp = 'AMBER';
  let tfData = [], uhState = 'ok', uhRows = [], rwPayload = [], kevPayload = {vulnerabilities:[]}, feodoPayload = [];
  const json = (body,status=200) => new Response(JSON.stringify(body),{status});
  globalThis.fetch = async (url,options) => {
    if (url.includes('threatfox-api')) {calls++; return json({query_status:tfStatus,data:tfData});}
    if (url.includes('urlhaus-api')) {calls++; return json({query_status:uhState,urls:uhRows},urlStatus);}
    if (url.includes('changes.csv')) return new Response('fixture.json,2026-12-01T00:00:00Z');
    if (url.includes('/white/fixture.json')) return json({document:{distribution:{tlp:{label:tlp}},tracking:{id:'fixture',version:'1'}},vulnerabilities:[]});
    if (url.includes('known_exploited')) return json(kevPayload);
    if (url.includes('recentvictims')) return json(rwPayload);
    if (url.includes('ipblocklist.json')) return json(feodoPayload);
    if (url.includes('rss') || url.includes('.rdf') || url.includes('/feed/')) return new Response('<rss/>');
    return json([]);
  };
  async function read(env,status=false) {
    const pending = [];
    const res = await onRequestGet({request:new Request('https://radar.wmm-hoa.com/api/cyberlive'+(status?'?status=1&check=abusech':'')),env,waitUntil:p=>pending.push(p)});
    await Promise.all(pending); return res.json();
  }
  const blocked = {ABUSECH_AUTH_KEY:'mock-only'};
  const allowed = {...blocked,ABUSECH_PUBLIC:'1'};
  assert.equal((await read(blocked,true)).abusech.state,'BLOCKED_TERMS');
  assert.equal(calls,0);
  assert.equal((await read(blocked)).ok.csaf,false);
  store.clear(); tlp = 'CLEAR';
  assert.equal((await read(allowed)).abusech.state,'OK');
  assert.equal(calls,2);
  assert.equal((await read(blocked)).abusech.state,'BLOCKED_TERMS');
  assert.equal((await read({})).abusech.state,'CONFIG_REQUIRED');
  assert.equal(calls,2);
  store.clear(); urlStatus=403;
  assert.equal((await read(allowed)).abusech.state,'AUTH_FAILED');
  store.clear(); urlStatus=200; tfStatus='error';
  assert.equal((await read(allowed)).abusech.state,'UPSTREAM_ERROR');
  // Missing TLP must fail independently of an explicit restricted label.
  store.clear(); tlp = undefined;
  assert.equal((await read(blocked)).ok.csaf,false);
  store.clear(); tlp = 'CLEAR';
  assert.equal((await read(blocked)).ok.csaf,true);
  // A 200 with error-shaped JSON is not an empty successful feed.
  store.clear(); rwPayload = {error:'fixture'}; kevPayload = {}; feodoPayload = {error:'fixture'};
  let malformed = await read(blocked,true);
  assert.equal(malformed.sources.rw,false);
  assert.equal(malformed.sources.kev,false);
  assert.equal(malformed.sources.c2,false);
  assert.equal(malformed.abusech.probe,'NO_PUBLIC_PROBE');
  store.clear(); rwPayload=[]; kevPayload={vulnerabilities:[]}; feodoPayload=[];
  let validEmpty = await read(blocked,true);
  for(const key of ['rw','kev','c2']) { assert.equal(validEmpty.sources[key],true); assert.equal(validEmpty.counts[key],0); }
  // Contradictory and malformed authenticated payloads fail closed (mock only).
  store.clear(); tfStatus='no_result'; tfData=[{}];
  assert.equal((await read(allowed)).abusech.state,'UPSTREAM_ERROR');
  store.clear(); tfStatus='ok'; tfData=[null];
  assert.equal((await read(allowed)).abusech.state,'UPSTREAM_ERROR');
  store.clear(); tfStatus='no_result'; tfData=undefined; uhState='no_results'; uhRows=undefined;
  const empty = (await read(allowed)).abusech;
  assert.equal(empty.state,'OK'); assert.equal(empty.tf.n,0); assert.equal(empty.uh.n,0);
  store.clear(); uhState='no_results'; uhRows=[{}];
  assert.equal((await read(allowed)).abusech.state,'UPSTREAM_ERROR');
  store.clear(); uhState='ok'; uhRows=[{tags:'not-an-array'}];
  assert.equal((await read(allowed)).abusech.state,'UPSTREAM_ERROR');
  console.log('Cyber mocked safety checks PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        result = subprocess.run(["node", "-e", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Cyber mocked safety checks PASS", result.stdout)

if __name__ == "__main__":
    unittest.main()
