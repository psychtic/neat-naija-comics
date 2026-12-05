"""Neatnaija daily ad: 'How to book a laundry pickup on WhatsApp'.

Vertical 1080x1920 video (~28 s) that loops smoothly. No voice: festive/seasonal background
music only. The look, greeting, hook line and music change with the date (Christmas in December,
New Year, Valentine, Independence Day, harmattan, rainy season, everyday).
Everything is drawn with Pillow + numpy and joined by ffmpeg: free, offline, no downloads.

Testing helpers (environment variables):
  VIDEO_DATE=2026-12-05   pretend today is this date
  STILLS=1,5,9  STILLS_DIR=/some/folder   save PNG frames at those seconds and stop
"""
import datetime, math, os, random, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 24
WHITE = (255, 255, 255)
WA = (37, 211, 102)
WA_DARK = (14, 120, 60)
BRAND = (27, 138, 58)
GOLD = (255, 206, 92)
RED = (214, 40, 57)
INK = (28, 32, 34)
GREY = (120, 128, 132)

NUMBER = os.environ.get("WHATSAPP_NUMBER", "").strip()
SHOW_NUMBER = ("+" + NUMBER) if NUMBER else "Tap the WhatsApp button"
LINK = ("wa.me/" + NUMBER) if NUMBER else ""
SERVICES = "Laundry   |   House   |   Office   |   Sofa & Carpet"

# ======================================================================
# Seasons
# ======================================================================
EVERYDAY_HOOKS = [
    "Laundry pile don tall?", "No time to wash? We go come.", "Wash day wahala? Done.",
    "Book laundry pickup in 1 minute", "Your clothes. Our work. Your phone.",
    "Stop queueing. Start chatting.", "Laundry pickup from your door", "Fresh clothes, zero stress",
]

SEASONS = {
    "christmas": dict(
        greeting="Merry Christmas!", outro=["Merry Christmas", "& Happy New Year!"],
        hooks=["Christmas outfits? We got you.", "Get your clothes ready before the Christmas rush",
               "Fresh and sharp this Christmas", "Spend Christmas with family, not with laundry",
               "Christmas guests coming? Clean clothes, clean house", "Owambe season? Your outfit must shine"],
        offer="Order early, before the Christmas rush",
        msg1="Hello Neatnaija, I need a pickup for my Christmas outfits",
        msg3="Merry Christmas! Our rider is on the way to you",
        msg4="Your clothes are clean, pressed and ready for Christmas!",
        bg=((12, 70, 46), (5, 30, 21)), decor="christmas", music="christmas", hat=True),
    "newyear": dict(
        greeting="Happy New Year!", outro=["Happy New Year", "from Neatnaija!"],
        hooks=["New year, fresh start, fresh clothes", "Start the year with a clean wardrobe",
               "New year, new you. Clean clothes included"],
        offer="Start the year fresh. Book your pickup today",
        msg1="Hello Neatnaija, I need a laundry pickup please",
        msg3="Happy New Year! Our rider is on the way to you",
        msg4="Your clothes are clean, pressed and ready for the new year!",
        bg=((12, 28, 78), (6, 12, 40)), decor="confetti", music="upbeat", hat=False),
    "valentine": dict(
        greeting="Happy Valentine's!", outro=["Happy Valentine's", "from Neatnaija!"],
        hooks=["Date night outfit ready? We got you", "Look good for the one you love"],
        offer="Date outfit ready on time. Book your pickup",
        msg1="Hello Neatnaija, I need a pickup for my date night outfit",
        msg3="Confirmed! Our rider is on the way to you",
        msg4="Your outfit is clean, pressed and date-night ready!",
        bg=((92, 18, 52), (44, 8, 28)), decor="hearts", music="upbeat", hat=False),
    "independence": dict(
        greeting="Happy Independence Day!", outro=["Happy Independence", "Day, Nigeria!"],
        hooks=["Green, white, green and fresh", "Celebrate Nigeria in clean clothes"],
        offer="Celebrate in clean clothes. Book your pickup",
        msg1="Hello Neatnaija, I need a laundry pickup please",
        msg3="Confirmed! Our rider is on the way to you",
        msg4="Your clothes are clean, pressed and on the way back to you",
        bg=((14, 96, 48), (6, 44, 22)), decor="confetti", music="upbeat", hat=False),
    "harmattan": dict(
        greeting="Harmattan season", outro=["Stay fresh", "this harmattan!"],
        hooks=["Harmattan dust on your clothes? We wash it away", "Dusty season? Clean clothes, no stress"],
        offer="Beat the dust. Book your pickup today",
        msg1="Hello Neatnaija, I need a laundry pickup please",
        msg3="Confirmed! Our rider is on the way to you",
        msg4="Your clothes are clean, dust-free and on the way back",
        bg=((74, 58, 36), (34, 26, 16)), decor="none", music="upbeat", hat=False),
    "rainy": dict(
        greeting="Rainy season? No wahala", outro=["Wet weather?", "We dry your clothes!"],
        hooks=["Rain no let your clothes dry?", "Wet clothes pile up? We go handle am"],
        offer="We wash, dry and deliver. Book your pickup",
        msg1="Hello Neatnaija, the rain won't let my clothes dry. I need a pickup",
        msg3="No wahala! Our rider is on the way to you",
        msg4="Your clothes are clean, fully dry and on the way back",
        bg=((22, 62, 92), (8, 28, 46)), decor="none", music="upbeat", hat=False),
    "everyday": dict(
        greeting="Laundry pickup, made easy", outro=["That is all!", "Easy, right?"],
        hooks=EVERYDAY_HOOKS,
        offer="Clean clothes without the stress",
        msg1="Hello Neatnaija, I need a laundry pickup please",
        msg3="Confirmed! Our rider is on the way to you",
        msg4="Your clothes are clean, pressed and on the way back to you",
        bg=((14, 84, 48), (6, 40, 24)), decor="none", music="upbeat", hat=False),
}


def season_for(d):
    md = (d.month, d.day)
    if (12, 1) <= md <= (12, 26):
        return "christmas"
    if md >= (12, 27) or md <= (1, 6):
        return "newyear"
    if (2, 7) <= md <= (2, 14):
        return "valentine"
    if (9, 28) <= md <= (10, 2):
        return "independence"
    if (11, 1) <= md <= (11, 30) or (1, 7) <= md <= (2, 6):
        return "harmattan"
    if (4, 1) <= md <= (10, 31):
        return "rainy"
    return "everyday"


# ======================================================================
# Timeline
# ======================================================================
STEPS = ["Tap the WhatsApp button", "Say hello, ask for a pickup", "Send your address and time",
         "We come to your door", "Clean clothes come back"]
STORY = os.environ.get("AD_FORMAT", "").lower() == "story"   # Instagram / Facebook Story version (about 15 s)
INTRO_S, STEP_S, OUTRO_S = (2.6, 1.9, 2.8) if STORY else (4.0, 4.0, 4.5)
TOTAL = INTRO_S + STEP_S * len(STEPS) + OUTRO_S

S = SEASONS["everyday"]  # replaced in main()
TODAY = datetime.date.today()


# ======================================================================
# Small helpers
# ======================================================================
SANS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
SERIF = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"] + SANS
_fonts = {}
_cache = {}
_tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))


def font(size, serif=False):
    key = (int(size), serif)
    if key not in _fonts:
        for p in (SERIF if serif else SANS):
            if os.path.exists(p):
                _fonts[key] = ImageFont.truetype(p, int(size))
                break
        else:
            _fonts[key] = ImageFont.load_default(int(size))
    return _fonts[key]


