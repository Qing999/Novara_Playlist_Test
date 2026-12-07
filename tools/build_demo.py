#!/usr/bin/env python3
"""Build the Novara demo playlist.

  python build_demo.py fetch --pixabay-key YOUR_PIXABAY_KEY   (or --key YOUR_PEXELS_KEY)
      downloads stock clips into raw/

  python build_demo.py build --base http://YOUR-SERVER:8080
      normalises the clips, draws logos and posters, writes
      out/demo.m3u and out/epg.xml. Upload out/ to the web server.

Requirements: Python 3.9+, Pillow (pip install pillow), ffmpeg in PATH.
"""
import argparse
import datetime as dt
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

try:
    from PIL import Image, ImageDraw, ImageFont, ImageEnhance
except ImportError:  # epg needs no Pillow
    Image = ImageDraw = ImageFont = ImageEnhance = None

import catalog as C

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
OUT = os.path.join(HERE, "out")
FONTS = os.path.join(HERE, "fonts")

LIVE_SECONDS = 180      # length of each live channel file
MOVIE_SECONDS = 90      # length of each film file
EPISODE_SECONDS = 45    # length of each episode file


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg failed:\n" + " ".join(cmd) + "\n" + r.stderr[-2000:])
    return r.stdout


# --------------------------------------------------------------------------
# Jobs: every video file the playlist needs, with the searches that feed it
# --------------------------------------------------------------------------
def jobs():
    j = []
    for cid, name, group, searches, _ in C.CHANNELS:
        j.append(("live", cid, searches, LIVE_SECONDS))
    for title, year, genre, group, searches, _ in C.MOVIES:
        j.append(("movie", slug(title), searches, MOVIE_SECONDS))
    for title, year, genre, group, eps in C.SERIES:
        for s, e, searches in eps:
            j.append(("series", f"{slug(title)}-s{s:02d}e{e:02d}", searches, EPISODE_SECONDS))
    return j


