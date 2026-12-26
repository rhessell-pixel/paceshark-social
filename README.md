> **From 21 Dec 2026 (Ruan):** Monday, Wednesday and Friday a reel that **posts itself** at 19:02 (`mode: "auto"`, its own brand music baked
> in). Tuesday, Thursday, Saturday and Sunday an **idea** post (`content.json` has `"idea"`: title, why, shots, text, caption; `plan.json` type
> `"idea"`, `mode: "manual"`, file `idea1.txt`): the website emails it at 18:00 the evening before and Ruan films or photographs it himself
> and posts it with a trending sound. **Saturdays** also get the signature carousel "We know something you don't..." (cover fixed in
> make_content.py SERIES_COVER), posted automatically at 12:07 without music (Ruan adds a sound when he edits it). No other carousels. `tools/make_content.py --posts 1` decides by weekday. The 11 Dec notes below are history.

> **From 11 Dec 2026 (Ruan): ONE post a day, and every second day two (a reel + a carousel). Everything posts by itself ("auto") and the reels have
> brand music baked in** (tools/music/track-1..3.m4a, synthesised from scratch, nothing to license; tools/build.js mixes one in with ffmpeg).
> `python3 tools/make_content.py --posts 1` is now the default (workflows daily-batch and monthly-batch use it). Two-post days are the even
> date ordinals (12, 14, 16 Dec ...). Reels post at 19:02 (the South African evening peak, from research on 11 Dec); the second post on a two-post day is a PHOTO carousel at 12:07 (every slide a photo with one short line; each slide's own `photo` words, so the Add-photos workflow fetches one per slide). Music is our own upbeat tracks (126-138 BPM, `python3 tools/make-reel-music.py` remakes them); Instagram's API cannot add its own library. Nothing needs doing by hand. Older notes below about manual reels and trending sounds no longer apply.

# PaceShark daily Instagram posts

The website (www.paceshark.com) reads this repo and posts each day's batch to Instagram @pace.shark.
Everything here goes public on Instagram anyway, so the repo is public. Never put keys or private files here.

## One folder per day

```
queue/2026-11-14/
  plan.json
  post1.mp4        post1.txt      (animated reel, 06:30)
  post2.mp4        post2.txt      (slideshow reel, 12:30)
  post3-01.png ... post3-07.png   post3.txt   (carousel, 18:30)
```

`plan.json`:

```json
{
  "posts": [
    { "slot": 1, "time": "06:30", "type": "reel",     "mode": "manual", "files": ["post1.mp4"], "caption": "post1.txt" },
    { "slot": 2, "time": "12:30", "type": "reel",     "mode": "manual", "files": ["post2.mp4"], "caption": "post2.txt" },
    { "slot": 3, "time": "18:30", "type": "carousel", "mode": "auto",   "files": ["post3-01.png", "post3-02.png", "post3-03.png", "post3-04.png", "post3-05.png", "post3-06.png", "post3-07.png"], "caption": "post3.txt" }
  ]
}
```

- Times are Cape Town time. `type`: `reel` (one mp4), `carousel` (2-10 png/jpg, in order) or `image` (one png/jpg).
- `mode`:
  - `auto`: posted by the website at that time, with the caption.
  - `manual`: 5 minutes before, Ruan gets an email with the file and the caption, and posts it himself with a trending sound.
  - Ruan's choice (13 Nov 2026): both reels `manual`, the carousel `auto`.
- Captions are plain text files (UTF-8), exactly as they should appear on Instagram, with the 5 hashtags at the end.
- File names: letters, numbers, `.`, `_`, `-` only.
- Reels: mp4 (H.264), 1080x1920, under 90 seconds and 100 MB. Carousel slides: png or jpg, 1080x1350, under 8 MB each.
- Push the batch the evening before. Each post goes out once; a later change to a posted day does nothing.


## Two reels a day, a month at a time (30 Nov 2026)

- Run the workflow **Make a month of posts** (Actions tab > Run workflow) to write and build a whole month: two reels
  (`post1.mp4` suggested 07:00, `post2.mp4` suggested 17:00) per day, `mode: "manual"`. Carousels are off for now (30 Nov 2026).
  `content.json` may leave out `reel2` and/or `carousel`; `tools/build.js` builds whatever is there.
- Days that already have a folder are skipped, so it is safe to run again after a failure.
- The posts are listed in Admin > Posts on www.paceshark.com with download buttons and copy-caption buttons.
  Reels are silent on purpose: add the music when scheduling.
