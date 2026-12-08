"""Creative brain of the hard-drops ad robot.

It holds the copy bank (hooks, payoffs, CTAs), the colour palettes, and `compose()`, which turns a set of
"genes" (hook type, body layout, palette, CTA, tempo) into a frame-exact timeline of scenes and sound hits.
The learning loop (learn.py) decides WHICH genes to try; this file decides what each gene looks like.
"""
import datetime, json, os, random, re, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "brand.json"), encoding="utf-8") as fh:
    BRAND = json.load(fh)

PALETTES = {
    "neon":      {"dark": "#000000", "dark2": "#0a0a0a", "acc": "#19e68c", "light": "#ffffff", "stamp": "#ff2b4a", "stamp_text": "#ffffff"},
    "gold":      {"dark": "#050505", "dark2": "#0d0b05", "acc": "#ffc928", "light": "#ffffff", "stamp": "#19e68c", "stamp_text": "#000000"},
    "deepgreen": {"dark": "#042a1d", "dark2": "#06331f", "acc": "#19e68c", "light": "#f4fff9", "stamp": "#ffc928", "stamp_text": "#000000"},
    "sunrise":   {"dark": "#0b0b0b", "dark2": "#141010", "acc": "#ff7a1a", "light": "#fff7ee", "stamp": "#19e68c", "stamp_text": "#000000"},
}

GENE_OPTIONS = {
    "hook": ["pain", "price", "time", "convenience", "season", "case", "compare", "myth"],
    "body": ["A", "B", "C", "D"],
    "palette": list(PALETTES),
    "cta": ["chat", "book", "send"],
    "bpm": [120, 140],
}

CTA_LABELS = {"chat": "CHAT ON WHATSAPP", "book": "BOOK PICKUP NOW", "send": 'SEND "PICKUP"'}


def _price(name):
    for n, p in BRAND["prices"]:
        if n == name:
            return p
    return BRAND["from_price"]


# (line1, line2, turn1, turn2)  -- line1/line2 are the two fast cuts, turn1/turn2 the big colour flip
HOOKS = {
    "pain": [("DIRTY", "CLOTHES?", "NOT YOUR", "PROBLEM."),
             ("PILING UP", "LAUNDRY?", "WE'LL TAKE", "IT."),
             ("TIRED OF", "WASHING?", "LET US", "DO IT.")],
    "price": [("SHIRT", _price("SHIRT") + ".", "YES,", "REALLY."),
              ("LAUNDRY", "FROM " + BRAND["from_price"] + ".", "NO", "STRESS.")],
    "time": [("NO TIME", "TO WASH?", "WE GOT", "YOU."),
             ("BUSY", "WEEK?", "SKIP THE", "LAUNDRY.")],
    "convenience": [("WE COME", "TO YOU.", "PICKUP.", "DELIVERY."),
                    ("DON'T LEAVE", "THE HOUSE.", "WE COME", "TO YOU.")],
    # the three non-explainer formats (see compose): each is a different kind of marketing animation
    "case": [("QUICK", "CASE STUDY.", "ONE ORDER.", "NO STRESS."),
             ("CASE", "STUDY.", "BUSY WEEK.", "SOLVED."),
             ("HOW ONE", "ORDER WORKS.", "START TO", "FINISH.")],
    "compare": [("WASH IT", "YOURSELF?", "OR LET", "US."),
                ("YOU VS", "THE LAUNDRY.", "WE'LL", "WIN IT.")],
    "myth": [("3 LAUNDRY", "MYTHS.", "BUSTED.", "FAST."),
             ("LAUNDRY", "MYTHS?", "LET'S", "BUST THEM.")],
}
NEW_FORMATS = ("case", "compare", "myth")
PAIN_ROWS = [("HAND WASH", "HOURS"), ("RAIN + DRYING", "STRESS"), ("IRONING", "MORE HOURS"),
             ("THE SHOP RUN", "TRAFFIC"), ("SUNDAY NIGHT", "PANIC")]
MYTHS = [("TOO<br>PRICEY.", "FROM<br>{from_price}."), ("TOO<br>FAR.", "WE COME<br>TO YOU."), ("TOO MUCH<br>HASSLE.", "ONE<br>MESSAGE.")]


def _money(n):
    return "\u20a6{:,}".format(n)


def _plural(name, n):
    return name if n == 1 else name + "S"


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


