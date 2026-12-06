"""Posts today's ad as a Facebook Story, an Instagram Story and an Instagram Reel (the Instagram "clip").
Choose what to post with the PARTS environment variable (default: fb_story,ig_story,ig_reel).

  python hardrops/post_stories.py ad_story.mp4

Uses the same secrets as the Facebook poster (FB_PAGE_ID, FB_PAGE_TOKEN). Instagram must be a Business or Creator account
connected to the Page. This script NEVER fails the daily run: every problem is written down in ad_posted.json
("story_errors") and Telegram is told, so the Facebook video and the learning loop carry on.
It never retries a post (a post that timed out may still have gone through).
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from post_ad_facebook import GRAPH, graph_get, page_token_for  # noqa: E402

POSTED = os.environ.get("AD_POSTED", "ad_posted.json")


def load():
    try:
        with open(POSTED, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save(d):
    with open(POSTED, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1)


def call(url, data=None, headers=None, timeout=600, form=None):
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8") or "{}"
            return json.loads(body)
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
            raise RuntimeError("%s (code %s)" % (err.get("message", "HTTP %s" % e.code), err.get("code")))
        except ValueError:
            raise RuntimeError("HTTP %s" % e.code)


def fb_story(page_id, token, video):
    size = os.path.getsize(video)
    start = call("%s/%s/video_stories" % (GRAPH, page_id), form={"upload_phase": "start", "access_token": token})
    vid, upload_url = start["video_id"], start["upload_url"]
    with open(video, "rb") as fh:
        data = fh.read()
    call(upload_url, data=data, headers={"Authorization": "OAuth " + token, "offset": "0", "file_size": str(size)})
    fin = call("%s/%s/video_stories" % (GRAPH, page_id), form={"upload_phase": "finish", "video_id": vid, "access_token": token})
    if not fin.get("success", True):
        raise RuntimeError("Facebook did not confirm the story: %s" % fin)
    return vid


def wait_ready(container, token, minutes=6):
    end = time.time() + minutes * 60
    while time.time() < end:
        st = graph_get(container, token, "status_code,status")
        code = st.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError("Instagram could not process the video: %s" % st.get("status"))
        time.sleep(8)
    raise RuntimeError("Instagram took too long to process the video")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def public_url_from_release(video, code):
    """Fallback for Instagram: put the video on a GitHub release and hand Instagram a direct link."""
    repo, gh = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not gh:
        raise RuntimeError("no GITHUB_TOKEN to host the video for Instagram")
    h = {"Authorization": "Bearer " + gh, "Accept": "application/vnd.github+json"}
    tag = "ad-%s-%d" % (code, int(time.time()))
    rel = call("https://api.github.com/repos/%s/releases" % repo, data=json.dumps({"tag_name": tag, "name": "Ad " + code, "prerelease": True}).encode(),
               headers=dict(h, **{"Content-Type": "application/json"}))
    with open(video, "rb") as fh:
        data = fh.read()
    asset = call("https://uploads.github.com/repos/%s/releases/%s/assets?name=ad.mp4" % (repo, rel["id"]), data=data,
                 headers=dict(h, **{"Content-Type": "video/mp4"}))
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        opener.open(urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "neatnaija"}), timeout=60)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307) and e.headers.get("Location"):
            return e.headers["Location"]
    return asset["browser_download_url"]


def ig_caption(code):
    """Instagram captions cannot hold clickable links, so show the number and the ad code instead."""
    try:
        text = open("ad.txt", encoding="utf-8").read()
    except OSError:
        text = "Laundry pickup and delivery, straight to your door."
    number = os.environ.get("WHATSAPP_NUMBER", "").strip() or "2349074412554"
    out = []
    for line in text.splitlines():
        if line.startswith("Chat with us now:"):
            line = "WhatsApp us: +%s (mention ad code %s)" % (number, code)
        out.append(line)
    return "\n".join(out)[:2000]


def ig_publish(page_id, token, video, code, kind):
    ig = graph_get(page_id, token, "instagram_business_account").get("instagram_business_account", {}).get("id")
    if not ig:
        raise RuntimeError("no Instagram Business account is connected to the Page")
    extra = {"media_type": kind}
    if kind == "REELS":
        extra.update({"caption": ig_caption(code), "share_to_feed": "true"})
    container = None
    try:   # first choice: send the file straight to Instagram
        size = os.path.getsize(video)
        c = call("%s/%s/media" % (GRAPH, ig), form=dict(extra, upload_type="resumable", access_token=token))
        with open(video, "rb") as fh:
            data = fh.read()
        call(c["uri"], data=data, headers={"Authorization": "OAuth " + token, "offset": "0", "file_size": str(size)})
        container = c["id"]
    except Exception as e:
        print("Instagram direct upload did not work (%s), trying a public link instead" % str(e)[:100])
    if not container:
        url = public_url_from_release(video, code)
        container = call("%s/%s/media" % (GRAPH, ig), form=dict(extra, video_url=url, access_token=token))["id"]
    wait_ready(container, token)
    return call("%s/%s/media_publish" % (GRAPH, ig), form={"creation_id": container, "access_token": token})["id"]


def main():
    video = sys.argv[1] if len(sys.argv) > 1 else "ad_story.mp4"
    page_id, token = os.environ.get("FB_PAGE_ID", "").strip(), os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not page_id or not token:
        print("Stories skipped: FB_PAGE_ID and/or FB_PAGE_TOKEN is not set yet.")
        return
    posted = load()
    errors = posted.setdefault("story_errors", [])
    try:
        plan = json.load(open("ad_plan.json", encoding="utf-8"))
    except Exception:
        plan = {}
    token = page_token_for(page_id, token)
    parts = set(p.strip() for p in os.environ.get("PARTS", "fb_story,ig_story,ig_reel").split(","))
    code = plan.get("code", "ad")
    jobs = (("fb_story", "Facebook Story", "fb_story_id", lambda: fb_story(page_id, token, video)),
            ("ig_story", "Instagram Story", "ig_story_id", lambda: ig_publish(page_id, token, video, code, "STORIES")),
            ("ig_reel", "Instagram Reel", "ig_reel_id", lambda: ig_publish(page_id, token, video, code, "REELS")))
    for part, name, key, fn in jobs:
        if part not in parts:
            continue
        try:
            posted[key] = fn()
            print("%s posted. id: %s" % (name, posted[key]))
        except Exception as e:
            msg = "%s: %s" % (name, str(e)[:200])
            errors.append(msg)
            print("Could not post -", msg)
        save(posted)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # the daily run must never fail because of Stories
        print("Stories step stopped:", str(e)[:200])
