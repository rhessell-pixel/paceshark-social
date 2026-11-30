#!/usr/bin/env python3
"""Writes tomorrow's content.json with the Claude API, used by the daily GitHub workflow (.github/workflows/daily-batch.yml) so
the 18:00 email never depends on a Claude chat session having usage left (20 Nov 2026: the scheduled task failed with
"usage limit reached" and nothing was made). Needs ANTHROPIC_API_KEY. Skips when queue/<day>/ already has a plan.json or content.json.
    python3 tools/make_content.py            # tomorrow in South African time
    python3 tools/make_content.py 2026-11-21
    python3 tools/make_content.py --posts 2  # two posts (one reel + one carousel) instead of three
    python3 tools/make_content.py --from 2026-12-01 --days 30 --posts 2   # a whole month, one content.json per day
    python3 tools/make_content.py --shoot    # a list of 8 things for Ruan to film himself (shoot/latest.json), shown in Admin > Posts
Prints the day it made, or "exists" when there was nothing to do (month mode prints one line per day)."""
import argparse, json, os, sys, re, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = os.environ.get("POSTS_MODEL", "claude-sonnet-5-5")
SAST = timezone(timedelta(hours=2))
FLAVOUR = ["Monday: training tip", "Tuesday: race spotlight", "Wednesday: fuelling and hydration", "Thursday: mindset or a myth busted",
           "Friday: race week and kit", "Saturday: long runs and the weekend", "Sunday: fun and community"]

RULES = """You write tomorrow's three Instagram posts for PaceShark (www.paceshark.com, @pace.shark), a race-specific running training
platform from Cape Town run by Ruan, an ultra runner. Ruan's earlier posts got 30-40 views each against 200-1,000 before. Likely causes:
every post about the same race, every post looking the same, weak first frames and several calls to action. So: variety, broad appeal,
a first frame that stops the scroll, ONE call to action per post. Ruan also wants to reach running CLUBS.

Pick three topics with this mix:
- AT MOST ONE post tied to a specific race (South African races first: UTCT, Two Oceans, Comrades, Otter, backyard ultras; then big
  international ones). Do NOT state dates, cut-offs, times or results unless you are certain; prefer training advice for that kind of course.
- AT LEAST ONE post any runner relates to whatever their race: pacing, easy runs, the long run, shoes, niggles and recovery, classic mistakes,
  funny runner habits, signs you're a runner, running in heat, wind or the dark. Broad appeal is what gets shown to non-followers.
- ONE club post: run clubs in general, so club runners share it and tag their club (tag your run club, signs you've found your club, club
  etiquette, the people at every club run, why club runners stick with it, how a club's Tuesday session fits a race plan, club vs club
  because PaceShark has a club leaderboard, starting a run club). Never name or praise a real club, person or result.
Any of reel1, reel2 or the carousel can be the club post; rotate which. Reels (06:30 and 12:30) and one carousel (18:30).

REELS: 3 to 8 frames, one short idea per frame. Frame keys: s (small line in capitals), b (big white words), h (green highlight words),
u (optional short line under). The FIRST frame must stop the scroll on its own: a big, bold, curious or relatable hook (never a
near-empty frame). Last frame: ONE call to action.
KEEP EVERY PROMISE: if a hook says "6 people", "5 mistakes" or "3 signs", there must be exactly that many items, each on its OWN frame
or slide, numbered 1, 2, 3. Never squeeze several items into one frame. If it does not fit, promise fewer (a reel is at most 8 frames:
hook, up to 6 items, call to action).
CAROUSEL: 5 to 8 slides: a cover {"kind":"cover","small","big","hl","sub"}, numbered slides {"n","tag","title","head","body"}, and a last
{"kind":"cta","small","big","hl","sub"} slide.
ONE call to action per post, rotating through: "Save this for your next long run" / "Running [race]? Your course plan: link in bio" /
"Which race are you training for? Tell me below." / for club posts "Tag your run club" or "Run with a club? Add it on PaceShark: link in bio"
or "Send this to your club's WhatsApp group".
CAPTIONS: a hook on line 1, one or two short lines, the one call to action, a blank line, then 3 to 5 hashtags that fit THIS post (club posts:
#runclub #runningclub #runningcommunity; others #runningSA #trailrunningsa #runningtips; the race hashtag only on the race post; and
#PaceShark). Do not reuse the same hashtag set as the recent posts.
PHOTO: reel1, reel2 and carousel each get "photo": 2 to 4 English search words for a stock photo that matches the hook, specific and visual
(what is in the picture), relatable and where it fits funny, e.g. "exhausted runner lying on grass", "runner eating pasta", "group of
runners laughing", "muddy trail shoes". Never anything that looks like a real race, brand or famous person.
HARD RULES: never mention AI. Never say "free program" or "free plan". Only www.paceshark.com links, or "link in bio". No emojis anywhere.
Never invent statistics, quotes, results or names. General training advice only, no medical claims. Plain, confident, runner-to-runner
voice with some humour. Do not repeat any topic, hook, angle or race from the recent posts listed below, and never the same race as yesterday.
Answer with ONLY the JSON object, no markdown, in this shape:
{"reel1": {"photo": "...", "frames": [{"s": "", "b": "", "h": "", "u": ""}], "caption": "..."},
 "reel2": {"photo": "...", "frames": [], "caption": "..."},
 "carousel": {"photo": "...", "slides": [], "caption": "..."}}"""