def season_hooks(d):
    s = season_for(d)
    yr = d.year + 1 if d.month == 12 else d.year
    table = {
        "christmas": ([("CHRISTMAS", "OUTFIT?", "FRESH.", "PRESSED."), ("OWAMBE", "SEASON?", "LOOK", "SHARP."),
                       ("DETTY", "DECEMBER?", "CLEAN CLOTHES", "FIRST.")], ("LOOK", "SHARP", "THIS XMAS.")),
        "newyear": ([("NEW YEAR.", "NEW FIT.", "START", "FRESH."), (str(yr), "LOADING.", "CLEAN CLOTHES", "FIRST.")],
                    ("START", "FRESH", "THIS YEAR.")),
        "valentine": ([("DATE", "NIGHT?", "LOOK", "SHARP."), ("DRESS", "TO IMPRESS.", "WE'LL HANDLE", "THE REST.")],
                      ("LOOK", "SHARP", "TONIGHT.")),
        "independence": ([("NAIJA", "PRIDE.", "LOOK", "SHARP."), ("PROUDLY", "NAIJA.", "FRESH.", "PRESSED.")],
                         ("LOOK", "SHARP", "NAIJA.")),
        "harmattan": ([("DUSTY", "CLOTHES?", "HARMATTAN", "IS HERE."), ("HARMATTAN", "DUST?", "WE'LL", "CLEAN IT.")],
                      ("STAY", "FRESH", "ALL SEASON.")),
        "rainy": ([("RAINY", "SEASON?", "NO SUN.", "NO STRESS."), ("LAUNDRY", "PILING UP?", "WE'LL", "HANDLE IT.")],
                  ("STAY", "FRESH", "ALL SEASON.")),
    }
    wd = {0: ("MONDAY", "SHIRTS?", "WE'LL", "SORT THEM."), 4: ("WEEKEND", "OUTFIT?", "FRESH.", "PRESSED."),
          5: ("OWAMBE", "TODAY?", "LOOK", "SHARP."), 6: ("CHURCH", "CLOTHES?", "FRESH.", "PRESSED.")}
    if s in table:
        return table[s]
    day = wd.get(d.weekday(), ("MID-WEEK", "LAUNDRY?", "WE'LL", "TAKE IT."))
    return [day], ("LOOK", "SHARP", "EVERY DAY.")


TYPING_HEADERS = [("ORDER IN", "ONE MESSAGE."), ("BOOKING IS", "ONE MESSAGE."), ("ORDER IN", "ONE TEXT.")]
TYPING_WORDS = ["PICKUP", "HI", "LAUNDRY"]


def all_variants(hook, d):
    return season_hooks(d)[0] if hook == "season" else HOOKS[hook]


def pick_variant(hook, d, recent, rng):
    """Index of a copy variant for this hook, avoiding ones used recently."""
    options = all_variants(hook, d)
    used = {r for r in recent if r.startswith(hook + ":")}
    fresh = [i for i in range(len(options)) if "%s:%d:%s" % (hook, i, "|".join(options[i])) not in used]
    i = rng.choice(fresh or list(range(len(options))))
    return i, "%s:%d:%s" % (hook, i, "|".join(options[i]))


def _acc_punct(s):
    if s and s[-1] in "?.!":
        return s[:-1] + '<span class="a">' + s[-1] + "</span>"
    return s


def _esc(s):
    return s.replace("&", "&amp;")


def format_number(n):
    n = "".join(ch for ch in n if ch.isdigit())
    if len(n) == 13 and n.startswith("234"):
        return "+%s %s<br>%s %s" % (n[:3], n[3:6], n[6:9], n[9:])
    return "+" + n


