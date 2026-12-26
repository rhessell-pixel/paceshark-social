#!/usr/bin/env node
/**
 * Builds one day's batch from a content file, in the PaceShark post look (black #0D0D0D, green #3DFF6E, Poppins-style bold
 * type, faint grid, shark logo top left, www.paceshark.com bottom left).
 *
 *   node tools/build.js queue/2026-11-18/content.json
 *
 * FROM 11 DEC 2026 (Ruan): ONE reel a day, and every second day a reel + a carousel (content.json has "reel1" and, on those days,
 * "carousel"). Everything is posted AUTOMATICALLY by the website (mode "auto"). Reels get brand music baked in (tools/music/track-N.m4a,
 * synthesised from scratch, so nothing to license; ffmpeg mixes it with a fade out). Instagram's API cannot add its own music library.
 * Writes post1.mp4 + post1.txt (reel), post3-01.png ... + post3.txt (carousel) and plan.json. Old two-reel days (reel2) still build.
 * Needs Playwright (chromium) and ffmpeg.
 *
 * content.json:
 * {
 *   "reel1":    { "frames": [ { "s": "SMALL LINE", "b": "BIG WHITE WORDS", "h": "GREEN HIGHLIGHT", "u": "optional line under" } ], "caption": "..." },
 *   "reel2":    { "frames": [ ... ], "caption": "..." },
 *   "carousel": { "slides": [
 *       { "kind": "cover", "small": "...", "big": "...", "hl": "...", "sub": "..." },
 *       { "n": 1, "tag": "Topic", "title": "SHORT TITLE", "head": "One bold line", "body": "One or two sentences." },
 *       { "kind": "cta", "small": "...", "big": "...", "hl": "...", "sub": "..." } ], "caption": "..." }
 * }
 * 4-6 frames per reel (about 3 s each), 5-8 carousel slides. Keep each frame/slide to one idea.
 *
 * PHOTOS (18 Nov 2026): add "photo": "2-4 search words" to reel1, reel2 and/or carousel. The first reel frame and the
 * carousel cover then get a faded Pexels photo behind the text. Needs PEXELS_API_KEY in the environment (the GitHub
 * Action .github/workflows/build-posts.yml has it as a repo secret and rebuilds a day when its content.json is pushed).
 * Without the key the posts build exactly as before. A downloaded photo is kept as photo-<post>.jpg next to the content
 * file, so rebuilding a day reuses it; delete that file to get a different photo. Photos already used on another day
 * (tools/used-photos.json) are skipped, so the same picture never comes back.
 */
const fs = require("fs"), path = require("path"), { execFileSync } = require("child_process");
let chromium;
try { ({ chromium } = require("playwright")); } catch { ({ chromium } = require(path.join(execFileSync("npm", ["root", "-g"]).toString().trim(), "playwright"))); }