TWO_POSTS = """THIS RUN IS TWO POSTS A DAY, NOT THREE: one reel ("reel1") and one carousel ("carousel"). Do NOT write "reel2".
Apply the mix to the two posts: at most one race post; at least one post any runner relates to; the run-club angle on about three days in
seven (either post can carry it). Reel and carousel must be about DIFFERENT topics. Answer with ONLY the JSON object in this shape:
{"reel1": {"photo": "...", "frames": [{"s": "", "b": "", "h": "", "u": ""}], "caption": "..."},
 "carousel": {"photo": "...", "slides": [], "caption": "..."}}"""


# Post formats (30 Nov 2026, from Ruan's study of two backyard-ultra coaches' grids). Each day gets one reel format and one carousel
# format, rotated by date so a month has a mix of value, mindset, reframes, humour and community prompts, and every format keeps ONE
# fixed series label on its first frame ("s" for reels, "small" for the carousel cover) so it is recognisable in the grid.
# Formats that need real footage, a real runner or real results are not here: this pipeline only makes designed text posts.
REEL_FORMATS = [
    ("RUN THE MINDSET", "mindset one-liner: a bold claim that flips a belief (e.g. '3am is not the time to decide', 'Every number you've ever hit was delusional before you hit it' are the KIND of line, never copy them), 4-5 frames, each frame one short line, the last frame a reason to comment"),
    ("THE MATHS", "reframe with simple numbers: show how a big scary thing is small when split up (a long run is 'only' a few easy chunks; a week is 5 easy days and 2 that matter). Frame 1 states the scary number, the next frames do the sums, the last frame is the reframe"),
    ("3 TIPS", "tip reel with a big headline: '3 [topic] tips for your next [race type]' (exactly 3 tips, one per frame, numbered), practical and specific"),
    ("WHO ARE YOU BACKING", "hype or question post: a relatable runner situation or a choice between two options ('Hills or intervals?', 'Morning run or evening run?') and a clear invitation to comment which one they pick"),
    ("THE DARK SIDE", "honest talk: the part of the sport nobody posts about (the boring training weeks, the doubt at the start line, the niggle you ignore), a contrarian hook like 'The dark side of ...' then 3-4 frames, ending on what to do about it"),
]
CAROUSEL_FORMATS = [
    ("MY 10 ESSENTIALS", "practical list carousel: 'N [things] I take to every [race or long run]' with ONE item per numbered slide and a one-line reason each (kit, fuel, recovery or admin). The cover is a bold headline"),
    ("GET TO KNOW YOUR", "recurring character series, funny and relatable: 'Get to know your [archetype runner]' (the always-early runner, the strava-segment hunter, the one who never skips the coffee stop). Never a real person. Numbered slides of their habits, ends asking which one the reader is"),
    ("THE MATHS", "reframe with simple numbers across slides: one big scary number on the cover, then the sums that make it small, ending on the practical takeaway"),
    ("MYTH OR FACT", "myth-busting series: cover 'Myth or fact?', then one myth per slide with the straight answer; general training advice only, nothing medical"),
    ("RACE WEEK CHECKLIST", "checklist carousel: a numbered, tick-it-off list for the last days before a race or a long run, one item per slide, specific and practical"),
]
FORMAT_RULES = """FORMATS TODAY (rotated so the month has variety; use them, but the topic must still be new):
- reel1 format: {reel}
- carousel format: {car}
SERIES LABEL: put the series label '{rlabel}' in the "s" line of the FIRST reel frame and '{clabel}' in the "small" line of the carousel cover, exactly as written, so the post is recognisable in the grid.
EVERY post: the first frame/cover hook is a bold claim, a number or a question (never a vague opener); the last frame/slide gives ONE reason to comment (examples of the kind: "Comment your long run distance", "Which one are you?", "Tell me your number"), which is the post's single call to action. Do not invent results, quotes, statistics or runner names."""


