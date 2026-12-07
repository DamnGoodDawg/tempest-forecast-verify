# Tempest Weekly Scorecard (2026-12-07)

*Source: `scores.json` generated 2026-12-06 19:22 UTC (latest capture: data/2026-12-06). Station: Statham, GA.*

## ⚠️ Station Health Summary: one new capture miss (the station itself is fine)
- **⚠️ FLAG: `capture_misses` went from 1 to 2.** There is **no data/2026-12-01** folder. The bot commit labeled "capture 2026-12-01" ran at 00:08 UTC (19:08 ET on 11-30) and wrote into **data/2026-11-30**. The next run was 12-02 09:07 UTC. So **no forecast snapshot was taken on 12-01.** The other miss is the known 2026-07-09 gap.
- **The online streak dropped to 5 days (it was 143 in last week's report). That happened because of the capture gap, not a station outage.** `extract.py` counts the streak as consecutive capture days, so the missing 12-01 reset it. `hub_online = true`.
- Minor: there is no Dawg (house) snapshot for 12-02 (`dawg: issued_date 2026-12-01 != capture date`, which is non-fatal).
- Battery 2.66 V (fine), CoCoRaHS feed OK, last snapshot 0 h before the build. The anchor monitor is **OK** (0 watches, 0 faults, 189 days).
- **Action:** check the capture workflow's cron or timezone. The 12-01 run fired about 9 hours early and wrote the snapshot under the previous day's date. If this keeps happening, more days will go missing.

## Headline Verdict: **TEMPEST BEHIND**
Over the last 90 days (n_days = 88), Tempest is within 3°F on **62%** of days. The best public forecast, **NWS**, is within 3°F on **70%**. The 90-day 1-day MAE is Tempest 2.60°F vs NWS 2.33°F. The Diebold-Mariano p-value is **0.0095**, so the gap is significant. Since the Aug 1 window opened (n = 125), the gap is wider: 65% vs 74%, p = 0.0001. The verdict has been TEMPEST BEHIND every day. The 90-day p-value has risen from 0.0015 to 0.0095 over the week because NWS had a rough week, but it is still well below 0.05.

## Standings: 1-Day Lead (all-time, about 180 days)
| Provider | MAE °F | % within 3°F | Precip CSI |
|---|---|---|---|
| Blend (house) | 2.14 | 75% | 0.61 |
| NWS | 2.14 | 75% | 0.43 |
| Dawg (house, n=77) | 2.16 | 73% | 0.62 |
| NBM | 2.32 | 68% | 0.34 |
| **▶ Tempest** | **2.45** | **67%** | **0.53** |
| GFS | 2.46 | 68% | 0.34 |
| ECMWF | 3.00 | 55% | 0.65 |

On the rolling 90-day window, the two compare like this:

| Measure | Tempest | NWS | Result |
|---|---|---|---|
| MAE | 2.60 | 2.33 | NWS ahead |
| % within 3°F | 62% | 70% | NWS ahead |
| Precip CSI | 0.61 | 0.62 | about even (NWS) |
| PoP Brier | 0.076 | 0.075 | about even (NWS) |

## Weekly MAE Trend: Tempest vs NWS (best public)
| Week of | Tempest | NWS | Gap |
|---|---|---|---|
| 10-26 | 2.04 | 1.89 | +0.15 |
| 11-02 | 2.70 | 2.79 | **−0.09** |
| 11-09 | 3.06 | 3.31 | **−0.25** |
| 11-16 | 2.82 | 2.41 | +0.41 |
| 11-23 | 2.78 | 3.01 | **−0.23** |
| 11-30* | 3.45 | 3.77 | **−0.32** |

*The 11-30 week is partial (through 12-05, with no 12-01 snapshot). **Tempest beat NWS in 4 of the last 5 weeks**, but mostly because NWS did badly, not because Tempest did well. Tempest's own weekly MAE is still 2.7–3.5°F. The 90-day gap shrank only from 0.31 to 0.27°F. With about 7 days per week, these weekly numbers only describe what happened; significance comes from the cumulative n = 88. Tempest's 28-day cold bias is −1.35°F (NBM −2.05°F).

## Biggest Busts (this week)
- 12-05 GFS high: forecast 72°F, actual 79°F (−7)
- 12-01 ECMWF high: forecast 57°F, actual 64°F (−7)
- 11-28 GFS high: forecast 56°F, actual 63°F (−7)

No Tempest forecast was among the top busts this week.

## Rain Totals (recent rain days)
| Date | Tempest raw | RainCheck | CoCoRaHS gauge |
|---|---|---|---|
| 11-25 | 0.182" | 0.182" | 0.78" ⚠️ |
| 11-26 | 0.376" | 0.376" | — |
| 11-29 | 0.484" | 0.484" | 0.53" |
| **12-04** | **0.817"** | **0.817"** | **0.94"** |
| 12-05 | 0.006" | 0.006" | — |

On 12-04, Tempest caught about 87% of the gauge total, and on 11-29 about 91%. That is reasonable agreement. The 11-25 under-catch (23%) has not happened again. RainCheck made no corrections, and `rain_sensor_ok = true`.

## 🔋 STATION HEALTH
| Metric | Value | Status |
|---|---|---|
| Capture days | 186 | — |
| **Capture misses** | **2** (07-09, **12-01 new**) | **⚠️ FLAG** |
| Last snapshot | 0 h ago at build (scores.json about 17 h old at report time) | ✅ (< 48 h) |
| Station online streak | **5 days** (143 last week) | ⚠️ reset by the 12-01 capture gap, not by the station |
| Hub online | true | ✅ |
| Battery | 2.66 V, battery_warn = false | ✅ (WARN at ≤ 2.40, ALERT at ≤ 2.355) |
| CoCoRaHS feed | cocorahs_ok = true | ✅ |
| Rain sensor | ok | ✅ |
| Sensor faults | null | ⚪ not monitored, so this does not mean "healthy" |
| RSSI / hub RSSI | null | ⚪ not monitored |

Anchor check (health.json): overall OK. KWDR, KAHN and WATUGA are all reporting. On 12-06 at 19:21Z, Tempest read 70.2°F, KAHN 69.1°F and KWDR 68.0°F.

## Guarantee Timeline
- Window opened: **2026-08-01** ✅
- 5-month mark: **2026-10-31** ✅ (passed; Tempest was behind)
- **Claim deadline: 2027-01-25**, **49 days from today**
- The evidence supports a claim: 90-day p = 0.0095, and since Aug 1 p = 0.0001 with a 9-point gap in % within 3°F. Tempest's recent wins come from NWS having bad weeks, and they have not changed the verdict. **File the claim soon.** Don't wait for the deadline.

Dashboard: https://damngooddawg.github.io/tempest-forecast-verify/dashboard.html
