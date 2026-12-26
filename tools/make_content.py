#!/usr/bin/env python3
"""Writes tomorrow's content.json with the Claude API, used by the daily GitHub workflow (.github/workflows/daily-batch.yml) so
the 18:00 email never depends on a Claude chat session having usage left (20 Nov 2026: the scheduled task failed with
"usage limit reached" and nothing was made). Needs ANTHROPIC_API_KEY. Skips when queue/<day>/ already has a plan.json or content.json.
    python3 tools/make_content.py            # tomorrow in South African time
    python3 tools/make_content.py 2026-11-21
    python3 tools/make_content.py --posts 1  # DEFAULT FROM 11 DEC 2026: ONE reel a day; every second day (even date ordinal) also a carousel
    python3 tools/make_content.py --posts 2  # two REELS a day (no carousel) instead of two reels + a carousel
    python3 tools/make_content.py --from 2026-12-01 --days 30 --posts 2   # a whole month, one content.json per day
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
  etiquette, the people at every club run, why club runners stick with it, how a club's Tuesday session fits a race plan, starting a
  run club). Never name or praise a real club, person or result.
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
"Which race are you training for? Tell me below." / for club posts "Tag your run club" or "Send this to your club's WhatsApp group".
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


TWO_POSTS = """THIS RUN IS TWO REELS A DAY, NO CAROUSEL (Ruan, 30 Nov 2026: carousels are not getting anywhere): "reel1" and "reel2" only. Do NOT write a
"carousel". Apply the mix to the two reels: at most one race post; at least one reel any runner relates to; the run-club angle on about three
days in seven (either reel can carry it). The two reels must be about DIFFERENT topics and use DIFFERENT formats. Answer with ONLY the JSON
object in this shape:
{"reel1": {"photo": "...", "frames": [{"s": "", "b": "", "h": "", "u": ""}], "caption": "..."},
 "reel2": {"photo": "...", "frames": [{"s": "", "b": "", "h": "", "u": ""}], "caption": "..."}}"""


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
FORMAT_RULES = """FORMATS TODAY (rotated so the month has variety; use them, but the topics must still be new):
- reel1 format: {r1}
- reel2 format: {r2}
SERIES LABELS: put the series label '{l1}' in the "s" line of the FIRST frame of reel1 and '{l2}' in the "s" line of the FIRST frame of reel2, exactly as written, so each reel is recognisable in the grid.
EVERY reel: the first frame hook is a bold claim, a number or a question (never a vague opener); the last frame gives ONE reason to comment (examples of the kind: "Comment your long run distance", "Which one are you?", "Tell me your number"), which is the reel's single call to action. Do not invent results, quotes, statistics or runner names."""


def formats_for(day):
    n = datetime.strptime(day, "%Y-%m-%d").toordinal()
    (l1, f1), (l2, f2) = REEL_FORMATS[n % len(REEL_FORMATS)], REEL_FORMATS[(n + 2) % len(REEL_FORMATS)]
    return FORMAT_RULES.format(r1=f1, r2=f2, l1=l1, l2=l2)


def two_post_day(day):
    """21 Dec 2026: no more carousels (nothing posts itself any more)."""
    return False


def reel_day(day):
    """21 Dec 2026 (Ruan): a reel that posts itself on Monday, Wednesday and Friday; the other days are an idea Ruan makes himself."""
    return datetime.strptime(day, "%Y-%m-%d").weekday() in (0, 2, 4)


def series_day(day):
    """26 Dec 2026 (Ruan): every Saturday the "We know something you don't..." carousel posts itself at 12:07, next to the idea."""
    return datetime.strptime(day, "%Y-%m-%d").weekday() == 5