# --------------------------------------------------------------------------
# fetch: Pexels API
# --------------------------------------------------------------------------
def pexels_search(key, query, page=1):
    q = urllib.parse.urlencode({"query": query, "orientation": "landscape",
                                "size": "medium", "per_page": 30, "page": page})
    req = urllib.request.Request(f"https://api.pexels.com/videos/search?{q}",
                                 headers={"Authorization": key, "User-Agent": "novara-demo/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        videos = json.load(r)["videos"]
    out = []
    for v in videos:
        files = [f for f in v["video_files"]
                 if f.get("file_type") == "video/mp4" and f.get("width") and f["width"] >= 1280]
        if not files:
            continue
        files.sort(key=lambda f: (abs(f["width"] - 1920), f["width"]))
        out.append({"id": f"pexels-{v['id']}", "duration": v["duration"], "link": files[0]["link"],
                    "author": v["user"]["name"], "page": v["url"]})
    return out


def pixabay_search(key, query, page=1):
    q = urllib.parse.urlencode({"key": key, "q": query[:100], "video_type": "film",
                                "safesearch": "true", "per_page": 50, "page": page})
    req = urllib.request.Request(f"https://pixabay.com/api/videos/?{q}",
                                 headers={"User-Agent": "novara-demo/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        hits = json.load(r)["hits"]
    out = []
    for v in hits:
        vids = v.get("videos", {})
        pick = None
        for size in ("large", "medium"):          # large is up to 1920/4K, medium 1280
            f = vids.get(size) or {}
            if f.get("url") and f.get("width", 0) >= 1280 and f.get("width", 0) >= f.get("height", 0):
                if pick is None or abs(f["width"] - 1920) < abs(pick["width"] - 1920):
                    pick = f
        if not pick:
            continue
        out.append({"id": f"pixabay-{v['id']}", "duration": v["duration"], "link": pick["url"],
                    "author": v.get("user", ""), "page": v.get("pageURL", "")})
    return out


def cmd_fetch(a):
    os.makedirs(RAW, exist_ok=True)
    manifest_path = os.path.join(RAW, "manifest.json")
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}
    excluded = set(getattr(C, "EXCLUDE", ()))
    for k in [k for k in manifest if not k.startswith("_")]:
        manifest[k] = [c for c in manifest[k] if c["pexels_id"] not in excluded]
    used = {c["pexels_id"] for k, clips in manifest.items() if not k.startswith("_") for c in clips} | excluded
    if a.pixabay_key:
        search, key, src = pixabay_search, a.pixabay_key, "Pixabay (pixabay.com/service/license-summary)"
    elif a.key:
        search, key, src = pexels_search, a.key, "Pexels (pexels.com/license)"
    else:
        sys.exit("Need --pixabay-key (or PIXABAY_API_KEY) or --key (or PEXELS_API_KEY).")
    manifest.setdefault("_source", src)
    cache = {}
    for kind, jid, searches, seconds in jobs():
        have = manifest.get(jid, [])
        for c in list(have):
            dest = os.path.join(RAW, c["file"])
            if not os.path.exists(dest) and c.get("link"):
                print(f"  {jid}: re-downloading {c['pexels_id']}")
                req = urllib.request.Request(c["link"], headers={"User-Agent": "novara-demo/1.0"})
                with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as o:
                    shutil.copyfileobj(r, o)
                os.replace(dest + ".part", dest)
        have = [c for c in have if os.path.exists(os.path.join(RAW, c["file"]))]
        total = sum(c["duration"] for c in have)
        need = seconds if kind != "live" else seconds * 0.6   # live files loop clips if short
        qi = 0
        while total < need and qi < len(searches) * 2:
            query = searches[qi % len(searches)]
            page = 1 + qi // len(searches)
            qi += 1
            ck = (query, page)
            if ck not in cache:
                try:
                    cache[ck] = search(key, query, page)
                except Exception as e:
                    print(f"  search failed for '{query}': {e}")
                    cache[ck] = []
            for v in cache[ck]:
                if total >= need:
                    break
                if v["id"] in used or v["duration"] < 6:
                    continue
                dest = os.path.join(RAW, f"{v['id']}.mp4")
                if not os.path.exists(dest):
                    print(f"  {jid}: downloading {v['id']} ({v['duration']}s, '{query}')")
                    try:
                        req = urllib.request.Request(v["link"], headers={"User-Agent": "novara-demo/1.0"})
                        with urllib.request.urlopen(req, timeout=180) as r, open(dest + ".part", "wb") as o:
                            shutil.copyfileobj(r, o)
                        os.replace(dest + ".part", dest)
                    except Exception as e:
                        print(f"    failed: {e}")
                        continue
                used.add(v["id"])
                have.append({"pexels_id": v["id"], "file": f"{v['id']}.mp4", "link": v["link"],
                             "duration": v["duration"], "author": v["author"],
                             "page": v["page"], "query": query})
                total += v["duration"]
        manifest[jid] = have
        json.dump(manifest, open(manifest_path, "w"), indent=1)
        print(f"{jid}: {len(have)} clips, {total}s")
    print("\nDone. Check a few clips in raw/ for visible brand logos, then run build.")


def cmd_fake(a):
    """Synthetic clips, only for testing the pipeline without Pexels."""
    os.makedirs(RAW, exist_ok=True)
    manifest = {}
    srcs = ["mandelbrot=s=1280x720:rate=30", "life=s=1280x720:mold=10:r=30:ratio=0.1:death_color=#C83232:life_color=#00ff00",
            "cellauto=s=1280x720:rule=110:r=30", "gradients=s=1280x720:r=30:speed=0.02", "testsrc2=s=1280x720:r=30"]
    for i, (kind, jid, searches, seconds) in enumerate(jobs()):
        dest = os.path.join(RAW, f"fake{i}.mp4")
        if not os.path.exists(dest):
            run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", srcs[i % len(srcs)], "-t", "8",
                 "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", dest])
        manifest[jid] = [{"pexels_id": -i, "file": f"fake{i}.mp4", "duration": 8,
                          "author": "test", "page": "", "query": searches[0]}]
    json.dump(manifest, open(os.path.join(RAW, "manifest.json"), "w"), indent=1)


# --------------------------------------------------------------------------
# build: video
# --------------------------------------------------------------------------
VF = ("scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
      "fps=30,format=yuv420p,setsar=1")


def make_video(clips, seconds, dest):
    """Concatenate (and loop if needed) clips into one H.264/AAC file."""
    if os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    inputs, parts = [], []
    total, i = 0.0, 0
    while total < seconds:
        c = clips[i % len(clips)]
        inputs += ["-i", os.path.join(RAW, c["file"])]
        take = min(c["duration"], seconds - total)
        parts.append((len(parts), take))
        total += take
        i += 1
    flt = "".join(f"[{n}:v]trim=duration={t:.2f},setpts=PTS-STARTPTS,{VF}[v{n}];" for n, t in parts)
    flt += "".join(f"[v{n}]" for n, _ in parts) + f"concat=n={len(parts)}:v=1:a=0[v]"
    tmp = dest + ".tmp.mp4"
    run(["ffmpeg", "-v", "error", "-y", *inputs,
         "-f", "lavfi", "-t", str(seconds), "-i", "anullsrc=r=48000:cl=stereo",
         "-filter_complex", flt, "-map", "[v]", "-map", f"{len(parts)}:a",
         "-c:v", "libx264", "-preset", os.environ.get("ENCODE_PRESET", "medium"), "-crf", "23", "-profile:v", "high", "-level", "4.1",
         "-g", "60", "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", tmp])
    os.replace(tmp, dest)


def make_hls(mp4, name, outdir, url_base):
    """Cut a finished MP4 into an HLS playlist with 6 s segments (no re-encode).
    All segments live in one .ts file addressed by byte ranges, so a channel
    is two files. Segment URLs are absolute, so redirects do not break them."""
    playlist = os.path.join(outdir, f"{name}.m3u8")
    run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-c", "copy", "-f", "hls",
         "-hls_time", "6", "-hls_playlist_type", "vod", "-hls_flags", "single_file+independent_segments",
         "-hls_segment_filename", os.path.join(outdir, f"{name}.ts"),
         "-hls_base_url", f"{url_base}/", playlist])
    return playlist


