#!/usr/bin/env python3
"""review.py – Wochenreview: Kennzahlen holen, KI bewerten lassen, Regeln speichern."""
import datetime, json, os, pathlib
import requests
from content_machine import NICHE, HISTORY, LEARN, gemini_json, load, save

IG_TOKEN = os.environ["IG_TOKEN"]
GRAPH = "https://graph.facebook.com/v21.0"
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TG_CHAT = os.getenv("TELEGRAM_CHAT_ID")


def metrics(media_id: str) -> dict:
    m = requests.get(f"{GRAPH}/{media_id}", params={
        "fields": "like_count,comments_count", "access_token": IG_TOKEN}, timeout=30).json()
    i = requests.get(f"{GRAPH}/{media_id}/insights", params={
        "metric": "reach,saved,shares", "access_token": IG_TOKEN}, timeout=30).json()
    out = {"likes": m.get("like_count"), "comments": m.get("comments_count")}
    for item in i.get("data", []):
        vals = item.get("values")
        out[item["name"]] = vals[0]["value"] if vals else item.get("total_value", {}).get("value")
    return out


def notify(text: str):
    if TG_TOKEN and TG_CHAT:
        requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                      json={"chat_id": TG_CHAT, "text": text[:4000]}, timeout=30)


def main():
    history = load(HISTORY, [])
    week_ago = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    recent = [h for h in history if h["date"] >= week_ago and h.get("media_id")]
    if not recent:
        print("Keine veröffentlichten Posts diese Woche.")
        return

    for h in recent:
        h["metrics"] = metrics(h["media_id"])
    save(HISTORY, history)

    compact = [{"title": h["title"], "keyword": h["keyword"], "metrics": h["metrics"]} for h in recent]
    rules = load(LEARN, {"rules": []}).get("rules", [])
    prompt = f"""Du bewertest die Instagram-Carousels der letzten 7 Tage (How-to-Format, Nische: {NICHE}).
Daten:
{json.dumps(compact, ensure_ascii=False, indent=2)}

Bisherige Regeln:
{json.dumps(rules, ensure_ascii=False)}

Aufgabe:
1. Vergleiche Reichweite, Saves, Shares und Kommentare. Bei wenigen Posts vorsichtig urteilen.
2. "rules": maximal 15 kurze, konkrete Regeln für die nächsten Carousels (Headline-Länge,
   Schritt-Format, Themenarten, Tool-Auswahl). Bewährte Regeln behalten, widerlegte ersetzen.
3. "summary": drei Sätze auf Deutsch.

Gib NUR JSON zurück: {{"summary": "...", "rules": ["..."]}}"""
    result = gemini_json(prompt)

    rules_new = [str(r)[:200] for r in result.get("rules", [])[:15]]
    today = datetime.date.today().isoformat()
    save(LEARN, {"updated": today, "rules": rules_new, "summary": result.get("summary", "")})

    report = pathlib.Path("state/reviews") / f"{today}.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(f"# Review {today}\n\n{result.get('summary', '')}\n\n## Regeln\n"
                      + "\n".join("- " + r for r in rules_new), encoding="utf-8")
    notify(f"Wochenreview {today}\n\n{result.get('summary', '')}")
    print("Review gespeichert:", report)


if __name__ == "__main__":
    main()