SERIES_COVER = {"kind": "cover", "small": "EVERY SATURDAY", "big": "We know something", "hl": "you don't...", "sub": ""}
SERIES = """TODAY IS ALSO THE WEEKLY "WE KNOW SOMETHING YOU DON'T..." CAROUSEL (Ruan's signature series). Besides "idea", write "carousel":
6 to 8 slides. Slide 1 is the cover {"kind": "cover", "small": "EVERY SATURDAY", "big": "We know something", "hl": "you don't...", "sub": "<a short
teaser line that makes people swipe, max 8 words>"} - keep small, big and hl EXACTLY as written. Slide 2 reveals ONE surprising, genuinely useful
and TRUE thing about training, racing, recovery, fuelling or reaching a running goal; slides 3 to the last-but-one explain why it works and how to
use it (numbered slides, one idea each, short text); the last slide is a cta slide ({"kind": "cta", ...}) with ONE call to action. It may be about how
PaceShark builds plans, using ONLY these true facts: plans are built backwards from the runner's race date; they adapt after every synced run;
easy runs are kept to about half the long run; the last long run comes 5 to 9 days before race day and is shorter than the biggest ones; race week
ends with a short 3 km shakeout the day before; hard sessions are never on back-to-back days; there are lighter recovery weeks; runners do a
weekly check-in. Never invent statistics, studies, quotes, results or runner names. Give every slide its own "photo" (2-4 English search words,
runners, trails, roads, shoes, kit, food, finish lines; no real race, brand, famous person or children). The carousel and the idea must be
different topics. Caption: hook on line 1, one or two short lines, the call to action, blank line, 3-5 hashtags including #weknowsomethingyoudont.
Answer with ONE JSON object holding both "idea" and "carousel"."""


IDEA = """TODAY IS A MAKE-IT-YOURSELF DAY (Ruan, 21 Dec 2026). Ruan films or photographs this post himself on his phone and adds a trending
sound in Instagram, so write NO reel and NO carousel - write "idea" only. Ruan is an ultra runner in Cape Town (he came 2nd at The Rock Ultra
100 km in Paarl in December 2026, ran the UTCT 100 miler, five full Ironmans and a 3:20 marathon) who trains on Helderberg and Peninsula
trails and roads; he is the coach behind PaceShark. Real footage of a real runner gets far more reach than stock photos, so the idea must be
something he can actually shoot in 10 minutes on a normal training day: a clip from his run, his kit laid out, his fuel, a quick tip to
camera, a before/after, a "day in the life" of training, a trail view with one line of text, a reaction or a myth busted to camera.
Follow the topic mix, voice and HARD RULES above (no emojis, never invent results or numbers beyond the facts given here, one call to action).
Answer with ONLY the JSON object in this shape:
{"idea": {"title": "a few words", "why": "one sentence on why this will stop the scroll",
 "shots": ["3 to 6 short, concrete clips or photos to take, in order"], "text": ["the on-screen text, one short line per clip, first line the hook"],
 "caption": "hook on line 1, one or two short lines, the one call to action, blank line, 3-5 hashtags"}}"""


ONE_POST = """THIS RUN IS ONE REEL A DAY (Ruan, 11 Dec 2026: three a day was too much; reels matter most). Write "reel1" only. {carousel}
The reel is silent text frames: brand music is added automatically, so never mention sound or music. Make the first frame stop the scroll.
Answer with ONLY the JSON object in this shape:
{{"reel1": {{"photo": "...", "frames": [{{"s": "", "b": "", "h": "", "u": ""}}], "caption": "..."}}{carousel_shape}}}"""
CAROUSEL_ON = """TODAY IS A TWO-POST DAY: also write "carousel" (5 to 9 slides: a cover, numbered slides, a cta slide, as described above) on a DIFFERENT topic
from the reel, in the carousel format given below. The reel and the carousel must not repeat each other.
THE CAROUSEL IS A PHOTO CAROUSEL: every slide is a full photo with ONE short line over it, so keep each slide's text short (a headline of
about 8 words, a body of one short sentence at most) and give EVERY slide its own "photo": 2-4 English search words for a different, specific
stock photo of runners, trails, roads, shoes, kit, food or a finish line (never a real race, brand or famous person, no children)."""
CAROUSEL_OFF = """Do NOT write a "carousel" today."""