def compose(genes, variant_idx, date, rng):
    bpm = genes["bpm"]
    B = 60.0 / bpm
    total_beats = int(round(15.0 / B))
    hooks = all_variants(genes["hook"], date)
    w1, w2, t1, t2 = hooks[variant_idx % len(hooks)]
    payoff = season_hooks(date)[1]
    season = season_for(date)
    tl = {"bpm": bpm, "palette": PALETTES[genes["palette"]], "texts": [], "bg": [], "nums": [], "stripes": [], "hits": [],
          "rows": None, "stamp": None, "typing": None, "cta": None, "marquee": None, "energy": [],
          "mood": "festive" if (genes["hook"] == "season" and season not in ("everyday", "rainy", "harmattan")) else "dark"}

    def bg(b0, b1, key): tl["bg"].append([b0 * B, b1 * B, key])
    def tx(b0, b1, html, size, color, y): tl["texts"].append({"t0": b0 * B, "t1": b1 * B, "html": html, "size": size, "color": color, "y": y})
    def hit(b, typ, shake, flash=0.0, **kw):
        d = {"t": round(b * B, 3), "type": typ, "shake": shake, "flash": flash}
        d.update(kw)
        tl["hits"].append(d)

    # ---- HOOK (4 beats): two fast cuts, then a colour flip with the first drop
    c = 0.0
    bg(0, 1, "dark"); tx(0, 1, _esc(w1), 330, "light", 820); hit(0, "thud", 1.0, .5)
    bg(1, 2, "dark"); tx(1, 2, _acc_punct(_esc(w2)), 200, "light", 820); hit(1, "thud", 1.0, .5)
    bg(2, 4, "acc"); tx(2, 4, _esc(t1) + ("<br>" + _esc(t2) if t2 else ""), 300, "dark", 520); hit(2, "drop", 1.5, .9)
    c = 4.0
    energy_start = c

    # ---- body scenes (every body option is 11 beats long)
    def steps(c):
        spec = [("PICK UP.", "dark", "light", 320), ("WASH.", "acc", "dark", 360), ("FOLD.", "light", "dark", 360), ("DELIVER.", "dark", "acc", 320)]
        sh = [1.0, 1.0, 1.1, 1.2]; fl = [.6, .6, .6, .7]
        for i, (word, bgk, col, size) in enumerate(spec):
            bg(c + i, c + i + 1, bgk)
            tx(c + i, c + i + 1, '<span style="font-size:.5em">WE</span><br>' + word, size, col, 640)
            tl["nums"].append({"t0": (c + i) * B, "t1": (c + i + 1) * B, "text": "0%d" % (i + 1), "bg": bgk})
            hit(c + i, "thud", sh[i], fl[i], stab=True)
        tl["stripes"].append([c * B, (c + 4) * B])
        return c + 4

    def services(c):
        pool = BRAND["services"][:]
        chosen = rng.sample(pool, 4)
        order = [("dark", "light"), ("acc", "dark"), ("light", "dark"), ("dark", "acc")]
        for i, name in enumerate(chosen):
            bgk, col = order[i]
            words = _esc(name).replace(" ", "<br>") + "."
            lines = words.count("<br>") + 1
            tx(c + i, c + i + 1, '<span style="font-size:.5em">WE DO</span><br>' + words, 300, col, 640 if lines == 1 else 500)
            bg(c + i, c + i + 1, bgk)
            tl["nums"].append({"t0": (c + i) * B, "t1": (c + i + 1) * B, "text": "0%d" % (i + 1), "bg": bgk})
            hit(c + i, "thud", 1.0 + .05 * i, .6, stab=True)
        tl["stripes"].append([c * B, (c + 4) * B])
        return c + 4

    def promise(c):
        bg(c, c + 1, "dark"); tx(c, c + 1, "PICKUP.", 300, "light", 820); hit(c, "thud", 1.0, .6)
        bg(c + 1, c + 2, "acc"); tx(c + 1, c + 2, "DELIVERY.", 260, "dark", 820); hit(c + 1, "thud", 1.1, .6)
        bg(c + 2, c + 3, "light"); tx(c + 2, c + 3, "DONE.", 400, "dark", 820); hit(c + 2, "drop", 1.5, .9, riser=.45)
        return c + 3

    def prices(c):
        names = [n for n, _ in BRAND["prices"]]
        others = [n for n in names if n != "SHIRT"]
        rows_n = ["SHIRT"] + rng.sample(others, 3)
        items = [{"l": n, "p": _price(n)} for n in rows_n]
        bg(c, c + 7, "dark2")
        tx(c, c + 7, 'PRICES?<br><span class="a">EASY.</span>', 140, "light", 215); hit(c, "thud", .9, .5)
        times = [(c + 1 + i) * B for i in range(4)]
        for i in range(4):
            hit(c + 1 + i, "thud", .8, 0.0)
        tl["rows"] = {"items": items, "times": times, "t1": (c + 7) * B}
        tl["stamp"] = {"t0": (c + 5.2) * B, "t1": (c + 7) * B, "text": "FROM " + BRAND["from_price"]}
        hit(c + 5.2, "drop", 1.6, .9)
        return c + 7

    def case_study(c):
        """A sample order built from the real price list. It is labelled EXAMPLE, never a made-up customer."""
        pool = [(n, int(re.sub(r"\D", "", p))) for n, p in BRAND["prices"]]
        picks = rng.sample(pool, 3)
        rows_, total, parts = [], 0, []
        for n, price in picks:
            cnt = rng.randint(3, 10) if price <= 800 else rng.randint(1, 4)
            line = "%d %s" % (cnt, _plural(n, cnt))
            rows_.append({"l": line, "p": _money(cnt * price)})
            total += cnt * price
            parts.append("%s %s" % (line.lower(), _money(cnt * price)))
        tl["caption_extra"] = "Example order at our listed prices: " + ", ".join(parts) + ". Total " + _money(total) + "."
        # the problem (3 beats)
        bg(c, c + 1, "dark"); tx(c, c + 1, "THE<br>PROBLEM.", 300, "light", 820); hit(c, "thud", 1.0, .6)
        bg(c + 1, c + 3, "light"); tx(c + 1, c + 3, "PILING UP<br>& NO TIME.", 230, "dark", 760); hit(c + 1, "drop", 1.4, .8)
        c += 3
        # the fix (3 beats)
        bg(c, c + 1, "dark"); tx(c, c + 1, "THE FIX.", 300, "light", 820); hit(c, "thud", 1.0, .6)
        bg(c + 1, c + 3, "acc"); tx(c + 1, c + 3, "ONE<br>WHATSAPP.", 320, "dark", 700); hit(c + 1, "drop", 1.5, .9, riser=.4)
        c += 3
        # the bill (7 beats)
        bg(c, c + 7, "dark2")
        tx(c, c + 7, 'SAMPLE<br><span class="a">ORDER.</span>', 140, "light", 215); hit(c, "thud", .9, .5)
        for i in range(3):
            hit(c + 1 + i, "thud", .8, 0.0)
        tl["rows"] = {"items": rows_, "times": [(c + 1 + i) * B for i in range(3)], "t1": (c + 7) * B}
        tl["stamp"] = {"t0": (c + 4.6) * B, "t1": (c + 7) * B, "text": "TOTAL " + _money(total)}
        hit(c + 4.6, "drop", 1.6, .9)
        tl["stripes"].append([c * B, (c + 3) * B])
        c += 7
        # the result (3 beats)
        for i, (word, bgk, col) in enumerate([("FRESH.", "dark", "light"), ("PRESSED.", "acc", "dark"), ("DELIVERED.", "light", "dark")]):
            bg(c + i, c + i + 1, bgk); tx(c + i, c + i + 1, word, 340, col, 820)
            hit(c + i, "drop" if i == 2 else "thud", 1.5 if i == 2 else 1.0, .9 if i == 2 else .6, **({"riser": .45} if i == 2 else {}))
        return c + 3

    def compare_rows(c):
        rows_ = [{"l": a, "p": b} for a, b in rng.sample(PAIN_ROWS, 3)] + [{"l": "NEATNAIJA", "p": "1 MESSAGE"}]
        bg(c, c + 7, "dark2")
        tx(c, c + 7, 'WASH DAY:<br><span class="a">YOU VS US.</span>', 130, "light", 215); hit(c, "thud", .9, .5)
        for i in range(4):
            hit(c + 1 + i, "thud" if i < 3 else "drop", .8 if i < 3 else 1.4, 0.0 if i < 3 else .8)
        tl["rows"] = {"items": rows_, "times": [(c + 1 + i) * B for i in range(4)], "t1": (c + 7) * B}
        tl["stamp"] = {"t0": (c + 5.2) * B, "t1": (c + 7) * B, "text": "WE GOT IT."}
        hit(c + 5.2, "drop", 1.6, .9)
        return c + 7

    def myths(c):
        for myth, fact in MYTHS:
            bg(c, c + 1, "dark"); tx(c, c + 1, '<span style="font-size:.4em" class="a">MYTH:</span><br>' + myth, 260, "light", 640)
            hit(c, "thud", 1.0, .6)
            bg(c + 1, c + 3, "acc")
            tx(c + 1, c + 3, '<span style="font-size:.4em">FACT:</span><br>' + fact.replace("{from_price}", BRAND["from_price"]), 260, "dark", 640)
            hit(c + 1, "drop", 1.5, .9)
            c += 3
        tl["stripes"].append([(c - 9) * B, c * B])
        return c

    layouts = {"A": [steps, prices], "B": [services, prices], "C": [steps, services, promise], "D": [prices, steps]}
    fmt = genes["hook"]
    if fmt == "case":
        body_fns, has_typing = [case_study], False
    elif fmt == "compare":
        body_fns, has_typing = [compare_rows, promise], True
    elif fmt == "myth":
        body_fns, has_typing = [myths], True
    else:
        body_fns, has_typing = layouts[genes["body"]], True
    for fn in body_fns:
        c = fn(c)

    # ---- typing scene (6 beats): quiet moment, then the "send" and a drop
    typing_start = c
    if has_typing:
        hdr1, hdr2 = rng.choice(TYPING_HEADERS)
        word = rng.choice(TYPING_WORDS)
        bg(c, c + 4.2, "dark")
        tx(c, c + 4.2, _esc(hdr1) + '<br><span class="a">' + _esc(hdr2) + "</span>", 130, "light", 330); hit(c, "thud", 1.0, .6)
        step = min(.12, 1.4 * B / len(word))
        type0 = (c + 2.0) * B
        tl["typing"] = {"t0": (c + 1.6) * B, "t1": (c + 3.5) * B, "word": word, "type0": type0, "step": step,
                        "send0": (c + 3.5) * B, "send1": (c + 4.2) * B}
        hit(c + 1.6, "pop", .3)
        for i in range(len(word)):
            tl["hits"].append({"t": round(type0 + i * step, 3), "type": "tick", "shake": .12, "flash": 0.0})
        hit(c + 3.5, "whoosh", 0.0)
        bg(c + 4.2, c + 6, "acc"); tx(c + 4.2, c + 6, "THAT'S<br>IT.", 420, "dark", 430); hit(c + 4.2, "drop", 1.5, .9, riser=.55)
        energy_end_1 = typing_start
        c += 6
    else:
        energy_end_1 = c

    # ---- payoff (3 beats)
    p1, p2, tag = payoff
    payoff_start = c
    bg(c, c + 3, "light")
    tx(c, c + 3, _esc(p1) + "<br>" + _esc(p2), 330, "dark", 330)
    tx(c + 1, c + 3, '<span style="background:var(--acc);padding:0 24px">' + _esc(tag) + "</span>", 150, "dark", 1120)
    hit(c, "drop", 1.6, 1.0, riser=.5, bells=(tl["mood"] == "festive")); hit(c + 1, "thud", 1.1, .6)
    c += 3

    # ---- CTA (fills the rest)
    end = float(total_beats)
    n = end - c
    bg(c, end, "dark")
    tx(c, end, "NEAT<br>NAIJA", 330, "acc", 300)
    tl["cta"] = {"t0": (c + 1.2) * B, "t1": end * B, "label": CTA_LABELS[genes["cta"]]}
    number = os.environ.get("WHATSAPP_NUMBER", "").strip() or BRAND["number_default"]
    tx(c + 2.4, end, format_number(number), 130, "light", 1250)
    hit(c, "drop", 1.7, 1.0, riser=.8)
    hit(c + 1.2, "thud", 1.0, .5); hit(c + 2.4, "thud", .9, .4)
    p = c + 3.8
    while p < end - 2.2:
        hit(p, "pulse", .25); p += 2.0
    hit(end - 1.2, "thud", 1.0, 0.0, bells=(tl["mood"] == "festive"))
    tl["marquee"] = {"t0": energy_start * B, "t1": end * B - .1,
                     "text": "NEATNAIJA  ✦  LAUNDRY  ✦  PICKUP  ✦  DELIVERY  ✦  "}
    tl["energy"] = [[energy_start * B, energy_end_1 * B], [payoff_start * B, end * B - .1]]
    tl["total"] = end * B
    tl["variant"] = [w1, w2, t1, t2]
    return tl


def tracking_code(d):
    return "D%02d%02d" % (d.month, d.day)


def caption(genes, variant, date, number, code, extra=None):
    w1, w2, t1, t2 = variant
    wa = "https://wa.me/" + number + "?text=" + urllib.parse.quote("Hi Neatnaija, I need a laundry pickup please. (Ad code %s)" % code)
    price_line = " | ".join("%s %s" % (n.title(), p) for n, p in BRAND["prices"][:4])
    lines = ["%s %s %s %s" % (w1, w2, t1, t2), "", "Laundry pickup and delivery, straight to your door.", "",
             *([extra, ""] if extra else []),
             "Prices: " + price_line, "Also: " + ", ".join(s.title() for s in BRAND["services"]), "",
             "Chat with us now: " + wa, "", BRAND["hashtags"]]
    return "\n".join(lines)
