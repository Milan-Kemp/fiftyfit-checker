"""Draaien met: python test_check_fiftyfit.py"""
from datetime import date

from check_fiftyfit import parse_month


def cell(day, lessons=""):
    return f"<!-- Day Number --><span> {day} </span>{lessons}"


def lesson(sid, start, name, count):
    return f"<div x-on:click=\"go('?lesson={sid}')\"><div>{start}</div><div>{name}</div><span> {count} </span></div>"


# Januari 2099 begint op donderdag, dus de kalender begint op ma 29 december
page = "".join([
    cell(29), cell(30), cell(31),
    cell(1, lesson(1, "11:45", "Fifty-fit", "49/50") + lesson(2, "13:00", "Fifty-fit", "50/50")),
    cell(2, lesson(3, "11:00", "Fifty-fit", "0") + lesson(4, "12:00", "Aquajoggen", "0/50")),
])
slots = parse_month(page, date(2099, 1, 1))
assert [(s["id"], s["date"], s["time"]["start"], s["availability"]["amount"]) for s in slots] == [
    (1, "2099-01-01", "11:45", 1),
    (2, "2099-01-01", "13:00", 0),
    (3, "2099-01-02", "11:00", 0),
]
assert all(s["selectable"] for s in slots)

# Klopt de opbouw niet meer, dan moet het hard falen in plaats van stil verkeerde data geven
try:
    parse_month(cell(5), date(2099, 1, 1))
except RuntimeError:
    pass
else:
    raise AssertionError("verkeerde dag niet opgemerkt")

print("ok")
