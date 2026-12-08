"""Make today's Neatnaija ad in the hard-drops style.

  python hardrops/make_ad.py ad.mp4

Writes: ad.mp4 (1080x1920, 15 s, with sound), ad.txt (Facebook caption), ad_plan.json (what was tried, for the
learning loop) and ad_notes.txt (a short note for Telegram).
Test helpers (environment variables): VIDEO_DATE=2026-12-06, FORCE_GENES='{"hook":"price",...}', SEED=3,
STILLS=0.5,3.2 (save PNG pictures instead of a video; STILLS_DIR=folder), WHATSAPP_NUMBER.
"""
import datetime, json, os, random, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import creative, learn, synth  # noqa: E402

FPS = 30


def build_html(tl):
    with open(os.path.join(HERE, "ad.html"), encoding="utf-8") as fh:
        html = fh.read().replace("__TL__", json.dumps(tl, ensure_ascii=False))
    path = os.path.join(HERE, "_build.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return path


def render_video(tl, silent_path, stills=None, stills_dir="."):
    from playwright.sync_api import sync_playwright
    html = build_html(tl)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto("file://" + html)
        page.evaluate("window.ready")
        if stills:
            os.makedirs(stills_dir, exist_ok=True)
            for sec in stills:
                page.evaluate("t=>render(t)", float(sec))
                page.screenshot(path=os.path.join(stills_dir, "t%s.png" % sec))
            browser.close()
            return
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", silent_path], stdin=subprocess.PIPE)
        for i in range(int(round(tl["total"] * FPS))):
            page.evaluate("t=>render(t)", i / FPS)
            ff.stdin.write(page.screenshot(type="jpeg", quality=93))
        ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit("ffmpeg failed while making the picture")
        browser.close()


def main(out_path):
    date = learn.today()
    seed = date.toordinal() * 7919 + int(os.environ.get("SEED", "0"))
    rng, crng = random.Random(seed), random.Random(seed + 1)   # crng only builds the ad, so the same genes give the same ad
    ads = learn.load(learn.ADS, [])
    earlier = [a for a in ads if a.get("date") == date.isoformat() and a.get("variant_key")]
    vidx = None
    if os.environ.get("FORCE_GENES"):
        genes, reason = json.loads(os.environ["FORCE_GENES"]), "forced for a test"
    elif earlier:   # an ad was already posted today: make that same ad again so every place gets the identical video
        genes, reason = earlier[-1]["genes"], "same ad as earlier today, rebuilt so every place shows the identical video"
        vidx = int(earlier[-1]["variant_key"].split(":")[1])
    else:
        genes, reason = learn.choose(date, rng)
    recent = [a.get("variant_key", "") for a in ads[-12:]]
    if vidx is None:
        vidx, vkey = creative.pick_variant(genes["hook"], date, recent, crng)
    else:
        vkey = earlier[-1]["variant_key"]
    if genes["hook"] in creative.NEW_FORMATS:
        genes["body"] = "-"   # the new formats build their own middle section, so the body gene does not apply
    tl = creative.compose(genes, vidx, date, crng)
    number = os.environ.get("WHATSAPP_NUMBER", "").strip() or creative.BRAND["number_default"]
    code = creative.tracking_code(date)
    print("Ad code", code, "| genes", genes, "| season", creative.season_for(date), "|", reason)

    stills = os.environ.get("STILLS")
    if stills:
        render_video(tl, None, stills.split(","), os.environ.get("STILLS_DIR", "."))
        return

    work = tempfile.mkdtemp()
    silent, wav = os.path.join(work, "silent.mp4"), os.path.join(work, "sound.wav")
    render_video(tl, silent)
    synth.make_audio(tl, wav, seed=seed % 1000)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path], check=True)

    base = os.path.splitext(out_path)[0]
    with open(base + ".txt", "w", encoding="utf-8") as fh:
        fh.write(creative.caption(genes, tl["variant"], date, number, code, tl.get("caption_extra")))
    plan = {"engine": "hardrops", "date": date.isoformat(), "code": code, "genes": genes, "variant": tl["variant"],
            "variant_key": vkey, "reason": reason, "season": creative.season_for(date)}
    with open("ad_plan.json", "w", encoding="utf-8") as fh:
        json.dump(plan, fh, indent=1, ensure_ascii=False)
    with open("ad_notes.txt", "w", encoding="utf-8") as fh:
        fh.write("Today's creative test (ad code %s)\n%s\n\nIf a customer mentions this code, send it to me here, e.g. %s 2 (2 orders), "
                 "so the robot learns what really brings customers." % (code, reason, code))
    try:
        os.remove(os.path.join(HERE, "_build.html"))
    except OSError:
        pass
    print("Video saved:", out_path, "| seconds:", round(tl["total"], 1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ad.mp4")
