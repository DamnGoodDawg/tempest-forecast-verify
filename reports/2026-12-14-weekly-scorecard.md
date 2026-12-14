# Tempest Weekly Scorecard (2026-12-14)

*Source: `scores.json` generated 2026-12-14 11:23 UTC (latest capture: data/2026-12-14). Station: Statham, GA.*

## Station Health Summary: healthy, with no new problems this week
- **⚠️ FLAG: `capture_misses` = 2.** This is the same count as last week, so there were **no new misses**. Both misses are old: 2026-07-09 and 2026-12-01. Every daily folder from 12-02 through 12-14 is present.
- The station online streak is **13 days**. It restarted after the 12-01 capture gap and has counted up every day since. `hub_online = true`.
- Battery is **2.63 V**, down from 2.66 V last week. That is well above the 2.40 V warning level. The CoCoRaHS feed is OK. The last snapshot was 0 hours old when scores.json was built.
- The anchor monitor is **OK**: 197 days monitored, 0 active watches, 0 confirmed faults. On 12-14 at 11:23Z, Tempest read 57.6°F, KWDR 55.4°F and KAHN 59.0°F.

## Headline Verdict: **TEMPEST BEHIND**
Over the last 90 days (n_days = 88), Tempest is within 3°F on **60%** of days. The best public forecast, now **NBM**, is within 3°F on **64%**. The 90-day 1-day MAE is Tempest 2.70°F vs NBM 2.46°F. The Diebold-Mariano p-value is **0.0036**, so the gap is significant.
- NBM took over as best public from NWS on 12-08, after NWS had a very bad week.
- Since the Aug 1 window opened (n = 133), Tempest is within 3°F on 65% of days vs NWS's 72%, p = 0.0091.
- The verdict has been TEMPEST BEHIND every day.

## Standings: 1-Day Lead (all-time, about 188 days)
| Provider | MAE °F | % within 3°F | Precip CSI |
|---|---|---|---|
| Dawg (house, n=85) | 2.19 | 72% | 0.64 |
| Blend (house) | 2.21 | 73% | 0.62 |
| NWS | 2.21 | 74% | 0.45 |
| NBM | 2.33 | 68% | 0.37 |
| **▶ Tempest** | **2.46** | **67%** | **0.53** |
| GFS | 2.50 | 68% | 0.37 |
| ECMWF | 2.99 | 55% | 0.65 |

On the rolling 90-day window, Tempest compares with NBM like this:

| Measure | Tempest | NBM | Result |
|---|---|---|---|
| MAE | 2.70 | 2.46 | NBM ahead |
| % within 3°F | 60% | 64% | NBM ahead |
| Precip CSI | 0.60 | 0.50 | **Tempest ahead** |
| PoP Brier | 0.079 | 0.096 | **Tempest ahead** |

## Weekly MAE Trend: Tempest vs NBM (best public)
| Week of | Tempest | NBM | NWS | Gap (Tempest − NBM) |
|---|---|---|---|---|
| 11-02 | 2.70 | 2.92 | 2.79 | **−0.22** |
| 11-09 | 3.06 | 2.57 | 3.31 | +0.49 |
| 11-16 | 2.82 | 2.52 | 2.41 | +0.30 |
| 11-23 | 2.78 | 2.38 | 3.01 | +0.40 |
| 11-30 | 3.43 | 3.27 | 3.55 | +0.16 |
| 12-07 | 2.68 | 2.64 | 4.04 | +0.04 |

**The weekly gap to NBM is closing:** +0.40, then +0.16, then +0.04. Even so, the 90-day gap actually widened a little this week, from 0.21 to 0.24°F, and the p-value went from 0.0045 to 0.0036. Tempest beat NWS by 1.36°F last week, but that came from NWS doing badly. Each week has only about 7 days, so these weekly numbers only describe what happened; significance comes from the cumulative n = 88. Tempest's 28-day cold bias is −1.50°F (NBM −1.92°F). NBM and Tempest still track each other closely: their errors correlate at r = 0.89 over 28 days.

## Biggest Busts (this week)
All three busts were on the same day: on 12-08 the high was 64°F, and every model forecast it too cold.
- GFS: forecast 55°F (−9)
- **Tempest: forecast 57°F (−7)**
- NBM: forecast 57°F (−7)

## Rain Totals (recent rain days)
| Date | Tempest raw | RainCheck | CoCoRaHS gauge |
|---|---|---|---|
| 12-04 | 0.817" | 0.817" | 0.94" |
| **12-06** | **0.935"** | **0.935"** | **1.05"** |
| 12-07 | 0.007" | 0.007" | — |
| 12-09 | 0.069" | 0.069" | 0.07" |
| 12-10 | 0.002" | 0.002" | — |
| 12-13 | 0.210" | 0.210" | (pending) |

- On 12-06, Tempest caught about 89% of the gauge total. On 12-09 the two matched almost exactly.
- Tempest has run a steady 10–13% low on heavier rain days: 87% of the gauge on 12-04 and 89% on 12-06.
- RainCheck made no corrections, and `rain_sensor_ok = true`.

## 🔋 STATION HEALTH
| Metric | Value | Status |
|---|---|---|
| Capture days | 194 | — |
| **Capture misses** | **2** (07-09 and 12-01, no new ones) | **⚠️ FLAG (count is above 0)** |
| Last snapshot | 0 h before the scores.json build (about 2 h before this report) | ✅ (< 48 h) |
| Station online streak | 13 days | ✅ growing since the 12-01 reset |
| Hub online | true | ✅ |
| Battery | 2.63 V, battery_warn = false | ✅ (WARN at ≤ 2.40, ALERT at ≤ 2.355) |
| CoCoRaHS feed | cocorahs_ok = true | ✅ |
| Rain sensor | ok | ✅ |
| Sensor faults | null | ⚪ not monitored, so this does not mean "healthy" |
| RSSI / hub RSSI | null | ⚪ not monitored |

## Guarantee Timeline
- Window opened: **2026-08-01** ✅
- 5-month mark: **2026-10-31** ✅ (passed; Tempest was behind)
- **Claim deadline: 2027-01-25**, **42 days from today**
- The evidence still supports a claim. Over 90 days, p = 0.0036 against NBM. Since Aug 1, p = 0.0091 against NWS, with a 7-point gap in % within 3°F. **File the claim soon.** Don't wait for the deadline.

Dashboard: https://damngooddawg.github.io/tempest-forecast-verify/dashboard.html
