"""The learning loop of the Neatnaija ad robot.

  python hardrops/learn.py learn    fetch results of past ads, credit orders told to the Telegram bot, update the robot's memory
  python hardrops/learn.py record   log today's ad (after it was posted) so it can be judged later
  python hardrops/learn.py report   Sunday summary to Telegram (set FORCE_REPORT=1 to send any day)
  python hardrops/learn.py status   print what the robot currently believes

How it learns: every ad is built from "genes" (hook type, body layout, palette, CTA words, tempo).
After an ad is 2 days old its result is scored, and every gene it used gets credit or blame (a Thompson-sampling
bandit with a little forced exploration). Winning genes get picked more often; losers fade but are still retested
now and then, and old results slowly lose weight because what works in December may not work in March.

Score = reach + 20 x (reactions + comments + shares + replies) + 500 x orders.
Orders are the strongest signal: when a customer messages with an ad code (e.g. D1206), tell the Telegram bot "D1206 2"
(2 orders) and the robot credits that ad.
"""
import datetime, json, os, random, re, statistics, sys, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from creative import GENE_OPTIONS  # noqa: E402

STATE = os.path.join(HERE, "state")
ADS, BANDIT, META = (os.path.join(STATE, n) for n in ("ads.json", "bandit.json", "meta.json"))
EPSILON = 0.2          # chance, per gene, of forced exploration
DECAY = 0.97           # old evidence slowly fades
LEARN_AFTER_DAYS = 2   # an ad is judged when it is this old
GRAPH = os.environ.get("FB_GRAPH_BASE", "https://graph.facebook.com/v26.0")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)


def today():
    d = os.environ.get("VIDEO_DATE")
    return datetime.date.fromisoformat(d) if d else datetime.date.today()


# ----------------------------------------------------------------------------- choosing genes
def stat(bandit, dim, v):
    s = bandit.get(dim, {}).get(str(v), {})
    return s.get("a", 1.0), s.get("b", 1.0), s.get("n", 0)


def choose(date, rng):
    ads, bandit = load(ADS, []), load(BANDIT, {})
    last_hook = ads[-1]["genes"]["hook"] if ads else None
    genes, notes = {}, []
    for dim, opts in GENE_OPTIONS.items():
        cand = list(opts)
        if dim == "hook":   # never repeat a format/hook from the last 3 ads, so the feed never looks like a repeat
            recent_hooks = [a["genes"]["hook"] for a in ads[-3:]]
            fresh = [v for v in cand if v not in recent_hooks]
            cand = fresh or [v for v in cand if v != last_hook] or cand
            if last_hook is not None and last_hook not in ("case", "compare", "myth"):
                cand = [v for v in cand if v in ("case", "compare", "myth")] or cand   # after a steps-style ad, always a different kind
        if rng.random() < EPSILON:
            least = min(stat(bandit, dim, v)[2] for v in cand)
            pick = rng.choice([v for v in cand if stat(bandit, dim, v)[2] == least])
            notes.append("%s=%s (testing)" % (dim, pick))
        else:
            draws = {v: rng.betavariate(*stat(bandit, dim, v)[:2]) for v in cand}
            pick = max(draws, key=draws.get)
            a, b, n = stat(bandit, dim, pick)
            notes.append("%s=%s (%s)" % (dim, pick, "no data yet" if n == 0 else "winning, avg %d%% over %d ads" % (round(100 * a / (a + b)), n)))
        genes[dim] = pick
    return genes, ", ".join(notes)


