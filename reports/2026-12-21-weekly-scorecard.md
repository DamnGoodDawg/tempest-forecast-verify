# Tempest Weekly Scorecard (2026-12-21)

*Source: `scores.json` generated 2026-12-21 11:23 UTC (latest capture: data/2026-12-21). Station: Statham, GA.*

## Station Health Summary: healthy, with no new problems this week
- **⚠️ FLAG: `capture_misses` = 2.** Same count as the last two weeks, so **no new misses**. Both are old (2026-07-09 and 2026-12-01). Every daily folder from 12-02 through 12-21 is present.
- Station online streak is **20 days** (up from 13), still counting since the 12-01 reset. `hub_online = true`.
- Battery is **2.66 V** (up from 2.63 V last week), well above the 2.40 V warning level. CoCoRaHS feed OK. Last snapshot was 0 h old at build.
- Anchor monitor **OK**: 204 days monitored, 0 active watches, 0 confirmed faults.

## Headline Verdict (rolling 90 days): **TEMPEST BEHIND**
Over the last 90 days (n_days = 88), Tempest is within 3°F on **59%** of days vs best public **NBM** at **62%**. 1-day MAE: Tempest 2.79°F vs NBM 2.52°F. Diebold-Mariano p = **0.0009**, so the gap is significant (and stronger than last week's 0.0036).

**⚠️ Change in the claim window:** since Aug 1 (n = 140), the verdict is now **TIED**: Tempest 65% within 3°F vs NWS 71%, MAE 2.56 vs 2.34, but **p = 0.0566**, just above 0.05. Last week this window was p = 0.0091 (significant). NWS's run of bad weeks in December narrowed the gap. The rolling-90 window against NBM is still clearly significant.

## Standings: 1-Day Lead (all-time, about 193 days)
| Provider | MAE °F | % within 3°F | Precip CSI |
|---|---|---|---|
| Dawg (house, n=92) | 2.19 | 73% | 0.61 |
| NWS | 2.25 | 73% | 0.45 |
| Blend (house) | 2.26 | 73% | 0.61 |
| NBM | 2.35 | 68% | 0.38 |
| **▶ Tempest** | **2.48** | **67%** | **0.54** |
| GFS | 2.57 | 66% | 0.38 |
| ECMWF | 3.00 | 55% | 0.64 |

Rolling 90-day, Tempest vs NBM:

| Measure | Tempest | NBM | Result |
|---|---|---|---|
| MAE | 2.79 | 2.52 | NBM ahead |
| % within 3°F | 59% | 62% | NBM ahead |
| Precip CSI | 0.64 | 0.55 | **Tempest ahead** |
| PoP Brier | 0.076 | 0.085 | **Tempest ahead** |

## Weekly MAE Trend: Tempest vs NBM (best public)
| Week of | Tempest | NBM | NWS | Gap (Tempest − NBM) |
|---|---|---|---|---|
| 11-09 | 3.06 | 2.57 | 3.31 | +0.49 |
| 11-16 | 2.82 | 2.52 | 2.41 | +0.30 |
| 11-23 | 2.78 | 2.38 | 3.01 | +0.40 |
| 11-30 | 3.43 | 3.27 | 3.55 | +0.16 |
| 12-07 | 2.68 | 2.64 | 4.04 | +0.04 |
| 12-14 | 2.89 | 2.66 | 3.38 | +0.23 |

**Not closing:** last week's near-tie (+0.04) reopened to +0.23. The 90-day MAE gap widened from 0.24 to 0.27°F. Tempest beat NWS again (by 0.49°F) because NWS had another poor week. Weekly n ≈ 7, so these are descriptive only; significance comes from the cumulative n = 88. Tempest's 28-day cold bias is −2.14°F (NBM −1.73°F); Tempest/NBM error correlation r = 0.92 over 28 days.

## Biggest Busts (this week)
- 12-15: high was 61°F; **NWS and Blend both forecast 51°F (−10)**.
- 12-16: high was 51°F; GFS forecast 42°F (−9).
- Tempest was not among the week's biggest busts.

## Rain Totals (recent rain days)
| Date | Tempest raw | RainCheck | CoCoRaHS gauge |
|---|---|---|---|
| 12-06 | 0.935" | 0.935" | 1.05" |
| 12-09 | 0.069" | 0.069" | 0.07" |
| 12-13 | 0.210" | 0.210" | 1.48" |
| 12-14 | 0.980" | 0.980" | — |
| 12-15 | 0.127" | 0.127" | — |
| 12-17 | 0.028" | 0.028" | — |

- The 12-13 gauge reading (1.48") almost certainly covers the 12-13 → 12-14 morning storm (CoCoRaHS reads 7 am to 7 am). Tempest's 12-13 + 12-14 total is 1.19", about **80%** of the gauge, a bit lower than the usual 87–89%.
- Tempest continues to read low on heavy rain. RainCheck applied no corrections; `rain_sensor_ok = true`.
- The week of 12-16 to 12-20 was essentially dry.

## 🔋 STATION HEALTH
| Metric | Value | Status |
|---|---|---|
| Capture days | 201 | — |
| **Capture misses** | **2** (07-09 and 12-01, no new ones) | **⚠️ FLAG (count is above 0)** |
| Last snapshot | 0 h before the scores.json build | ✅ (< 48 h) |
| Station online streak | 20 days | ✅ growing |
| Hub online | true | ✅ |
| Battery | 2.66 V, battery_warn = false | ✅ (WARN ≤ 2.40, ALERT ≤ 2.355) |
| CoCoRaHS feed | cocorahs_ok = true | ✅ |
| Rain sensor | ok | ✅ |
| Sensor faults | null | ⚪ not monitored, so this does not mean "healthy" |
| RSSI / hub RSSI | null | ⚪ not monitored |

## Guarantee Timeline
- Window opened: **2026-08-01** ✅
- 5-month mark: **2026-10-31** ✅ (passed; Tempest was behind)
- **Claim deadline: 2027-01-25**, **35 days from today**
- The rolling-90 evidence is strong (p = 0.0009 vs NBM). But the since-Aug-1 window slipped to TIED (p = 0.057 vs NWS). If the claim rests on the since-Aug-1 window, it is weaker today than a week ago. **File soon, and lead with the 90-day result.**

Dashboard: https://damngooddawg.github.io/tempest-forecast-verify/dashboard.html
