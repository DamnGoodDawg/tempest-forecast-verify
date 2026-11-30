# Tempest Weekly Scorecard (2026-11-30)

*Source: `scores.json` generated 2026-11-29 19:24 UTC (latest capture: data/2026-11-29). Station: Statham, GA.*

## 🔋 Station Health Summary
**The station is healthy. One standing flag, no new problems:**
- **⚠️ `capture_misses = 1`:** This is still the known **2026-07-09** gap. There were **no new misses**: every data/ folder from 06-04 through 11-29 is present except 07-09.
- Battery 2.66 V (fine), hub online, 143-day online streak, CoCoRaHS feed OK. Anchor monitor: **OK** (0 watches, 0 faults, 182 days).

## Headline Verdict: **TEMPEST BEHIND**
Over the last 90 days (n_days = 90), Tempest is within 3°F on **63%** of days. The best public forecast, **NWS**, is within 3°F on **73%**. The 90-day 1-day MAE is Tempest 2.56°F vs NWS 2.25°F. The Diebold-Mariano p-value is **0.0015**, so the gap is statistically significant. The verdict has been TEMPEST BEHIND on every daily check since 2026-08-08. The p-value has loosened over the week (from about 0.000 to 0.0015) as NWS had a rough week, but it is still far below 0.05.

## Standings: 1-Day Lead (all-time, about 175 days)
| Provider | MAE °F | % within 3°F | Precip CSI |
|---|---|---|---|
| Dawg (house, n=73) | 2.05 | 76% | 0.61 |
| NWS | 2.09 | 76% | 0.41 |
| Blend (house) | 2.10 | 76% | 0.60 |
| NBM | 2.29 | 69% | 0.32 |
| **▶ Tempest** | **2.42** | **68%** | **0.52** |
| GFS | 2.43 | 69% | 0.32 |
| ECMWF | 2.98 | 55% | 0.64 |

On the rolling 90-day window, the two compare like this:

| Measure | Tempest | NWS | Result |
|---|---|---|---|
| MAE | 2.56°F | 2.25°F | NWS ahead |
| % within 3°F | 63% | 73% | NWS ahead |
| Precip CSI | 0.57 | 0.55 | Tempest ahead (narrowly) |
| PoP Brier | 0.075 | 0.075 | tie |

Tempest still loses on temperature, which is the guarantee's headline metric.

## Weekly MAE Trend: Tempest vs NWS (best public)
| Week of | Tempest | NWS | Gap |
|---|---|---|---|
| 10-19 | 3.56 | 2.32 | +1.24 |
| 10-26 | 2.04 | 1.89 | +0.15 |
| 11-02 | 2.70 | 2.79 | **−0.09** |
| 11-09 | 3.06 | 3.31 | **−0.25** |
| 11-16 | 2.82 | 2.41 | +0.41 |
| 11-23* | 2.64 | 2.99 | **−0.35** |

*The 11-23 week is partial (through 11-28). **The gap is not clearly closing.** Tempest beat NWS in 3 of the last 4 weeks, but the 90-day gap is still 0.31°F. The weekly n is about 7 days, so these numbers only describe what happened; significance comes from the cumulative 90-day window. Tempest still runs cold (28-day bias −1.7°F), though it is less cold than NBM (−2.4°F).

## Biggest Busts (this week)
- **11-24 Tempest high: forecast 57°F, actual 66°F (−9)**
- 11-24 NWS high: forecast 59°F, actual 66°F (−7)
- 11-22 ECMWF high: forecast 69°F, actual 62°F (+7)

Tempest had the worst bust of the week, a 9°F cold miss on 11-24.

## Rain Totals (rain days in November)
| Date | Tempest raw | RainCheck | CoCoRaHS gauge |
|---|---|---|---|
| 11-01 | 0.155" | 0.155" | — |
| 11-04 | 0.282" | 0.282" | 0.26" |
| 11-05 | 0.004" | 0.004" | 0.05" |
| 11-21 | 0.101" | 0.101" | 0.20" |
| **11-25** | **0.182"** | **0.182"** | **0.78"** ⚠️ |
| 11-26 | 0.376" | 0.376" | — |

**⚠️ Rain under-catch on 11-25:** Tempest recorded 0.18" while the gauge recorded 0.78", about 23% of the gauge total. Some of that rain probably went into Tempest's 11-26 total (0.38") because of how the observation days line up. Even combined, though, the two days come to 0.56", short of the gauge's 0.78". RainCheck applied no correction. The rain sensor still reports OK, but if under-catch keeps showing up, it may be worth cleaning or checking whether the station is level.

## 🔋 STATION HEALTH
| Metric | Value | Status |
|---|---|---|
| Capture days | 179 | — |
| **Capture misses** | **1** (2026-07-09) | **⚠️ FLAG: known and unchanged, no new misses** |
| Last snapshot | 0 h ago at build (scores.json about 18 h old at report time) | ✅ (< 48 h) |
| Station online streak | 143 days | ✅ (was 136 last week) |
| Hub online | true | ✅ |
| Battery | 2.66 V, battery_warn = false | ✅ (WARN at ≤ 2.40, ALERT at ≤ 2.355) |
| CoCoRaHS feed | cocorahs_ok = true | ✅ |
| Rain sensor | ok | ✅ (but see the 11-25 under-catch above) |
| Sensor faults | null | ⚪ not monitored, so this does not mean "healthy" |
| RSSI / hub RSSI | null | ⚪ not monitored |

Anchor check (health.json): overall OK, with 0 active watches and 0 confirmed faults. KWDR, KAHN and WATUGA are all reporting. On 11-29 at 19:24Z, Tempest read 54.3°F, KAHN 55.0°F and KWDR 51.8°F.

## Guarantee Timeline
- Window opened: **2026-08-01** ✅
- 5-month mark: **2026-10-31** ✅ (passed; Tempest was behind)
- **Claim deadline: 2027-01-25**, 56 days from today
- With n = 90, p = 0.0015 and a 0.31°F MAE gap, the data supports a Better Forecast Guarantee claim. Tempest's recent good weeks are not enough to flip the verdict. File well before the deadline.

Dashboard: https://damngooddawg.github.io/tempest-forecast-verify/dashboard.html
