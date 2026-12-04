"""Dates the content calendar shows: public holidays, special periods, events and awareness days, each for a country
(ISO code) or for everywhere ("").

A company sees the dates of its target countries (Settings -> Market) and the global ones; public holidays of the extra
countries it chose under "Also show holidays for" appear as notes, not days off (for_market below).

Sources: UAE government announcements (MoHRE / FAHR / MoE) via Gulf News, Khaleej Times and The National, checked
2026-11-18; Saudi Arabia's private-sector holidays (HRSD) via published holiday guides, checked 2026-12-04; India
holiday lists. Islamic holidays depend on the moon sighting: future ones are "expected" until confirmed. Add a country's
dates here to cover it; COUNTRIES_WITH_HOLIDAYS updates by itself.

kind: holiday | period | event | awareness | business (served as other_holiday for an "also show" country)
status: confirmed | expected
"""

from datetime import date
from typing import Any

from core.constants.markets import COUNTRIES
from core.services import market

_E = list[dict[str, Any]]


def _d(s: str) -> date:
    return date.fromisoformat(s)


# (start, end inclusive, title, kind, country, status, note)
_ITEMS: list[tuple[str, str, str, str, str, str, str]] = [
    # ---- United Arab Emirates: public holidays ----
    ('2025-12-01', '2025-12-01', 'Commemoration Day', 'holiday', 'AE', 'confirmed', "Honours the UAE's martyrs"),
    ('2025-12-02', '2025-12-03', 'UAE National Day (Eid Al Etihad)', 'holiday', 'AE', 'confirmed', ''),
    ('2026-01-01', '2026-01-01', "New Year's Day", 'holiday', 'AE', 'confirmed', ''),
    ('2026-03-19', '2026-03-22', 'Eid Al Fitr holiday', 'holiday', 'AE', 'confirmed', 'Eid was on 20 March; Ramadan ran the full 30 days'),
    ('2026-05-26', '2026-05-26', 'Arafat Day', 'holiday', 'AE', 'confirmed', ''),
    ('2026-05-27', '2026-05-29', 'Eid Al Adha', 'holiday', 'AE', 'confirmed', 'Private sector off 26–29 May; back on 1 June'),
    ('2026-06-15', '2026-06-15', 'Hijri New Year (1448)', 'holiday', 'AE', 'confirmed', ''),
    ('2026-08-28', '2026-08-28', "Prophet Muhammad's Birthday (holiday)", 'holiday', 'AE', 'confirmed', 'The birthday was Tue 25 Aug; the holiday was moved to Friday'),
    ('2026-12-01', '2026-12-01', 'Commemoration Day', 'holiday', 'AE', 'expected', 'Check the official announcement'),
    ('2026-12-02', '2026-12-03', 'UAE National Day (Eid Al Etihad)', 'holiday', 'AE', 'expected', 'Fixed dates; the government may add days'),
    ('2027-01-01', '2027-01-01', "New Year's Day", 'holiday', 'AE', 'confirmed', ''),
    ('2027-03-09', '2027-03-11', 'Eid Al Fitr holiday', 'holiday', 'AE', 'expected', 'Depends on the moon sighting; may run to 12 March'),
    ('2027-05-15', '2027-05-15', 'Arafat Day', 'holiday', 'AE', 'expected', 'Depends on the moon sighting'),
    ('2027-05-16', '2027-05-18', 'Eid Al Adha', 'holiday', 'AE', 'expected', 'Depends on the moon sighting'),
    ('2027-06-06', '2027-06-06', 'Hijri New Year (1449)', 'holiday', 'AE', 'expected', 'Depends on the moon sighting; the holiday may be moved'),
    ('2027-08-14', '2027-08-14', "Prophet Muhammad's Birthday", 'holiday', 'AE', 'expected', 'The holiday may be moved to the start or end of a week'),
    ('2027-12-02', '2027-12-03', 'UAE National Day (Eid Al Etihad)', 'holiday', 'AE', 'expected', ''),
    # ---- Saudi Arabia: public holidays (private sector) ----
    ('2026-02-22', '2026-02-22', 'Founding Day', 'holiday', 'SA', 'confirmed', 'Fixed date'),
    ('2026-03-19', '2026-03-22', 'Eid Al Fitr holiday', 'holiday', 'SA', 'confirmed', 'Private sector: four days from the end of work on 18 March'),
    ('2026-05-26', '2026-05-29', 'Arafat Day and Eid Al Adha', 'holiday', 'SA', 'confirmed', 'Private sector: four days from Arafat Day'),
    ('2026-09-23', '2026-09-23', 'Saudi National Day', 'holiday', 'SA', 'confirmed', 'Fixed date'),
    ('2027-02-22', '2027-02-22', 'Founding Day', 'holiday', 'SA', 'confirmed', 'Fixed date'),
    ('2027-03-09', '2027-03-12', 'Eid Al Fitr holiday', 'holiday', 'SA', 'expected', 'Depends on the moon sighting'),
    ('2027-05-15', '2027-05-18', 'Arafat Day and Eid Al Adha', 'holiday', 'SA', 'expected', 'Depends on the moon sighting'),
    ('2027-09-23', '2027-09-23', 'Saudi National Day', 'holiday', 'SA', 'confirmed', 'Fixed date'),
    # ---- India: public and major regional holidays ----
    ('2025-12-25', '2025-12-25', 'Christmas', 'holiday', 'IN', 'confirmed', ''),
    ('2026-01-14', '2026-01-14', 'Pongal / Makar Sankranti', 'holiday', 'IN', 'confirmed', 'Regional: Tamil Nadu and others'),
    ('2026-01-26', '2026-01-26', 'Republic Day', 'holiday', 'IN', 'confirmed', 'National'),
    ('2026-03-04', '2026-03-04', 'Holi', 'holiday', 'IN', 'confirmed', 'Mainly north India'),
    ('2026-08-15', '2026-08-15', 'Independence Day', 'holiday', 'IN', 'confirmed', 'National'),
    ('2026-08-26', '2026-08-26', 'Onam (Thiruvonam)', 'holiday', 'IN', 'confirmed', 'Regional: Kerala'),
    ('2026-10-02', '2026-10-02', 'Gandhi Jayanti', 'holiday', 'IN', 'confirmed', 'National'),
    ('2026-10-20', '2026-10-20', 'Dussehra', 'holiday', 'IN', 'confirmed', ''),
    ('2026-11-08', '2026-11-08', 'Diwali', 'holiday', 'IN', 'confirmed', 'Many people take the surrounding days off'),
    ('2026-12-25', '2026-12-25', 'Christmas', 'holiday', 'IN', 'confirmed', ''),
    ('2027-01-15', '2027-01-15', 'Pongal / Makar Sankranti', 'holiday', 'IN', 'expected', 'Some lists give 14 January'),
    ('2027-01-26', '2027-01-26', 'Republic Day', 'holiday', 'IN', 'confirmed', 'National'),
    ('2027-03-22', '2027-03-22', 'Holi', 'holiday', 'IN', 'expected', 'Some lists give 23 March'),
    ('2027-08-15', '2027-08-15', 'Independence Day', 'holiday', 'IN', 'confirmed', 'National'),
    ('2027-09-12', '2027-09-12', 'Onam (Thiruvonam)', 'holiday', 'IN', 'expected', 'Regional: Kerala'),
    ('2027-10-02', '2027-10-02', 'Gandhi Jayanti', 'holiday', 'IN', 'confirmed', 'National'),
    ('2027-10-09', '2027-10-09', 'Dussehra', 'holiday', 'IN', 'expected', ''),
    ('2027-10-29', '2027-10-29', 'Diwali', 'holiday', 'IN', 'expected', ''),
    ('2027-12-25', '2027-12-25', 'Christmas', 'holiday', 'IN', 'confirmed', ''),
    # ---- Special periods ----
    ('2026-02-18', '2026-03-19', 'Ramadan', 'period', '', 'confirmed', 'Shorter working hours; people are online later in the evening'),
    ('2027-02-08', '2027-03-09', 'Ramadan', 'period', '', 'expected', 'Depends on the moon sighting'),
    ('2026-07-01', '2026-08-31', 'Summer', 'period', 'AE', 'confirmed', 'Many residents travel; activity is usually lower'),
    ('2027-07-01', '2027-08-31', 'Summer', 'period', 'AE', 'confirmed', 'Many residents travel; activity is usually lower'),
    ('2025-12-08', '2026-01-04', 'UAE school winter break', 'period', 'AE', 'confirmed', 'MoE calendar 2025–26; some private schools differ'),
    ('2026-03-16', '2026-03-29', 'UAE school spring break', 'period', 'AE', 'confirmed', 'MoE calendar 2025–26; some private schools differ'),
    ('2026-07-03', '2026-08-30', 'UAE school summer break', 'period', 'AE', 'confirmed', 'Classes resumed on 31 August'),
    ('2026-10-12', '2026-10-18', 'UAE school mid-term break', 'period', 'AE', 'confirmed', 'MoE calendar 2026–27'),
    ('2026-12-14', '2027-01-03', 'UAE school winter break', 'period', 'AE', 'confirmed', 'MoE calendar 2026–27'),
    ('2027-04-05', '2027-04-11', 'UAE school spring break', 'period', 'AE', 'confirmed', 'MoE calendar 2026–27'),
    ('2027-07-03', '2027-08-31', 'UAE school summer break', 'period', 'AE', 'expected', 'The 2026–27 school year ends on 2 July'),
    # ---- Industry events ----
    ('2026-11-10', '2026-11-12', 'GESS Dubai (education)', 'event', 'AE', 'confirmed', 'Dubai World Trade Centre: schools, edtech, LMS'),
    ('2026-12-07', '2026-12-11', 'GITEX Global', 'event', 'AE', 'confirmed', 'Moved to December and to Expo City Dubai this year'),
    # ---- Awareness days worth a post ----
    ('2026-01-24', '2026-01-24', 'International Day of Education', 'awareness', '', 'confirmed', ''),
    ('2026-02-10', '2026-02-10', 'Safer Internet Day', 'awareness', '', 'confirmed', 'Second Tuesday of February'),
    ('2026-03-08', '2026-03-08', "International Women's Day", 'awareness', '', 'confirmed', ''),
    ('2026-08-28', '2026-08-28', "Emirati Women's Day", 'awareness', 'AE', 'confirmed', ''),
    ('2026-10-01', '2026-10-31', 'Cybersecurity Awareness Month', 'awareness', '', 'confirmed', ''),
    ('2026-10-05', '2026-10-05', "World Teachers' Day", 'awareness', '', 'confirmed', ''),
    ('2026-11-03', '2026-11-03', 'UAE Flag Day', 'awareness', 'AE', 'confirmed', ''),
    ('2027-01-24', '2027-01-24', 'International Day of Education', 'awareness', '', 'confirmed', ''),
    ('2027-02-09', '2027-02-09', 'Safer Internet Day', 'awareness', '', 'confirmed', 'Second Tuesday of February'),
    ('2027-03-08', '2027-03-08', "International Women's Day", 'awareness', '', 'confirmed', ''),
    ('2027-08-28', '2027-08-28', "Emirati Women's Day", 'awareness', 'AE', 'confirmed', ''),
    ('2027-10-01', '2027-10-31', 'Cybersecurity Awareness Month', 'awareness', '', 'confirmed', ''),
    ('2027-10-05', '2027-10-05', "World Teachers' Day", 'awareness', '', 'confirmed', ''),
    ('2027-11-03', '2027-11-03', 'UAE Flag Day', 'awareness', 'AE', 'confirmed', ''),
]

