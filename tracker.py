#!/usr/bin/env python3
"""
NEWSTRACKER — monitors Google News RSS for user-defined topics
and sends ntfy push notifications when new articles appear.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from email.utils import parsedate_to_datetime

import feedparser

DIR = Path(__file__).parent
TOPICS_FILE = DIR / "topics.json"
SEEN_FILE = DIR / "seen.json"


def load_topics():
    with open(TOPICS_FILE) as f:
        return json.load(f)


def load_seen():
    if SEEN_FILE.exists():
        with open(SEEN_FILE) as f:
            return json.load(f)
    return {}


def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(seen, f, indent=2)


def search_google_news(query, max_results=5):
    """Search Google News RSS for a topic. Returns list of (title, link, published)."""
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"
    feed = feedparser.parse(url)
    results = []
    for entry in feed.entries[:max_results]:
        results.append({
            "title": entry.get("title", ""),
            "link": entry.get("link", ""),
            "published": entry.get("published", ""),
        })
    return results


def send_ntfy(topic, title, message, url=None):
    """Send a push notification via ntfy.sh."""
    data = message.encode("utf-8")
    req = urllib.request.Request(
        f"https://ntfy.sh/{topic}",
        data=data,
        method="POST",
    )
    # HTTP headers must be latin-1 safe; strip non-ASCII from title
    safe_title = title[:250].encode("ascii", errors="replace").decode("ascii")
    req.add_header("Title", safe_title)
    req.add_header("Priority", "high")
    req.add_header("Tags", "newspaper")
    if url:
        req.add_header("Click", url)
        req.add_header("Actions", f"view, Open Article, {url}")
    try:
        urllib.request.urlopen(req, timeout=10)
        return True
    except Exception as e:
        print(f"  ✗ ntfy send failed: {e}", file=sys.stderr)
        return False


def run():
    config = load_topics()
    max_articles = config.get("max_articles_per_topic", 5)
    default_topic = config.get("ntfy_topic", "rl-newstracker")

    # Groups let different topic sets route to different ntfy topics (e.g. a shareable
    # WiseTech feed separate from the personal feed). Falls back to the legacy flat
    # "topics" + single "ntfy_topic" if no "groups" key is present.
    groups = config.get("groups")
    if not groups:
        groups = [{"name": "default", "ntfy_topic": default_topic,
                   "topics": config.get("topics", [])}]

    if not any(g.get("topics") for g in groups):
        print("No topics configured in topics.json")
        return

    seen = load_seen()
    new_count = 0
    now = datetime.now(timezone.utc).isoformat()
    total = sum(len(g.get("topics", [])) for g in groups)
    print(f"[{now}] Checking {total} topics across {len(groups)} group(s)...")

    for group in groups:
        gtopic = group.get("ntfy_topic", default_topic)
        for topic in group.get("topics", []):
            print(f"\n→ [{group.get('name','?')}] {topic}  (ntfy: {gtopic})")
            articles = search_google_news(topic, max_results=max_articles)

            for article in articles:
                link = article["link"]
                if link in seen:
                    continue

                # Skip articles older than 7 days
                try:
                    pub_dt = parsedate_to_datetime(article.get("published", ""))
                    if pub_dt < datetime.now(timezone.utc) - timedelta(days=7):
                        continue
                except (ValueError, TypeError):
                    pass  # If unparseable, let it through

                # New article found
                title = article["title"]
                published = article.get("published", "")
                print(f"  ✓ NEW: {title}")

                msg = f"Topic: {topic}\n{published}"
                send_ntfy(gtopic, title, msg, url=link)

                seen[link] = {
                    "topic": topic,
                    "title": title,
                    "published": published,
                    "notified_at": now,
                }
                new_count += 1

    # Prune seen entries older than 7 days to prevent unbounded growth
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    seen = {k: v for k, v in seen.items() if v.get("notified_at", "") > cutoff}

    save_seen(seen)
    print(f"\nDone. {new_count} new articles notified.")

    # Daily all-clear goes only to the personal default topic (never the shared feeds)
    if new_count == 0 and "--daily" in sys.argv:
        send_ntfy(default_topic, "NEWSTRACKER — No new stories",
                  "All quiet on the western front.")


if __name__ == "__main__":
    run()
