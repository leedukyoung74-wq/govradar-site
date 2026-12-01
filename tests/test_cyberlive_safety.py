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
  const json = (body,status=200) => new Response(JSON.stringify(body),{status});
  globalThis.fetch = async (url,options) => {
    if (url.includes('threatfox-api')) {calls++; return json({query_status:tfStatus,data:[]});}
    if (url.includes('urlhaus-api')) {calls++; return json({query_status:'ok',urls:[]},urlStatus);}
    if (url.includes('changes.csv')) return new Response('fixture.json,2026-12-01T00:00:00Z');
    if (url.includes('/white/fixture.json')) return json({document:{distribution:{tlp:{label:tlp}},tracking:{id:'fixture',version:'1'}},vulnerabilities:[]});
    if (url.includes('known_exploited')) return json({vulnerabilities:[]});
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
  console.log('Cyber mocked safety checks PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        result = subprocess.run(["node", "-e", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Cyber mocked safety checks PASS", result.stdout)

if __name__ == "__main__":
    unittest.main()
