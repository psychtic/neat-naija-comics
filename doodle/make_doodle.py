"""Make a doodle-style (hand-drawn stick-figure) Neatnaija ad.

  python doodle/make_doodle.py out.mp4

Writes out.mp4 (1080x1920, 15 s, music + cartoon sounds, no voice), out.txt (caption) and out_plan.json.
Test helpers (environment variables): FORCE_SCENE=relax, VIDEO_DATE=2026-12-08, STILLS=1,3.5,9 (PNG pictures instead of
a video; STILLS_DIR=folder), WHATSAPP_NUMBER.
"""
import datetime, json, os, random, subprocess, sys, tempfile, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import synth_doodle  # noqa: E402

FPS = 30
STATE = os.path.join(HERE, "state", "runs.json")
NUMBER_DEFAULT = "2349074412554"
HASHTAGS = "#Neatnaija #LaundryPickup #HomeCleaning #CleaningService #Nigeria"

# id -> meta. "seasons": months/days where the story is extra relevant (None = any time)
SCENES = {
    "relax": {"audience": "everyone", "mood": "bouncy", "bpm": 108,
              "line": "You relax. We clean.", "story": "Sunday at home, feet up, newspaper up. Team Neatnaija cleans the whole house around him.",
              "offer": "Home and office cleaning, laundry pickup and delivery."},
}


def season_boost(sid, d):
    return 1


def load_state():
    try:
        with open(STATE, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return []


def pick_scene(date, rng):
    forced = os.environ.get("FORCE_SCENE")
    if forced:
        return forced, "forced for a test"
    runs = load_state()
    recent = [r["scene"] for r in runs[-3:]]
    pool = [s for s in SCENES if s not in recent] or list(SCENES)
    weights = [season_boost(s, date) for s in pool]
    return rng.choices(pool, weights)[0], "rotation (not one of the last 3 stories)"


def build_html(scene, number):
    with open(os.path.join(HERE, "doodle.html"), encoding="utf-8") as fh:
        html = fh.read()
    js = ""
    for name in sorted(os.listdir(HERE)):
        if name.startswith("scenes_") and name.endswith(".js"):
            with open(os.path.join(HERE, name), encoding="utf-8") as fh:
                js += fh.read() + "\n"
    html = html.replace("__SCENES__", js).replace("__SCENE__", scene).replace("__NUMBER__", number).replace("__THEME__", os.environ.get("DOODLE_THEME", "sketch"))
    path = os.path.join(HERE, "_build.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return path


def caption(scene, date, number, code):
    m = SCENES[scene]
    wa = "https://wa.me/" + number + "?text=" + urllib.parse.quote("Hi Neatnaija, I saw your ad. (Ad code %s)" % code)
    return "\n".join([m["line"].upper(), "", m["story"], "", m["offer"], "", "Chat with us now: " + wa, "", HASHTAGS])


def main(out_path):
    date = datetime.date.fromisoformat(os.environ["VIDEO_DATE"]) if os.environ.get("VIDEO_DATE") else datetime.date.today()
    rng = random.Random(date.toordinal() * 7919 + int(os.environ.get("SEED", "0")))
    scene, reason = pick_scene(date, rng)
    number = "".join(ch for ch in (os.environ.get("WHATSAPP_NUMBER", "").strip() or NUMBER_DEFAULT) if ch.isdigit())
    shown = "+%s %s %s %s" % (number[:3], number[3:6], number[6:9], number[9:]) if len(number) == 13 and number.startswith("234") else "+" + number
    code = "Q%02d%02d" % (date.month, date.day)
    html = build_html(scene, shown)
    from playwright.sync_api import sync_playwright
    stills = os.environ.get("STILLS")
    work = tempfile.mkdtemp()
    silent, wav = os.path.join(work, "silent.mp4"), os.path.join(work, "sound.wav")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.on("pageerror", lambda e: print("PAGE ERROR:", e))
        page.goto("file://" + html)
        page.evaluate("window.ready")
        dur = float(page.evaluate("window.SCENE.dur"))
        hits = json.loads(page.evaluate("JSON.stringify(window.SCENE.hits)"))
        if stills:
            d = os.environ.get("STILLS_DIR", ".")
            os.makedirs(d, exist_ok=True)
            for sec in stills.split(","):
                page.evaluate("t=>render(t)", float(sec))
                page.screenshot(path=os.path.join(d, "t%s.png" % sec))
            browser.close()
            return
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
        for i in range(int(round(dur * FPS))):
            page.evaluate("t=>render(t)", i / FPS)
            ff.stdin.write(page.screenshot(type="jpeg", quality=92))
        ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit("ffmpeg failed while making the picture")
        browser.close()
    m = SCENES[scene]
    synth_doodle.make_audio(hits, dur, wav, mood=m["mood"], bpm=m["bpm"], seed=date.toordinal() % 1000)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path], check=True)
    base = os.path.splitext(out_path)[0]
    with open(base + ".txt", "w", encoding="utf-8") as fh:
        fh.write(caption(scene, date, number, code))
    with open("ad_plan.json", "w", encoding="utf-8") as fh:
        json.dump({"engine": "doodle", "date": date.isoformat(), "code": code, "scene": scene, "reason": reason}, fh, indent=1)
    try:
        os.remove(os.path.join(HERE, "_build.html"))
    except OSError:
        pass
    print("Doodle ad saved:", out_path, "| scene", scene, "| seconds", dur)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "doodle.mp4")
