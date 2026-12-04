# F1 stats

Two views of Formula 1 seasons, hosted with GitHub Pages:

- **Race pace** (`pace/`): team-mate against team-mate for every season from 2005 (2005–2017 from lap times only, see below), in five views: actual (raw) pace, fuel-and-tyre corrected, clean air, clean air with damage removed, and qualifying. Each team page has every race's gap against what form predicted, a track-type breakdown, stint/fuel/traffic/tyre splits, a lap chart, and an **all seasons together** panel that pools every race a pair shared, across all seasons.
- **Points & luck** (`luck/`): the top eight's standings recounted with bad luck undone (mechanical failures, being taken out, team blunders, safety-car timing), with knock-on effects for everyone else. Built for 2025 and 2026 so far.

The season picker at the top is the master setting; it carries across both sections.

## Data

| Source | Used for |
|---|---|
| [TracingInsights](https://github.com/TracingInsights) season archives (FastF1 / F1 live timing, 2018+) | lap times, sector timestamps, tyres, pit laps, track status, qualifying |
| [TracingInsights RaceData](https://github.com/TracingInsights/RaceData) (Ergast/Jolpica tables) | 2005–2017: lap times, pit stops, qualifying, safety cars; 2018–19 official results; previous-season standings for the left/right order where no odds exist |
| [Jolpica-F1](https://github.com/jolpica/jolpica-f1) (Ergast successor) | official classification (DSQs, post-race penalties), qualifying Q1/Q2/Q3 times where the archive has no segment labels |
| [OpenF1](https://openf1.org) (2023+) | tyre stints, to fill laps where the archive has no compound or tyre age |
| Race reports (Formula1.com, The Race, Motorsport.com/Autosport, Sky Sports, ESPN, PlanetF1, team reports) | damage lists, bad-luck incidents |
| Pre-season bookmaker odds (sources in `pipeline/odds/`, 2020+) | which driver sits on the left; before 2020 the previous championship order (generated) |

No API keys are needed. `pace/data/<year>/crosscheck.json` lists every place the sources disagree (written by the workflow).

## Updating

After a race weekend: **Actions → Update data → Run workflow** (leave "years" blank for the current season). It downloads the archive, cross-checks it against Jolpica and OpenF1, reruns the model, regenerates `allyears.json` and rebuilds the pages, then commits.

Locally: `pip install numpy pandas && python -I pipeline/update.py 2026` (add `--no-crossref` if Jolpica/OpenF1 aren't reachable).

Hand-maintained inputs:
- `pipeline/issues/<year>.json`: documented damage / car problems (drives the "damage removed" view; 2026 only so far)
- `pipeline/odds/<year>.json`: pre-season title odds and tiebreaks (2005–2019 are generated from the previous championship by `legacy.py odds`; replace with real odds if you find them)
- `pipeline/takeaways/<year>.json`: hand-written team takeaways (other seasons get generated ones)
- `src/luck/data_<year>.js`: race and sprint positions plus bad-luck incidents for the luck page. Add a file to add a season.

## Layout

```
index.html, pace/, luck/, assets/   built site (served by Pages)
src/                                page templates and luck data
pipeline/                           fetch, crossref, legacy, analyze, orient, takeaways, combine, build_site, update
```

## Method, briefly

One robust regression per race over the whole field: driver + lap (fuel/track evolution) + compound + compound × tyre age + traffic. Clean air = at least 2 s to the car ahead at the start line, both sector lines and the finish line, from every car's crossing times. Gaps are % of lap time; positive = the left driver is quicker. Seasons combine races with capped inverse-variance weights. Full notes are under "How the numbers are made" on each page.

**2005–2017** have no live-timing archive, so `pipeline/legacy.py` rebuilds them from the Ergast-style tables: no tyre compounds (one tyre-age term, laps since the last stop), every lap number its own term, clean air judged only at the finish line, safety cars from the archive's SC/VSC list plus a slow-lap check, and refuelling until 2009 adds noise. Reused three-letter codes are made unique (Michael Schumacher SCH, Ralf RSC, Vergne JEV, Albers ALS, Doornbos DRB, Haryanto HRY, Pantano PNT) so all-seasons records never mix two people.

Limits: tyre and fuel effects are estimated per field, not per car; energy modes, team orders and fuel loads are invisible in timing data; track types and the bad-luck counterfactuals are judgement calls (each incident carries a confidence level).
