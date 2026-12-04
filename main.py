#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out. Python 3.13, standard library only, no network, deterministic.

Method (fitted on the 12 public practice snapshots):
  * Week kind comes from platform drift: the median week-over-week change of
    daily visits of established games (visits >= 25,000). Drift below ~0.89
    means a week where nothing breaks out, so the answer is the empty list;
    drift above ~1.10 is a viral week (list up to 10); in between, quiet
    weeks get a short, high-precision list and normal weeks a medium one.
  * Each eligible game (visits < 25,000) gets a 30-day projection: its
    sustained daily level (mean of the last 3 days, winsorized so a single
    spike day cannot inflate it) grown at its recent log-linear growth rate
    (fit over the days since release only, shrunk toward zero when the
    history is short, capped, and decaying day by day), times a staying-power
    factor from its favorites/visits ratio. Games younger than 5 days are
    discounted: a 2-day history cannot prove a trend.
  * A game is picked when its projected 30-day visits reach a share of the
    visits it still needs to hit 100,000, ranked likeliest first.
"""

import json
import math
import os
import sys

# Fitted constants (see module docstring; tuned on the 12 practice weeks).
RMAX = 0.11          # cap on the daily log-growth rate used in projection
DECAY = 0.99         # per-day decay of the growth rate in the projection
SHRINK = 3.0         # slope shrinkage: n_obs / (n_obs + SHRINK)
FAV_W = 6.0          # weight of (favorites/visits - 0.05) in the multiplier
YOUNG_PEN = 0.5      # discount for games released <= 4 days ago
DAILY_CAP = 20000.0  # cap on a single projected day (saturation)
DRIFT_EMPTY = 0.89   # below this drift, answer the empty list
DRIFT_VIRAL = 1.10   # above this drift, it is a viral week
DRIFT_NORMAL = 0.98  # above this drift (and below viral), a normal week
THRESH_QUIET = 1.0   # projected/needed share required, quiet week
THRESH_NORMAL = 0.8  # projected/needed share required, normal week
THRESH_VIRAL = 0.4   # projected/needed share required, viral week
MAX_QUIET = 3
MAX_NORMAL = 6
MAX_VIRAL = 10
HORIZON = 30         # days projected forward


def median(values):
    vals = sorted(values)
    n = len(vals)
    if n == 0:
        return 0.0
    if n % 2:
        return float(vals[n // 2])
    return (vals[n // 2 - 1] + vals[n // 2]) / 2.0


def platform_drift(games):
    """Median week-over-week change of daily visits of established games."""
    ratios = []
    for game in games:
        if game.get("visits", 0) < 25000:
            continue
        dv = game.get("daily_visits") or []
        if len(dv) < 14:
            continue
        first = sum(dv[:7]) / 7.0
        second = sum(dv[7:14]) / 7.0
        if first > 0:
            ratios.append(second / first)
    if not ratios:
        return 1.0
    return median(ratios)


def game_score(game):
    """Projected 30-day visits as a share of the visits still needed."""
    visits = game.get("visits", 0)
    if visits >= 25000:
        return 0.0
    dv = game.get("daily_visits") or []
    if not dv:
        return 0.0
    dsr = game.get("days_since_release", len(dv))
    try:
        dsr = int(dsr)
    except (TypeError, ValueError):
        dsr = len(dv)
    # Only the days since release carry signal; earlier entries are zeros.
    k = max(1, min(dsr, len(dv)))
    tail = dv[-k:]
    nonzero = sorted(v for v in tail if v > 0)
    med = float(nonzero[len(nonzero) // 2]) if nonzero else 0.0
    cap = max(3.0 * med, 50.0)
    wins = [min(float(v), cap) for v in tail]
    # Sustained level: mean of the last three (winsorized) days.
    last3 = wins[-3:]
    level = sum(last3) / len(last3)
    if level <= 0:
        return 0.0
    # Recent log-linear growth rate over the available history.
    if len(wins) >= 2:
        xs = list(range(len(wins)))
        ly = [math.log(v + 1.0) for v in wins]
        xm = sum(xs) / len(xs)
        ym = sum(ly) / len(ly)
        den = sum((x - xm) ** 2 for x in xs)
        slope = sum((x - xm) * (y - ym) for x, y in zip(xs, ly)) / den if den else 0.0
    else:
        slope = 0.0
    n_obs = len(wins)
    rate = slope * (n_obs / (n_obs + SHRINK))
    rate = max(0.0, min(rate, RMAX))
    # Project 30 days with a slowly decaying growth rate.
    total = 0.0
    cur = level
    rr = rate
    for _ in range(HORIZON):
        total += min(cur, DAILY_CAP)
        cur *= 1.0 + rr
        rr *= DECAY
    fav = game.get("favorites", 0) / max(1, visits)
    mult = 1.0 + FAV_W * (fav - 0.05)
    if dsr <= 4:
        mult *= YOUNG_PEN
    need = 100000 - visits
    if need <= 0:
        return 0.0
    return total * mult / need


def rank(snapshot):
    games = snapshot.get("games", [])
    drift = platform_drift(games)
    if drift < DRIFT_EMPTY:
        return []
    if drift > DRIFT_VIRAL:
        thresh, limit = THRESH_VIRAL, MAX_VIRAL
    elif drift > DRIFT_NORMAL:
        thresh, limit = THRESH_NORMAL, MAX_NORMAL
    else:
        thresh, limit = THRESH_QUIET, MAX_QUIET
    scored = []
    for game in games:
        if game.get("visits", 0) >= 25000:
            continue
        s = game_score(game)
        if s >= thresh:
            scored.append((s, game["id"]))
    # Highest projected share first; id breaks ties deterministically.
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:limit]]


def find_input():
    if len(sys.argv) > 1:
        return sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    in_dir = "/input"
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        raise SystemExit("no .in file found in /input")
    name = names[0]
    stem = name[:-3]
    return os.path.join(in_dir, name), os.path.join("/output", stem + ".out")


def main():
    in_path, out_path = find_input()
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank(snapshot)
    if out_path is None:
        out_path = os.path.join("/output", os.path.basename(in_path)[:-3] + ".out")
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()