def cmd_hls(a):
    """Make HLS versions of the live channel MP4s in --dir."""
    vbase = a.video_base.rstrip("/")
    for cid, *_ in C.CHANNELS:
        mp4 = os.path.join(a.dir, f"{cid}.mp4")
        if not os.path.exists(mp4):
            sys.exit(f"missing {mp4}")
        make_hls(mp4, cid, a.dir, f"{vbase}/live")
        print("hls", cid)


def frame_at(video, t, dest):
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", video, "-frames:v", "1", dest])
    return Image.open(dest).convert("RGB")


# --------------------------------------------------------------------------
# build: channel logos (512x512, transparent)
# --------------------------------------------------------------------------
def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def fit(draw, text, fnt_name, max_w, start):
    size = start
    while size > 10:
        f = font(fnt_name, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return font(fnt_name, size)


def centered(draw, y, text, fnt, fill, W=512):
    w = draw.textlength(text, font=fnt)
    draw.text(((W - w) / 2, y), text, font=fnt, fill=fill)


def logo(cid, name, style, bg, fg, acc):
    S = 2  # draw at 2x and downsample for clean edges
    W = 512 * S
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bg, fg, acc = hexrgb(bg), hexrgb(fg), hexrgb(acc)
    words = name.replace(" HD", "").split()
    short = name.replace(" HD", "")

    if style == "badge":                       # Arena: shield with number
        d.rounded_rectangle((80 * S, 70 * S, 432 * S, 442 * S), radius=60 * S, fill=bg)
        num = re.findall(r"\d+", short)
        f1 = font("oswald-700.ttf", 64 * S)
        centered(d, 120 * S, "ARENA", f1, fg, W)
        d.rectangle((150 * S, 210 * S, 362 * S, 218 * S), fill=acc)
        f2 = font("oswald-700.ttf", 150 * S)
        centered(d, 220 * S, f"SPORT {num[0]}" if num else "SPORT", fit(d, f"SPORT {num[0]}" if num else "SPORT", "oswald-700.ttf", 300 * S, 120 * S), fg, W)
    elif style == "slant":                     # Velocity, FitLife
        d.polygon([(40 * S, 330 * S), (110 * S, 180 * S), (472 * S, 180 * S), (402 * S, 330 * S)], fill=bg)
        f = fit(d, short.upper(), "bebas-neue-400.ttf", 330 * S, 140 * S)
        tw = d.textlength(short.upper(), font=f)
        d.text(((W - tw) / 2, 190 * S), short.upper(), font=f, fill=fg)
        d.polygon([(380 * S, 345 * S), (395 * S, 345 * S), (370 * S, 395 * S), (355 * S, 395 * S)], fill=acc)
        d.polygon([(405 * S, 345 * S), (420 * S, 345 * S), (395 * S, 395 * S), (380 * S, 395 * S)], fill=acc)
    elif style == "peak":                      # Summit
        d.rounded_rectangle((56 * S, 56 * S, 456 * S, 456 * S), radius=48 * S, fill=fg)
        d.polygon([(256 * S, 90 * S), (400 * S, 300 * S), (112 * S, 300 * S)], fill=bg)
        d.polygon([(256 * S, 90 * S), (300 * S, 155 * S), (270 * S, 145 * S), (240 * S, 165 * S), (215 * S, 150 * S)], fill=acc)
        f = font("montserrat-800.ttf", 64 * S)
        centered(d, 320 * S, words[0].upper(), f, bg, W)
        f2 = font("montserrat-600.ttf", 34 * S)
        centered(d, 400 * S, " ".join(words[1:]).upper(), f2, bg, W)
    elif style == "serif":                     # Cinema One
        d.ellipse((96 * S, 96 * S, 416 * S, 416 * S), fill=bg, outline=acc, width=8 * S)
        f = font("playfair-display-900.ttf", 74 * S)
        centered(d, 165 * S, words[0], f, fg, W)
        f2 = font("montserrat-600.ttf", 40 * S)
        centered(d, 275 * S, " ".join(words[1:]).upper(), f2, acc, W)
    elif style == "moon":                      # Nightfall
        d.ellipse((176 * S, 60 * S, 336 * S, 220 * S), fill=acc)
        d.ellipse((216 * S, 40 * S, 376 * S, 200 * S), fill=(0, 0, 0, 0))
        f = fit(d, short.upper(), "montserrat-800.ttf", 440 * S, 90 * S)
        centered(d, 260 * S, short.upper(), f, fg, W)
        d.rectangle((150 * S, 370 * S, 362 * S, 376 * S), fill=acc)
    elif style == "round":                     # Laughline
        d.ellipse((60 * S, 60 * S, 452 * S, 452 * S), fill=bg)
        f = fit(d, short.lower(), "montserrat-800.ttf", 330 * S, 100 * S)
        centered(d, 205 * S, short.lower(), f, fg, W)
        d.arc((170 * S, 290 * S, 342 * S, 380 * S), 20, 160, fill=acc, width=14 * S)
    elif style == "leaf":                      # Wildlands
        d.rounded_rectangle((40 * S, 30 * S, 472 * S, 410 * S), radius=40 * S, fill=fg)
        d.ellipse((156 * S, 60 * S, 356 * S, 260 * S), fill=bg)
        d.polygon([(256 * S, 90 * S), (316 * S, 170 * S), (256 * S, 250 * S), (196 * S, 170 * S)], fill=acc)
        d.line((256 * S, 110 * S, 256 * S, 240 * S), fill=bg, width=6 * S)
        f = fit(d, short.upper(), "playfair-display-700.ttf", 400 * S, 84 * S)
        centered(d, 290 * S, short.upper(), f, bg, W)
    elif style == "wave":                      # Deep Blue
        d.rounded_rectangle((56 * S, 120 * S, 456 * S, 392 * S), radius=40 * S, fill=bg)
        for k in range(3):
            y = (310 + k * 22) * S
            pts = [(x * S, y + int(10 * S * math.sin((x / 40) + k))) for x in range(76, 437, 4)]
            d.line(pts, fill=acc, width=6 * S)
        f = fit(d, short.upper(), "montserrat-800.ttf", 360 * S, 84 * S)
        centered(d, 170 * S, short.upper(), f, fg, W)
    elif style == "thin":                      # Nordlicht, Wanderlust
        d.ellipse((96 * S, 96 * S, 416 * S, 416 * S), fill=bg)
        f = fit(d, short.upper(), "montserrat-600.ttf", 280 * S, 60 * S)
        centered(d, 230 * S, short.upper(), f, fg, W)
        d.line((176 * S, 300 * S, 336 * S, 300 * S), fill=acc, width=5 * S)
        d.arc((176 * S, 140 * S, 336 * S, 260 * S), 200, 340, fill=acc, width=6 * S)
    elif style == "block":                     # Skyline, Market Today
        d.rectangle((60 * S, 176 * S, 452 * S, 336 * S), fill=bg)
        d.rectangle((60 * S, 176 * S, 96 * S, 336 * S), fill=acc)
        f = fit(d, short.upper(), "oswald-700.ttf", 320 * S, 100 * S)
        tw = d.textlength(short.upper(), font=f)
        d.text((112 * S + (340 * S - tw) / 2, 196 * S), short.upper(), font=f, fill=fg)
    elif style == "news":                      # Newsdesk 24
        d.rectangle((60 * S, 150 * S, 452 * S, 300 * S), fill=bg)
        f = fit(d, words[0].upper(), "oswald-700.ttf", 360 * S, 110 * S)
        centered(d, 160 * S, words[0].upper(), f, fg, W)
        d.rectangle((300 * S, 300 * S, 452 * S, 380 * S), fill=(20, 20, 20))
        f2 = font("oswald-700.ttf", 64 * S)
        tw = d.textlength(words[-1], font=f2)
        d.text((376 * S - tw / 2, 298 * S), words[-1], font=f2, fill=fg)
    elif style == "bubble":                    # Kids Zone
        for (x, y, r, col) in [(170, 200, 120, bg), (330, 230, 110, acc), (250, 330, 90, (255, 107, 107))]:
            d.ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), fill=col)
        f = fit(d, short.lower(), "montserrat-800.ttf", 380 * S, 96 * S)
        tw = d.textlength(short.lower(), font=f)
        d.text(((W - tw) / 2, 210 * S), short.lower(), font=f, fill=fg,
               stroke_width=7 * S, stroke_fill=(20, 40, 90))
    elif style == "pulse":                     # Pulse
        pts = [(60, 256), (170, 256), (200, 190), (235, 330), (270, 150), (305, 300), (330, 256), (452, 256)]
        d.line([(x * S, y * S) for x, y in pts], fill=acc, width=14 * S, joint="curve")
        f = font("montserrat-800.ttf", 88 * S)
        centered(d, 340 * S, short.upper(), f, acc, W)
    elif style == "script":                    # Taste
        d.ellipse((96 * S, 96 * S, 416 * S, 416 * S), fill=bg, outline=acc, width=6 * S)
        f = font("playfair-display-900.ttf", 110 * S)
        centered(d, 168 * S, short.lower(), f, fg, W)
        d.line((190 * S, 330 * S, 322 * S, 330 * S), fill=acc, width=4 * S)

    im = im.resize((512, 512), Image.LANCZOS)
    return im


