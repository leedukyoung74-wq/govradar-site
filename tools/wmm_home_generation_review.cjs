"use strict";
// Bounded theoretical screening only. No installation, network or electrical control.
// Wind: fixed air density 1.225 kg/m3; net efficiency is an assumption, not turbine certification.
// Hydro: net head after losses; flow must be sustainably available. Neither equation is an annual forecast.
function estimate(x){
 if(!x||typeof x!=="object")throw Error("Missing input");
 const number=(k,min,max)=>{const v=x[k];if(typeof v!=="number"||!Number.isFinite(v)||v<min||v>max)throw Error("Invalid "+k);return v};
 let watts;
 if(x.kind==="wind"){const d=number("diameter_m",0.01,10),v=number("wind_m_s",0,25),eta=number("net_efficiency",0,0.593);watts=0.5*1.225*Math.PI*d*d/4*v**3*eta;}
 else if(x.kind==="hydro"){watts=9.81*number("flow_l_s",0,1000)*number("net_head_m",0,100)*number("net_efficiency",0,1);}
 else throw Error("Unknown kind");
 const hours=number("hours_at_given_conditions",0,24),days=number("days",1,31),kwh=watts*hours*days/1000;
 return {status:"THEORETICAL_ONLY",watts,kwh,installation_ready:false,claims_verified:false};
}
module.exports={estimate};
if(require.main===module){const a=require("node:assert/strict");const cases=[[{"kind":"wind","diameter_m":1,"wind_m_s":5,"net_efficiency":0.25,"hours_at_given_conditions":24,"days":30},15.033011719],[{"kind":"hydro","flow_l_s":5,"net_head_m":3,"net_efficiency":0.5,"hours_at_given_conditions":24,"days":30},73.575]];for(const [x,w] of cases){const r=estimate(x);a.ok(Math.abs(r.watts-w)<.01);a.equal(r.installation_ready,false)}for(const x of [{...cases[0][0],net_efficiency:.9},{...cases[1][0],flow_l_s:-1},{...cases[0][0],hours_at_given_conditions:25}])a.throws(()=>estimate(x));console.log("PASS: 5 theoretical fixtures");}