const file = process.argv[2];
if (!file) { console.error("usage: node tools/build.js queue/YYYY-MM-DD/content.json"); process.exit(1); }
const dir = path.dirname(path.resolve(file));
const c = JSON.parse(fs.readFileSync(file, "utf8"));
// reel2 and the carousel are optional (Nov 2026): a day can be two reels (post1, post2), one reel plus a carousel, or all three.
for (const k of ["reel1"]) if (!c[k] && !c.idea) { console.error(`content.json needs "${k}" or "idea"`); process.exit(1); }
const logo = fs.readFileSync(path.join(__dirname, "logo.png")).toString("base64");
const esc = t => String(t ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const base = `
*{box-sizing:border-box;margin:0}
body{background:#0d0d0d;color:#fff;font-family:'Poppins','Montserrat','Helvetica Neue',Arial,sans-serif;position:relative;overflow:hidden;
 background-image:linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);background-size:54px 54px}
body:after{content:"";position:absolute;right:-200px;bottom:-250px;width:800px;height:800px;background:radial-gradient(circle,rgba(61,255,110,.10),transparent 65%)}
.brand{position:absolute;left:56px;top:52px;display:flex;align-items:center;gap:18px}
.brand img{width:96px;height:96px;object-fit:cover;mix-blend-mode:screen;margin:-18px}
.brand span{font-weight:800;font-size:44px;letter-spacing:1px}.brand b{color:#3DFF6E}
.url{position:absolute;left:56px;bottom:44px;font-weight:600;font-size:26px}
.hint{position:absolute;right:56px;bottom:44px;font-size:24px;color:#8a8a8a}
.tag{position:absolute;left:90px;top:150px;font-size:26px;color:#9a9a9a}
.main{position:absolute;left:90px;right:90px;top:260px}
.num{color:#3DFF6E;font-weight:800;font-size:150px;line-height:1}
h1{font-weight:800;font-size:96px;line-height:1.02;text-transform:uppercase;letter-spacing:-1px;color:#3DFF6E;margin-top:10px}
h2{font-weight:700;font-size:44px;line-height:1.25;margin-top:44px}
p{font-size:36px;line-height:1.5;color:#c9c9c9;margin-top:28px}
.cover{position:absolute;left:70px;right:70px;text-align:center}
.cover .s{font-weight:700;font-size:34px;letter-spacing:3px}
.cover .b{font-weight:800;font-size:84px;line-height:1.08;text-transform:uppercase;margin-top:22px;letter-spacing:-1px}
.cover .h{display:inline-block;background:#3DFF6E;color:#0d0d0d;padding:2px 26px;margin-top:6px}
.cover .u{font-size:38px;color:#cfcfcf;margin-top:44px;line-height:1.4}
.dots{position:absolute;left:0;right:0;display:flex;justify-content:center;gap:14px}
.dots i{width:14px;height:14px;border-radius:7px;background:#3a3a3a}.dots i.on{background:#3DFF6E;width:44px}`;
const brand = `<div class="brand"><img src="data:image/png;base64,${logo}"><span>PACE<b>SHARK</b></span></div>`;
const dots = (n, i) => `<div class="dots">${Array.from({ length: n }, (_, k) => `<i class="${k === i ? "on" : ""}"></i>`).join("")}</div>`;
const cover = (small, big, hl, sub) => `<div class="cover"><div class="s">${esc(small)}</div><div class="b">${esc(big)}<br><span class="h">${esc(hl)}</span></div>${sub ? `<div class="u">${esc(sub)}</div>` : ""}</div>`;

// ── Faded Pexels photo behind the first frame / cover ─────────────────────────────────────────────────────────────
const usedFile = path.join(__dirname, "used-photos.json");
const used = (() => { try { return JSON.parse(fs.readFileSync(usedFile, "utf8")); } catch { return {}; } })();
const credits = [];
async function photoFor(key, query, w, h) {
  const local = path.join(dir, `photo-${key}.jpg`);
  if (fs.existsSync(local)) return fs.readFileSync(local).toString("base64");
  const apiKey = (process.env.PEXELS_API_KEY || "").trim();
  if (!query || !apiKey) return null;
  try {
    const r = await fetch(`https://api.pexels.com/v1/search?query=${encodeURIComponent(query)}&orientation=portrait&per_page=20`, { headers: { Authorization: apiKey } });
    if (!r.ok) { console.warn(`Pexels search "${query}" failed: ${r.status}`); return null; }
    const list = ((await r.json()).photos || []).filter(p => !used[p.id]);
    if (!list.length) { console.warn(`Pexels: nothing new for "${query}"`); return null; }
    const p = list[Math.floor(Math.random() * Math.min(5, list.length))]; // one of the 5 best matches, so it isn't always the same
    const img = await fetch(`${p.src.original}?auto=compress&cs=tinysrgb&fit=crop&w=${w}&h=${h}`);
    if (!img.ok) return null;
    const buf = Buffer.from(await img.arrayBuffer());
    fs.writeFileSync(local, buf);
    used[p.id] = { day: path.basename(dir), query, url: p.url };
    credits.push({ post: key, query, photographer: p.photographer, url: p.url });
    return buf.toString("base64");
  } catch (e) { console.warn(`Pexels "${query}": ${e.message}`); return null; }
}
// Faded: the photo at ~45%, darkened top and bottom so the brand, hook and URL stay easy to read.
const photoBg = (b64, pos = "center", op = .5) => b64 ? `<div style="position:absolute;inset:0;background:url(data:image/jpeg;base64,${b64}) ${pos}/cover;opacity:${op};filter:saturate(.85) contrast(1.05)"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(13,13,13,.75) 0%,rgba(13,13,13,.35) 30%,rgba(13,13,13,.45) 60%,rgba(13,13,13,.9) 100%)"></div>` : "";

// Brand music: every reel gets its OWN track (14 Dec 2026, Ruan: "the same song is being used, needs to be different every time"),
// made by tools/make-reel-music.py from a seed (brand + day + post), so key, chords, tempo and melody change every time and never
// match Lekker Hustle's. If that fails, one of the three old tracks (tools/music/track-1..3.m4a). The picture is copied untouched,
// the sound is mixed in with a 1.5 s fade out, AAC so Instagram accepts it. If everything fails the reel stays silent.
function addMusic(video, secs) {
  try {
    let track = video + ".music.m4a";
    try {
      const py = fs.existsSync("/usr/bin/python3") ? "/usr/bin/python3" : "python3";
      execFileSync(py, [path.join(__dirname, "make-reel-music.py"), "--seed", `ps-${path.basename(dir)}-${path.basename(video)}`, "--dur", String(secs),
        "--out", track, "--brand", "ps"], { stdio: "inherit" });
    } catch (e) {
      console.warn("own track not made, using a stock one:", e.message);
      const day = Date.parse(path.basename(dir) + "T00:00:00Z") / 86400000;
      track = path.join(__dirname, "music", `track-${(Math.abs(Math.floor(day)) % 3) + 1}.m4a`);
    }
    if (!fs.existsSync(track)) return;
    const tmp = video + ".tmp.mp4";
    execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", video, "-ss", "0", "-i", track, "-t", String(secs), "-map", "0:v", "-map", "1:a",
      "-af", `volume=0.85,afade=t=in:d=0.5,afade=t=out:st=${Math.max(0, secs - 1.5).toFixed(2)}:d=1.5`,
      "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", tmp], { stdio: "inherit" });
    fs.renameSync(tmp, video);
    if (track.endsWith(".music.m4a")) fs.rmSync(track, { force: true });
  } catch (e) { console.warn("music not added:", e.message); }
}

