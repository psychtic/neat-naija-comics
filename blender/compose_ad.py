"""Turns the rendered Blender pictures into the finished 15 s ad: captions, WhatsApp button, music and sound effects.
Usage: python3 blender/compose_ad.py frames_dir out.mp4"""
import sys, os, subprocess, pathlib
from PIL import Image, ImageDraw, ImageFont
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "doodle")); import synth_doodle
frames, out = sys.argv[1], sys.argv[2]
FONT = str(ROOT / "hardrops" / "fonts" / "Montserrat-Variable.ttf")
NUMBER = os.environ.get("WHATSAPP_DISPLAY", "+234 907 441 2554")
def font(sz):
    f = ImageFont.truetype(FONT, sz)
    try: f.set_variation_by_axes([900])
    except Exception: pass
    return f
W, H = 1080, 1920
tmp = pathlib.Path(out).parent / "ov"; tmp.mkdir(parents=True, exist_ok=True)
def text_png(name, lines, y, size, fill, stroke, strokew):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = font(size); yy = y
    for ln in lines:
        w = d.textlength(ln, font=f); d.text(((W - w) / 2 + 0, yy + 6), ln, font=f, fill=(0, 0, 0, 90), stroke_width=strokew, stroke_fill=(0, 0, 0, 90))
        d.text(((W - w) / 2, yy), ln, font=f, fill=fill, stroke_width=strokew, stroke_fill=stroke); yy += int(size * 1.12)
    p = tmp / (name + ".png"); im.save(p); return p
def end_png():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f1, f2, f3 = font(72), font(50), font(54)
    t = "Book your pickup"; d.text(((W - d.textlength(t, font=f1)) / 2, 1190), t, font=f1, fill=(0, 92, 40, 255))
    bw, bh = 700, 120; x0 = (W - bw) // 2; y0 = 1330
    d.rounded_rectangle((x0, y0 + 10, x0 + bw, y0 + bh + 10), 60, fill=(14, 122, 64, 255)); d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 60, fill=(37, 211, 102, 255))
    t = "CHAT ON WHATSAPP"; d.text(((W - d.textlength(t, font=f2)) / 2, y0 + 30), t, font=f2, fill=(255, 255, 255, 255))
    d.text(((W - d.textlength(NUMBER, font=f3)) / 2, 1500), NUMBER, font=f3, fill=(0, 92, 40, 255))
    p = tmp / "end.png"; im.save(p); return p
white, gdark = (255, 255, 255, 255), (6, 70, 34, 255)
items = [(text_png("c1", ["Dirty laundry", "piling up?"], 1250, 96, white, gdark, 8), .4, 4.0),
         (text_png("c2", ["We pick it up.", "We wash it."], 1250, 96, white, gdark, 8), 4.4, 8.2),
         (text_png("c3", ["Fresh. Folded.", "Delivered."], 1250, 96, white, gdark, 8), 8.5, 11.8),
         (end_png(), 12.4, 15.0)]
hits = [{"t": .3, "type": "whoosh"}, {"t": 1.0, "type": "swish"}, {"t": 2.4, "type": "swish"}, {"t": 4.1, "type": "whoosh"}, {"t": 4.5, "type": "spray"}, {"t": 5.3, "type": "pop"}, {"t": 6.0, "type": "pop2"}, {"t": 6.8, "type": "pop"}, {"t": 7.5, "type": "pop2"},
        {"t": 8.35, "type": "whoosh"}, {"t": 8.5, "type": "poof"}, {"t": 9.0, "type": "ding"}, {"t": 9.7, "type": "ding"}, {"t": 12.0, "type": "whoosh"}, {"t": 12.3, "type": "tada"}, {"t": 12.5, "type": "cheer"}]
wav = str(pathlib.Path(out).parent / "a.wav"); synth_doodle.make_audio(hits, 15.0, wav, mood="warm", bpm=96, seed=21)
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(frames, "f%03d.png")]
for p, a, b in items: cmd += ["-loop", "1", "-t", "15", "-i", str(p)]
cmd += ["-i", wav]
fc = []; last = "0:v"
for i, (p, a, b) in enumerate(items):
    fc.append(f"[{i+1}:v]format=rgba,fade=t=in:st={a}:d=0.3:alpha=1,fade=t=out:st={b-0.3}:d=0.3:alpha=1[o{i}]")
    fc.append(f"[{last}][o{i}]overlay=0:0:format=auto[v{i}]"); last = f"v{i}"
cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", f"{len(items)+1}:a", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", "15", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True); print("done", out)
