#!/usr/bin/env python3
"""telegram_bot.py – sendet den Themen-Poll und wertet ihn nach der Abstimmung aus.

  python telegram_bot.py send    # Poll senden, Poll-ID in state/pending.json speichern
  python telegram_bot.py close   # Poll beenden, Gewinner ausgeben (GITHUB_OUTPUT: choice=N)
"""
import json, os, pathlib, sys
import requests

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT = os.environ["TELEGRAM_CHAT_ID"]          # nur dieser Chat darf den Poll sehen/beenden
API = f"https://api.telegram.org/bot{TOKEN}"
PENDING = pathlib.Path("state/pending.json")


def call(method: str, **payload):
    r = requests.post(f"{API}/{method}", json=payload, timeout=30)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method} fehlgeschlagen: {data.get('description')}")
    return data["result"]


def load_pending() -> dict:
    return json.loads(PENDING.read_text(encoding="utf-8"))


def send():
    pending = load_pending()
    if pending.get("poll_message_id"):
        print("Poll existiert schon.")
        return
    msg = call("sendPoll",
               chat_id=CHAT,
               question=f"Carousel {pending['date']}: welches Thema?"[:300],
               options=[f"{i}. {t['title']}"[:100] for i, t in enumerate(pending["topics"], 1)],
               is_anonymous=False,
               allows_multiple_answers=False)
    pending["poll_message_id"] = msg["message_id"]
    PENDING.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Poll gesendet.")


def close():
    pending = load_pending()
    if pending.get("choice") is None:
        if not pending.get("poll_message_id"):
            raise SystemExit("Kein Poll vorhanden.")
        poll = call("stopPoll", chat_id=CHAT, message_id=pending["poll_message_id"])
        counts = [o["voter_count"] for o in poll["options"]]
        if sum(counts) == 0:
            pending["choice"] = 0          # keine Stimme -> heute kein Post
        else:
            pending["choice"] = counts.index(max(counts)) + 1  # Gleichstand: erste Option
        PENDING.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf-8")

    choice = pending["choice"]
    print("Gewinner:", choice or "keiner (keine Stimmen)")
    out = os.getenv("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"choice={choice or ''}\n")


if __name__ == "__main__":
    {"send": send, "close": close}[sys.argv[1]]()