// 21 Dec 2026 (Ruan): reach dropped from 200-500 views to 12-30 with a post every day. Now: Mon, Wed, Fri a reel that posts itself
// at 19:02 (with its own brand music), and on the other days an "idea" (content.json "idea": title, why, shots, text, caption),
// emailed at 18:00 the evening before, that Ruan films or photographs himself and posts with a trending sound.
function writeIdea() {
  const it = c.idea;
  const lines = [`IDEA: ${it.title}`, "", `WHY IT WORKS: ${it.why}`, "", "WHAT TO FILM OR PHOTOGRAPH:",
    ...(it.shots || []).map((x, i) => `${i + 1}. ${x}`), "", "TEXT ON SCREEN (one line per clip or photo):", ...(it.text || []).map(x => `- ${x}`), "",
    "MUSIC: pick a trending sound in Instagram (Reels > the music icon > Trending)."];
  fs.writeFileSync(path.join(dir, "idea1.txt"), lines.join("\n") + "\n");
  fs.writeFileSync(path.join(dir, "post1.txt"), it.caption.trim() + "\n");
  const posts = [{ slot: 1, time: "19:02", type: "idea", mode: "manual", files: ["idea1.txt"], caption: "post1.txt" }];
  if (!c.carousel) {
    fs.writeFileSync(path.join(dir, "plan.json"), JSON.stringify({ posts }, null, 2) + "\n");
    console.log(`Built ${dir}: idea post (make it yourself), caption, plan.json`);
  }
  return posts;
}