# ----------------------------------------------------------------------------- Telegram
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
TG_BASE = (os.environ.get("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")


def tg(method, fields):
    if not TG_TOKEN or not TG_CHAT:
        return None
    try:
        req = urllib.request.Request("%s/bot%s/%s" % (TG_BASE, TG_TOKEN, method), data=urllib.parse.urlencode(fields).encode())
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.load(r)
    except Exception as e:  # never break the run over a message
        print("Telegram problem:", str(e)[:120])
        return None


def tell(text):
    tg("sendMessage", {"chat_id": TG_CHAT, "text": text[:3900]})


def poll_orders(ads, meta):
    """Messages like 'D1206 2' or 'order D1206' to the bot credit orders to that ad."""
    res = tg("getUpdates", {"offset": meta.get("tg_offset", 0), "timeout": 0})
    if not res:
        return 0
    credited = 0
    for u in res.get("result", []):
        meta["tg_offset"] = u["update_id"] + 1
        msg = u.get("message") or {}
        if str((msg.get("chat") or {}).get("id", "")) != TG_CHAT:
            continue
        for m in re.finditer(r"\b[dD](\d{4})\b(?:\D{0,12}?(\d{1,3})\b)?", msg.get("text") or ""):
            code, n = "D" + m.group(1), int(m.group(2) or 1)
            match = [a for a in ads if a.get("code") == code]
            if match:
                match[-1]["orders"] = match[-1].get("orders", 0) + n
                credited += n
                tell("Logged %d order(s) for ad %s. Thank you, the robot will learn from it." % (n, code))
            else:
                tell("I could not find an ad with code %s." % code)
    return credited


# ----------------------------------------------------------------------------- Meta insights (defensive: every call may fail)
def gget(path, token, params):
    q = urllib.parse.urlencode(dict(params, access_token=token))
    try:
        with urllib.request.urlopen("%s/%s?%s" % (GRAPH, path, q), timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return {"error": json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "HTTP %s" % e.code)}
        except Exception:
            return {"error": "HTTP %s" % e.code}
    except Exception as e:
        return {"error": str(e)[:100]}


def first_value(resp):
    try:
        d = resp["data"][0]
        v = d["values"][0]["value"] if d.get("values") else d["total_value"]["value"]
        return v if isinstance(v, (int, float)) else None
    except Exception:
        return None


def fb_video_metrics(vid, token, errs):
    out = {}
    node = gget(vid, token, {"fields": "likes.summary(true).limit(0),comments.summary(true).limit(0),shares"})
    if "error" in node:
        errs.append("fb %s: %s" % (vid, node["error"]))
    else:
        out["likes"] = (node.get("likes") or {}).get("summary", {}).get("total_count", 0)
        out["comments"] = (node.get("comments") or {}).get("summary", {}).get("total_count", 0)
        out["shares"] = (node.get("shares") or {}).get("count", 0)
    for m in ("total_video_views", "total_video_impressions", "total_video_impressions_unique"):
        r = gget(vid + "/video_insights", token, {"metric": m})
        v = first_value(r)
        if v is not None:
            out[m] = v
        elif "error" in r:
            errs.append("fb %s %s: %s" % (vid, m, r["error"]))
    return out


def ig_metrics(mid, token, errs):
    out = {}
    for m in ("reach", "views", "replies", "shares", "total_interactions"):
        r = gget(mid + "/insights", token, {"metric": m})
        v = first_value(r)
        if v is not None:
            out[m] = v
        elif "error" in r:
            errs.append("ig %s %s: %s" % (mid, m, r["error"]))
    return out


def summarize(metrics):
    reach = actions = 0
    for kind, m in metrics.items():
        if kind.startswith("fb"):
            reach += max(m.get("total_video_impressions_unique", 0), m.get("total_video_views", 0))
            actions += m.get("likes", 0) + m.get("comments", 0) + m.get("shares", 0)
        else:
            reach += max(m.get("reach", 0), m.get("views", 0))
            actions += m.get("replies", 0) + m.get("shares", 0)
    return reach, actions


def refresh_metrics(ad, token, errs):
    posted = ad.get("posted", {})
    metrics = {}
    if token:
        if posted.get("fb_video_id"):
            metrics["fb_feed"] = fb_video_metrics(posted["fb_video_id"], token, errs)
        if posted.get("fb_story_id"):
            metrics["fb_story"] = fb_video_metrics(posted["fb_story_id"], token, errs)
        if posted.get("ig_story_id"):
            metrics["ig_story"] = ig_metrics(posted["ig_story_id"], token, errs)
        if posted.get("ig_reel_id"):
            metrics["ig_reel"] = ig_metrics(posted["ig_reel_id"], token, errs)
    if any(metrics.values()):   # only overwrite what we know when new numbers really came back
        ad["metrics"] = metrics
        ad["reach"], ad["actions"] = summarize(metrics)


def page_token():
    pid, tok = os.environ.get("FB_PAGE_ID", "").strip(), os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not pid or not tok:
        return None
    try:
        from post_ad_facebook import page_token_for
        return page_token_for(pid, tok)
    except Exception as e:
        print("Token step failed:", str(e)[:100])
        return tok


# ----------------------------------------------------------------------------- learning
def score(ad):
    return ad.get("reach", 0) + 20 * ad.get("actions", 0) + 500 * ad.get("orders", 0)


def update_bandit(bandit, ad, reward):
    for dim, v in ad["genes"].items():
        d = bandit.setdefault(dim, {})
        for k in d:  # forget a little
            d[k]["a"] = 1 + (d[k]["a"] - 1) * DECAY
            d[k]["b"] = 1 + (d[k]["b"] - 1) * DECAY
        s = d.setdefault(str(v), {"a": 1.0, "b": 1.0, "n": 0})
        s["a"] += reward
        s["b"] += 1 - reward
        s["n"] += 1


def cmd_learn():
    ads, bandit, meta = load(ADS, []), load(BANDIT, {}), load(META, {})
    credited = poll_orders(ads, meta)
    if credited:
        print("Orders credited:", credited)
    token, errs, d0 = page_token(), [], today()
    learned_now = []
    for ad in ads:
        age = (d0 - datetime.date.fromisoformat(ad["date"])).days
        if ad.get("learned") or age < 1:
            continue
        refresh_metrics(ad, token, errs)
        if age < LEARN_AFTER_DAYS:
            continue
        s = score(ad)
        if s == 0:
            ad["learned"], ad["no_data"] = True, True   # no numbers came back: do not punish the genes for a data problem
            continue
        done = [score(a) for a in ads if a.get("learned") and not a.get("no_data")][-14:]
        base = statistics.median(done) if done and statistics.median(done) > 0 else None
        reward = 0.5 if base is None else max(0.0, min(1.0, s / (2.0 * base)))
        ad["reward"], ad["learned"] = round(reward, 3), True
        update_bandit(bandit, ad, reward)
        learned_now.append("%s: score %d -> reward %d%%" % (ad["code"], s, round(reward * 100)))
    save(ADS, ads); save(BANDIT, bandit); save(META, meta)
    for e in errs[:6]:
        print("Insights note:", e)
    if learned_now:
        print("Learned from:", "; ".join(learned_now))
        tell("Robot learning update:\n" + "\n".join(learned_now))
    print("learn: %d ads on record, %d judged" % (len(ads), sum(1 for a in ads if a.get("learned"))))


def cmd_record():
    plan = load(os.environ.get("AD_PLAN", "ad_plan.json"), None)
    if not plan or not plan.get("genes"):
        print("record: no plan file, nothing to log")
        return
    posted = load(os.environ.get("AD_POSTED", "ad_posted.json"), {})
    all_ads = load(ADS, [])
    for a in all_ads:   # a second run for the same ad adds to what was already posted
        if a.get("code") == plan["code"] and a.get("date") == plan["date"] and a.get("genes") == plan["genes"]:
            posted = dict(a.get("posted", {}), **{k: v for k, v in posted.items() if k != "story_errors"})
            posted["story_errors"] = a.get("posted", {}).get("story_errors", []) + [e for e in load(os.environ.get("AD_POSTED", "ad_posted.json"), {}).get("story_errors", [])]
    ads = [a for a in all_ads if a.get("code") != plan["code"] or a.get("date") != plan["date"] or a.get("genes") != plan["genes"]]
    ads.append({"date": plan["date"], "code": plan["code"], "genes": plan["genes"], "variant": plan["variant"],
                "variant_key": plan.get("variant_key", ""), "reason": plan.get("reason", ""), "posted": posted, "orders": 0, "learned": False})
    save(ADS, ads[-400:])
    print("record: logged ad", plan["code"], plan["genes"])
    ok = lambda k: "yes" if posted.get(k) else "no"
    msg = "Ad %s is live.\nFacebook video: %s | Facebook Story: %s | Instagram Reel: %s | Instagram Story: %s" % (plan["code"], ok("fb_video_id"), ok("fb_story_id"), ok("ig_reel_id"), ok("ig_story_id"))
    if posted.get("story_errors"):
        msg += "\nProblems:\n" + "\n".join(posted["story_errors"][:3])
    tell(msg)


def means(bandit, dim):
    rows = []
    for v, s in bandit.get(dim, {}).items():
        rows.append((s["a"] / (s["a"] + s["b"]), v, s["n"]))
    return sorted(rows, reverse=True)


def cmd_status(send=False):
    ads, bandit = load(ADS, []), load(BANDIT, {})
    judged = [a for a in ads if a.get("learned") and not a.get("no_data")]
    lines = ["Neatnaija ad robot, weekly report",
             "%d ads made, %d judged so far, %d orders credited." % (len(ads), len(judged), sum(a.get("orders", 0) for a in ads))]
    if not judged:
        lines.append("Still collecting data. For now the robot is testing different styles. Tell me real orders by sending the ad code, e.g. D1206 2.")
    else:
        best = max(judged, key=lambda a: a.get("reward", 0))
        lines.append("Best ad so far: %s (%s, %s, %s CTA)." % (best["code"], best["genes"]["hook"], best["genes"]["palette"], best["genes"]["cta"]))
        for dim in GENE_OPTIONS:
            r = means(bandit, dim)
            if r:
                lines.append("%s: " % dim + ", ".join("%s %d%% (%d)" % (v, round(m * 100), n) for m, v, n in r))
    text = "\n".join(lines)
    print(text)
    return text


def cmd_report():
    if os.environ.get("FORCE_REPORT") != "1" and today().weekday() != 6:
        print("report: not Sunday, skipping")
        return
    tell(cmd_status())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"learn": cmd_learn, "record": cmd_record, "report": cmd_report, "status": cmd_status}[cmd]()