# --------------------------------------------------------------------------
# build: posters (600x900)
# --------------------------------------------------------------------------
GRADES = {   # (tint colour, tint strength, contrast, saturation)
    "drama": ((40, 70, 110), 0.25, 1.10, 0.75),
    "thriller": ((10, 40, 60), 0.35, 1.25, 0.6),
    "scifi": ((60, 20, 120), 0.30, 1.20, 0.9),
    "comedy": ((255, 170, 60), 0.15, 1.05, 1.15),
    "adventure": ((200, 120, 40), 0.18, 1.12, 1.05),
}
TITLE_FONTS = {"drama": "playfair-display-700.ttf", "thriller": "bebas-neue-400.ttf",
               "scifi": "oswald-700.ttf", "comedy": "montserrat-800.ttf", "adventure": "bebas-neue-400.ttf"}
CREDIT_NAMES = ["Lena Marek", "Jonas Albrecht", "Sofia Reyes", "Tom Halvorsen", "Mira Kovac",
                "David Lindqvist", "Anna Petrova", "Lucas Moreau", "Elif Demir", "Noah Brandt"]


def poster(frame, title, year, genre, tagline, seed, bottom=None):
    rnd = random.Random(seed)
    W, H = 600, 900
    fw, fh = frame.size
    # 2:3 crop around the centre third, slight zoom
    cw = int(fh * W / H)
    x0 = max(0, min(fw - cw, int((fw - cw) * rnd.uniform(0.35, 0.65))))
    im = frame.crop((x0, 0, x0 + cw, fh)).resize((W, H), Image.LANCZOS)
    tint, k, con, sat = GRADES.get(genre, GRADES["drama"])
    im = ImageEnhance.Color(im).enhance(sat)
    im = ImageEnhance.Contrast(im).enhance(con)
    im = Image.blend(im, Image.new("RGB", (W, H), tint), k)
    # vignette + bottom fade for the title block
    shade = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shade)
    for y in range(H):
        a = max(0, (y - H * 0.45) / (H * 0.55)) ** 1.4 * 235
        sd.line((0, y, W, y), fill=int(a))
    top = Image.new("L", (W, H), 0)
    td = ImageDraw.Draw(top)
    for y in range(int(H * 0.18)):
        td.line((0, y, W, y), fill=int((1 - y / (H * 0.18)) * 150))
    black = Image.new("RGB", (W, H), (6, 6, 10))
    im = Image.composite(black, im, shade)
    im = Image.composite(black, im, top)

    d = ImageDraw.Draw(im)
    names = rnd.sample(CREDIT_NAMES, 3)
    f_names = font("montserrat-600.ttf", 15)
    line = "   ".join(n.upper() for n in names[:2])
    d.text(((W - d.textlength(line, font=f_names)) / 2, 34), line, font=f_names, fill=(235, 235, 235))

    tf = TITLE_FONTS.get(genre, "bebas-neue-400.ttf")
    t = title.upper() if tf != "playfair-display-700.ttf" else title
    f_title = fit(d, t, tf, W - 80, 110)
    tw = d.textlength(t, font=f_title)
    bbox = d.textbbox((0, 0), t, font=f_title)
    th = bbox[3] - bbox[1]
    ty = H - 250 - th
    d.text(((W - tw) / 2, ty - bbox[1]), t, font=f_title, fill=(250, 250, 250))

    f_tag = font("roboto-400.ttf", 20)
    d.text(((W - d.textlength(tagline, font=f_tag)) / 2, ty + th + 22), tagline, font=f_tag, fill=(220, 220, 220))

    f_cred = font("roboto-400.ttf", 11)
    credits = (f"A FILM BY {names[2].upper()}   MUSIC BY {names[0].upper()}   "
               f"EDITED BY {names[1].upper()}")
    d.text(((W - d.textlength(credits, font=f_cred)) / 2, H - 92), credits, font=f_cred, fill=(160, 160, 160))
    f_date = font("oswald-500.ttf", 22)
    date = bottom or f"IN CINEMAS {year}"
    d.text(((W - d.textlength(date, font=f_date)) / 2, H - 62), date, font=f_date, fill=(235, 235, 235))
    return im