(async () => {
  // Saturday (26 Dec 2026, Ruan): the idea for him to film PLUS the "We know something you don't..." carousel, which posts itself
  // at 12:07 (no music; Ruan adds a sound when he edits it). Any other idea day is the idea alone.
  const ideaPosts = c.idea ? writeIdea() : null;
  if (c.idea && !c.carousel) return;
  const b = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const coverPhoto = c.carousel ? await photoFor("carousel", c.carousel.photo, 1080, 1350) : null;
  const reelKeys = !c.reel1 ? [] : c.reel2 ? ["reel1", "reel2"] : ["reel1"];
  const reelPhoto = { reel1: c.reel1 ? await photoFor("reel1", c.reel1.photo, 1080, 1920) : null, reel2: c.reel2 ? await photoFor("reel2", c.reel2.photo, 1080, 1920) : null };
  // Carousel, 1080x1350
  const slides = c.carousel ? c.carousel.slides : [];
  // PHOTO CAROUSEL (Ruan, 11 Dec 2026): every slide is a real photo with one short line over it. A slide can have its own "photo" search words
  // (photo-carousel-<n>.jpg is kept); a slide without one reuses the cover photo with a different crop so the slides still differ.
  const slidePhoto = [];
  for (const [i, sl] of slides.entries()) slidePhoto.push(i === 0 ? coverPhoto : (sl.photo ? await photoFor(`carousel-${i + 1}`, sl.photo, 1080, 1350) : null) || coverPhoto);
  const CROPS = ["50% 50%", "20% 30%", "80% 60%", "30% 80%", "70% 20%", "50% 90%", "10% 60%", "90% 40%", "40% 10%"];
  let pg = await b.newPage({ viewport: { width: 1080, height: 1350 } });
  const shots = [];
  for (const [i, s] of slides.entries()) {
    const inner = s.kind ? cover(s.small, s.big, s.hl, s.sub)
      : `<div class="tag">${esc(s.tag)}</div><div class="main"><div class="num">${esc(s.n ?? i)}</div><h1>${esc(s.title)}</h1><h2>${esc(s.head)}</h2><p>${esc(s.body)}</p></div>`;
    await pg.setContent(`<style>${base}body{width:1080px;height:1350px}.cover{top:430px}.dots{bottom:130px}</style><body>${photoBg(slidePhoto[i], CROPS[i % CROPS.length], .75)}${brand}${inner}${dots(slides.length, i)}<div class="url">www.paceshark.com</div><div class="hint">${i < slides.length - 1 ? "Swipe →" : ""}</div></body>`);
    await pg.waitForTimeout(150);
    const name = `post3-${String(i + 1).padStart(2, "0")}.png`;
    await pg.screenshot({ path: path.join(dir, name) }); shots.push(name);
  }
  // Reel frames, 1080x1920
  pg = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  for (const r of reelKeys) {
    const fr = c[r].frames;
    for (const [i, f] of fr.entries()) {
      await pg.setContent(`<style>${base}body{width:1080px;height:1920px}.cover{top:576px}.dots{bottom:160px}</style><body>${i === 0 ? photoBg(reelPhoto[r]) : ""}${brand}${cover(f.s, f.b, f.h, f.u)}${dots(fr.length, i)}<div class="url">www.paceshark.com</div></body>`);
      await pg.waitForTimeout(150);
      await pg.screenshot({ path: path.join(dir, `.${r}-${i + 1}.png`) });
    }
  }
  await b.close();
  // Reels: ~2.8 s a frame with a 0.4 s crossfade, H.264, no audio
  for (const [r, out] of [["reel1", "post1.mp4"], ["reel2", "post2.mp4"]].filter(([r]) => reelKeys.includes(r))) {
    const n = c[r].frames.length, d = 2.8, x = 0.4, args = ["-y", "-loglevel", "error"];
    for (let i = 1; i <= n; i++) args.push("-loop", "1", "-t", String(d + x), "-i", path.join(dir, `.${r}-${i}.png`));
    const f = []; let last = "[0:v]";
    for (let i = 1; i < n; i++) { f.push(`${last}[${i}:v]xfade=transition=fade:duration=${x}:offset=${(i * d).toFixed(2)}[v${i}]`); last = `[v${i}]`; }
    f.push(`${last}format=yuv420p,fps=30[out]`);
    args.push("-filter_complex", f.join(";"), "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-movflags", "+faststart", "-an", path.join(dir, out));
    execFileSync("ffmpeg", args, { stdio: "inherit" });
    addMusic(path.join(dir, out), n * d + x); // reels post themselves, so they carry their own brand music
    for (let i = 1; i <= n; i++) fs.rmSync(path.join(dir, `.${r}-${i}.png`), { force: true });
  }
  if (c.reel1) fs.writeFileSync(path.join(dir, "post1.txt"), c.reel1.caption.trim() + "\n");
  if (c.reel2) fs.writeFileSync(path.join(dir, "post2.txt"), c.reel2.caption.trim() + "\n");
  if (c.carousel) fs.writeFileSync(path.join(dir, "post3.txt"), c.carousel.caption.trim() + "\n");
  // All posts are "auto" (the website posts them at their time). Times (research 11 Dec 2026): the reel goes up in the SA evening peak at 19:02 (7-9:30 pm is the strongest reel window for South Africa; Buffer also finds Wed 6 pm strong), a second post at lunch, 12:07. Odd minutes on purpose.
  const posts = [];
  if (ideaPosts) posts.push({ slot: 3, time: "12:07", type: "carousel", mode: "auto", files: shots, caption: "post3.txt" }, ...ideaPosts);
  else if (c.reel2 && !c.carousel) { // old two-reel days
    posts.push({ slot: 1, time: "07:00", type: "reel", mode: "auto", files: ["post1.mp4"], caption: "post1.txt" },
      { slot: 2, time: "17:00", type: "reel", mode: "auto", files: ["post2.mp4"], caption: "post2.txt" });
  } else if (c.carousel) {
    posts.push({ slot: 3, time: "12:07", type: "carousel", mode: "auto", files: shots, caption: "post3.txt" },
      { slot: 1, time: "19:02", type: "reel", mode: "auto", files: ["post1.mp4"], caption: "post1.txt" });
  } else posts.push({ slot: 1, time: "19:02", type: "reel", mode: "auto", files: ["post1.mp4"], caption: "post1.txt" });
  fs.writeFileSync(path.join(dir, "plan.json"), JSON.stringify({ posts, ...(credits.length ? { photos: credits } : {}) }, null, 2) + "\n");
  if (credits.length) fs.writeFileSync(usedFile, JSON.stringify(used, null, 1) + "\n");
  console.log(`Built ${dir}: ${reelKeys.length} reel${reelKeys.length > 1 ? "s" : ""}, ${shots.length} carousel slides, captions, plan.json`);
})().catch(e => { console.error(e); process.exit(1); });