def formats_one(day):
    n = datetime.strptime(day, "%Y-%m-%d").toordinal()
    l1, f1 = REEL_FORMATS[n % len(REEL_FORMATS)]
    txt = f"FORMAT TODAY (rotated for variety; the topic must still be new):\n- reel1 format: {f1}\nSERIES LABEL: put '{l1}' in the \"s\" line of the FIRST frame of reel1, exactly as written.\n"
    txt += "The first frame hook is a bold claim, a number or a question. The last frame gives ONE reason to comment (that is the single call to action). Do not invent results, quotes, statistics or runner names."
    if two_post_day(day):
        l2, f2 = CAROUSEL_FORMATS[(n // 2) % len(CAROUSEL_FORMATS)]
        txt += f"\n- carousel format: {f2}\nSERIES LABEL: put '{l2}' in the \"small\" line of the carousel cover, exactly as written."
    return txt


def big_races_note(day):
    """Big races (tools/big-races.json) coming up within their window. At most ONE race reel a day; dates only from this list."""
    try:
        races = json.loads((ROOT / "tools" / "big-races.json").read_text(encoding="utf-8"))["races"]
    except Exception:
        return ""
    d = datetime.strptime(day, "%Y-%m-%d")
    up = [r for r in races if 0 < (datetime.strptime(r["date"], "%Y-%m-%d") - d).days <= r["weeks"] * 7]
    if not up:
        return ""
    lines = "\n".join(f"- {r['name']}: {r['say']}" for r in up)
    return ("\n\nBIG RACES COMING UP (verified dates, the ONLY dates you may state; never state a date for any other race):\n" + lines +
            "\nOn about one day in four, make ONE reel about one of these, with its date in the caption or a frame. Never more than one race reel a day.")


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
                for k in ("reel1", "reel2", "carousel", "idea"):
                    if k in c:
                        out.append(f"[{d.name} {k}] " + str(c[k].get("caption", "")).strip().split("\n")[0])
            except Exception:
                pass
    return "\n".join(out) or "(none yet)"


def valid(c, posts=3, day=None):
    try:
        if posts == 1 and day and not reel_day(day):
            it = c["idea"]
            for k in ("reel1", "reel2") + (() if series_day(day) else ("carousel",)):
                c.pop(k, None)
            if series_day(day):
                sl = c["carousel"]["slides"]
                assert 6 <= len(sl) <= 8 and sl[-1].get("kind") == "cta" and c["carousel"]["caption"].strip()
                sl[0] = dict(SERIES_COVER, sub=str(sl[0].get("sub") or "Swipe to find out")[:60])
                c["carousel"].setdefault("photo", sl[0].get("photo") or (sl[1].get("photo") if len(sl) > 1 else None) or "runner trail sunrise")
            assert it.get("title") and it.get("why") and it.get("caption", "").strip()
            assert 3 <= len(it.get("shots") or []) <= 6 and 2 <= len(it.get("text") or []) <= 8
            blob = json.dumps(c, ensure_ascii=False)
            assert not re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", blob)
            assert not re.search(r"free (program|plan)|\bAI\b|intervals\.icu", blob, re.I)
            return True
        if posts == 1:
            c.pop("reel2", None)
            if not two_post_day(day):
                c.pop("carousel", None)
            else:
                sl = c["carousel"]["slides"]
                assert 5 <= len(sl) <= 9 and sl[0].get("kind") == "cover" and sl[-1].get("kind") == "cta"
                assert c["carousel"]["caption"].strip() and c["carousel"].get("photo")
                assert all(x.get("photo") for x in sl[1:]), "every carousel slide needs photo words"
        if posts == 2:
            c.pop("carousel", None)
        reels = ("reel1",) if posts == 1 else ("reel1", "reel2")
        for k in reels:
            fr = c[k]["frames"]
            assert 3 <= len(fr) <= 8 and all(f.get("b") for f in fr) and c[k]["caption"].strip() and c[k].get("photo")
        if posts == 3:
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


def make_day(day, posts):
    """Writes queue/<day>/content.json. Returns "made", "exists" or "failed"."""
    folder = ROOT / "queue" / day
    if (folder / "plan.json").exists() or (folder / "content.json").exists():
        return "exists"
    wd = FLAVOUR[datetime.strptime(day, "%Y-%m-%d").weekday()]
    if posts == 1 and not reel_day(day):
        extra = "\n\n" + IDEA + ("\n\n" + SERIES if series_day(day) else "") + big_races_note(day)
    elif posts == 1:
        tp = two_post_day(day)
        extra = "\n\n" + ONE_POST.format(carousel=CAROUSEL_ON if tp else CAROUSEL_OFF, carousel_shape=',\n "carousel": {"photo": "...", "slides": [], "caption": "..."}' if tp else "") + f"\n\n{formats_one(day)}" + big_races_note(day)
    else:
        extra = (f"\n\n{TWO_POSTS}" if posts == 2 else "") + (f"\n\n{formats_for(day)}" if posts == 2 else "") + big_races_note(day)
    prompt = f"{RULES}{extra}\n\nThe posts are for {day} ({wd}). Weekly flavour: blend it in, do not force it.\n\nRecent posts (first lines of captions):\n{recent_captions(before=day)}"
    for attempt in range(4):
        try:
            c = ask(prompt)
            if valid(c, posts, day):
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
    ap.add_argument("--posts", type=int, default=1, choices=(1, 2, 3))
    a = ap.parse_args()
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


if __name__ == "__main__":
    main()
