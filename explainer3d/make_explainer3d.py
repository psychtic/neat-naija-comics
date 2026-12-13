"""Renders the 15-second three.js explainer (mobile laundry: pickup -> wash -> dispatch delivery) to MP4 with sound.
Needs: playwright+chromium, ffmpeg, numpy/scipy. Output: out/explainer3d.mp4"""
import os, sys, json, subprocess, threading, http.server, socketserver, functools, pathlib
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "doodle"))
import synth_doodle
FPS, DUR = 24, 15.0
OUT = pathlib.Path(os.environ.get("OUT_DIR", HERE / "out")); OUT.mkdir(parents=True, exist_ok=True)
PORT = 8765
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
H.log_message = lambda *a, **k: None
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
silent, wav, final = OUT / "silent.mp4", OUT / "a.wav", OUT / "explainer3d.mp4"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    pg.goto(f"http://127.0.0.1:{PORT}/explainer3d/explainer.html"); pg.wait_for_function("window.READY", timeout=60000)
    hits = pg.evaluate("window.HITS")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    n = int(DUR * FPS)
    for i in range(n):
        pg.evaluate("t=>window.renderAt(t)", i / FPS)
        ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
        if i % 48 == 0: print("frame", i, "/", n, flush=True)
    ff.stdin.close(); ff.wait(); b.close()
synth_doodle.make_audio(hits, DUR, str(wav), mood="bouncy", bpm=112, seed=11)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(final)], check=True)
print("done", final)