# Quarter ends: a useful hook for finance and operations content everywhere
_QUARTER_ENDS = ['2025-12-31', '2026-03-31', '2026-06-30', '2026-09-30', '2026-12-31', '2027-03-31', '2027-06-30', '2027-09-30', '2027-12-31']

# The countries whose public holidays are listed here
COUNTRIES_WITH_HOLIDAYS = sorted({r[4] for r in _ITEMS if r[3] == "holiday"})

# Which periods the posting-time model treats as their own kind of day
PERIOD_TAGS = {"Ramadan": "ramadan", "Summer": "summer"}


def all_items() -> _E:
    out: _E = []
    for start, end, title, kind, country, status, note in _ITEMS:
        out.append({"start": start, "end": end, "title": title, "kind": kind, "country": country, "status": status, "note": note})
    for q in _QUARTER_ENDS:
        out.append({"start": q, "end": q, "title": "Quarter end", "kind": "business", "country": "", "status": "confirmed",
                    "note": "Many businesses close their books for the quarter"})
    return out


def for_market() -> _E:
    """The dates for the request's company: global ones, its target countries' ones, and the public holidays of its
    extra holiday countries (kind other_holiday). Each carries the country's name ("" for global ones) and a tag for
    Ramadan and summer."""
    p = market.profile()
    targets, extra = set(p["target_countries"]), set(p["holiday_countries"]) - set(p["target_countries"])
    out: _E = []
    for i in all_items():
        c = i["country"]
        if c and c not in targets and not (i["kind"] == "holiday" and c in extra):
            continue
        kind = "other_holiday" if c in extra else i["kind"]
        tag = PERIOD_TAGS.get(i["title"]) if i["kind"] == "period" else None
        out.append({**i, "kind": kind, "country": COUNTRIES[c]["name"] if c in COUNTRIES else c, "tag": tag})
    return out


def items_between(start: date, end: date) -> _E:
    """The company's dates overlapping start..end (inclusive)."""
    return [i for i in for_market() if _d(i["start"]) <= end and _d(i["end"]) >= start]


def covered_years() -> tuple[int, int]:
    days = [_d(i["start"]) for i in all_items()]
    return min(days).year, max(days).year


__all__ = ["COUNTRIES_WITH_HOLIDAYS", "all_items", "covered_years", "for_market", "items_between"]
