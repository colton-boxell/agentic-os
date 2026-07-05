#!/usr/bin/env python3
"""
Resolve today's training sessions from the macrocycle.
Usage: python3 training_today.py [YYYY-MM-DD]
Prints a compact training summary for the daily brief.
"""
import sys
from datetime import date, timedelta

GPP_START   = date(2026, 6, 29)
COMP_DATE   = date(2026, 10, 3)
RECOVERY_START = date(2026, 10, 5)
RECOVERY_END   = date(2026, 10, 18)

# Phase week boundaries (inclusive)
PHASE_MAP = [
    (date(2026, 6, 21), date(2026, 6, 27), "Recovery",    None),   # post-competition recovery
    (date(2026, 6, 29), date(2026, 7,  5), "GPP",         1),
    (date(2026, 7,  6), date(2026, 7, 12), "GPP",         2),
    (date(2026, 7, 13), date(2026, 7, 19), "GPP",         3),
    (date(2026, 7, 20), date(2026, 7, 26), "GPP Deload",  4),
    (date(2026, 7, 27), date(2026, 8,  2), "GPP",         5),
    (date(2026, 8,  3), date(2026, 8,  9), "SPP",         6),
    (date(2026, 8, 10), date(2026, 8, 16), "SPP",         7),
    (date(2026, 8, 17), date(2026, 8, 23), "SPP",         8),
    (date(2026, 8, 24), date(2026, 8, 30), "SPP Deload",  9),
    (date(2026, 8, 31), date(2026, 9,  6), "SPP",         10),
    (date(2026, 9,  7), date(2026, 9, 13), "Peaking",     11),
    (date(2026, 9, 14), date(2026, 9, 20), "Peaking",     12),
    (date(2026, 9, 21), date(2026, 9, 27), "Peaking",     13),
    (date(2026, 9, 28), date(2026, 10, 4), "Competition", 14),
    (date(2026, 10, 5), date(2026, 10,18), "Post-Comp",   None),
]

