# Undervisited Radar

[![Undervisited Radar bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/zamrdzhu/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/zamrdzhu/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for make.fun's [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) bounty ($500 in USDC). `main.py` reads one snapshot of Roblox game records from `/input/<id>.in` and writes a ranked shortlist of the games under 25,000 visits most likely to pass 100,000 visits within 30 days to `/output/<id>.out`.

## How it works

- **Week kind from platform drift.** The median week-over-week change of daily visits of established games (25,000+ visits) reveals the kind of week: below ~0.89 nothing breaks out, so the answer is the empty list; above ~1.10 it is a viral week (list up to 10); in between, quiet weeks get a short, high-precision list and normal weeks a medium one.
- **30-day projection per game.** A game's sustained daily level (mean of the last 3 days, winsorized so one spike day cannot inflate it) is grown at its recent log-linear growth rate — fit over the days since release only, shrunk toward zero when the history is short, capped, and decaying day by day — and scaled by a staying-power factor from its favorites/visits ratio. Games released in the last 4 days are discounted: two days of history cannot prove a trend.
- **Pick rule.** A game is picked when its projected 30-day visits reach a share of the visits it still needs to hit 100,000, likeliest first. A single-day spike that fades is not a breakout; steady growth is.

## Run

```sh
python3 main.py
```

Python 3.13, standard library only, no network, deterministic, ~50 ms per snapshot.

## Results on the public examples

Verified with the kit's own checker (`node examples/reference/checker/pack/main.ts <input> <reference> <answer>`) and by running `main.py` twice per case with byte-identical outputs. 13 of 13 pass at the dev bar (score ≥ 0.4; ex1 and the three nothing-broke-out weeks score 1.0):

| case | kind | score |
| ---- | ---- | ----- |
| ex1 | example | 1.000 |
| p01–p03 | quiet | 0.613 / 0.613 / 0.765 |
| p04–p06 | normal | 0.509 / 0.494 / 0.510 |
| p07–p09 | viral | 0.473 / 0.824 / 0.498 |
| p10–p12 | nothing broke out | 1.000 / 1.000 / 1.000 |
