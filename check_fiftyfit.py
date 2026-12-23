"""
Checkt FiftyFit (Leeghwaterbad, Spurd) op vrije plekken en stuurt een
push via ntfy.sh zodra een volle les plekken vrij krijgt.

Instellen via environment variables:
  NTFY_TOPIC   verplicht, je eigen geheime ntfy-topicnaam
  WEEKDAYS     optioneel, bv "0,2"  (0=ma ... 6=zo). Leeg = alle dagen
  TIMES        optioneel, bv "11:00,13:00". Leeg = alle tijden
"""
import json
import os
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

# Openbaar FiftyFit-rooster (Dewi Online), zoals ingesloten op BOOK_URL
ROOSTER_URL = (
    "https://spurd.dewi-online.nl/iframe/lessons/club/940"
    "?signature=1bad3f681675a05f0a9bb1029e37324756c984fd5a69bf57f1c00233b73e26b5"
    "&activity=8536&view=month&date="
)
BOOK_URL = "https://leeghwaterbad.nl/aanbod/fiftyfit/"
# shortcut: lessen verder dan 9 maanden vooruit worden niet gezien, ophogen als Spurd verder vooruit plant
MAANDEN = 9
STATE_FILE = Path("state.json")
DAGEN = ["ma", "di", "wo", "do", "vr", "za", "zo"]


def parse_month(page, first):
    """Haalt de lessen uit de maandkalender die `first` (de 1e van de maand) bevat."""
    day = first - timedelta(days=first.weekday())  # de kalender begint op maandag
    slots = []
    for cell in page.split("<!-- Day Number -->")[1:]:
        number = re.search(r">\s*(\d+)\s*<", cell)
        if not number or int(number[1]) != day.day:
            raise RuntimeError(f"Rooster heeft een andere opbouw dan verwacht (bij {day})")
        parts = re.split(r"lesson=(\d+)'\)", cell)
        for sid, lesson in zip(parts[1::2], parts[2::2]):
            if "fifty" not in lesson.lower():
                continue
            start = re.search(r">\s*(\d\d:\d\d)\s*<", lesson)[1]
            # "49/50" = aanmeldingen/maximum; zonder maximum is niet te zien of er plek is
            count = re.search(r">\s*(\d+)\s*/\s*(\d+)\s*<", lesson)
            free = max(0, int(count[2]) - int(count[1])) if count else 0
            slots.append({
                "id": int(sid),
                "date": day.isoformat(),
                "time": {"start": start},
                "availability": {"amount": free},
                "selectable": day >= date.today(),
            })
        day += timedelta(days=1)
    return slots


def get_slots():
    slots = {}
    first = date.today().replace(day=1)
    for _ in range(MAANDEN):
        req = urllib.request.Request(
            ROOSTER_URL + first.isoformat(), headers={"User-Agent": "Mozilla/5.0 (plekken-checker)"}
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8")
        if "<!-- Day Number -->" not in page:
            raise RuntimeError("Geen kalender gevonden: is het rooster van Spurd veranderd?")
        slots.update({slot["id"]: slot for slot in parse_month(page, first)})  # randdagen staan in twee maanden
        first = (first + timedelta(days=32)).replace(day=1)
    if not slots:
        raise RuntimeError("Geen FiftyFit-lessen gevonden: is het rooster van Spurd veranderd?")
    return list(slots.values())


def matches_filter(slot):
    weekdays = os.environ.get("WEEKDAYS", "").strip()
    times = os.environ.get("TIMES", "").strip()
    d = date.fromisoformat(slot["date"])
    if weekdays and str(d.weekday()) not in weekdays.split(","):
        return False
    if times and slot["time"]["start"] not in times.split(","):
        return False
    return True


def notify(message):
    topic = os.environ["NTFY_TOPIC"]
    req = urllib.request.Request(
        f"https://ntfy.sh/{topic}",
        data=message.encode("utf-8"),
        headers={"Title": "FiftyFit: plek vrij!", "Click": BOOK_URL, "Tags": "swimmer"},
    )
    urllib.request.urlopen(req, timeout=20)


def main():
    previous = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    slots = get_slots()
    current = {}
    newly_free = []

    for slot in slots:
        sid = str(slot["id"])
        free = slot["availability"]["amount"] if slot["selectable"] else 0
        current[sid] = free

        if not matches_filter(slot):
            continue
        was_free = previous.get(sid, 0)
        # Melding als een les van 0 naar >0 gaat (of nieuw verschijnt met plek)
        if free > 0 and was_free == 0:
            d = date.fromisoformat(slot["date"])
            newly_free.append(
                f"{DAGEN[d.weekday()]} {d.strftime('%d-%m')} {slot['time']['start']}: {free} vrij"
            )

    # Eerste run: alleen state opslaan, geen spam met alles wat nu al vrij is
    if previous and newly_free:
        notify("\n".join(newly_free))
        print("Melding verstuurd:\n" + "\n".join(newly_free))
    else:
        print(f"Geen nieuwe plekken ({len(slots)} lessen gecheckt).")

    STATE_FILE.write_text(json.dumps(current, indent=0))


if __name__ == "__main__":
    main()
