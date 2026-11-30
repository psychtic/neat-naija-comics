"""Makes the daily Neatnaija 'how to book a laundry pickup on WhatsApp' explainer video.

Vertical 1080x1920 (Reels / Shorts / Facebook video), about 25 seconds, ends so that it
loops smoothly. Each day gets a different opening hook so the posts do not look identical.
No paid tools and no internet are needed: pictures are drawn with Pillow, video made by ffmpeg.
"""
import datetime, math, os, struct, subprocess, sys, tempfile, wave, random
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 24
GREEN = (27, 138, 58)
DARK = (14, 84, 36)
WA = (37, 211, 102)
BEIGE = (236, 229, 221)
WHITE = (255, 255, 255)
INK = (28, 28, 28)
BUBBLE_ME = (217, 253, 211)

NUMBER = os.environ.get("WHATSAPP_NUMBER", "").strip()          # e.g. 2348012345678
SHOW_NUMBER = ("+" + NUMBER) if NUMBER else "Tap the WhatsApp button"
LINK = ("wa.me/" + NUMBER) if NUMBER else ""

HOOKS = [
    "Laundry pile don tall?",
    "No time to wash? We go come.",
    "Wash day wahala? Done.",
    "Book laundry pickup in 1 minute",
    "Your clothes. Our work. Your phone.",
    "Stop queueing. Start chatting.",
    "Laundry pickup from your door",
    "Too busy this week? Send a message.",
    "Fresh clothes, zero stress",
    "Sunday laundry? Not anymore.",
]
SERVICES = "Laundry  |  House  |  Office  |  Sofa & Carpet"

FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
_cache = {}


