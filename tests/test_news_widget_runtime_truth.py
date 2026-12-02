"""Offline regression for the actual news widget load() in a fake browser."""
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "cf/extra/assets/newsbox.js"

class NewsWidgetRuntimeTruth(unittest.TestCase):
    def test_failure_and_out_of_order_responses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is not installed")
        source = SOURCE.read_text(encoding="utf-8")
        block = source[source.index("    var requestSerial = 0;"):source.index("\n    if (tabs)", source.index("    var requestSerial = 0;"))]
        harness = r'''
const assert = require("assert");
const L="en", T={note:"source",at:"Last fetched"}, R=["","","","","","not verified"];
const ul={innerHTML:""}, nb={textContent:""}, el={getAttribute:()=>12};
const e=x=>String(x??""), httpsURL=x=>typeof x==="string"&&x.startsWith("https://")?x:"", ago=()=>"recent";
let cur="t:war", requests=[];
const fetch=()=>new Promise((resolve,reject)=>requests.push({resolve,reject}));
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const item=(title,date=Date.now())=>({t:title,s:"publisher",u:"https://example.org",d:date});
const response=(items,ok=true,at=new Date().toISOString())=>({ok:true,json:async()=>({items,ok,at,verification:"SEARCH_HEADLINES_NOT_FACT_CHECKED"})});
''' + block + r'''
(async()=>{
 load(); cur="t:cyber"; load();
 requests[1].resolve(response([item("cyber headline")])); await tick();
 requests[0].resolve(response([item("wrong old tab")])); await tick();
 assert(ul.innerHTML.includes("cyber headline")); assert(!ul.innerHTML.includes("wrong old tab"));
 assert(nb.textContent.includes("Last fetched"));
 load(); requests[2].resolve(response([],false)); await tick();
 assert(!nb.textContent.includes("Last fetched")); assert(ul.innerHTML.includes("could not be confirmed"));
 load(); requests[3].resolve(response([item("expired",Date.now()-4*86400000)])); await tick();
 assert(!ul.innerHTML.includes("expired")); assert(!nb.textContent.includes("Last fetched"));
 load(); requests[4].resolve(response([item("valid")],true,new Date(Date.now()+86400000).toISOString())); await tick();
 assert(ul.innerHTML.includes("valid")); assert(!nb.textContent.includes("Last fetched"));
 load(); requests[5].reject(new Error("offline")); await tick();
 assert(!nb.textContent.includes("Last fetched")); assert(ul.innerHTML.includes("could not be confirmed"));
 load(); requests[6].resolve({ok:false,json:async()=>({})}); await tick();
 assert(!nb.textContent.includes("Last fetched")); assert(ul.innerHTML.includes("could not be confirmed"));
})().catch(e=>{console.error(e);process.exit(1)});
'''
        result = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)

if __name__ == "__main__":
    unittest.main()