# --------------------------------------------------------------------------
# build: EPG
# --------------------------------------------------------------------------
def xmltv(base, days=7):
    now = dt.datetime.now().astimezone()
    off = now.strftime("%z")
    start_day = (now - dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = start_day + dt.timedelta(days=days + 1)
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<tv generator-info-name="novara-demo">']
    for cid, name, group, _, _ in C.CHANNELS:
        out.append(f'  <channel id="{cid}.demo"><display-name>{escape(name)}</display-name>'
                   f'<icon src="{base}/logos/{cid}.png"/></channel>')
    for cid, name, group, _, _ in C.CHANNELS:
        rnd = random.Random(cid)
        titles = C.EPG_TITLES[group]
        t = start_day
        ep = {}
        while t < end:
            length = rnd.choice([30, 30, 45, 60, 60, 90]) if group != "News" else rnd.choice([15, 30, 30, 60])
            title = rnd.choice(titles)
            ep[title] = ep.get(title, rnd.randint(1, 40)) + 1
            stop = t + dt.timedelta(minutes=length)
            out.append(f'  <programme start="{t:%Y%m%d%H%M%S} {off}" stop="{stop:%Y%m%d%H%M%S} {off}" channel="{cid}.demo">'
                       f'<title lang="en">{escape(title)}</title>'
                       f'<sub-title lang="en">Episode {ep[title]}</sub-title>'
                       f'<desc lang="en">{escape(C.EPG_DESC[group])}</desc>'
                       f'<category lang="en">{escape(group)}</category></programme>')
            t = stop
    out.append("</tv>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def cmd_build(a):
    global OUT
    OUT = os.path.abspath(a.out)
    base = a.base.rstrip("/")
    vbase = (a.video_base or a.base).rstrip("/")
    manifest = json.load(open(os.path.join(RAW, "manifest.json")))
    for sub in ("live", "movie", "series", "logos", "posters"):
        os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    tmpdir = os.path.join(HERE, "tmp")
    os.makedirs(tmpdir, exist_ok=True)

    missing = [jid for _, jid, _, _ in jobs() if not manifest.get(jid)]
    if missing:
        sys.exit("No clips for: " + ", ".join(missing) + "\nRun fetch again or edit catalog.py searches.")

    print("Videos ...")
    for kind, jid, _, seconds in jobs():
        print(f"  {kind}/{jid}.mp4")
        make_video(manifest[jid], seconds, os.path.join(OUT, kind, f"{jid}.mp4"))

    print("HLS for live channels ...")
    for cid, *_ in C.CHANNELS:
        make_hls(os.path.join(OUT, "live", f"{cid}.mp4"), cid, os.path.join(OUT, "live"), f"{vbase}/live")

    print("Logos ...")
    for cid, name, group, _, (style, bg, fg, acc) in C.CHANNELS:
        logo(cid, name, style, bg, fg, acc).save(os.path.join(OUT, "logos", f"{cid}.png"))

    print("Posters ...")
    for i, (title, year, genre, group, _, tagline) in enumerate(C.MOVIES):
        s = slug(title)
        fr = frame_at(os.path.join(OUT, "movie", f"{s}.mp4"), 4, os.path.join(tmpdir, f"{s}.png"))
        poster(fr, title, year, genre, tagline, seed=i).save(os.path.join(OUT, "posters", f"{s}.jpg"), quality=90)
    for i, (title, year, genre, group, eps) in enumerate(C.SERIES):
        s = slug(title)
        first = f"{s}-s{eps[0][0]:02d}e{eps[0][1]:02d}"
        fr = frame_at(os.path.join(OUT, "series", f"{first}.mp4"), 4, os.path.join(tmpdir, f"{s}.png"))
        tag = "A new season begins." if genre == "drama" else "The last wild places on Earth."
        poster(fr, title, year, genre, tag, seed=100 + i, bottom=f"SEASON 1  ·  ALL EPISODES {year}").save(os.path.join(OUT, "posters", f"{s}.jpg"), quality=90)

    print("Playlist ...")
    write_m3u(base, vbase, os.path.join(OUT, "demo.m3u"))
    open(os.path.join(OUT, "epg.xml"), "w", encoding="utf-8").write(xmltv(base))

    # who made the footage (not required by the Pexels licence, but good to keep)
    with open(os.path.join(OUT, "CREDITS.txt"), "w", encoding="utf-8") as f:
        f.write(f"Stock footage: {manifest.get('_source', 'Pexels (pexels.com/license)')}\n\n")
        for jid, clips in manifest.items():
            if jid.startswith("_"):
                continue
            for c in clips:
                f.write(f"{jid}: {c['author']}  {c['page']}\n")
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"\nReady: {OUT}\nPlaylist URL: {base}/demo.m3u")


def write_m3u(base, vbase, path):
    """Same layout as the playlists Novara already reads: a bare #EXTM3U line,
    a blank line after every entry, CRLF line endings."""
    m = ["#EXTM3U", ""]
    for cid, name, group, _, _ in C.CHANNELS:
        m.append(f'#EXTINF:-1 tvg-id="{cid}.demo" tvg-name="{name}" tvg-logo="{base}/logos/{cid}.png" '
                 f'group-title="{group}",{name}')
        m.append(f"{vbase}/live/{cid}.m3u8")
        m.append("")
    for title, year, genre, group, _, _ in C.MOVIES:
        s = slug(title)
        m.append(f'#EXTINF:-1 tvg-id="" tvg-name="{title} ({year})" tvg-logo="{base}/posters/{s}.jpg" '
                 f'group-title="{group}",{title} ({year})')
        m.append(f"{vbase}/movie/{s}.mp4")
        m.append("")
    for title, year, genre, group, eps in C.SERIES:
        s = slug(title)
        for se, e, _ in eps:
            m.append(f'#EXTINF:-1 tvg-id="" tvg-name="{title} ({year}) S{se:02d} E{e:02d}" '
                     f'tvg-logo="{base}/posters/{s}.jpg" group-title="{group}",{title} ({year}) S{se:02d} E{e:02d}')
            m.append(f"{vbase}/series/{s}-s{se:02d}e{e:02d}.mp4")
            m.append("")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(m))


