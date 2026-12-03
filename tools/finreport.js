#!/usr/bin/env node
/**
 * THE FIN REPORT (prototype, Dec 2026). A shark fin swims along the REAL elevation profile of a race and slows at its
 * biggest climbs. Everything on screen comes from the route file (distance, climbs, gain); nothing is invented.
 *
 *   node tools/finreport.js <route.gpx> "THE ROCK ULTRA 100" out.mp4 [--frame out.png]
 *
 * 1080x1920, about 16 s, silent (Ruan adds a sound in Instagram). Needs Playwright and ffmpeg.
 */
const fs = require("fs"), path = require("path"), os = require("os"), { execFileSync } = require("child_process");
let chromium;
try { ({ chromium } = require("playwright")); } catch { ({ chromium } = require(path.join(execFileSync("npm", ["root", "-g"]).toString().trim(), "playwright"))); }

const [gpxFile, title, outFile] = process.argv.slice(2);
const gainArg = process.argv.includes("--gain") ? +process.argv[process.argv.indexOf("--gain") + 1] : null; // organiser's published climbing, when the route file under-counts
const frameOut = process.argv.includes("--frame") ? process.argv[process.argv.indexOf("--frame") + 1] : null;
if (!gpxFile || !title || !outFile) { console.error('usage: node tools/finreport.js route.gpx "RACE NAME" out.mp4 [--frame still.png]'); process.exit(1); }

