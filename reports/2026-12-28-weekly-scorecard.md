# Tempest Weekly Scorecard (2026-12-28)

*Source: `scores.json` generated 2026-12-28 11:23 UTC (latest capture: data/2026-12-28). Station: Statham, GA.*

## Station Health Summary: healthy, with no new problems this week
- **⚠️ FLAG: `capture_misses` = 2.** Same count as the last three weeks, so **no new misses**. Both are old (2026-07-09 and 2026-12-01). Every daily folder from 12-02 through 12-28 is present.
- Station online streak is **27 days** (up from 20). `hub_online = true`.
- Battery is **2.61 V** (down from 2.66 V last week), still well above the 2.40 V warning level. This is normal winter drift. CoCoRaHS feed OK. Last snapshot was 0 h old at build.
- Anchor monitor **OK**: 211 days monitored, 0 active watches, 0 confirmed faults.

## Headline Verdict (rolling 90 days): **TEMPEST BEHIND**
Over the last 90 days (n_days = 88), Tempest is within 3°F on **56%** of days vs best public **NBM** at **59%**. 1-day MAE: Tempest 2.91°F vs NBM 2.67°F. Diebold-Mariano p = **0.0067**. That is still significant, but weaker than last week's 0.0009.

**⚠️ The claim window got weaker:** since Aug 1 (n = 147), the verdict is still **TIED**: Tempest 64% within 3°F vs NWS 70%, MAE 2.63 vs 2.46. But **p = 0.218**, up from 0.057 last week. NWS had a very bad week (MAE 4.89), so the since-Aug-1 window is no longer close to significant. Only the rolling-90 window against NBM is significant now.

## Standings: 1-Day Lead (all-time, about 202 days)
| Provider | MAE °F | % within 3°F | Precip CSI |
|---|---|---|---|
| Dawg (house, n=99) | 2.27 | 71% | 0.66 |
| NWS | 2.34 | 72% | 0.46 |
| Blend (house) | 2.35 | 72% | 0.63 |
| NBM | 2.40 | 66% | 0.39 |
| **▶ Tempest** | **2.52** | **66%** | **0.56** |
| GFS | 2.62 | 65% | 0.39 |
| ECMWF | 3.01 | 55% | 0.66 |

Rolling 90-day, Tempest vs NBM:

| Measure | Tempest | NBM | Result |
|---|---|---|---|
| MAE | 2.91 | 2.67 | NBM ahead |
| % within 3°F | 56% | 59% | NBM ahead |
| Precip CSI | 0.68 | 0.56 | **Tempest ahead** |
| PoP Brier | 0.076 | 0.086 | **Tempest ahead** |

## Weekly MAE Trend: Tempest vs NBM (best public)
| Week of | Tempest | NBM | NWS | Gap (Tempest − NBM) |
|---|---|---|---|---|
| 11-16 | 2.82 | 2.52 | 2.41 | +0.30 |
| 11-23 | 2.78 | 2.38 | 3.01 | +0.40 |
| 11-30 | 3.43 | 3.27 | 3.55 | +0.16 |
| 12-07 | 2.68 | 2.64 | 4.04 | +0.04 |
| 12-14 | 2.89 | 2.66 | 3.38 | +0.23 |
| 12-21 | 3.86 | 3.88 | 4.89 | **−0.02** |

**A tie this week, in a hard week for every forecast:** Tempest edged out NBM by 0.02°F and beat NWS by about 1°F. Every source struggled in the warm Christmas Eve spell. Even so, the 90-day MAE gap is 0.24°F, down from 0.27°F, so it is barely closing. Weekly n ≈ 7, so these are descriptive only; significance comes from the cumulative n = 88. Tempest's 28-day cold bias has grown to −2.55°F (NBM −1.84°F); Tempest/NBM error correlation r = 0.96 over 28 days. Tempest still behaves like a lightly adjusted NBM.

## Biggest Busts (this week)
- 12-24: high was 64°F; **NWS and Blend both forecast 50°F (−14)**. This was the worst miss of the month.
- 12-26: high was 58°F; GFS forecast 49°F (−9).
- Tempest was not among the week's biggest busts.

## Rain Totals (recent rain days)
| Date | Tempest raw | RainCheck | CoCoRaHS gauge |
|---|---|---|---|
| 12-22 | 0.208" | 0.208" | 1.13" |
| 12-23 | 1.684" | 1.684" | 1.00" |
| 12-24 | 0.360" | 0.360" | 0.06" |
| 12-27 | 0.617" | 0.617" | — (not reported yet) |

- The gauge is read 7 am to 7 am, so its days are shifted against Tempest's calendar days. Over the whole 12-22 to 12-24 storm, Tempest measured **2.25"** and the gauge **2.19"**, about **103%**. That is better than Tempest's usual 80–89% catch on heavy rain.
- RainCheck applied no corrections; `rain_sensor_ok = true`.

## 🔋 STATION HEALTH
| Metric | Value | Status |
|---|---|---|
| Capture days | 208 | — |
| **Capture misses** | **2** (07-09 and 12-01, no new ones) | **⚠️ FLAG (count is above 0)** |
| Last snapshot | 0 h before the scores.json build | ✅ (< 48 h) |
| Station online streak | 27 days | ✅ growing |
| Hub online | true | ✅ |
| Battery | 2.61 V, battery_warn = false | ✅ (WARN ≤ 2.40, ALERT ≤ 2.355) |
| CoCoRaHS feed | cocorahs_ok = true | ✅ |
| Rain sensor | ok | ✅ |
| Sensor faults | null | ⚪ not monitored, so this does not mean "healthy" |
| RSSI / hub RSSI | null | ⚪ not monitored |

## Guarantee Timeline
- Window opened: **2026-08-01** ✅
- 5-month mark: **2026-10-31** ✅ (passed; Tempest was behind)
- **Claim deadline: 2027-01-25**, **28 days from today**
- The rolling-90 evidence is still significant (p = 0.0067 vs NBM), but it is getting weaker. The since-Aug-1 window has fallen to p = 0.22 vs NWS. **File soon, and lead with the 90-day result.** Waiting is not helping the case.

Dashboard: https://damngooddawg.github.io/tempest-forecast-verify/dashboard.html