def formats_for(day):
    n = datetime.strptime(day, "%Y-%m-%d").toordinal()
    (rl, rf), (cl, cf) = REEL_FORMATS[n % len(REEL_FORMATS)], CAROUSEL_FORMATS[(n // 2) % len(CAROUSEL_FORMATS)]
    return FORMAT_RULES.format(reel=rf, car=cf, rlabel=rl, clabel=cl)


def recent_captions(before=None):
    """First line of each recent caption. Days made earlier in the same run only have a content.json (the build comes later),
    so those are read from it; this is what stops a month of posts repeating itself."""
    out = []
    days = [d for d in sorted((ROOT / "queue").glob("20*")) if before is None or d.name < before][-45:]
    for d in days:
        txts = sorted(d.glob("post*.txt"))
        if txts:
            for f in txts:
                out.append(f"[{d.name} {f.stem}] " + f.read_text(encoding="utf-8").strip().split("\n")[0])
        elif (d / "content.json").exists():
            try:
                c = json.loads((d / "content.json").read_text(encoding="utf-8"))
                for k in ("reel1", "reel2", "carousel"):
                    if k in c:
                        out.append(f"[{d.name} {k}] " + str(c[k].get("caption", "")).strip().split("\n")[0])
            except Exception:
                pass
    return "\n".join(out) or "(none yet)"


def valid(c, posts=3):
    try:
        if posts == 2:
            c.pop("reel2", None)
        reels = ("reel1", "reel2") if posts == 3 else ("reel1",)
        for k in reels:
            fr = c[k]["frames"]
            assert 3 <= len(fr) <= 8 and all(f.get("b") for f in fr) and c[k]["caption"].strip() and c[k].get("photo")
        sl = c["carousel"]["slides"]
        assert 5 <= len(sl) <= 9 and sl[0].get("kind") == "cover" and sl[-1].get("kind") == "cta"
        assert c["carousel"]["caption"].strip() and c["carousel"].get("photo")
        blob = json.dumps(c, ensure_ascii=False)
        assert not re.search(r"[\U0001F300-\U0001FAFF☀-➿]", blob)
        assert not re.search(r"free (program|plan)|\bAI\b|intervals\.icu", blob, re.I)
        # a hook that promises N items must have N numbered frames (hook + N + call to action)
        for k in reels:
            m = re.search(r"\b(\d)\b", c[k]["frames"][0].get("b", "") + " " + c[k]["frames"][0].get("h", ""))
            if m and int(m.group(1)) >= 3:
                assert len(c[k]["frames"]) == int(m.group(1)) + 2, "promise count"
        return True
    except Exception:
        return False


def ask(prompt):
    body = json.dumps({"model": MODEL, "max_tokens": 5000, "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "content-type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    txt = "".join(b.get("text", "") for b in data["content"])
    return json.loads(txt[txt.index("{"): txt.rindex("}") + 1])


SHOOT_RULES = """You write a shoot list for Ruan, an ultra runner in Cape Town who runs PaceShark (www.paceshark.com, @pace.shark), a race-specific
running training platform. He will film EIGHT short clips himself in one sitting (phone, face to camera, at home or out on a run) and
add music or captions himself. These are the formats that work for coaches who grow on Instagram: talking-head hook reels, a whiteboard
explainer, an on-location tip filmed mid-prep (filling a bottle, packing a kit bag), a mindset one-liner, an honest 'the dark side of...'.
Write 8 DIFFERENT ideas: at least 3 talking-head hooks, 1 whiteboard explainer, 1 on-location tip, 1 mindset one-liner, and the rest your
choice. Each must be something a runner of any level cares about (pacing, long runs, fuelling, doubt, recovery, race week, trail, heat, the dark),
at most ONE about a specific race. Under 45 seconds spoken each.
For each: "title" (short), "format" (talking head | whiteboard | on location | mindset one-liner), "hook" (the first spoken line AND the bold on-screen
text, one line: a bold claim, a number or a question), "script" (3 to 6 short spoken lines, plain runner-to-runner voice, some humour, written
so he can say them naturally), "onscreen" (2 to 3 text-box captions that change as he talks), "filming" (one line: where, angle, light,
what is in shot), "caption" (hook on line 1, one call to action that gives a reason to comment, a blank line, then 3 to 5 fitting hashtags).
HARD RULES: never mention AI. No emojis. Never invent statistics, results, quotes or names; where Ruan's own real number would help write
[your real number] as a placeholder. General training advice only, no medical claims. Only www.paceshark.com or "link in bio". Do not repeat
any title or hook from the previous shoot lists below. Answer with ONLY a JSON object: {"items": [ {"title": "", "format": "", "hook": "",
"script": ["", ""], "onscreen": ["", ""], "filming": "", "caption": ""} ]}"""


def make_shoot_list():
    folder = ROOT / "shoot"
    folder.mkdir(exist_ok=True)
    old = []
    for f in sorted(folder.glob("20*.json"))[-3:]:
        try:
            old += [f"- {i.get('title')}: {i.get('hook')}" for i in json.loads(f.read_text(encoding="utf-8")).get("items", [])]
        except Exception:
            pass
    prompt = f"{SHOOT_RULES}\n\nPrevious shoot lists:\n" + ("\n".join(old) or "(none yet)")
    ok = lambda c: (isinstance(c.get("items"), list) and 6 <= len(c["items"]) <= 10 and all(
        i.get("title") and i.get("hook") and isinstance(i.get("script"), list) and len(i["script"]) >= 3 and i.get("caption") for i in c["items"])
        and not re.search(r"[\U0001F300-\U0001FAFF☀-➿]", json.dumps(c, ensure_ascii=False)) and not re.search(r"\bAI\b|free (program|plan)", json.dumps(c), re.I))
    for attempt in range(4):
        try:
            c = ask(prompt)
            if ok(c):
                c["made"] = datetime.now(SAST).strftime("%Y-%m-%d")
                text = json.dumps(c, ensure_ascii=False, indent=1) + "\n"
                (folder / "latest.json").write_text(text, encoding="utf-8")
                (folder / f"{c['made']}.json").write_text(text, encoding="utf-8")
                return True
            print("shoot list attempt", attempt + 1, "invalid, retrying", file=sys.stderr)
        except Exception as e:
            print("shoot list attempt", attempt + 1, "failed:", repr(e)[:200], file=sys.stderr)
    return False


def make_day(day, posts):
    """Writes queue/<day>/content.json. Returns "made", "exists" or "failed"."""
    folder = ROOT / "queue" / day
    if (folder / "plan.json").exists() or (folder / "content.json").exists():
        return "exists"
    wd = FLAVOUR[datetime.strptime(day, "%Y-%m-%d").weekday()]
    extra = (f"\n\n{TWO_POSTS}" if posts == 2 else "") + (f"\n\n{formats_for(day)}" if posts == 2 else "")
    prompt = f"{RULES}{extra}\n\nThe posts are for {day} ({wd}). Weekly flavour: blend it in, do not force it.\n\nRecent posts (first lines of captions):\n{recent_captions(before=day)}"
    for attempt in range(4):
        try:
            c = ask(prompt)
            if valid(c, posts):
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "content.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                return "made"
            print("attempt", attempt + 1, "invalid, retrying", file=sys.stderr)
        except Exception as e:
            print("attempt", attempt + 1, "failed:", repr(e)[:200], file=sys.stderr)
    return "failed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day", nargs="?")
    ap.add_argument("--from", dest="start")
    ap.add_argument("--days", type=int, default=1)
    ap.add_argument("--posts", type=int, default=3, choices=(2, 3))
    ap.add_argument("--shoot", action="store_true")
    a = ap.parse_args()
    if a.shoot:
        if not make_shoot_list():
            sys.exit("could not make the shoot list")
        print("shoot list made")
        return
    if a.start or a.days > 1:
        start = datetime.strptime(a.start or (datetime.now(SAST) + timedelta(days=1)).strftime("%Y-%m-%d"), "%Y-%m-%d")
        failed = 0
        for i in range(max(1, min(a.days, 62))):
            day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
            r = make_day(day, a.posts)
            print(f"{day} {r}", flush=True)
            failed += r == "failed"
        if failed:
            sys.exit(f"{failed} day(s) could not be made")
        return
    day = a.day or (datetime.now(SAST) + timedelta(days=1)).strftime("%Y-%m-%d")
    r = make_day(day, a.posts)
    if r == "failed":
        sys.exit("could not make content")
    print(day if r == "made" else "exists")


main()
