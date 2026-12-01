"""Posts today's ad video to the Neatnaija Facebook Page.

Needs two GitHub secrets: FB_PAGE_ID and FB_PAGE_TOKEN. If either is missing it just says so
and stops without failing, so the video robot keeps working. It never retries a post, because a
post that timed out may still have gone through (that would make a double post).

Usage: python post_ad_facebook.py ad.mp4 ad.txt
"""
import json, os, sys, urllib.error, urllib.request, uuid

GRAPH_VIDEO = os.environ.get("FB_GRAPH_VIDEO_BASE", "https://graph-video.facebook.com/v26.0")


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
    video, caption_file = sys.argv[1], sys.argv[2]
    with open(video, "rb") as fh:
        data = fh.read()
    with open(caption_file, encoding="utf-8") as fh:
        caption = fh.read()
    body, ctype = multipart({"access_token": token, "description": caption, "published": "true"}, "source", "neatnaija-ad.mp4", data)
    req = urllib.request.Request("%s/%s/videos" % (GRAPH_VIDEO, page_id), data=body, headers={"Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            print("Posted to Facebook. Video id:", json.loads(r.read().decode("utf-8")).get("id"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except Exception:
            err = {}
        sys.exit("Facebook refused the post (code %s): %s" % (err.get("code"), err.get("message", "HTTP %s" % e.code)))
    except OSError as e:
        sys.exit("Could not reach Facebook (the post may or may not have gone through - check the page): %s" % e)


if __name__ == "__main__":
    main()
