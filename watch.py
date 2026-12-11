#!/usr/bin/env python3
"""Watch a Naver Game Lounge board and push new or edited posts to ntfy.

Run by GitHub Actions every 5 minutes. Standard library only.

  watch.py          check once, notify on new or edited posts
  watch.py --test   send a test notification and exit

The ntfy topic is read from the WATCH_TOPIC environment variable.
"""
import hashlib
import html
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LOUNGE = "GhostSoulAFK"
BOARD_ID = 2  # "업데이트" board
LIST_URL = (
    "https://comm-api.game.naver.com/nng_main/v1/community/lounge/"
    f"{LOUNGE}/feed?boardId={BOARD_ID}&limit=20&offset=0"
)
POST_URL = f"https://m.game.naver.com/lounge/{LOUNGE}/board/detail/{{}}"
NTFY_URL = "https://ntfy.sh/"

STATE_PATH = os.environ.get("WATCH_STATE") or os.path.join(HERE, "state.json")
TOPIC = (os.environ.get("WATCH_TOPIC") or "").strip()


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def fetch_posts():
    req = urllib.request.Request(LIST_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as res:
        data = json.load(res)
    if data.get("code") != 200:
        raise RuntimeError(f"API code {data.get('code')}")
    posts = {}
    for item in data["content"]["feeds"]:
        feed = item["feed"]
        title = html.unescape(feed.get("title") or "").strip()
        body = feed.get("contents") or feed.get("updatedDate") or ""
        sig = hashlib.sha1((title + "\n" + body).encode("utf-8")).hexdigest()
        posts[str(feed["feedId"])] = {"title": title, "sig": sig}
    return posts


def fetch_posts_with_retry(attempts=3, wait=10):
    for n in range(1, attempts + 1):
        try:
            return fetch_posts()
        except Exception as e:
            log(f"fetch attempt {n} failed: {e}")
            if n < attempts:
                time.sleep(wait)
    return None


def notify(title, message, feed_id=None):
    payload = {"topic": TOPIC, "title": title, "message": message}
    if feed_id:
        payload["click"] = POST_URL.format(feed_id)
    req = urllib.request.Request(
        NTFY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as res:
        res.read()


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, STATE_PATH)


def main():
    if not TOPIC:
        log("WATCH_TOPIC is not set")
        return 1

    if "--test" in sys.argv:
        notify("귀혼키우기 알림 테스트", "이 알림이 보이면 연결된 것입니다.")
        log("test notification sent")
        return 0

    posts = fetch_posts_with_retry()
    if posts is None:
        # Fail the run so a lasting outage shows up instead of going unnoticed.
        return 1
    if not posts:
        log("empty list, skipping")
        return 0

    state = load_state()
    if state is None:
        # First run: remember what is already there without notifying.
        save_state({k: v["sig"] for k, v in posts.items()})
        log(f"seeded with {len(posts)} posts")
        return 0

    sent = 0
    failed = 0
    # Oldest first so notifications arrive in posting order.
    for feed_id in sorted(posts, key=int):
        post = posts[feed_id]
        old = state.get(feed_id)
        if old == post["sig"]:
            continue
        heading = "귀혼키우기 업데이트 새 글" if old is None else "귀혼키우기 업데이트 글 수정됨"
        try:
            notify(heading, post["title"], feed_id)
        except Exception as e:
            # Leave the state untouched so this post is retried next run.
            log(f"notify failed for {feed_id}: {e}")
            failed += 1
            continue
        state[feed_id] = post["sig"]
        save_state(state)
        sent += 1
        log(f"notified ({'new' if old is None else 'edited'}) {feed_id}")
    log(f"ok, {len(posts)} posts, {sent} sent, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
