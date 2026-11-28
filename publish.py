#!/usr/bin/env python3
"""publish.py – veröffentlicht den heutigen Carousel über die Instagram Graph API."""
import datetime, json, os, pathlib, time
import requests

IG_USER_ID = os.environ["IG_USER_ID"]
IG_TOKEN = os.environ["IG_TOKEN"]
PAGES_BASE = os.environ["PAGES_BASE"].rstrip("/")
GRAPH = "https://graph.facebook.com/v21.0"
HISTORY = pathlib.Path("state/history.json")


def post(path: str, **data):
    data["access_token"] = IG_TOKEN
    r = requests.post(f"{GRAPH}/{path}", data=data, timeout=60)
    if not r.ok:
        raise RuntimeError(f"Graph-API-Fehler (HTTP {r.status_code}): {r.text[:300]}")
    return r.json()


def wait_for_url(url: str):
    for _ in range(60):
        try:
            if requests.head(url, timeout=15, allow_redirects=True).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(10)
    raise RuntimeError(f"Bild nicht erreichbar: {url}")


def wait_container(container_id: str):
    for _ in range(30):
        r = requests.get(f"{GRAPH}/{container_id}",
                         params={"fields": "status_code", "access_token": IG_TOKEN}, timeout=30)
        status = r.json().get("status_code")
        if status == "FINISHED":
            return
        if status == "ERROR":
            raise RuntimeError("Instagram-Container fehlgeschlagen")
        time.sleep(10)
    raise RuntimeError("Timeout beim Warten auf Instagram")


def main():
    today = datetime.date.today().isoformat()
    day = pathlib.Path("docs/posts") / today
    if not (day / "caption.txt").exists() or (day / "published.txt").exists():
        print("Nichts zu veröffentlichen.")
        return

    slides = sorted(day.glob("slide_*.jpg"))
    if not slides:
        raise SystemExit("Keine Slides gefunden.")
    wait_for_url(f"{PAGES_BASE}/{today}/{slides[0].name}")

    children = []
    for slide in slides:
        c = post(f"{IG_USER_ID}/media", image_url=f"{PAGES_BASE}/{today}/{slide.name}",
                 is_carousel_item="true")
        wait_container(c["id"])
        children.append(c["id"])

    carousel = post(f"{IG_USER_ID}/media", media_type="CAROUSEL",
                    children=",".join(children),
                    caption=(day / "caption.txt").read_text(encoding="utf-8"))
    wait_container(carousel["id"])
    result = post(f"{IG_USER_ID}/media_publish", creation_id=carousel["id"])
    (day / "published.txt").write_text(json.dumps(result), encoding="utf-8")

    # Media-ID merken, damit das Wochenreview die Kennzahlen abrufen kann
    history = json.loads(HISTORY.read_text(encoding="utf-8"))
    for h in history:
        if h["date"] == today:
            h["media_id"] = result["id"]
    HISTORY.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Veröffentlicht:", result)


if __name__ == "__main__":
    main()