def cmd_m3u(a):
    write_m3u(a.base.rstrip("/"), (a.video_base or a.base).rstrip("/"), a.out)
    print("wrote", a.out)


def cmd_epg(a):
    open(a.out, "w", encoding="utf-8").write(xmltv(a.base.rstrip("/")))
    print("wrote", a.out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("fetch", help="download clips from Pixabay or Pexels")
    f.add_argument("--pixabay-key", default=os.environ.get("PIXABAY_API_KEY"), help="Pixabay API key (preferred)")
    f.add_argument("--key", default=os.environ.get("PEXELS_API_KEY"), help="Pexels API key")
    sp.add_parser("fake", help="make synthetic test clips (no download)")
    b = sp.add_parser("build", help="build videos, logos, posters, playlist and EPG")
    b.add_argument("--base", required=True, help="public base URL of the out/ folder, e.g. http://1.2.3.4:8080")
    b.add_argument("--video-base", help="base URL for live/ movie/ series/ if videos live elsewhere "
                   "(GitHub: https://github.com/USER/REPO/releases/download)")
    b.add_argument("--out", default=OUT, help="output folder (default: out/)")
    h = sp.add_parser("hls", help="make HLS (.m3u8 + .ts) from live channel MP4s")
    h.add_argument("--dir", required=True, help="folder with the live MP4s")
    h.add_argument("--video-base", required=True)
    mm = sp.add_parser("m3u", help="rewrite only demo.m3u")
    mm.add_argument("--base", required=True)
    mm.add_argument("--video-base")
    mm.add_argument("--out", default=os.path.join(OUT, "demo.m3u"))
    e = sp.add_parser("epg", help="rewrite only epg.xml (for a daily refresh)")
    e.add_argument("--base", required=True, help="base URL where logos/ is served")
    e.add_argument("--out", default=os.path.join(OUT, "epg.xml"), help="file to write")
    a = p.parse_args()
    {"fetch": cmd_fetch, "fake": cmd_fake, "build": cmd_build, "epg": cmd_epg, "m3u": cmd_m3u, "hls": cmd_hls}[a.cmd](a)


if __name__ == "__main__":
    main()
