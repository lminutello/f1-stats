# F1 history back end

Every World Championship season from 1950, as plain JSON, built by `pipeline/history.py` and checked by `pipeline/history_check.py`. The GOAT page and anything else on the site can read it directly.

| File | What's in it |
|---|---|
| `index.json` | every season (races, champion, constructors' champion), record counts, column names, corrections applied |
| `drivers.json` | every driver (916): name, nationality, birth/death, official career totals, best results, season-by-season teams, starts, championship position and points |
| `constructors.json` | every constructor: name, country, official totals, seasons |
| `seasons/<year>.json` | every race: date, circuit, laps, full race result (grid, qualifying position, finishing position, laps, time, retirement reason, points, pole, fastest lap, grand slam), qualifying times (Q1/Q2/Q3 in ms), sprint results, final driver and constructor standings |
| `crosscheck.json` | what the checker compared and every difference it found |

Row layouts are listed in `index.json` under `columns`.

## Sources and corrections

- **F1DB** (github.com/f1db/f1db), via the TracingInsights RaceData archive, is the primary source.
- Rounds F1DB hasn't published yet are filled from the **Ergast/Jolpica** tables in the same archive. That covers late 2026, including the relocated Bahrain GP in Malaysia, and Rafael Câmara, who isn't in F1DB yet. Those drivers' career totals are counted from the results.
- `pipeline/history_fixes.json` holds verified corrections. So far there's one: F1DB dates the 2021 Turkish GP as 3 October, but it ran on 10 October.

## Checks (run on every build)

- Since 1991, race + sprint points add up to the final standings exactly, every driver, every season. Before 1991, best-N-results rules and shared drives mean the sums legitimately differ.
- Wins, podiums, poles, fastest laps, starts and titles counted from the race files match F1DB's official career totals for every driver. Shared drives count once per race.
- The top ten of every race is compared with Ergast/Jolpica. The 34 differences are documented in `crosscheck.json`: provisional results Ergast never updated (e.g. 2009 Brazil, Kovalainen's post-race penalty), how many finishers are classified, and 1950s shared drives / Indy 500 entries.

Rebuild: `python -I pipeline/history.py .cache/racedata history && python -I pipeline/history_check.py history .cache/racedata history/crosscheck.json`
