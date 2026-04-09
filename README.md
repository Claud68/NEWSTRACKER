# NEWSTRACKER

Monitors Google News for user-defined topics and sends push notifications via [ntfy.sh](https://ntfy.sh) when new articles appear.

## Setup

```bash
pip install -r requirements.txt
```

Subscribe to the `rl-newstracker` topic in the ntfy app on your phone.

## Usage

**Edit topics** — open `topics.json` and add/remove from the `topics` array:

```json
{
  "topics": [
    "Marathon Florida",
    "Florida Keys fishing",
    "WiseTech Global"
  ],
  "ntfy_topic": "rl-newstracker",
  "check_interval_hours": 12,
  "max_articles_per_topic": 5
}
```

**Run manually:**

```bash
python3 tracker.py
```

**Runs automatically** every 12 hours via macOS LaunchAgent.

## How it works

1. Reads topics from `topics.json`
2. Searches Google News RSS for each topic
3. Compares against `seen.json` to skip already-notified articles
4. Sends ntfy push notification with article title and link
5. Auto-prunes seen articles older than 7 days