def font(size):
    if size not in _cache:
        for p in FONTS:
            if os.path.exists(p):
                _cache[size] = ImageFont.truetype(p, size)
                break
        else:
            _cache[size] = ImageFont.load_default(size)
    return _cache[size]


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=f) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------- drawing helpers ----------
def tick(d, x, y, size, color):
    d.line((x, y + size * 0.55, x + size * 0.35, y + size * 0.9, x + size, y + size * 0.1), fill=color, width=max(4, size // 6), joint="curve")


def whatsapp_logo(d, cx, cy, r):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WA)
    d.ellipse((cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62), outline=WHITE, width=max(4, int(r * 0.12)))
    d.polygon([(cx - r * 0.55, cy + r * 0.72), (cx - r * 0.5, cy + r * 0.25), (cx - r * 0.12, cy + r * 0.55)], fill=WHITE)
    # phone handset hint
    d.arc((cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3), 200, 340, fill=WHITE, width=max(4, int(r * 0.14)))


def button(d, cx, cy, w, h, label, scale=1.0, sub=None):
    w, h = int(w * scale), int(h * scale)
    box = (cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2)
    d.rounded_rectangle((box[0], box[1] + 8, box[2], box[3] + 8), radius=h // 2, fill=DARK)
    d.rounded_rectangle(box, radius=h // 2, fill=WA)
    whatsapp_logo(d, box[0] + h // 2 + 8, cy, int(h * 0.30))
    size = int(h * 0.34)
    room = w - h - 30            # space left of the logo
    while size > 20 and d.textlength(label, font=font(size)) > room:
        size -= 2
    tx = box[0] + h + (room + 30) // 2 - 10
    d.text((tx, cy - (14 if sub else 0)), label, font=font(size), fill=WHITE, anchor="mm")
    if sub:
        sub_size = int(h * 0.20)
        while sub_size > 14 and d.textlength(sub, font=font(sub_size)) > room:
            sub_size -= 2
        d.text((tx, cy + int(h * 0.26)), sub, font=font(sub_size), fill=WHITE, anchor="mm")


def bubble(d, x, y, w, text, mine, alpha=1.0, name=None):
    f = font(40)
    lines = wrap(d, text, f, w - 60)
    h = len(lines) * 52 + 50 + (36 if name else 0)
    col = lerp(BEIGE, BUBBLE_ME if mine else WHITE, alpha)
    if mine:
        x = x + (420 - w) if False else x
    d.rounded_rectangle((x, y, x + w, y + h), radius=34, fill=col)
    ty = y + 24
    if name:
        d.text((x + 30, ty), name, font=font(30), fill=lerp(BEIGE, GREEN, alpha))
        ty += 36
    for i, ln in enumerate(lines):
        d.text((x + 30, ty + i * 52), ln, font=f, fill=lerp(BEIGE, INK, alpha))
    if mine:
        tick(d, x + w - 70, y + h - 42, 22, lerp(BEIGE, (52, 152, 219), alpha))
        tick(d, x + w - 52, y + h - 42, 22, lerp(BEIGE, (52, 152, 219), alpha))
    return h


def phone(d, top, height):
    x0, x1 = 90, W - 90
    d.rounded_rectangle((x0 - 14, top - 14, x1 + 14, top + height + 14), radius=90, fill=(20, 20, 20))
    d.rounded_rectangle((x0, top, x1, top + height), radius=76, fill=BEIGE)
    d.rounded_rectangle((x0, top, x1, top + 150), radius=76, fill=GREEN)
    d.rectangle((x0, top + 80, x1, top + 150), fill=GREEN)
    d.ellipse((x0 + 34, top + 28, x0 + 124, top + 118), fill=WHITE)
    d.text((x0 + 79, top + 73), "N", font=font(52), fill=GREEN, anchor="mm")
    d.text((x0 + 150, top + 50), "Neatnaija", font=font(46), fill=WHITE)
    d.text((x0 + 150, top + 104), "online", font=font(28), fill=(190, 235, 200))
    return x0 + 36, top + 190, x1 - x0 - 72


# ---------- the story: 5 steps ----------
STEPS = [
    ("1", "Tap the WhatsApp button"),
    ("2", "Say hi and ask for a pickup"),
    ("3", "Send your address and time"),
    ("4", "We come to your door"),
    ("5", "Clean clothes come back"),
]
STEP_SECONDS = 4.0
INTRO_SECONDS = 4.0
OUTRO_SECONDS = 4.5
TOTAL = INTRO_SECONDS + STEP_SECONDS * len(STEPS) + OUTRO_SECONDS


def header(d, hook, step=None, p=1.0):
    d.rectangle((0, 0, W, 300), fill=GREEN)
    d.text((W // 2, 70), "NEATNAIJA", font=font(52), fill=(190, 235, 200), anchor="mm")
    lines = wrap(d, hook, font(70), W - 120)[:2]
    for i, ln in enumerate(lines):
        d.text((W // 2, 160 + i * 80), ln, font=font(70), fill=WHITE, anchor="mm")


def step_title(d, num, text, p):
    a = ease(p * 3)
    y = 345
    col = lerp(WHITE, GREEN, a)
    d.ellipse((90, y, 190, y + 100), fill=lerp(WHITE, GREEN, a))
    d.text((140, y + 50), num, font=font(60), fill=WHITE, anchor="mm")
    d.text((222, y + 50), text, font=font(54), fill=lerp(WHITE, INK, a), anchor="lm")


def progress(d, idx, p):
    y = H - 70
    seg = (W - 180) // len(STEPS)
    for i in range(len(STEPS)):
        x = 90 + i * seg
        d.rounded_rectangle((x, y, x + seg - 14, y + 14), radius=7, fill=(215, 215, 215))
        fill = 1.0 if i < idx else (p if i == idx else 0.0)
        if fill > 0:
            d.rounded_rectangle((x, y, x + int((seg - 14) * fill), y + 14), radius=7, fill=GREEN)


def draw_frame(t, hook):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    header(d, hook)

    # ---- intro ----
    if t < INTRO_SECONDS:
        p = t / INTRO_SECONDS
        d.text((W // 2, 520), "Book a laundry pickup", font=font(78), fill=INK, anchor="mm")
        d.text((W // 2, 620), "in 5 easy steps", font=font(78), fill=GREEN, anchor="mm")
        s = 1 + 0.05 * math.sin(p * math.pi * 4)
        button(d, W // 2, 960, 760, 190, "WhatsApp", scale=s, sub="No app to download")
        d.text((W // 2, 1250), SERVICES, font=font(36), fill=(90, 90, 90), anchor="mm")
        return img

    # ---- outro ----
    if t >= INTRO_SECONDS + STEP_SECONDS * len(STEPS):
        p = (t - INTRO_SECONDS - STEP_SECONDS * len(STEPS)) / OUTRO_SECONDS
        d.text((W // 2, 520), "That is all!", font=font(90), fill=GREEN, anchor="mm")
        d.text((W // 2, 640), "Clean clothes without the stress", font=font(46), fill=INK, anchor="mm")
        s = 1 + 0.05 * math.sin(p * math.pi * 6)
        button(d, W // 2, 960, 860, 220, "Chat on WhatsApp", scale=s, sub=SHOW_NUMBER)
        if LINK:
            d.text((W // 2, 1150), LINK, font=font(44), fill=GREEN, anchor="mm")
        d.text((W // 2, 1300), SERVICES, font=font(36), fill=(90, 90, 90), anchor="mm")
        d.text((W // 2, 1420), "Pickup  -  Wash  -  Delivery", font=font(44), fill=INK, anchor="mm")
        # fade to the first frame so the loop feels smooth
        if p > 0.85:
            f = (p - 0.85) / 0.15
            fade = Image.new("RGB", (W, H), WHITE)
            return Image.blend(img, fade, ease(f) * 0.9)
        return img

    # ---- the 5 steps ----
    st = t - INTRO_SECONDS
    idx = min(int(st // STEP_SECONDS), len(STEPS) - 1)
    p = (st - idx * STEP_SECONDS) / STEP_SECONDS
    num, text = STEPS[idx]
    step_title(d, num, text, p)
    progress(d, idx, p)

    if idx == 0:
        # a hand taps a big button
        s = 1 + 0.06 * math.sin(p * math.pi * 6)
        button(d, W // 2, 900, 800, 200, "WhatsApp", scale=s, sub="Chat with Neatnaija")
        d.text((W // 2, 1100), "Find it on our Facebook page", font=font(44), fill=INK, anchor="mm")
        d.text((W // 2, 1180), "or tap the link below", font=font(44), fill=INK, anchor="mm")
        # tap ripple
        if p > 0.5:
            r = int(40 + (p - 0.5) * 260)
            d.ellipse((W // 2 + 200 - r, 960 - r, W // 2 + 200 + r, 960 + r), outline=GREEN, width=8)
            d.ellipse((W // 2 + 180, 940, W // 2 + 220, 980), fill=INK)
        return img

    top, height = 470, 1280
    cx, cy, cw = phone(d, top, height)
    y = cy + 20
    msgs = []
    if idx >= 1:
        msgs.append(("Hello Neatnaija, I need a laundry pickup please", True, 1 if idx > 1 else p))
    if idx >= 2:
        msgs.append(("12 Allen Avenue, Ikeja. Tomorrow 10am", True, 1 if idx > 2 else p))
    if idx >= 3:
        msgs.append(("Confirmed! Our rider is on the way to you", False, 1 if idx > 3 else p))
    if idx >= 4:
        msgs.append(("Your clothes are clean, pressed and on the way back to you", False, p))
    for text_m, mine, a in msgs:
        a = ease(a * 2.2)
        w = 640
        x = cx + (cw - w if mine else 0)
        h = bubble(d, x, y + int((1 - a) * 40), w, text_m, mine, alpha=a, name=None if mine else "Neatnaija")
        y += h + 30
    if idx == 3:
        # rider arrives bar
        bw = int((cw - 40) * ease(p))
        d.rounded_rectangle((cx + 20, top + height - 150, cx + cw - 20, top + height - 120), radius=15, fill=(210, 210, 210))
        d.rounded_rectangle((cx + 20, top + height - 150, cx + 20 + bw, top + height - 120), radius=15, fill=WA)
        d.text((cx + cw // 2, top + height - 190), "Rider on the way", font=font(34), fill=INK, anchor="mm")
    return img


# ---------- sound: voiceover + music ----------
# Voices tried in order (Nigerian English first). If the free voice service is down,
# the video is still made, just with music only, so the robot never breaks.
VOICES = ["en-NG-EzinneNeural", "en-NG-AbeoNeural", "en-GB-SoniaNeural", "en-US-AriaNeural"]
NARRATION = [
    (0.3, "Need a laundry pickup? Here is how to book it in five easy steps."),
    (INTRO_SECONDS + 0.2, "Step one. Tap the WhatsApp button."),
    (INTRO_SECONDS + STEP_SECONDS * 1 + 0.2, "Step two. Say hello and ask for a pickup."),
    (INTRO_SECONDS + STEP_SECONDS * 2 + 0.2, "Step three. Send your address, and the time."),
    (INTRO_SECONDS + STEP_SECONDS * 3 + 0.2, "Step four. Our rider comes to your door."),
    (INTRO_SECONDS + STEP_SECONDS * 4 + 0.2, "Step five. Your clean clothes come back to you."),
    (INTRO_SECONDS + STEP_SECONDS * 5 + 0.3, "Tap the button now, and chat with Neatnaija on WhatsApp."),
]


def make_voice(workdir):
    done = []
    voice = None
    for i, (start, text) in enumerate(NARRATION):
        out = os.path.join(workdir, "v%d.mp3" % i)
        for v in ([voice] if voice else VOICES):
            r = subprocess.run([sys.executable, "-m", "edge_tts", "--voice", v, "--text", text,
                                "--write-media", out], capture_output=True, text=True, timeout=90)
            if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 1000:
                voice = v
                done.append((start, out))
                break
            print("Voice", v, "failed:", (r.stderr or r.stdout)[-160:].replace("\n", " "))
        else:
            print("No voice for line", i + 1, "- skipping it")
    print("Voice lines made:", len(done), "of", len(NARRATION), "| voice:", voice)
    return done


def make_music(path, seconds):
    """A soft, upbeat looping tune made from scratch (no downloads, no copyright)."""
    sr = 22050
    n = int(seconds * sr)
    bpm = 104
    beat = 60.0 / bpm
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    bass = [110.0, 87.31, 130.81, 98.0]
    rnd = random.Random(7)
    samples = [0.0] * n
    for i in range(n):
        t = i / sr
        bar = int(t / (beat * 4)) % 4
        bt = t % beat
        pos = (t / beat)
        v = 0.0
        # bass note on every beat
        env = math.exp(-bt * 5)
        v += 0.30 * env * math.sin(2 * math.pi * bass[bar] * t)
        # plucked arpeggio on every half beat
        step = int(pos * 2) % 3
        pt = (t % (beat / 2))
        penv = math.exp(-pt * 12)
        v += 0.16 * penv * math.sin(2 * math.pi * chords[bar][step] * 2 * t)
        # soft hi-hat on off-beats
        if int(pos * 2) % 2 == 1:
            v += 0.05 * math.exp(-pt * 40) * rnd.uniform(-1, 1)
        samples[i] = v
    fade = int(1.0 * sr)
    for i in range(fade):
        k = i / fade
        samples[i] *= k
        samples[n - 1 - i] *= k
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 30000)) for x in samples))


def mux(video_path, music_path, voices, out_path):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", video_path, "-i", music_path]
    for _, f in voices:
        cmd += ["-i", f]
    parts = ["[1:a]volume=0.5,aresample=44100[m]"]
    labels = ["[m]"]
    for i, (start, _) in enumerate(voices):
        ms = int(start * 1000)
        parts.append("[%d:a]aresample=44100,adelay=%d|%d,volume=1.6[a%d]" % (i + 2, ms, ms, i))
        labels.append("[a%d]" % i)
    parts.append("".join(labels) + "amix=inputs=%d:normalize=0:duration=longest[aout]" % len(labels))
    cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-t", str(TOTAL), "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)


def main(out_path):
    today = datetime.date.today()
    hook = HOOKS[today.toordinal() % len(HOOKS)]
    total_frames = int(TOTAL * FPS)
    work = tempfile.mkdtemp()
    silent = os.path.join(work, "silent.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", str(W) + "x" + str(H), "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", silent]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(total_frames):
        proc.stdin.write(draw_frame(i / FPS, hook).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg failed")

    music = os.path.join(work, "music.wav")
    make_music(music, TOTAL)
    voices = []
    try:
        voices = make_voice(work)
    except Exception as e:
        print("Voiceover skipped:", e)
    mux(silent, music, voices, out_path)
    print("Video saved:", out_path, "| hook:", hook, "| seconds:", round(TOTAL, 1), "| voice lines:", len(voices))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ad.mp4")