// ── route → profile ───────────────────────────────────────────────────────────
const xml = fs.readFileSync(gpxFile, "utf8");
const pts = [...xml.matchAll(/<(?:trkpt|rtept)[^>]*lat="([-\d.]+)"[^>]*lon="([-\d.]+)"[^>]*>(?:[\s\S]*?<ele>([-\d.]+)<\/ele>)?/g)].map(m => ({ lat: +m[1], lon: +m[2], ele: m[3] != null ? +m[3] : null }));
if (pts.length < 50 || pts.some(p => p.ele == null)) { console.error("GPX needs track points with elevation"); process.exit(1); }
const R = 6371, rad = d => d * Math.PI / 180;
let dist = [0];
for (let i = 1; i < pts.length; i++) {
  const a = pts[i - 1], b = pts[i];
  const h = Math.sin(rad(b.lat - a.lat) / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
  dist.push(dist[i - 1] + 2 * R * Math.asin(Math.sqrt(h)));
}
const totalKm = dist[dist.length - 1];
// resample every 100 m, smooth over about 500 m
const N = Math.floor(totalKm * 10), prof = [];
let j = 0;
for (let i = 0; i <= N; i++) {
  const d = i / 10;
  while (j < dist.length - 2 && dist[j + 1] < d) j++;
  const f = (d - dist[j]) / Math.max(1e-9, dist[j + 1] - dist[j]);
  prof.push(pts[j].ele + (pts[j + 1].ele - pts[j].ele) * Math.min(1, Math.max(0, f)));
}
const sm = prof.map((_, i) => { let s = 0, n = 0; for (let k = Math.max(0, i - 3); k <= Math.min(prof.length - 1, i + 3); k++) { s += prof[k]; n++; } return s / n; });
let ascent = 0; for (let i = 1; i < sm.length; i++) if (sm[i] > sm[i - 1]) ascent += sm[i] - sm[i - 1];
// climbs: zig-zag with a 120 m threshold, keep the three biggest
const sw = [{ i: 0, e: sm[0] }]; let dir = 0;
for (let i = 1; i < sm.length; i++) {
  const last = sw[sw.length - 1];
  if (dir >= 0 && sm[i] >= last.e) { if (dir === 0 || true) { if (dir === 1) sw[sw.length - 1] = { i, e: sm[i] }; else if (sm[i] - last.e >= 120) { sw.push({ i, e: sm[i] }); dir = 1; } } }
  else if (dir <= 0 && sm[i] <= last.e) { if (dir === -1) sw[sw.length - 1] = { i, e: sm[i] }; else if (last.e - sm[i] >= 120) { sw.push({ i, e: sm[i] }); dir = -1; } }
  else if (dir === 1 && last.e - sm[i] >= 120) { sw.push({ i, e: sm[i] }); dir = -1; }
  else if (dir === -1 && sm[i] - last.e >= 120) { sw.push({ i, e: sm[i] }); dir = 1; }
}
const climbs = [];
for (let k = 1; k < sw.length; k++) if (sw[k].e > sw[k - 1].e) climbs.push({ a: sw[k - 1].i / 10, b: sw[k].i / 10, gain: Math.round(sw[k].e - sw[k - 1].e) });
const top = climbs.sort((x, y) => y.gain - x.gain).slice(0, 3).sort((x, y) => x.a - y.a);
const emin = Math.min(...sm), emax = Math.max(...sm);
console.log(`route ${totalKm.toFixed(1)} km, ascent ${Math.round(ascent)} m, climbs`, top.map(c => `km ${c.a.toFixed(1)}-${c.b.toFixed(1)} +${c.gain}`).join(" | "));

// ── page ──────────────────────────────────────────────────────────────────────
const logo = fs.readFileSync(path.join(__dirname, "logo.png")).toString("base64");
const W = 1080, H = 1920, PX = 130, PW = W - 2 * PX, PY0 = 640, PH = 700; // plot box
const xOf = km => PX + (km / totalKm) * PW, yOf = e => PY0 + PH - ((e - emin) / (emax - emin || 1)) * (PH - 60) - 20;
const data = sm.map((e, i) => [xOf(i / 10), yOf(e)]);
const FPS = 30, INTRO = 1.6, OUTRO = 2.2, TRAVEL = 12.5, TOTAL = INTRO + TRAVEL + OUTRO;
// time warp: climbs take 3x the screen time per km, so the fin visibly slows
const wts = []; for (let i = 0; i <= N; i++) wts.push(top.some(c => i / 10 >= c.a && i / 10 <= c.b) ? 3.2 : 1);
const cum = [0]; for (let i = 1; i < wts.length; i++) cum.push(cum[i - 1] + wts[i]);

const html = `<!doctype html><meta charset=utf-8><style>
*{box-sizing:border-box;margin:0}body{width:${W}px;height:${H}px;background:#0d0d0d;color:#fff;font-family:'Poppins','Montserrat','Helvetica Neue',Arial,sans-serif;position:relative;overflow:hidden;
background-image:linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);background-size:54px 54px}
.brand{position:absolute;left:56px;top:52px;display:flex;align-items:center;gap:18px}.brand img{width:96px;height:96px;object-fit:cover;mix-blend-mode:screen;margin:-18px}
.brand span{font-weight:800;font-size:44px;letter-spacing:1px}.brand b{color:#3DFF6E}
.url{position:absolute;left:56px;bottom:44px;font-weight:600;font-size:26px}
.kick{position:absolute;left:80px;right:80px;top:250px;font-weight:700;font-size:34px;letter-spacing:4px;color:#9a9a9a}
h1{position:absolute;left:80px;right:80px;top:310px;font-weight:800;font-size:104px;line-height:1.0;text-transform:uppercase;letter-spacing:-1px}
h1 em{font-style:normal;color:#3DFF6E}
.stats{position:absolute;left:80px;right:80px;top:${PY0 + PH + 70}px;display:flex;gap:60px}
.stats div{font-size:26px;color:#9a9a9a;letter-spacing:2px;font-weight:600}.stats b{display:block;font-size:64px;color:#fff;letter-spacing:0;font-weight:800}
.call{position:absolute;left:80px;right:80px;top:${PY0 + PH + 270}px;height:240px}
.call .k{font-size:30px;font-weight:700;letter-spacing:4px;color:#3DFF6E}.call .t{font-size:72px;font-weight:800;line-height:1.05;margin-top:12px}.call .s{font-size:34px;color:#cfcfcf;margin-top:16px}
.end{position:absolute;left:0;right:0;top:0;bottom:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;background:#0d0d0d;padding:0 90px}
.end .a{font-size:92px;font-weight:800;line-height:1.05;text-transform:uppercase}.end .a em{font-style:normal;background:#3DFF6E;color:#0d0d0d;padding:0 22px}
.end .b{font-size:40px;color:#cfcfcf;margin-top:46px;line-height:1.4}.end .c{font-size:36px;font-weight:700;color:#3DFF6E;margin-top:70px}
</style><body>
<div class=brand><img src="data:image/png;base64,${logo}"><span>PACE<b>SHARK</b></span></div>
<div class=kick id=kick>THE FIN REPORT</div>
<h1>${title.replace(/(\d+.*)$/, "<em>$1</em>")}</h1>
<svg id=svg width=${W} height=${H} style="position:absolute;left:0;top:0"></svg>
<div class=stats><div>DISTANCE<b>${Math.round(totalKm)} km</b></div><div>CLIMBING<b>+${(gainArg || Math.round(ascent / 50) * 50).toLocaleString("en-US")} m</b></div></div>
<div class=call id=call></div>
<div class=url>www.paceshark.com</div>
<div class=end id=end style="display:none"><div class=a>Know your <em>course</em><br>before it knows you</div><div class=b>A plan built for this exact race.<br>Race profile, climbs and all.</div><div class=c>Link in bio</div></div>
<script>
const D=${JSON.stringify(data)},TOP=${JSON.stringify(top)},CUM=${JSON.stringify(cum)},TOTALKM=${totalKm},N=${N};
const NS="http://www.w3.org/2000/svg",svg=document.getElementById("svg");
const el=(n,a,p=svg)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const line=D.map((p,i)=>(i?"L":"M")+p[0].toFixed(1)+" "+p[1].toFixed(1)).join(" ");
el("path",{d:line+" L${PX + PW} ${PY0 + PH} L${PX} ${PY0 + PH} Z",fill:"rgba(255,255,255,.04)"});
el("path",{d:line,fill:"none",stroke:"#3a3a3a","stroke-width":6,"stroke-linejoin":"round"});
const doneFill=el("path",{d:"",fill:"rgba(61,255,110,.14)"}),done=el("path",{d:"",fill:"none",stroke:"#3DFF6E","stroke-width":8,"stroke-linejoin":"round","stroke-linecap":"round"});
TOP.forEach((c,i)=>{const x=${PX}+(c.a+(c.b-c.a)/2)/TOTALKM*${PW};el("text",{x,y:${PY0 + PH + 40},"text-anchor":"middle",fill:"#6a6a6a","font-size":24,"font-weight":700,"font-family":"Poppins,Arial"}).textContent="km "+Math.round(c.a+(c.b-c.a)/2)});
const fin=el("g",{});
el("ellipse",{cx:0,cy:6,rx:78,ry:11,fill:"none",stroke:"rgba(255,255,255,.45)","stroke-width":3},fin);
el("ellipse",{cx:0,cy:6,rx:112,ry:17,fill:"none",stroke:"rgba(255,255,255,.2)","stroke-width":3},fin);
el("path",{d:"M-46 2 C-26 -20 -2 -64 30 -128 C26 -86 34 -44 74 2 C46 -12 6 -10 -46 2 Z",fill:"#3DFF6E",stroke:"#0d0d0d","stroke-width":4,"stroke-linejoin":"round"},fin);
el("path",{d:"M-8 -18 C4 -40 14 -62 28 -96",fill:"none",stroke:"rgba(255,255,255,.55)","stroke-width":4,"stroke-linecap":"round"},fin);
const info=(t)=>{const km=Math.min(TOTALKM,Math.max(0,t)*TOTALKM);return km};
function pos(p){ // p 0..1 of travel time -> index along route using the time-warp
 const target=p*CUM[CUM.length-1];let lo=0,hi=CUM.length-1;while(lo<hi){const m=(lo+hi)>>1;if(CUM[m]<target)lo=m+1;else hi=m}return lo}
function render(t){
 const INTRO=${INTRO},TRAVEL=${TRAVEL},OUTRO=${OUTRO};
 const end=document.getElementById("end");
 const p=Math.min(1,Math.max(0,(t-INTRO)/TRAVEL)),e=p<.02?p*p*2500*.0004:p;
 const idx=pos(p),pt=D[Math.min(D.length-1,idx)],km=idx/10;
 done.setAttribute("d",D.slice(0,idx+1).map((q,i)=>(i?"L":"M")+q[0].toFixed(1)+" "+q[1].toFixed(1)).join(" "));
 doneFill.setAttribute("d",idx>0?D.slice(0,idx+1).map((q,i)=>(i?"L":"M")+q[0].toFixed(1)+" "+q[1].toFixed(1)).join(" ")+" L"+pt[0]+" ${PY0 + PH} L${PX} ${PY0 + PH} Z":"");
 const bob=Math.sin(t*5)*3;fin.setAttribute("transform","translate("+pt[0].toFixed(1)+","+(pt[1]+bob).toFixed(1)+")");
 fin.style.opacity=t<INTRO-.3?0:1;
 const c=TOP.find(c=>km>=c.a&&km<=c.b),call=document.getElementById("call"),kick=document.getElementById("kick");
 if(t<INTRO){call.innerHTML="";kick.textContent="THE FIN REPORT"}
 else if(c){const n=TOP.indexOf(c)+1;kick.textContent="THE FIN SLOWS";call.innerHTML='<div class=k>CLIMB '+n+' OF '+TOP.length+'</div><div class=t>+'+c.gain+' m in '+(c.b-c.a).toFixed(0)+' km</div><div class=s>km '+Math.round(c.a)+' to km '+Math.round(c.b)+'</div>'}
 else{kick.textContent="KM "+Math.round(km);call.innerHTML=""}
 end.style.display=t>INTRO+TRAVEL+.4?"flex":"none";end.style.opacity=Math.min(1,(t-INTRO-TRAVEL-.4)/.4);
}
window.render=render;render(0);
</script>`;

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "fin-"));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: W, height: H } });
  await page.setContent(html);
  await page.evaluate(() => document.fonts && document.fonts.ready);
  if (frameOut) { await page.evaluate(t => window.render(t), INTRO + TRAVEL * 0.5); await page.screenshot({ path: frameOut }); }
  const frames = Math.round(TOTAL * FPS);
  for (let f = 0; f < frames; f++) {
    await page.evaluate(t => window.render(t), f / FPS);
    await page.screenshot({ path: path.join(tmp, `f${String(f).padStart(5, "0")}.png`) });
  }
  await browser.close();
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", path.join(tmp, "f%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast", outFile]);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log("wrote", outFile);
})();
