# The World in One Image — Saturday 5 December 2026

[![make.fun · news-image-20261205](https://make.fun/badge/news-image-20261205.svg)](https://make.fun/bounty/news-image-20261205?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205)
[![rank](https://make.fun/badge/news-image-20261205/Trellisy/news-image-20261205/rank.svg)](https://make.fun/bounty/news-image-20261205/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205)
[![reward](https://make.fun/badge/news-image-20261205/Trellisy/news-image-20261205/reward.svg)](https://make.fun/bounty/news-image-20261205?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205)

One image that sums up the world news of Saturday 5 December 2026 — 39 stories
across 11 regions, 13 drawn scene cards, a world map with numbered pins, a
UTC timeline, a numbers strip and 26 more one-line stories, plus a HOW SURE
legend and a DATE CHECK bar naming the other days' stories left out (Bolton's
sentencing, the RBI rate hike, Italy's general strike, Yoon's cut sentence,
Kim's train home, Kyiv's day of mourning, the Paris shadow-fleet talks — all
4 December; Huang's testimony itself, the permitting overhaul and the Kyiv
mall strike — 1–3 December).

Lead stories: a US F-16 goes down near the Strait of Hormuz and its pilot is
rescued by a drone boat; Trump names Mike Waltz White House press secretary;
militants storm Barrick's Reko Diq mine in Balochistan and take 20+ hostages;
Gambia votes as Barrow seeks a third term; a truck fire kills 26 in a Fujian
highway tunnel; a recount confirms Labour's win in a New Zealand electorate;
Russian missiles hit Kyiv homes; the Ebola outbreak tops 12,500 cases; the
House releases the 253-page transcript of Nvidia chief Jensen Huang's
testimony; Edmundo González returns from exile in Caracas; Houthi fire hits
Riyadh for a third night; the Papua toll rises to 64; Trump says the US is
running Venezuela.

## How it works

`main.py` draws the whole picture in code with Pillow — flat hand-drawn-style
illustrations, no photos, no network, no third-party packages beyond Pillow.
It renders at 2048×2048 and downscales to 1024×1024, then writes
`/output/entry.png` (or wherever `MAKEFUN_OUTPUT_DIR` points). Running it
twice writes byte-identical output (verified: same SHA-256 on repeat runs).

```
python3 main.py
```

Output: 1024×1024 PNG, 708,662 bytes (under the 1 MiB cap).

`entry.png` in this repo is the image the program produces, kept here for
reference; the program itself is the entry.

## Sources

Reuters, Al Jazeera, WION, Xinhua, Africa CDC, Globe TV, CCTV, AFP, House
Foreign Affairs Committee, CENTCOM, Ghanaian Times, GaiaDB, myKhel,
Inshorts, ESPN, Wisevoter. Every story carries its source and a UTC time on
the image; every story carries a status badge (DONE / SAID / REPORTED /
OFFICIAL) under the HOW SURE legend.
