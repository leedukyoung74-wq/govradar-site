/* GOV RADAR radar globe for the /start/ hero. Decoration only: the page text, figures and form are not changed. */
(function(){
if(!/^\/start\/(en\/)?(index\.html)?$/.test(location.pathname))return;
// WMM official logo: large, at the left of the company name in the footer
function mark(){
 var w=document.querySelector('footer.sf .w');if(!w||w.querySelector('.st-wmm'))return;
 var css=document.createElement('style');css.textContent='footer.sf .w{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:32px;align-content:center;align-items:center}footer.sf .w>*{grid-column:2}footer.sf .w>.st-wmm{grid-column:1;grid-row:1/span 2;width:148px;height:148px}footer.sf .w>nav{align-self:end}footer.sf .w>p{align-self:start;margin-bottom:0}@media(max-width:700px){footer.sf .w{grid-template-columns:minmax(0,1fr)}footer.sf .w>*,footer.sf .w>.st-wmm{grid-column:1;grid-row:auto;align-self:start}footer.sf .w>.st-wmm{width:112px;height:112px;margin-bottom:16px}}';
 document.head.appendChild(css);
 var i=document.createElement('img');i.className='st-wmm';i.src='/assets/wmm-logo-white.png';i.alt='World Making Members';w.insertBefore(i,w.firstChild);
}
function run(){
 mark();
 var box=document.querySelector('.hero .st-globe');if(!box||box.dataset.on)return;box.dataset.on=1;
 function lib(src){return new Promise(function(ok,no){var s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=no;document.head.appendChild(s)})}
 function get(u){return fetch(u,{cache:'no-cache'}).then(function(r){if(!r.ok)throw 0;return r.json()})}
 (window.d3&&window.d3.geoOrthographic?Promise.resolve():lib('/map/d3.min.js')).then(function(){return window.topojson?0:lib('/map/topojson.min.js')})
 .then(function(){return Promise.all([get('/map/countries.json'),get('/map/world.json'),document.fonts.ready])}).then(function(a){build(a[0],a[1])}).catch(function(){});
 function build(C,TOPO){
  const DATA={};for(const k in C)DATA[k]=[C[k].n.ko,C[k].to||0];
  const cv=box.querySelector('canvas'),g=cv.getContext('2d');
  // fewer outline points so a frame is cheap to draw (80k -> about 1/6)
  const t=TOPO.transform;if(t){TOPO.arcs=TOPO.arcs.map(arc=>{let x=0,y=0;const p=arc.map(q=>{x+=q[0];y+=q[1];return[x*t.scale[0]+t.translate[0],y*t.scale[1]+t.translate[1]]});
   const out=[p[0]];for(let i=1;i<p.length-1;i++){const l=out[out.length-1];if(Math.hypot(p[i][0]-l[0],p[i][1]-l[1])>.55)out.push(p[i])}out.push(p[p.length-1]);
   if(out.length<5&&p.length>out.length){const n=Math.min(5,p.length);return Array.from({length:n},(_,k)=>p[Math.round(k*(p.length-1)/(n-1))])}return out});delete TOPO.transform}
  const F=topojson.feature(TOPO,TOPO.objects.countries).features;
  // a tiny ring can collapse or flip when thinned, and would then paint the whole globe: drop those
  F.forEach(f=>{const q=f.geometry;if(!q)return;const ok=c=>{const a=d3.geoArea({type:'Polygon',coordinates:c});return a>0&&a<6};
   if(q.type==='Polygon'){if(!ok(q.coordinates))q.coordinates=[]}else if(q.type==='MultiPolygon')q.coordinates=q.coordinates.filter(ok)});
F.forEach(f=>{const d=DATA[f.id];f.n=d?d[1]:0;f.ko=d?d[0]:'';f.c=d3.geoCentroid(f)});
// a country made of far-apart pieces (US, FR) is pinned on its largest piece
F.forEach(f=>{if(f.geometry.type==='MultiPolygon'){let best=null,a=0;f.geometry.coordinates.forEach(c=>{const p={type:'Polygon',coordinates:c},s=d3.geoArea(p);if(s>a){a=s;best=p}});f.c=d3.geoCentroid(best)}});
const proj=d3.geoOrthographic().clipAngle(90),path=d3.geoPath(proj,g),grat=d3.geoGraticule().step([20,20])();
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
let W,H,R,cx,cy,rot=[-28,-28],target=null,drag=null,idle=0,t0=0,sweep=-1.2;
  function size(){
   const d=Math.min(devicePixelRatio||1,1.25),w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return;W=w;H=h;const bw=Math.round(w*d),bh=Math.round(h*d);if(cv.width!==bw)cv.width=bw;if(cv.height!==bh)cv.height=bh;
   R=Math.min(W,H)*.40;cx=W/2;cy=H/2;proj.scale(R).translate([cx,cy]);draw()}
  // 그리기 직전마다 실제 캔버스 크기와 좌표계를 맞춘다: 크기 변경 알림을 놓쳐도 지구본이 한쪽으로 밀리지 않는다
  function fit(){const d=Math.min(devicePixelRatio||1,1.25);if(cv.clientWidth!==W||cv.clientHeight!==H||cv.width!==Math.round(W*d)||cv.height!==Math.round(H*d)){size();return false}g.setTransform(cv.width/W,0,0,cv.height/H,0,0);return true}
  const fill=n=>!n?'#2a4a78':n<5?'#776a52':n<12?'#a28a5a':n<25?'#c8a96a':'#efd595';
function draw(){if(!fit())return;g.clearRect(0,0,W,H);proj.rotate(rot);
 g.strokeStyle='#7fa6ff22';g.lineWidth=1;[1.08,1.16,1.23].forEach(k=>{g.beginPath();g.arc(cx,cy,R*k,0,7);g.stroke()});
 for(let i=0;i<72;i++){const a=i*Math.PI/36,l=i%6?5:12;g.beginPath();g.moveTo(cx+Math.cos(a)*R*1.08,cy+Math.sin(a)*R*1.08);g.lineTo(cx+Math.cos(a)*(R*1.08+l),cy+Math.sin(a)*(R*1.08+l));g.stroke()}
 let gr=g.createRadialGradient(cx,cy,R*.95,cx,cy,R*1.18);gr.addColorStop(0,'#4d86ff55');gr.addColorStop(1,'#4d86ff00');g.fillStyle=gr;g.beginPath();g.arc(cx,cy,R*1.18,0,7);g.fill();
 gr=g.createRadialGradient(cx-R*.35,cy-R*.4,R*.1,cx,cy,R);gr.addColorStop(0,'#21477a');gr.addColorStop(1,'#0d2444');g.fillStyle=gr;g.beginPath();path({type:'Sphere'});g.fill();
 g.strokeStyle='#8fb0ff1c';g.beginPath();path(grat);g.stroke();
 g.lineWidth=.7;g.strokeStyle='#050d22';F.forEach(f=>{g.beginPath();path(f);g.fillStyle=fill(f.n);g.fill();g.stroke()});
 // radar beam and the countries it has just passed
 if(!still){const beam=g.createConicGradient(sweep-1.1,cx,cy);beam.addColorStop(0,'#c8a96a00');beam.addColorStop(.175,'#c8a96a45');beam.addColorStop(.176,'#c8a96a00');g.fillStyle=beam;g.beginPath();g.arc(cx,cy,R*1.23,0,7);g.fill();
  g.strokeStyle='#e9d3a0';g.lineWidth=1.6;g.beginPath();g.moveTo(cx,cy);g.lineTo(cx+Math.cos(sweep)*R*1.23,cy+Math.sin(sweep)*R*1.23);g.stroke()}
 const centre=[-rot[0],-rot[1]];
 F.forEach(f=>{if(!f.n||d3.geoDistance(f.c,centre)>1.5)return;const p=proj(f.c);let age=((sweep-Math.atan2(p[1]-cy,p[0]-cx))%6.2832+6.2832)%6.2832;if(still)age=9;
  const k=Math.max(0,1-age/2.2),r=1.6+Math.sqrt(f.n)*.45;
  if(k){g.strokeStyle='rgba(255,236,180,'+k+')';g.lineWidth=1.4;g.beginPath();g.arc(p[0],p[1],r+(1-k)*22,0,7);g.stroke()}
  g.fillStyle=k>.2?'#fff':'#fff3d0';g.beginPath();g.arc(p[0],p[1],r*.6,0,7);g.fill()});
}
  // 화면 밖이거나 숨겨진 탭이면 다음 프레임을 예약하지 않는다. 다시 보이면 go()가 이어서 돌린다
  let raf=0,seen=true;
  function go(){if(!raf&&!still&&seen&&!document.hidden)raf=requestAnimationFrame(tick)}
  function stop(){cancelAnimationFrame(raf);raf=0}
  function tick(t){raf=0;if(t-t0<32){go();return}const dt=Math.min(64,t-t0||32);t0=t;sweep=(sweep+dt*.0011)%6.2832;
 if(target){const dx=((target[0]-rot[0]+540)%360)-180,dy=target[1]-rot[1];rot=[rot[0]+dx*.07,rot[1]+dy*.07];if(Math.abs(dx)+Math.abs(dy)<.3){target=null;idle=t+4000}}
 else if(!drag&&t>idle)rot[0]+=dt*.0035;
 draw();go()}
cv.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY,rot[0],rot[1]];target=null;cv.setPointerCapture(e.pointerId)});
cv.addEventListener('pointermove',e=>{if(!drag)return;rot=[drag[2]+(e.clientX-drag[0])*.3,Math.max(-70,Math.min(70,drag[3]-(e.clientY-drag[1])*.3))];if(still)draw()});
const up=()=>{drag=null;idle=performance.now()+2500};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
  new IntersectionObserver(e=>{seen=e[e.length-1].isIntersecting;seen?go():stop()}).observe(cv);
  new ResizeObserver(size).observe(cv);size();
  ['resize','pageshow','orientationchange'].forEach(e=>addEventListener(e,()=>{size();go()}));
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();else{size();go()}});
  const poster=box.querySelector('.gl-poster');if(poster)poster.remove();
  go();
 }
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run);else run();
})();
