"""Send today's ad to Telegram and wait for a veto before it is posted.

Usage: python veto_telegram.py ad.mp4 ad.txt [minutes]

Tap "Cancel post" (or type /stop) in the Telegram chat -> approved=false, nothing is posted.
Tap "Post now" -> approved=true straight away.
Do nothing -> approved=true when the waiting time is over.
If Telegram cannot be reached or is not set up, the answer is approved=false (safe side).
The answer is written to the GitHub step output as "approved=true" or "approved=false".
"""
import json, os, sys, time, uuid
import urllib.error, urllib.parse, urllib.request

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
BASE = (os.environ.get("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")


def answer(ok, why):
    print("RESULT:", "approved" if ok else "NOT approved", "-", why)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write("approved=" + ("true" if ok else "false") + "\n")
    raise SystemExit(0)


def call(method, fields=None, file=None, timeout=60):
    url = BASE + "/bot" + TOKEN + "/" + method
    if file:
        boundary = uuid.uuid4().hex
        parts = []
        for k, v in (fields or {}).items():
            parts.append(("--" + boundary + '\r\nContent-Disposition: form-data; name="' + k + '"\r\n\r\n' + str(v) + "\r\n").encode())
        with open(file[1], "rb") as fh:
            data = fh.read()
        parts.append(("--" + boundary + '\r\nContent-Disposition: form-data; name="' + file[0] + '"; filename="ad.mp4"\r\nContent-Type: video/mp4\r\n\r\n').encode() + data + b"\r\n")
        parts.append(("--" + boundary + "--\r\n").encode())
        req = urllib.request.Request(url, data=b"".join(parts), headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
    else:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(fields or {}).encode())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def main():
    if len(sys.argv) < 3:
        answer(False, "usage: veto_telegram.py video caption [minutes]")
    video, caption_file = sys.argv[1], sys.argv[2]
    minutes = float(sys.argv[3]) if len(sys.argv) > 3 else 30.0
    if not TOKEN or not CHAT:
        answer(False, "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is missing, so nothing is posted")
    try:
        caption = open(caption_file, encoding="utf-8").read().strip()
    except OSError:
        caption = ""

    try:
        # ignore anything said before now
        last = call("getUpdates", {"offset": -1, "timeout": 0}).get("result", [])
        offset = last[-1]["update_id"] + 1 if last else 0

        buttons = json.dumps({"inline_keyboard": [[
            {"text": "Cancel post", "callback_data": "stop"},
            {"text": "Post now", "callback_data": "go"},
        ]]})
        mins = int(minutes) if minutes == int(minutes) else minutes
        head = "Neatnaija ad ready. It will be posted to the Facebook page in " + str(mins) + " minutes unless you cancel."
        call("sendVideo", {"chat_id": CHAT, "caption": head, "reply_markup": buttons, "supports_streaming": "true"}, file=("video", video), timeout=180)
        if caption:
            call("sendMessage", {"chat_id": CHAT, "text": "Caption:\n\n" + caption[:3800]})
        if os.path.exists("ad_notes.txt"):
            call("sendMessage", {"chat_id": CHAT, "text": open("ad_notes.txt", encoding="utf-8").read()[:3800]})
    except Exception as e:
        answer(False, "could not reach Telegram (" + str(e)[:120] + ")")

    deadline = time.time() + minutes * 60
    while True:
        left = deadline - time.time()
        if left <= 0:
            break
        try:
            res = call("getUpdates", {"offset": offset, "timeout": int(min(25, max(1, left)))}, timeout=40)
        except Exception as e:
            print("Telegram poll problem:", str(e)[:120])
            time.sleep(5)
            continue
        for u in res.get("result", []):
            offset = u["update_id"] + 1
            cb = u.get("callback_query")
            msg = u.get("message") or {}
            decision = None
            if cb and str((cb.get("message") or {}).get("chat", {}).get("id", "")) == CHAT:
                decision = cb.get("data")
                try:
                    call("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Cancelled" if decision == "stop" else "Posting now"})
                except Exception:
                    pass
            elif str(msg.get("chat", {}).get("id", "")) == CHAT:
                text = (msg.get("text") or "").strip().lower()
                if text in ("/stop", "stop", "cancel", "/cancel"):
                    decision = "stop"
                elif text in ("/go", "go", "post", "post now"):
                    decision = "go"
            if decision == "stop":
                try:
                    call("sendMessage", {"chat_id": CHAT, "text": "Cancelled. Nothing was posted today."})
                except Exception:
                    pass
                answer(False, "you cancelled it in Telegram")
            if decision == "go":
                try:
                    call("sendMessage", {"chat_id": CHAT, "text": "Posting now."})
                except Exception:
                    pass
                answer(True, "you tapped Post now")
    try:
        call("sendMessage", {"chat_id": CHAT, "text": "No veto received. Posting now."})
    except Exception:
        pass
    answer(True, "waiting time over, no veto")


main()