# Sessions per phase × weekday (0=Mon … 6=Sun)
# Each entry: (time, description, venue, intent)
SESSIONS = {
    "GPP": {
        0: [("7:00 AM",  "S&C — Session A (Lower Body)",        "Anytime Fitness",    "Back squat · RDL · BSS · Zone 2"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Takedowns · live wrestling"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Positional drilling (GPP = not full rolling)")],
        1: [("6:00 AM",  "Golden Bears Wrestling (optional)",    "UofA",               "Early technical session"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Striking — MMA-specific")],
        2: [("7:00 AM",  "S&C — Session B (Upper Pull)",         "Anytime Fitness",    "Pull-ups · rows · bench · grip"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Competition wrestling"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Positional/specific work")],
        3: [("6:00 AM",  "Golden Bears Wrestling (optional)",    "UofA",               "Early session"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Striking — MMA-specific")],
        4: [("7:00 AM",  "S&C — Session C (Full Body + Aerobic)","Anytime Fitness",    "Trap bar DL · OHP · 6 × 400 m"),
            ("6:30 PM",  "NoGi Wrestling",                      "Ludus",              "Full live rolling — highest mat intensity")],
        5: [("10:00 AM", "Golden Bears Wrestling",               "UofA",               "Competition simulation rounds"),
            ("12:00 PM", "Adult MMA",                           "Ludus",              "Striking + grappling integration")],
        6: [("Morning",  "Active recovery",                      "—",                  "Walk · swim · mobility only")],
    },
    "GPP Deload": {
        0: [("7:00 AM",  "S&C — Session A (Lower Body) DELOAD",  "Anytime Fitness",    "−40% sets · hold RPE · back squat · RDL"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Reduced — no hard rounds"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Positional only — no full rolling")],
        1: [("6:00 AM",  "Golden Bears Wrestling (optional)",    "UofA",               "Light technical"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Light — technical focus")],
        2: [("7:00 AM",  "S&C — Session B (Upper Pull) DELOAD",  "Anytime Fitness",    "−40% sets · pull-ups · rows · grip"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Reduced volume"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "2-exercise FCT only")],
        3: [("6:00 AM",  "Golden Bears Wrestling (optional)",    "UofA",               "Light technical"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Light — technical focus")],
        4: [("7:00 AM",  "S&C — Session C DELOAD",               "Anytime Fitness",    "−40% volume · aerobic at RPE ≤7"),
            ("6:30 PM",  "NoGi Wrestling",                      "Ludus",              "Positional only — cut hard rounds 50%")],
        5: [("10:00 AM", "Golden Bears Wrestling",               "UofA",               "Light rounds — deload week"),
            ("12:00 PM", "Adult MMA",                           "Ludus",              "Technical work only")],
        6: [("Morning",  "Active recovery",                      "—",                  "Walk · swim · mobility only")],
    },
    "SPP": {
        0: [("7:00 AM",  "S&C — Session A (Max Strength Lower)", "Anytime Fitness",    "Heavy squat + plyometrics · 82–85% anchors"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Full live rounds"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Live rolling")],
        1: [("6:00 AM",  "Golden Bears Wrestling (MANDATORY)",   "UofA",               "Double day — mandatory SPP"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Hard striking rounds")],
        2: [("7:00 AM",  "S&C — Session B (Max Strength Upper)", "Anytime Fitness",    "Heavy pull-ups + press · full FCT"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Full live rounds"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Live rolling")],
        3: [("6:00 AM",  "Golden Bears Wrestling (MANDATORY)",   "UofA",               "Double day — mandatory SPP"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Hard striking rounds")],
        4: [("7:00 AM",  "S&C — Session C (Full Body + Lactate)","Anytime Fitness",    "Lactate threshold · full FCT complex"),
            ("6:30 PM",  "NoGi Wrestling",                      "Ludus",              "Live rolling")],
        5: [("10:00 AM", "Golden Bears Wrestling",               "UofA",               "Competition sim rounds"),
            ("12:00 PM", "Adult MMA",                           "Ludus",              "Full MMA integration — hardest day of week")],
        6: [("—",        "Full rest",                            "—",                  "SPP demands it — no training")],
    },
    "SPP Deload": {
        0: [("7:00 AM",  "S&C — Session A DELOAD (hold intensity)","Anytime Fitness",  "−40% volume · 85–90% anchors"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Reduced — hold quality"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "2 complexes only")],
        1: [("6:00 AM",  "Golden Bears Wrestling",               "UofA",               "Optional — drop if HRV low"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Technical focus")],
        2: [("7:00 AM",  "S&C — Session B DELOAD",               "Anytime Fitness",    "−40% volume · hold intensity"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Reduced"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Drop one Ludus if HRV flagged")],
        3: [("6:00 AM",  "Golden Bears Wrestling",               "UofA",               "Optional — drop if HRV low"),
            ("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Technical focus")],
        4: [("7:00 AM",  "S&C — Session C DELOAD",               "Anytime Fitness",    "−40% volume · lactate lite"),
            ("6:30 PM",  "NoGi Wrestling",                      "Ludus",              "Positional focus")],
        5: [("10:00 AM", "Golden Bears Wrestling",               "UofA",               "Deload sim — quality over quantity"),
            ("12:00 PM", "Adult MMA",                           "Ludus",              "Technical work")],
        6: [("—",        "Full rest",                            "—",                  "Deload Sunday — complete rest")],
    },
    "Peaking": {
        0: [("7:00 AM",  "S&C — Session A (Heavy Full Body)",    "Anytime Fitness",    "CNS prime — heavy · low volume · 88–90%"),
            ("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Sharp technical rounds only")],
        1: [("6:00 PM",  "Alliance Boxing Sparring",             "Alliance Boxing",    "Light sparring — technical focus")],
        2: [("5:00 PM",  "Golden Bears Wrestling",               "UofA",               "Light positional wrestling"),
            ("6:45 PM",  "Adult NoGi",                          "Ludus",              "Technical drilling only — no full rolling")],
        3: [("7:00 AM",  "S&C — Session B (Power + Upper)",      "Anytime Fitness",    "Jump squats · med ball · speed work · 90–92%"),
            ("6:00 PM",  "Alliance Boxing Sparring (light)",     "Alliance Boxing",    "Optional — feel-based")],
        4: [("6:30 PM",  "NoGi Wrestling",                      "Ludus",              "Light positional sparring")],
        5: [("10:00 AM", "Golden Bears Wrestling",               "UofA",               "Competition simulation — treat like a match"),
            ("12:00 PM", "Adult MMA",                           "Ludus",              "Optional — skip if fatigued")],
        6: [("—",        "Off",                                  "—",                  "Full rest")],
    },
    "Competition": {
        0: [("7:00 AM",  "Optional light S&C (<70% 1RM)",        "Anytime Fitness",    "3–5 reps only · no conditioning"),
            ("—",        "Light technical drilling",             "Ludus/UofA",         "No hard rounds")],
        1: [("—",        "Light technical drilling",             "Ludus/UofA",         "No intensity")],
        2: [("—",        "Light technical drilling",             "Ludus/UofA",         "No intensity")],
        3: [("—",        "Light technical drilling",             "Ludus/UofA",         "No intensity")],
        4: [("—",        "REST",                                 "—",                  "Full rest before competition")],
        5: [("—",        "COMPETE",                             "Competition venue",   "Oct 3 — main event")],
        6: [("—",        "Rest",                                 "—",                  "Post-competition recovery")],
    },
    "Post-Comp": {
        0: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
        1: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
        2: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
        3: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
        4: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
        5: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
        6: [("—", "Active recovery", "—", "Walk · swim · mobility only. No lifting, no hard rolling.")],
    },
    "Recovery": {
        0: [("—", "Recovery week — no S&C, no hard rolling", "—", "Walk · swim · light mobility 20–30 min")],
        1: [("—", "Recovery week — no S&C, no hard rolling", "—", "Walk · swim · light mobility 20–30 min")],
        2: [("—", "Recovery week — no S&C, no hard rolling", "—", "Walk · swim · light mobility 20–30 min")],
        3: [("—", "Recovery week — no S&C, no hard rolling", "—", "Walk · swim · light mobility 20–30 min")],
        4: [("—", "Recovery week — no S&C, no hard rolling", "—", "Walk · swim · light mobility 20–30 min")],
        5: [("—", "Optional light positional drilling",       "—", "No intensity — feel-based only")],
        6: [("—", "Rest",                                     "—", "Competition aftermath — full rest")],
    },
}


def resolve_phase(d: date):
    for start, end, phase, week in PHASE_MAP:
        if start <= d <= end:
            return phase, week
    return None, None


def main():
    if len(sys.argv) > 1:
        d = date.fromisoformat(sys.argv[1])
    else:
        from datetime import date as _date
        d = _date.today()

    phase, week = resolve_phase(d)

    if phase is None:
        print(f"Outside macrocycle — no structured training scheduled for {d}.")
        return

    phase_key = phase
    if phase_key not in SESSIONS:
        print(f"Phase '{phase}' has no session data.")
        return

    weekday = d.weekday()  # 0=Mon, 6=Sun
    sessions = SESSIONS[phase_key].get(weekday, [])

    week_label = f"Week {week} — " if week else ""
    header = f"Phase: {phase} ({week_label}{d.strftime('%A %b %d')})"
    print(header)
    print()

    if not sessions:
        print("No sessions scheduled.")
        return

    for time_str, name, venue, intent in sessions:
        if time_str and time_str != "—":
            print(f"  {time_str}  {name} @ {venue}")
        else:
            print(f"  {name} @ {venue}")
        print(f"           → {intent}")

    # Deload/competition flags
    if "Deload" in phase:
        print()
        print("  ⚠ DELOAD WEEK — all S&C at −40% volume; hold RPE/intensity.")
    if phase == "Competition" and weekday == 5:
        print()
        print("  ★ COMPETITION DAY — Oct 3, 2026")


if __name__ == "__main__":
    main()
