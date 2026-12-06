"""Posts today's ad video to the Neatnaija Facebook Page.

Needs two GitHub secrets: FB_PAGE_ID and FB_PAGE_TOKEN. If either is missing it just says so
and stops without failing, so the video robot keeps working. It never retries a post, because a
post that timed out may still have gone through (that would make a double post).

Usage: python post_ad_facebook.py ad.mp4 ad.txt
"""
import json, os, sys, urllib.error, urllib.request, uuid

GRAPH_VIDEO = os.environ.get("FB_GRAPH_VIDEO_BASE", "https://graph-video.facebook.com/v26.0")


GRAPH = os.environ.get("FB_GRAPH_BASE", "https://graph.facebook.com/v26.0")


def graph_get(path, token, fields):
    url = "%s/%s?fields=%s&access_token=%s" % (GRAPH, path, fields, token)
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except Exception:
            err = {}
        return {"error": err.get("message", "HTTP %s" % e.code)}
    except OSError as e:
        return {"error": str(e)}


def page_token_for(page_id, token):
    """Posting needs the PAGE token. If a personal (User) token was saved, swap it for the Page token."""
    me = graph_get("me", token, "id,name")
    if me.get("error"):
        print("Token check problem:", me["error"])
        return token
    if str(me.get("id")) == page_id:
        print("Token check: this is the Page token for", me.get("name"))
        return token
    print("Token check: this is a personal token (%s), asking Facebook for the Page token..." % me.get("name"))
    swap = graph_get(page_id, token, "access_token,name")
    if swap.get("access_token"):
        print("Token check: now using the Page token for", swap.get("name"))
        return swap["access_token"]
    print("Token check: Facebook did not give a Page token:", swap.get("error"))
    return token


def multipart(fields, file_field, file_name, file_bytes):
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode("utf-8"))
    parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: video/mp4\r\n\r\n"
                  % (boundary, file_field, file_name)).encode("utf-8"))
    parts.append(file_bytes)
    parts.append(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(parts), "multipart/form-data; boundary=" + boundary


def main():
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not page_id or not token:
        print("Facebook posting skipped: FB_PAGE_ID and/or FB_PAGE_TOKEN secret is not set yet.")
        return
    token = page_token_for(page_id, token)
    video, caption_file = sys.argv[1], sys.argv[2]
    with open(video, "rb") as fh:
        data = fh.read()
    with open(caption_file, encoding="utf-8") as fh:
        caption = fh.read()
    body, ctype = multipart({"access_token": token, "description": caption, "published": "true"}, "source", "neatnaija-ad.mp4", data)
    req = urllib.request.Request("%s/%s/videos" % (GRAPH_VIDEO, page_id), data=body, headers={"Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            vid = json.loads(r.read().decode("utf-8")).get("id")
            print("Posted to Facebook. Video id:", vid)
            try:   # remembered so the learning loop can check how this ad performed
                try:
                    done = json.load(open("ad_posted.json", encoding="utf-8"))
                except (OSError, ValueError):
                    done = {}
                done["fb_video_id"] = vid
                json.dump(done, open("ad_posted.json", "w", encoding="utf-8"))
            except OSError:
                pass
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except Exception:
            err = {}
        print("Facebook refused the post (code %s): %s" % (err.get("code"), err.get("message", "HTTP %s" % e.code)))
        if err.get("code") in (100, 200, 10):
            print("Hint: the token may be missing the video permission, or the app may need the Page task 'Create content'.")
        sys.exit(1)
    except OSError as e:
        sys.exit("Could not reach Facebook (the post may or may not have gone through - check the page): %s" % e)


if __name__ == "__main__":
    main()