def cached(key, fn):
    if key not in _cache:
        _cache[key] = fn()
    return _cache[key]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def wrap(text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if _tmp.textlength(t, font=f) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def ss_sprite(w, h, fn, ss=3):
    im = Image.new("RGBA", (int(w * ss), int(h * ss)), (0, 0, 0, 0))
    fn(ImageDraw.Draw(im), ss)
    return im.resize((int(w), int(h)), Image.LANCZOS)


def text_sprite(text, size, color, serif=False, max_w=None, shadow=True, line_gap=1.18):
    def build():
        f = font(size, serif)
        lines = wrap(text, f, max_w) if max_w else [text]
        lh = int(size * line_gap)
        w = int(max(_tmp.textlength(l, font=f) for l in lines)) + 16
        h = lh * len(lines) + 14
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, l in enumerate(lines):
            x = (w - _tmp.textlength(l, font=f)) / 2
            y = 6 + i * lh
            if shadow:
                d.text((x + 2, y + 4), l, font=f, fill=(0, 0, 0, 120))
            d.text((x, y), l, font=f, fill=tuple(color) + (255,))
        return im
    return cached(("txt", text, size, tuple(color), serif, max_w, shadow), build)


def fit_size(text, max_w, size, serif=False):
    while size > 24 and _tmp.textlength(text, font=font(size, serif)) > max_w:
        size -= 2
    return size


def blit(img, spr, x, y):
    """Paste a sprite with correct transparency onto an RGB or RGBA image (clips to the edges)."""
    x, y = int(x), int(y)
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(spr.width, img.width - x), min(spr.height, img.height - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    piece = spr if (sx0 == 0 and sy0 == 0 and sx1 == spr.width and sy1 == spr.height) else spr.crop((sx0, sy0, sx1, sy1))
    if img.mode == "RGBA":
        img.alpha_composite(piece, (x + sx0, y + sy0))
    else:
        img.paste(piece, (x + sx0, y + sy0), piece)


def put(img, spr, cx, cy, alpha=1.0, scale=1.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    s = spr
    if abs(scale - 1.0) > 0.005:
        s = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BICUBIC)
    if alpha < 0.99:
        al = s.getchannel("A").point([int(i * alpha) for i in range(256)])
        s = s.copy()
        s.putalpha(al)
    blit(img, s, cx - s.width / 2, cy - s.height / 2)


def gradient(top, bot, w=W, h=H):
    ys = np.linspace(0, 1, h)[:, None, None]
    arr = np.array(top)[None, None, :] * (1 - ys) + np.array(bot)[None, None, :] * ys
    return Image.fromarray(np.broadcast_to(arr, (h, w, 3)).astype(np.uint8), "RGB")


# ======================================================================
# Sprites
# ======================================================================
def wa_logo(d, cx, cy, r, k):
    cx, cy, r = cx * k, cy * k, r * k
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE)
    d.ellipse((cx - r * 0.80, cy - r * 0.80, cx + r * 0.80, cy + r * 0.80), fill=WA)
    d.polygon([(cx - r * 0.98, cy + r * 0.98), (cx - r * 0.90, cy + r * 0.30), (cx - r * 0.30, cy + r * 0.80)], fill=WHITE)
    d.arc((cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42), 200, 340, fill=WHITE, width=max(3, int(r * 0.16)))
    d.line((cx - r * 0.42, cy + r * 0.02, cx - r * 0.30, cy + r * 0.26), fill=WHITE, width=max(3, int(r * 0.16)))
    d.line((cx + r * 0.42, cy + r * 0.02, cx + r * 0.30, cy + r * 0.26), fill=WHITE, width=max(3, int(r * 0.16)))


def button_sprite(label, sub, w, h):
    def build():
        def fn(d, k):
            d.rounded_rectangle((0, 10 * k, w * k, (h + 10) * k), radius=h * k // 2, fill=WA_DARK + (255,))
            d.rounded_rectangle((0, 0, w * k, h * k), radius=h * k // 2, fill=WA + (255,))
            wa_logo(d, h * 0.5, h * 0.5, h * 0.30, k)
        im = ss_sprite(w, h + 12, fn)
        d = ImageDraw.Draw(im)
        room = w - h - 36
        size = int(h * 0.36)
        while size > 20 and d.textlength(label, font=font(size)) > room:
            size -= 2
        tx = h + (w - h) // 2 - 8
        ty = h // 2 - (int(h * 0.13) if sub else 0)
        d.text((tx, ty), label, font=font(size), fill=WHITE, anchor="mm")
        if sub:
            ssz = int(h * 0.21)
            while ssz > 14 and d.textlength(sub, font=font(ssz)) > room:
                ssz -= 2
            d.text((tx, h // 2 + int(h * 0.25)), sub, font=font(ssz), fill=(235, 255, 240), anchor="mm")
        return im
    return cached(("btn", label, sub, w, h), build)


def avatar_sprite(r, hat):
    def build():
        pad = int(r * 0.8) if hat else 0
        w, h = 2 * r + (pad // 2), 2 * r + pad

        def fn(d, k):
            cx, cy, R = r * k, (r + pad) * k, r * k
            d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=WHITE + (255,))
            d.ellipse((cx - R * 0.90, cy - R * 0.90, cx + R * 0.90, cy + R * 0.90), fill=BRAND + (255,))
            if hat:
                d.polygon([(cx - 0.92 * R, cy - 0.42 * R), (cx + 0.92 * R, cy - 0.42 * R),
                           (cx + 0.58 * R, cy - 1.30 * R), (cx + 0.05 * R, cy - 1.50 * R)], fill=RED + (255,))
                d.rounded_rectangle((cx - 1.02 * R, cy - 0.66 * R, cx + 1.02 * R, cy - 0.24 * R), radius=int(0.2 * R), fill=WHITE + (255,))
                d.ellipse((cx + 0.40 * R, cy - 1.72 * R, cx + 0.86 * R, cy - 1.26 * R), fill=WHITE + (255,))
        im = ss_sprite(w, h, fn)
        d = ImageDraw.Draw(im)
        d.text((r, r + pad + int(r * 0.08)), "N", font=font(int(r * 1.15)), fill=WHITE, anchor="mm")
        return im
    return cached(("avatar", r, hat), build)


def chip_sprite():
    def build():
        av = avatar_sprite(46, S["hat"])
        f1, f2 = font(44), font(26)
        t1, t2 = "NEATNAIJA", "Laundry & Cleaning"
        w = av.width + 24 + int(max(_tmp.textlength(t1, font=f1) + 7 * len(t1), _tmp.textlength(t2, font=f2))) + 12
        im = Image.new("RGBA", (w, av.height), (0, 0, 0, 0))
        im.paste(av, (0, 0), av)
        d = ImageDraw.Draw(im)
        base = av.height - 46
        tx = av.width + 24
        for ch in t1:
            d.text((tx, base - 26), ch, font=f1, fill=WHITE + (255,), anchor="lm")
            tx += _tmp.textlength(ch, font=f1) + 7
        d.text((av.width + 24, base + 18), t2, font=f2, fill=GOLD + (255,), anchor="lm")
        return im
    return cached(("chip", S["hat"]), build)


TREE_BAUBLES = []


def tree_sprite():
    def build():
        w, h = 520, 720
        TREE_BAUBLES.clear()
        rnd = random.Random(5)

        def fn(d, k):
            P = lambda x, y: (x * k, y * k)
            d.rectangle((228 * k, 630 * k, 292 * k, 700 * k), fill=(110, 70, 38, 255))
            tiers = [(80, 300, 150, (18, 104, 58)), (200, 470, 205, (24, 124, 68)), (330, 640, 255, (32, 146, 80))]
            for apex, base, hw, col in tiers:
                d.polygon([P(260, apex), P(260 - hw, base), P(260 + hw, base)], fill=col + (255,))
                d.polygon([P(260, apex), P(260 - hw * 0.15, base), P(260 - hw, base)], fill=lerp(col, (0, 0, 0), 0.14) + (255,))
                # gold garland
                d.line([P(260 - hw * 0.92, base - 8), P(260 - hw * 0.3, base - 58), P(260 + hw * 0.35, base - 36), P(260 + hw * 0.92, base - 70)], fill=GOLD + (255,), width=int(6 * k), joint="curve")
            colors = [RED, GOLD, (70, 150, 255), (255, 255, 255), (255, 120, 60)]
            for i in range(22):
                tier = rnd.choice(tiers)
                apex, base, hw, _ = tier
                y = rnd.uniform(apex + (base - apex) * 0.35, base - 18)
                half = hw * (y - apex) / (base - apex)
                x = 260 + rnd.uniform(-half * 0.8, half * 0.8)
                r = rnd.choice([11, 13, 15])
                col = colors[i % len(colors)]
                TREE_BAUBLES.append((x, y, col))
                d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=col + (255,))
                d.ellipse(((x - r * 0.5) * k, (y - r * 0.6) * k, (x - r * 0.1) * k, (y - r * 0.2) * k), fill=(255, 255, 255, 170))
            pts = []
            for i in range(10):
                ang = -math.pi / 2 + i * math.pi / 5
                rad = 52 if i % 2 == 0 else 22
                pts.append(P(260 + rad * math.cos(ang), 66 + rad * math.sin(ang)))
            d.polygon(pts, fill=GOLD + (255,))
        return ss_sprite(w, h, fn)
    return cached(("tree",), build)


def gift_sprite(color, size=170):
    def build():
        def fn(d, k):
            s = size
            d.rounded_rectangle((s * .10 * k, s * .38 * k, s * .90 * k, s * .94 * k), radius=int(8 * k), fill=color + (255,))
            d.rounded_rectangle((s * .06 * k, s * .28 * k, s * .94 * k, s * .46 * k), radius=int(8 * k), fill=lerp(color, WHITE, 0.15) + (255,))
            d.rectangle((s * .44 * k, s * .28 * k, s * .56 * k, s * .94 * k), fill=GOLD + (255,))
            d.ellipse((s * .22 * k, s * .08 * k, s * .50 * k, s * .30 * k), outline=GOLD + (255,), width=int(9 * k))
            d.ellipse((s * .50 * k, s * .08 * k, s * .78 * k, s * .30 * k), outline=GOLD + (255,), width=int(9 * k))
            d.ellipse((s * .44 * k, s * .22 * k, s * .56 * k, s * .34 * k), fill=GOLD + (255,))
        return ss_sprite(size, size, fn)
    return cached(("gift", color, size), build)


def bulb_sprite(color, level):
    def build():
        glow = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
        a = [0, 70, 130][level]
        ImageDraw.Draw(glow).ellipse((22, 26, 68, 72), fill=tuple(color) + (a,))
        glow = glow.filter(ImageFilter.GaussianBlur(10))
        bright = [0.55, 0.8, 1.0][level]
        col = tuple(int(c * bright + 255 * (bright - 0.8) * 0.3) if bright > 0.8 else int(c * bright) for c in color)
        col = tuple(min(255, c) for c in col)

        def fn(d, k):
            d.rectangle((38 * k, 14 * k, 52 * k, 28 * k), fill=(40, 60, 50, 255))
            d.ellipse((32 * k, 24 * k, 58 * k, 64 * k), fill=col + (255,))
            d.ellipse((38 * k, 30 * k, 44 * k, 40 * k), fill=(255, 255, 255, 190))
        body = ss_sprite(90, 90, fn)
        glow.alpha_composite(body)
        return glow
    return cached(("bulb", tuple(color), level), build)


def lights_wire():
    def build():
        def fn(d, k):
            pts = [(x * k, (22 + 34 * math.sin(math.pi * ((x % 216) / 216))) * k) for x in range(0, W + 8, 6)]
            d.line(pts, fill=(18, 40, 30, 255), width=int(5 * k), joint="curve")
        return ss_sprite(W, 110, fn, ss=2)
    return cached(("wire",), build)


def heart_sprite(size, color):
    def build():
        def fn(d, k):
            pts = []
            for i in range(60):
                t = i / 60 * 2 * math.pi
                x = 16 * math.sin(t) ** 3
                y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
                pts.append(((size / 2 + x * size / 36) * k, (size / 2 + y * size / 36 - size * .04) * k))
            d.polygon(pts, fill=color + (255,))
        return ss_sprite(size, size, fn)
    return cached(("heart", size, color), build)


def soft_dot(r, alpha):
    def build():
        im = Image.new("RGBA", (r * 4, r * 4), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((r, r, r * 3, r * 3), fill=(255, 255, 255, alpha))
        return im.filter(ImageFilter.GaussianBlur(max(1, r * 0.35)))
    return cached(("dot", r, alpha), build)


def confetti_sprite(color, angle):
    def build():
        im = Image.new("RGBA", (34, 34), (0, 0, 0, 0))
        ImageDraw.Draw(im).rectangle((12, 6, 22, 28), fill=tuple(color) + (255,))
        return im.rotate(angle, resample=Image.BICUBIC)
    return cached(("conf", tuple(color), angle), build)


def bokeh_sprite(r, color, alpha):
    def build():
        im = Image.new("RGBA", (r * 2 + 12, r * 2 + 12), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((6, 6, r * 2 + 6, r * 2 + 6), fill=tuple(color) + (alpha,),
                                   outline=tuple(color) + (min(255, int(alpha * 1.7)),), width=max(2, r // 10))
        return im.filter(ImageFilter.GaussianBlur(max(1.5, r * 0.06)))
    return cached(("bokeh", r, tuple(color), alpha), build)


def particles():
    """Returns (far, near). Far ones sit behind the subject, near ones pass in front, out of focus."""
    def build():
        rnd = random.Random(11)
        far, near = [], []
        decor = S["decor"]
        if decor == "christmas":
            for i in range(55):
                r = rnd.choice([3, 4, 5, 6])
                far.append(dict(spr=soft_dot(r, rnd.choice([150, 200, 235])), x=rnd.uniform(0, W), y=rnd.uniform(0, H + 60),
                                v=rnd.uniform(50, 120), amp=rnd.uniform(15, 40), ph=rnd.uniform(0, 6.28)))
            for i in range(9):
                r = rnd.randint(13, 20)
                near.append(dict(spr=soft_dot(r, 200), x=rnd.uniform(0, W), y=rnd.uniform(0, H + 100), v=rnd.uniform(230, 330),
                                 amp=rnd.uniform(30, 70), ph=rnd.uniform(0, 6.28)))
        elif decor == "confetti":
            cols = [GOLD, WHITE, (255, 90, 120), (90, 200, 255), (120, 230, 150)]
            for i in range(45):
                far.append(dict(spr=confetti_sprite(cols[i % len(cols)], rnd.choice([0, 30, 60, 90, 120, 150])), x=rnd.uniform(0, W),
                                y=rnd.uniform(0, H + 60), v=rnd.uniform(90, 200), amp=rnd.uniform(20, 55), ph=rnd.uniform(0, 6.28)))
        elif decor == "hearts":
            for i in range(20):
                sz = rnd.choice([34, 46, 60])
                far.append(dict(spr=heart_sprite(sz, rnd.choice([(255, 110, 150), (255, 170, 190), (230, 60, 100)])), x=rnd.uniform(0, W),
                                y=rnd.uniform(0, H + 80), v=-rnd.uniform(50, 110), amp=rnd.uniform(20, 50), ph=rnd.uniform(0, 6.28)))
        for i in range(5):  # big out-of-focus golden lights drifting in front of the lens
            r = rnd.randint(26, 54)
            near.append(dict(spr=bokeh_sprite(r, rnd.choice([GOLD, (255, 236, 190), (255, 160, 70)]), rnd.randint(26, 52)),
                             x=rnd.uniform(0, W), y=rnd.uniform(0, H + 100), v=-rnd.uniform(18, 46), amp=rnd.uniform(40, 90), ph=rnd.uniform(0, 6.28)))
        return far, near
    return cached(("parts", S["decor"]), build)


BW, BH = int(W * 1.3), int(H * 1.3)


def background():
    """Night-city backdrop: dark gradient, soft skyline and defocused lights. Bigger than the frame so the camera can drift."""
    def build():
        top = lerp(S["bg"][0], (0, 0, 0), 0.45)
        bot = lerp(S["bg"][1], (0, 0, 0), 0.55)
        img = gradient(top, bot, BW, BH).convert("RGBA")
        rnd = random.Random(21)
        warm = [(255, 196, 94), (255, 150, 60), (255, 236, 190), (255, 214, 140)]
        if S["decor"] == "christmas":
            warm += [(214, 40, 57), (90, 225, 130), (80, 170, 255)]
        glow = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((BW // 2 - 460, BH // 2 - 520, BW // 2 + 460, BH // 2 + 640), fill=lerp(top, WHITE, 0.18) + (110,))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
        # skyline silhouette
        sky = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        d = ImageDraw.Draw(sky)
        x = -20
        while x < BW:
            w = rnd.randint(70, 170)
            h = rnd.randint(260, 760)
            d.rectangle((x, BH - 300 - h, x + w, BH), fill=(3, 7, 6, 255))
            for wy in range(BH - 300 - h + 24, BH - 330, 38):
                for wx in range(x + 12, x + w - 14, 26):
                    if rnd.random() < 0.28:
                        d.rectangle((wx, wy, wx + 9, wy + 14), fill=(255, 200, 100, rnd.randint(70, 200)))
            x += w + rnd.randint(0, 14)
        img.alpha_composite(sky.filter(ImageFilter.GaussianBlur(2.2)))
        # defocused city lights (bokeh) and soft sky bokeh
        city = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        d = ImageDraw.Draw(city)
        for i in range(80):
            r = rnd.randint(14, 58)
            cx, cy = rnd.randint(0, BW), rnd.randint(BH - 1050, BH - 130)
            col = rnd.choice(warm)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col + (rnd.randint(30, 90),), outline=col + (rnd.randint(70, 150),), width=2)
        img.alpha_composite(city.filter(ImageFilter.GaussianBlur(5)))
        up = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        d = ImageDraw.Draw(up)
        for i in range(22):
            r = rnd.randint(45, 120)
            cx, cy = rnd.randint(0, BW), rnd.randint(0, BH - 900)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rnd.choice(warm) + (rnd.randint(14, 34),))
        img.alpha_composite(up.filter(ImageFilter.GaussianBlur(16)))
        return img.convert("RGB")
    return cached(("bg", S["decor"], S["bg"]), build)


# ---------- phone ----------
PX, PY, PW, PH, PM = 140, 500, 800, 1160, 60
CHAT_X, CHAT_Y, CHAT_W, CHAT_H = PX + 34, PY + 196, PW - 68, PH - 360


def phone_sprite():
    def build():
        w, h = PW + 2 * PM, PH + 2 * PM
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((PM, PM + 26, PM + PW, PM + PH + 26), radius=92, fill=(0, 0, 0, 150))
        sh = sh.filter(ImageFilter.GaussianBlur(26))

        def fn(d, k):
            o = PM * k
            d.rounded_rectangle((o, o, o + PW * k, o + PH * k), radius=92 * k, fill=(16, 18, 20, 255))
            d.rounded_rectangle((o, o, o + PW * k, o + PH * k), radius=92 * k, outline=GOLD + (150,), width=int(3 * k))
            d.rounded_rectangle((o + 14 * k, o + 14 * k, o + (PW - 14) * k, o + (PH - 14) * k), radius=80 * k, fill=(236, 229, 221, 255))
            d.rounded_rectangle((o + 14 * k, o + 14 * k, o + (PW - 14) * k, o + 190 * k), radius=80 * k, fill=BRAND + (255,))
            d.rectangle((o + 14 * k, o + 110 * k, o + (PW - 14) * k, o + 190 * k), fill=BRAND + (255,))
            d.rounded_rectangle((o + (PW / 2 - 78) * k, o + 24 * k, o + (PW / 2 + 78) * k, o + 52 * k), radius=14 * k, fill=(16, 18, 20, 255))
            # input bar
            by = PH - 128
            d.rounded_rectangle((o + 34 * k, o + by * k, o + (PW - 140) * k, o + (by + 84) * k), radius=42 * k, fill=WHITE + (255,))
            d.ellipse((o + (PW - 124) * k, o + by * k, o + (PW - 40) * k, o + (by + 84) * k), fill=WA + (255,))
            mx, my = o + (PW - 82) * k, o + (by + 42) * k
            d.rounded_rectangle((mx - 8 * k, my - 20 * k, mx + 8 * k, my + 8 * k), radius=8 * k, fill=WHITE + (255,))
            d.arc((mx - 16 * k, my - 10 * k, mx + 16 * k, my + 20 * k), 0, 180, fill=WHITE + (255,), width=int(4 * k))
            d.ellipse((o + 56 * k, o + (by + 26) * k, o + 88 * k, o + (by + 58) * k), outline=GREY + (255,), width=int(4 * k))
        body = ss_sprite(w, h, fn)
        sh.alpha_composite(body)
        d = ImageDraw.Draw(sh)
        d.text((PM + 60, PM + 36), "10:02", font=font(24), fill=WHITE, anchor="lm")
        d.text((PM + PW - 60, PM + 36), "5G  100%", font=font(22), fill=WHITE, anchor="rm")
        av = avatar_sprite(40, S["hat"])
        sh.paste(av, (PM + 40, PM + 100 - (av.height - 80)), av)
        d.text((PM + 140, PM + 122), "Neatnaija", font=font(42), fill=WHITE, anchor="lm")
        d.text((PM + 140, PM + 164), "online", font=font(26), fill=(190, 235, 205), anchor="lm")
        return sh
    return cached(("phone", S["hat"]), build)


def bubble_sprite(text, mine, name=None, stamp="10:02", maxw=560):
    def build():
        f = font(34)
        lines = wrap(text, f, maxw - 56)
        tw = max(_tmp.textlength(l, font=f) for l in lines)
        w = int(max(tw + 56, 210, (_tmp.textlength(name, font=font(26)) + 56) if name else 0))
        lh = 44
        h = int(len(lines) * lh + 40 + (34 if name else 0) + 30)
        ss = 3
        col = (220, 248, 198) if mine else WHITE
        im = Image.new("RGBA", ((w + 28) * ss, (h + 4) * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        x0 = 14
        d.rounded_rectangle((x0 * ss, 0, (x0 + w) * ss, h * ss), radius=26 * ss, fill=col + (255,))
        if mine:
            d.polygon([((x0 + w - 30) * ss, 0), ((x0 + w + 14) * ss, 0), ((x0 + w) * ss, 30 * ss)], fill=col + (255,))
        else:
            d.polygon([((x0 + 30) * ss, 0), (0, 0), (x0 * ss, 30 * ss)], fill=col + (255,))
        y = 22
        if name:
            d.text(((x0 + 28) * ss, (y + 14) * ss), name, font=font(26 * ss), fill=BRAND + (255,), anchor="lm")
            y += 34
        for i, l in enumerate(lines):
            d.text(((x0 + 28) * ss, (y + i * lh + 22) * ss), l, font=font(34 * ss), fill=INK + (255,), anchor="lm")
        sy = (h - 20) * ss
        d.text(((x0 + w - 24) * ss, sy), stamp, font=font(21 * ss), fill=(130, 140, 140, 255), anchor="rm")
        if mine:
            bx = (x0 + w - 24 - _tmp.textlength(stamp, font=font(21)) - 14)
            for off in (0, 9):
                d.line([((bx - 20 + off) * ss, (h - 19) * ss), ((bx - 14 + off) * ss, (h - 13) * ss), ((bx - 4 + off) * ss, (h - 26) * ss)],
                       fill=(53, 152, 219, 255), width=3 * ss, joint="curve")
        return im.resize((w + 28, h + 4), Image.LANCZOS)
    return cached(("bubble", text, mine, name, stamp, maxw), build)


def typing_sprite(active):
    def build():
        w, h = 170, 76

        def fn(d, k):
            d.rounded_rectangle((14 * k, 0, w * k, h * k), radius=30 * k, fill=WHITE + (255,))
            d.polygon([(44 * k, 0), (0, 0), (14 * k, 28 * k)], fill=WHITE + (255,))
            for i in range(3):
                cx = (54 + i * 40) * k
                cy = (h / 2 - (7 if i == active else 0)) * k
                c = (90, 100, 105, 255) if i == active else (170, 178, 180, 255)
                d.ellipse((cx - 9 * k, cy - 9 * k, cx + 9 * k, cy + 9 * k), fill=c)
        return ss_sprite(w, h, fn)
    return cached(("typing", active), build)


def route_sprite(delivered):
    def build():
        w, h = 700, 214

        def fn(d, k):
            d.rounded_rectangle((0, 0, w * k, h * k), radius=28 * k, fill=WHITE + (255,))
            d.rounded_rectangle((0, 0, w * k, h * k), radius=28 * k, outline=(205, 210, 212, 255), width=int(2 * k))
            ry = 150
            for x in range(70, 600, 26):
                d.rounded_rectangle((x * k, (ry - 3) * k, (x + 14) * k, (ry + 3) * k), radius=3 * k, fill=(190, 196, 198, 255))
            d.ellipse((46 * k, (ry - 24) * k, 94 * k, (ry + 24) * k), fill=BRAND + (255,))
            hx = 624
            d.polygon([(hx * k, (ry - 40) * k), ((hx + 36) * k, (ry - 8) * k), ((hx - 36) * k, (ry - 8) * k)], fill=(214, 70, 60, 255))
            d.rectangle(((hx - 26) * k, (ry - 8) * k, (hx + 26) * k, (ry + 26) * k), fill=(240, 190, 90, 255))
            d.rectangle(((hx - 7) * k, (ry + 4) * k, (hx + 7) * k, (ry + 26) * k), fill=(110, 70, 40, 255))
        im = ss_sprite(w, h, fn)
        d = ImageDraw.Draw(im)
        d.text((36, 44), "Delivered to your door" if delivered else "Neatnaija rider", font=font(34), fill=INK, anchor="lm")
        d.text((36, 90), "Clean clothes handed over" if delivered else "Arriving in about 8 minutes", font=font(26), fill=GREY, anchor="lm")
        if delivered:
            d.ellipse((w - 112, 20, w - 36, 96), fill=WA)
            d.line([(w - 94, 58), (w - 80, 74), (w - 54, 40)], fill=WHITE, width=9, joint="curve")
        return im
    return cached(("route", delivered), build)


def rider_sprite():
    def build():
        def fn(d, k):
            d.ellipse((2 * k, 2 * k, 50 * k, 50 * k), fill=WHITE + (255,))
            d.ellipse((8 * k, 8 * k, 44 * k, 44 * k), fill=WA + (255,))
            d.polygon([(18 * k, 20 * k), (34 * k, 26 * k), (18 * k, 32 * k)], fill=WHITE + (255,))
        return ss_sprite(52, 52, fn)
    return cached(("rider",), build)


def fbcard_sprite():
    def build():
        w, h = 880, 740
        btn = (0, 0)

        def fn(d, k):
            d.rounded_rectangle((0, 0, w * k, h * k), radius=40 * k, fill=WHITE + (255,))
        im = ss_sprite(w, h, fn)
        cover = gradient(BRAND, (12, 90, 40)).resize((w, 1)).resize((w, 250)) if False else None
        d = ImageDraw.Draw(im)
        cov = Image.new("RGB", (w, 250), BRAND)
        cd = ImageDraw.Draw(cov)
        for i in range(250):
            cd.line((0, i, w, i), fill=lerp((18, 120, 56), (10, 70, 36), i / 250))
        for i in range(18):
            r = random.Random(i)
            x, y, rr = r.randint(0, w), r.randint(0, 230), r.randint(8, 30)
            cd.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(34, 150, 74))
        mask = Image.new("L", (w, 250), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w, 330), radius=40, fill=255)
        im.paste(cov, (0, 0), mask)
        av = avatar_sprite(78, S["hat"])
        im.paste(av, (46, 170 - (av.height - 156) - 0), av)
        d.text((46 + 2 * 78 + 28, 300), "Neatnaija", font=font(58), fill=INK, anchor="lm")
        d.text((46 + 2 * 78 + 28, 358), "Laundry & Cleaning Service", font=font(30), fill=GREY, anchor="lm")
        d.line((46, 420, w - 46, 420), fill=(225, 228, 230), width=3)
        # buttons row
        by = 470
        d.rounded_rectangle((46, by, 236, by + 104), radius=26, fill=(228, 232, 235))
        d.text((141, by + 52), "Follow", font=font(34), fill=INK, anchor="mm")
        d.rounded_rectangle((254, by, 464, by + 104), radius=26, fill=(228, 232, 235))
        d.text((359, by + 52), "Message", font=font(34), fill=INK, anchor="mm")
        wb = button_sprite("WhatsApp", None, 370, 104)
        im.paste(wb, (484, by - 4), wb)
        bx, byc = 484 + 185, by + 52
        d.text((w // 2, 640), "Find the green WhatsApp button", font=font(32), fill=GREY, anchor="mm")
        return im, (bx, byc)
    return cached(("fbcard", S["hat"]), build)


# ======================================================================
# Scene drawing: everything below paints on a transparent 'subject' layer
# ======================================================================
def scene_chip(img, ps, alpha=1.0, y=190):
    put(img, chip_sprite(), W // 2, y, alpha=alpha)


def scene_intro(img, ps, t):
    scene_chip(img, ps, ease(ps / 0.4))
    g = S["greeting"]
    size = fit_size(g, 860, 112, serif=True)
    a = ease((ps - 0.15) / 0.5)
    put(img, text_sprite(g, size, GOLD, serif=True), W // 2, 335 + (1 - a) * 30, alpha=a)
    a = ease((ps - 0.5) / 0.5)
    hook = S["hooks"][TODAY.toordinal() % len(S["hooks"])]
    put(img, text_sprite(hook, 54, WHITE, max_w=900), W // 2, 470 + (1 - a) * 24, alpha=a)
    sc = back((ps - 0.2) / 0.8)
    if S["decor"] == "christmas":
        put(img, tree_sprite(), W // 2, 940, scale=0.86 * sc)
        if sc > 0.95:
            for i, (bx, by, col) in enumerate(TREE_BAUBLES):
                if math.sin(t * 3 + i * 1.3) > 0.55:
                    x = W // 2 + (bx - 260) * 0.86
                    y = 940 + (by - 360) * 0.86
                    sp = soft_dot(10, 190)
                    blit(img, sp, x - sp.width / 2, y - sp.height / 2)
    else:
        put(img, soft_dot(90, 90), W // 2, 930, scale=2.2 * sc)
        logo = ss_sprite(340, 340, lambda d, k: wa_logo(d, 170, 170, 150, k))
        put(img, logo, W // 2, 930, scale=sc * (1 + 0.03 * math.sin(t * 4)))
    a = ease((ps - 1.0) / 0.5)
    put(img, text_sprite("Book your laundry pickup", 62, WHITE), W // 2, 1345 + (1 - a) * 20, alpha=a)
    put(img, text_sprite("in 5 easy steps", 62, GOLD), W // 2, 1425 + (1 - a) * 20, alpha=a)
    a = ease((ps - 1.4) / 0.5)
    pulse = 1 + 0.035 * math.sin(t * 5)
    put(img, button_sprite("WhatsApp", "No app to download", 780, 190), W // 2, 1620, alpha=a, scale=pulse)


def scene_outro(img, ps, t):
    scene_chip(img, ps, ease(ps / 0.4), y=190)
    l1, l2 = S["outro"]
    a = ease((ps - 0.1) / 0.5)
    s1 = fit_size(l1, 960, 100, serif=True)
    s2 = fit_size(l2, 960, 100, serif=True)
    put(img, text_sprite(l1, s1, GOLD, serif=True), W // 2, 400 + (1 - a) * 28, alpha=a)
    put(img, text_sprite(l2, s2, WHITE, serif=True), W // 2, 520 + (1 - a) * 28, alpha=a)
    a = ease((ps - 0.4) / 0.5)
    put(img, text_sprite(S["offer"], 44, WHITE, max_w=1000), W // 2, 690 + (1 - a) * 20, alpha=a)
    if S["decor"] == "christmas":
        put(img, tree_sprite(), W // 2, 1010, scale=0.50 * back((ps - 0.2) / 0.6))
        put(img, gift_sprite(RED), 230, 1060, scale=1.0 * back((ps - 0.3) / 0.6))
        put(img, gift_sprite((40, 120, 220)), 850, 1070, scale=1.0 * back((ps - 0.4) / 0.6))
    a = ease((ps - 0.7) / 0.5)
    pulse = 1 + 0.04 * math.sin(t * 6)
    put(img, button_sprite("Chat on WhatsApp", SHOW_NUMBER, 900, 220), W // 2, 1370, alpha=a, scale=pulse)
    if LINK:
        put(img, text_sprite("Save this number and message us" if STORY else LINK, 46, GOLD), W // 2, 1545, alpha=a)
    put(img, text_sprite(SERVICES, 34, (215, 235, 222)), W // 2, 1650, alpha=a)
    put(img, text_sprite("Pickup  -  Wash  -  Delivery", 42, WHITE), W // 2, 1740, alpha=a)


def input_text(step, p):
    if step == 1:
        full, a, b = S["msg1"], 0.06, 0.46
    elif step == 2:
        full, a, b = "12 Allen Avenue, Ikeja. Tomorrow 10am", 0.06, 0.46
    else:
        return ""
    if p >= 0.5:
        return ""
    n = int(len(full) * max(0.0, min(1.0, (p - a) / (b - a))))
    return full[:n]


def _with_text(base, title, num, f):
    im = base.copy()
    d = ImageDraw.Draw(im)
    d.text((56, 57), num, font=font(54), fill=WHITE, anchor="mm")
    d.text((124, 56), title, font=f, fill=INK, anchor="lm")
    return im


def scene_step(img, step, ps, t):
    p = min(1.0, ps / STEP_S)
    scene_chip(img, ps, 1.0, y=170)
    a = ease(ps / 0.4)
    put(img, text_sprite(S["greeting"], 50, GOLD, serif=True), W // 2, 275, alpha=a)
    title = STEPS[step]
    f = font(48)
    tw = int(_tmp.textlength(title, font=f))
    pw, ph = tw + 190, 112

    def pill(d, k):
        d.rounded_rectangle((0, 0, pw * k, ph * k), radius=56 * k, fill=WHITE + (255,))
        d.ellipse((12 * k, 12 * k, (12 + 88) * k, (12 + 88) * k), fill=RED + (255,) if S["decor"] == "christmas" else BRAND + (255,))
    pl = cached(("pill", title, S["decor"]), lambda: ss_sprite(pw, ph, pill))
    pl = cached(("pill2", title, S["decor"]), lambda: _with_text(pl, title, str(step + 1), f))
    slide = ease(ps / 0.45)
    put(img, pl, W // 2 + (1 - slide) * 120, 392, alpha=slide)

    if step == 0:
        card, (bx, by) = fbcard_sprite()
        cx, cy = W // 2, 960
        put(img, card, cx, cy, alpha=ease(ps / 0.4), scale=0.98 + 0.02 * ease(ps / 0.6))
        if p > 0.45:
            q = (p - 0.45) / 0.5
            rx = cx - card.width // 2 + bx
            ry = cy - card.height // 2 + by
            for k in range(2):
                qq = max(0.0, q - k * 0.22)
                r = 30 + qq * 120
                al = int(200 * (1 - min(1, qq)))
                lay = Image.new("RGBA", (int(r * 2 + 10), int(r * 2 + 10)), (0, 0, 0, 0))
                ImageDraw.Draw(lay).ellipse((5, 5, r * 2 + 5, r * 2 + 5), outline=(255, 255, 255, al), width=8)
                blit(img, lay, rx - r - 5, ry - r - 5)
            dot = soft_dot(14, 230)
            blit(img, dot, rx - dot.width / 2 + 40, ry - dot.height / 2 + 40)
        put(img, text_sprite("Or tap the link in the caption", 40, WHITE), W // 2, 1420, alpha=ease((ps - 0.6) / 0.5))
        return

    put(img, phone_sprite(), PX + PW // 2, PY + PH // 2)

    def vis(appear_step, appear_p):
        if step > appear_step:
            return 1.0
        if step == appear_step:
            return ease((p - appear_p) / 0.12) if p >= appear_p else 0.0
        return 0.0

    items = []
    v = vis(1, 0.52)
    if v > 0:
        items.append(dict(spr=bubble_sprite(S["msg1"], True), mine=True, a=v))
    v = vis(2, 0.52)
    if v > 0:
        items.append(dict(spr=bubble_sprite("12 Allen Avenue, Ikeja. Tomorrow 10am", True, stamp="10:03"), mine=True, a=v))
    v = vis(3, 0.40)
    if v > 0:
        items.append(dict(spr=bubble_sprite(S["msg3"], False, name="Neatnaija", stamp="10:04"), mine=False, a=v))
    elif step == 3 and 0.04 <= p < 0.40:
        items.append(dict(spr=typing_sprite(int(t * 5) % 3), mine=False, a=ease((p - 0.04) / 0.08)))
    v = vis(3, 0.58)
    if v > 0:
        delivered = step == 4 and p > 0.62
        items.append(dict(spr=route_sprite(delivered), mine=False, a=v, route=True, pop=(back((p - 0.62) / 0.25) if (step == 4 and p > 0.62) else None)))
    v = vis(4, 0.34)
    if v > 0:
        items.append(dict(spr=bubble_sprite(S["msg4"], False, name="Neatnaija", stamp="10:20"), mine=False, a=v))
    elif step == 4 and 0.04 <= p < 0.34:
        items.append(dict(spr=typing_sprite(int(t * 5) % 3), mine=False, a=ease((p - 0.04) / 0.08)))

    gap = 22
    total = lambda n: sum(it["spr"].height for it in items[:n]) + gap * max(0, n - 1)
    n = len(items)
    off_now = max(0, total(n) - CHAT_H + 10)
    off_before = max(0, total(n - 1) - CHAT_H + 10) if n > 1 else 0
    last_a = items[-1]["a"] if items else 1
    scroll = off_before + (off_now - off_before) * ease(last_a)
    layer = Image.new("RGBA", (CHAT_W, CHAT_H), (0, 0, 0, 0))
    y = 6 - scroll
    for it in items:
        s_ = it["spr"]
        x = CHAT_W - s_.width if it["mine"] else 0
        if it.get("route"):
            x = (CHAT_W - s_.width) // 2
        rise = (1 - ease(it["a"])) * 26
        sp = s_
        if it.get("pop"):
            sc = 1 + 0.06 * math.sin(min(1, it["pop"]) * math.pi)
            sp = s_.resize((int(s_.width * sc), int(s_.height * sc)), Image.BICUBIC)
        if it["a"] < 0.99:
            al = sp.getchannel("A").point([int(i * it["a"]) for i in range(256)])
            sp = sp.copy()
            sp.putalpha(al)
        layer.paste(sp, (int(x - (sp.width - s_.width) / 2), int(y + rise - (sp.height - s_.height) / 2)), sp)
        if it.get("route") and it["a"] > 0.5:
            q = 1.0 if step == 4 else min(1.0, max(0.0, (p - 0.58) / 0.40))
            rx = 70 + q * (624 - 70 - 40)
            r = rider_sprite()
            layer.paste(r, (int(x + rx - 26), int(y + 150 - 26 + rise - 4)), r)
        y += s_.height + gap
    blit(img, layer, CHAT_X, CHAT_Y)

    txt = input_text(step, p)
    d = ImageDraw.Draw(img)
    if txt:
        shown = txt[-24:] + ("|" if int(t * 3) % 2 == 0 else "")
        d.text((PX + 100, PY + PH - 128 + 42), shown, font=font(30), fill=INK, anchor="lm")
    else:
        d.text((PX + 100, PY + PH - 128 + 42), "Message", font=font(30), fill=(165, 170, 172), anchor="lm")

    seg = 120
    x0 = (W - (seg * 5 + 14 * 4)) // 2
    for i in range(5):
        x = x0 + i * (seg + 14)
        d.rounded_rectangle((x, 1790, x + seg, 1802), radius=6, fill=lerp(S["bg"][1], WHITE, 0.25))
        fill = 1.0 if i < step else (p if i == step else 0)
        if fill > 0:
            d.rounded_rectangle((x, 1790, x + int(seg * fill), 1802), radius=6, fill=GOLD)
    if S["decor"] == "christmas":
        put(img, gift_sprite(RED, 150), 110, 1790)
        put(img, gift_sprite((40, 120, 220), 150), W - 110, 1796)


def scene_index(t):
    if t < INTRO_S:
        return 0, t
    st = t - INTRO_S
    if st < STEP_S * len(STEPS):
        i = int(st // STEP_S)
        return 1 + i, st - i * STEP_S
    return 1 + len(STEPS), st - STEP_S * len(STEPS)


def scene_len(scene):
    return INTRO_S if scene == 0 else (STEP_S if scene <= len(STEPS) else OUTRO_S)


def subject_layer(t, scene, ps):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if scene == 0:
        scene_intro(img, ps, t)
    elif scene <= len(STEPS):
        scene_step(img, scene - 1, ps, t)
    else:
        scene_outro(img, ps, t)
    if STORY:   # shrink the whole design into the area between y=270 and y=1540
        k = 0.71
        small = img.resize((int(W * k), int(H * k)), Image.LANCZOS)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out.alpha_composite(small, (int(W / 2 - small.width / 2), int(910 - 960 * k)))
        return out
    return img


# ======================================================================
# Virtual camera: dolly, orbit, handheld sway, rack focus, whip-pan, depth of field
# ======================================================================
CAM_F = 2200.0
PAN_T = 0.24


def sm(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def cam_params(t, scene, ps):
    dur = scene_len(scene)
    p = min(1.0, ps / dur)
    sway_x = 5 * math.sin(0.8 * t) + 3 * math.sin(2.1 * t + 1)
    sway_y = 6 * math.sin(0.6 * t + 2) + 3 * math.sin(1.7 * t)
    roll = 0.25 * math.sin(0.5 * t + 0.7)
    if scene == 0:       # opening: slow pull-back reveal
        scale, yaw, pitch = 1.06 - 0.04 * sm(p), -4 * (1 - sm(p)), 0.0
    elif scene <= len(STEPS):  # steps: push-in while orbiting around the subject, which stays centred and sharp
        k = scene - 1
        dirn = 1 if k % 2 == 0 else -1
        scale = 1.0 + 0.07 * sm(p)
        yaw = dirn * (-6 + 12 * sm(p))
        pitch = 2.5 * math.sin(math.pi * p)
    else:                # outro: gentle pull-back
        scale, yaw, pitch = 1.08 - 0.08 * sm(p), 4 * (1 - sm(p)), 0.0
    return dict(scale=scale, yaw=yaw, pitch=pitch, roll=roll, dx=sway_x, dy=sway_y)


def pan_dx(ps, dur, scene):
    """Whip-pan: content leaves to the left fast, the next scene arrives from the right and settles."""
    if scene > 0 and ps < PAN_T:
        q = max(0.0, ps / PAN_T)
        return W * 1.15 * (1 - q) ** 2.4
    if ps > dur - PAN_T:
        q = min(1.0, (ps - (dur - PAN_T)) / PAN_T)
        return -W * 1.15 * q ** 2.4
    return 0.0


def _coeffs(dst, src):
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float))


def cam_warp(layer_p, c, extra_dx, k=1.0):
    """layer_p is premultiplied (mode RGBa). Applies scale, yaw/pitch perspective, roll and shift."""
    cx, cy = W / 2, H / 2
    ya, pa, ra = math.radians(c["yaw"]), math.radians(c["pitch"]), math.radians(c["roll"])
    dst = []
    for x, y in [(-cx, -cy), (cx, -cy), (cx, cy), (-cx, cy)]:
        x1 = x * math.cos(ya)
        z1 = -x * math.sin(ya)
        y1 = y * math.cos(pa) - z1 * math.sin(pa)
        z2 = y * math.sin(pa) + z1 * math.cos(pa)
        pr = CAM_F / (CAM_F + z2)
        X, Y = x1 * pr * c["scale"], y1 * pr * c["scale"]
        dst.append(((cx + X * math.cos(ra) - Y * math.sin(ra) + c["dx"] + extra_dx) * k, (cy + X * math.sin(ra) + Y * math.cos(ra) + c["dy"]) * k))
    ow, oh = int(W * k), int(H * k)
    co = _coeffs(dst, [(0, 0), (ow, 0), (ow, oh), (0, oh)])
    return layer_p.transform((ow, oh), Image.PERSPECTIVE, tuple(co), Image.BICUBIC if k == 1.0 else Image.BILINEAR)


def subject_with_camera(layer, c, pans):
    lp = layer.convert("RGBa")
    if len(pans) == 1:
        return cam_warp(lp, c, pans[0]).convert("RGBA")
    half = lp.resize((W // 2, H // 2), Image.BILINEAR)
    acc = None
    for dx in pans:   # motion blur: average several positions inside the shutter time (half size: it is blurred anyway)
        a_ = np.asarray(cam_warp(half, c, dx, 0.5), dtype=np.float32)
        acc = a_ if acc is None else acc + a_
    acc /= len(pans)
    return Image.fromarray(acc.astype(np.uint8), "RGBa").resize((W, H), Image.BILINEAR).convert("RGBA")


def bg_frame(c, shift):
    z = 1.0 + (c["scale"] - 1.0) * 0.5
    cw, ch = W / z, H / z
    mx, my = (BW - cw) / 2 - 2, (BH - ch) / 2 - 2          # how far the window may slide without leaving the backdrop
    ox = max(-mx, min(mx, -shift * 0.35 - c["yaw"] * 6))
    oy = max(-my, min(my, -c["dy"] * 0.3 + c["pitch"] * 10))
    cx, cy = BW / 2 + ox, BH / 2 + oy
    return background().resize((W, H), Image.BILINEAR, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))


def draw_particles(img, plist, t, shift, factor):
    for p in plist:
        x = (p["x"] + p["amp"] * math.sin(p["ph"] + t * 0.9) - shift * factor) % (W + 160) - 80
        y = (p["y"] + p["v"] * t) % (H + 120) - 60
        s_ = p["spr"]
        blit(img, s_, x - s_.width / 2, y - s_.height / 2)


def lights_wire_wide():
    def build():
        def fn(d, k):
            pts = [((x + 200) * k, (22 + 34 * math.sin(math.pi * ((x % 216) / 216))) * k) for x in range(-200, W + 200, 6)]
            d.line(pts, fill=(14, 30, 24, 255), width=int(5 * k), joint="curve")
        return ss_sprite(W + 400, 110, fn, ss=2)
    return cached(("wire2",), build)


def draw_lights(img, t, shift):
    if S["decor"] != "christmas":
        return
    sh = max(-190, min(190, shift * 1.3))
    blit(img, lights_wire_wide(), -200 - sh, 0)
    cols = [RED, GOLD, (80, 170, 255), (90, 225, 130)]
    for i in range(-3, 19):
        x = 30 + i * 72
        y = 22 + 34 * math.sin(math.pi * ((x % 216) / 216))
        lvl = int(2.999 * (0.5 + 0.5 * math.sin(t * 2.6 + i * 1.9)))
        blit(img, bulb_sprite(cols[i % 4], lvl), x - 45 - sh, y - 6)


_post = {}


def post(img, t, idx):
    """Cinematic finish: vignette, travelling light sweep and fine film grain."""
    if not _post:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.414
        _post["vig"] = np.clip(1 - 0.55 * r ** 2.2, 0, 1)[..., None].astype(np.float32)
        _post["cmap"] = (xx / W * 0.55 + yy / H * 0.45).astype(np.float32)
        rng = np.random.default_rng(5)
        _post["noise"] = [rng.normal(0, 1.7, (H, W)).astype(np.float32) for _ in range(4)]
    arr = np.asarray(img, dtype=np.float32) * _post["vig"]
    pos = ((t * 0.14) % 1.7) - 0.35
    band = np.exp(-((_post["cmap"] - pos) / 0.07) ** 2) * 0.55
    arr += band[..., None] * np.array([44, 31, 10], np.float32)
    n = _post["noise"][idx % 4]
    arr += np.roll(n, (idx * 37) % H, axis=0)[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def render(t, idx):
    scene, ps = scene_index(t)
    dur = scene_len(scene)
    layer = subject_layer(t, scene, ps)
    if scene == 0 and ps < 1.0:   # rack focus: opens soft, pulls sharp
        layer = layer.filter(ImageFilter.GaussianBlur(14 * (1 - sm(ps / 1.0))))
    c = cam_params(t, scene, ps)
    main_pan = pan_dx(ps, dur, scene)
    if abs(main_pan) > 3:
        shutter = 0.5 / FPS
        smear = abs(pan_dx(ps + shutter / 2, dur, scene) - pan_dx(ps - shutter / 2, dur, scene))
        n = int(max(4, min(20, smear / 10)))
        pans = [pan_dx(ps + (k / (n - 1) - 0.5) * shutter, dur, scene) for k in range(n)]
    else:
        pans = [main_pan]
    sub = subject_with_camera(layer, c, pans)
    shift = c["dx"] + sum(pans) / len(pans)
    far, near = particles()
    img = bg_frame(c, shift)
    draw_particles(img, far, t, shift, 0.4)
    img.paste(sub, (0, 0), sub)
    draw_particles(img, near, t, shift, 1.8)
    draw_lights(img, t, shift)
    return post(img, t, idx)


# ======================================================================
# Music (made from scratch: public-domain carols, or an upbeat loop)
# ======================================================================
SR = 44100


def _add(buf, start, sig):
    i = int(start * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[:j - i]


def _bell(freq, dur, vel):
    n = int(SR * dur)
    t = np.arange(n) / SR
    env = np.exp(-t * 3.0) * (1 - np.exp(-t * 600))
    sig = np.sin(2 * np.pi * freq * t) + 0.45 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 4) + 0.22 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t * 8) + 0.10 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t * 14)
    return sig * env * vel


def _pad(freqs, dur, vel):
    n = int(SR * dur)
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.25) * np.exp(-t * 0.35) * np.minimum(1, (dur - t) / 0.25)
    sig = sum(np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2 * t) for f in freqs)
    return sig * env * vel


def _bass(freq, dur, vel):
    n = int(SR * dur)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 3.2) * (1 - np.exp(-t * 300)) * vel


def _jingle(rng, vel):
    n = int(SR * 0.16)
    t = np.arange(n) / SR
    sig = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in (3900, 4700, 5600, 6800))
    return sig * np.exp(-t * 30) * vel


NOTE = {"C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.0, "A4": 440.0, "B4": 493.88, "C5": 523.25,
        "F#4": 369.99}
CHORD = {"C": (130.81, 164.81, 196.0), "F": (174.61, 220.0, 261.63), "G": (196.0, 246.94, 293.66), "D": (146.83, 185.0, 220.0),
         "Am": (220.0, 261.63, 329.63)}
ROOT = {"C": 65.41, "F": 87.31, "G": 98.0, "D": 73.42, "Am": 110.0}

JINGLE = dict(bpm=132, beats=4, tune=[("E4", 1), ("E4", 1), ("E4", 2), ("E4", 1), ("E4", 1), ("E4", 2), ("E4", 1), ("G4", 1), ("C4", 1.5), ("D4", .5), ("E4", 4),
                                      ("F4", 1), ("F4", 1), ("F4", 1.5), ("F4", .5), ("F4", 1), ("E4", 1), ("E4", 1), ("E4", .5), ("E4", .5), ("E4", 1), ("D4", 1), ("D4", 1), ("E4", 1), ("D4", 2), ("G4", 2)],
              chords=["C", "C", "C", "C", "F", "C", "G", "G"])
WISH = dict(bpm=126, beats=3, tune=[("D4", 1), ("G4", 1), ("G4", .5), ("A4", .5), ("G4", .5), ("F#4", .5), ("E4", 1), ("E4", 1), ("E4", 1), ("A4", 1), ("A4", .5), ("B4", .5), ("A4", .5), ("G4", .5),
                                    ("F#4", 1), ("D4", 1), ("D4", 1), ("B4", 1), ("B4", .5), ("C5", .5), ("B4", .5), ("A4", .5), ("G4", 1), ("E4", 1), ("D4", .5), ("D4", .5), ("E4", 1), ("A4", 1), ("F#4", 1), ("G4", 3)],
            chords=["G", "G", "C", "D", "D", "G", "G", "D", "G"])


def make_christmas_music(path, seconds, which):
    spec = JINGLE if which == 0 else WISH
    beat = 60.0 / spec["bpm"]
    bpm_len = spec["beats"]
    rng = random.Random(9)
    buf = np.zeros(int(SR * seconds) + SR)
    tune_beats = sum(d for _, d in spec["tune"])
    lead_in = 0 if which == 0 else 0
    loop = 0
    while loop * tune_beats * beat < seconds:
        base = loop * tune_beats * beat
        pos = 0.0
        for name, d in spec["tune"]:
            st = base + pos * beat
            _add(buf, st, _bell(NOTE[name] * 2, min(2.5, d * beat + 0.6), 0.55))
            pos += d
        nmeas = int(math.ceil(tune_beats / bpm_len))
        for m in range(nmeas):
            ch = spec["chords"][m % len(spec["chords"])]
            st = base + m * bpm_len * beat
            _add(buf, st, _pad(CHORD[ch], bpm_len * beat, 0.07))
            _add(buf, st, _bass(ROOT[ch] * 2, beat * 1.8, 0.33))
            if bpm_len == 4:
                _add(buf, st + 2 * beat, _bass(ROOT[ch] * 2, beat * 1.8, 0.28))
        steps = int(tune_beats * 2)
        for k in range(steps):
            _add(buf, base + k * beat / 2, _jingle(rng, 0.075 if k % 2 == 0 else 0.045))
        loop += 1
    buf = buf[:int(SR * seconds)]
    return _finish(buf, path, seconds)


def make_upbeat_music(path, seconds):
    bpm = 108
    beat = 60.0 / bpm
    prog = ["Am", "F", "C", "G"]
    rng = random.Random(4)
    buf = np.zeros(int(SR * seconds) + SR)
    bars = int(seconds / (beat * 4)) + 1
    for m in range(bars):
        ch = prog[m % 4]
        st = m * 4 * beat
        _add(buf, st, _pad(CHORD[ch], 4 * beat, 0.08))
        for b in range(4):
            _add(buf, st + b * beat, _bass(ROOT[ch] * 2, beat * 0.9, 0.34))
        for k in range(8):
            f = CHORD[ch][k % 3] * 2
            _add(buf, st + k * beat / 2, _bell(f, 0.5, 0.20))
            if k % 2 == 1:
                _add(buf, st + k * beat / 2, _jingle(rng, 0.05))
    return _finish(buf[:int(SR * seconds)], path, seconds)


def _finish(buf, path, seconds):
    # a little echo for warmth
    for delay, gain in ((0.19, 0.22), (0.41, 0.12)):
        d = int(delay * SR)
        buf[d:] += buf[:-d] * gain
    fade = int(1.2 * SR)
    buf[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))
    buf[-fade:] *= np.linspace(1, 0, fade)
    peak = float(np.max(np.abs(buf))) or 1.0
    buf = buf / peak * 0.9
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32000).astype(np.int16).tobytes())


def make_music(path):
    if S["music"] == "christmas":
        make_christmas_music(path, TOTAL, TODAY.toordinal() % 2)
    else:
        make_upbeat_music(path, TOTAL)


# ======================================================================
# Main
# ======================================================================
def make_caption(path):
    """The Facebook post text that goes with today's video."""
    hook = S["hooks"][TODAY.toordinal() % len(S["hooks"])]
    lines = [hook, "", S["greeting"] + " " + S["offer"] + ".", "",
             "Book your laundry pickup on WhatsApp in 5 easy steps:",
             "1. Tap the WhatsApp button", "2. Say hello and ask for a pickup", "3. Send your address and time",
             "4. We come to your door", "5. Clean clothes come back to you", ""]
    if NUMBER:
        lines.append("Chat with us now: https://wa.me/" + NUMBER)
    lines += ["Laundry | House | Office | Sofa & Carpet cleaning", "", "#Neatnaija #LaundryPickup #LaundryService #CleaningService #Nigeria"]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def _render_bytes(i):
    return render(i / FPS, i).tobytes()


def main(out_path):
    global S, TODAY
    env_date = os.environ.get("VIDEO_DATE")
    TODAY = datetime.date.fromisoformat(env_date) if env_date else datetime.date.today()
    S = SEASONS[season_for(TODAY)]
    _cache.clear()

    print("WhatsApp number seen by the robot:", ("+" + NUMBER) if NUMBER else "NOT SET")
    stills = os.environ.get("STILLS")
    if stills:
        outdir = os.environ.get("STILLS_DIR", ".")
        os.makedirs(outdir, exist_ok=True)
        for sec in stills.split(","):
            render(float(sec), int(float(sec) * FPS)).save(os.path.join(outdir, "t%s.png" % sec))
        print("Stills saved for", season_for(TODAY))
        return

    work = tempfile.mkdtemp()
    silent = os.path.join(work, "silent.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-maxrate", "6M", "-bufsize", "12M",
           "-pix_fmt", "yuv420p", silent]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    import multiprocessing
    workers = max(1, os.cpu_count() or 1)
    background()  # build the shared backdrop once before the workers copy it
    ctx = multiprocessing.get_context("fork")
    with ctx.Pool(workers) as pool:
        for frame_bytes in pool.imap(_render_bytes, range(int(TOTAL * FPS)), chunksize=6):
            proc.stdin.write(frame_bytes)
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg failed")

    music = os.path.join(work, "music.wav")
    make_music(music)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", music, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", str(TOTAL), "-movflags", "+faststart", out_path], check=True)
    make_caption(os.path.splitext(out_path)[0] + ".txt")
    print("Video saved:", out_path, "| season:", season_for(TODAY), "| music:", S["music"], "| seconds:", round(TOTAL, 1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ad.mp4")
