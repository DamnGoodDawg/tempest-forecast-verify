#!/usr/bin/env python3
"""
extract.py - turn raw daily snapshots into scores.json (stdlib only).

Reads every data/YYYY-MM-DD/ snapshot, parses each provider's daily forecast into
tidy (date, lead, source, var, value) records, pulls observed actuals from the
Tempest station obs, scores everyone with verify.py, and writes scores.json in the
exact shape the dashboard expects (see claude-design-brief.md data contract).

Methodology (README.md): ForecastAdvisor-style. Temp accuracy = MAE and % within 3 F
over pooled high+low errors; precip occurrence CSI from PoP >= 50% vs observed wet
(>= 0.01"); PoP calibration Brier; paired Diebold-Mariano on the MAE loss differential
drives the headline verdict. Leads 1/2/3 plus a 1-3 blend.

Seven scored sources: Tempest (the subject), four PUBLIC forecasts (NBM/NWS/ECMWF/GFS) and
two HOUSE rows — "Dawg", the Mac's AI meteorologist call captured alongside everyone else,
and "Blend", a deterministic best-source-per-variable baseline computed here from the
captured files (so it back-fills across all history). The house rows are scored and shown
like anybody else, but the guarantee verdict stays Tempest vs the best PUBLIC source — see
PUBLIC_SOURCES and docs/dawg-source.md.

Degrades gracefully: until >= MIN_VERDICT_N scored days exist the verdict reads
TOO EARLY, and any source/section with no data is simply omitted. This script must
NEVER crash the daily run -- on any unexpected error it still writes a minimal,
valid TOO EARLY scores.json and exits 0.
"""
import json, os, sys, glob, csv, io, math, datetime as dt
from collections import defaultdict
from zoneinfo import ZoneInfo

import verify

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "scores.json")
HISTORY_OUT = os.path.join(BASE, "verdict_history.json")
NY = ZoneInfo("America/New_York")

INSTALL_DATE = "2026-05-31"
MILESTONES = {"window_opens": "2026-08-01", "five_month": "2026-10-31"}
# 2026-12-31: claim_deadline removed for good — Taylor is keeping the station (no sale, return
# or refund claim). Never publish a claim date, countdown or refund advice again.
# Dashboard v2 windows (2026-08-08 design): rolling-90 carries the verdict (the guarantee's own
# "3-month period immediately preceding your request" claim window); EPOCH = 2026-08-01, when
# WeatherFlow's claimed post-60-day forecast advantage opened — every earlier day is warm-up by
# their own framing; rolling-28 is TREND ONLY (weekly MAE swings ~4x the gap under test, so a
# 28-day verdict would flicker on noise — explicitly no verdict/p-value); all-time is demoted
# to context. Windows are calendar-day spans anchored to the latest SCORED date, not wall clock.
EPOCH = "2026-08-01"
ROLL90, ROLL28 = 90, 28
VERDICT_HISTORY_EMBED = 180   # most recent history rows embedded in scores.json
LEADS = [1, 2, 3]
MIN_VERDICT_N = 30          # README: DM verdicts once cumulative n >= 30 (definitive at 90)
WET = 0.01                  # inches; matches NWS PoP definition
RAIN_SENSOR_MIN_V = 2.355   # at/below this, the haptic rain sensor silently disables
BATTERY_WARN_V = 2.40       # early-warning threshold (act before the 2.355 V cutoff)
# Scored sources, in DISPLAY order (standings rows re-sort by MAE; this order only drives
# iteration, the trend-row key order and the `sources` block the dashboard reads).
#   PUBLIC_SOURCES — the four independent public forecasts. The guarantee verdict and
#     `verdict_history` are Tempest vs the best of THESE, and nothing else: a house row
#     winning on MAE must never be able to become the "best public forecast" in the claim
#     sentence (see temp_verdict).
#   HOUSE_SOURCES  — our own rows. NOT public, NOT the subject under test:
#     "Dawg"  = the Mac's AI meteorologist call, issued 05:35 ET and captured here at the
#               same instant as everyone else (docs/dawg-source.md).
#     "Blend" = a deterministic best-source-per-variable baseline computed here from the
#               captured public files (blend_records), so it back-fills across history.
# NOTE ON NAMES: the SOURCE "Blend" (a forecaster) is a different thing from the pooled
# standings KEY "blend" (= POOLED_KEY, the lead-1–3 pooled row set). Both spellings are
# load-bearing and pre-existing on the dashboard side; keep them straight.
SOURCES = ["Tempest", "Dawg", "Blend", "NBM", "ECMWF", "NWS", "GFS"]
PUBLIC_SOURCES = ["NBM", "NWS", "ECMWF", "GFS"]
HOUSE_SOURCES = ["Dawg", "Blend"]
POOLED_KEY = "blend"        # standings key for the lead-1–3 pooled rows (NOT the Blend source)
EARLY_N_DAYS = 10           # per-row n_days below this is labeled "early" on the dashboard
OM_MODELS = {"gfs_seamless": "GFS", "ecmwf_ifs025": "ECMWF", "ncep_nbm_conus": "NBM"}

# blend_records rule (keep VERBATIM in sync with docs/dawg-source.md and the Mac's blend):
#   high/low = NWS value, else NBM, else Tempest;
#   pop = mean(ECMWF pop, Tempest pop) when both exist, else whichever exists, else NWS.
BLEND_TEMP_PREFERENCE = ["NWS", "NBM", "Tempest"]


# ---------------------------------------------------------------- date helpers
def d(s):  # 'YYYY-MM-DD' -> date
    return dt.date.fromisoformat(s)

def epoch_to_date(ep):
    return dt.datetime.fromtimestamp(int(ep), NY).date().isoformat()

def iso_to_date(s):
    return dt.datetime.fromisoformat(s).astimezone(NY).date().isoformat()

def lead_of(target, capture):
    try:
        return (d(target) - d(capture)).days
    except Exception:
        return None

def monday_of(date_str):
    dd = d(date_str)
    return (dd - dt.timedelta(days=dd.weekday())).isoformat()

def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


# ---------------------------------------------------------------- forecast parsers
# Each returns a list of records {date, lead, source, var, value}; tolerant of gaps.
def rec(out, target, lead, source, var, value):
    if value is None or lead not in LEADS:
        return
    try:
        out.append({"date": target, "lead": lead, "source": source, "var": var, "value": float(value)})
    except (TypeError, ValueError):
        pass

def parse_tempest(j, capture):
    out = []
    daily = ((j or {}).get("data") or {}).get("forecast", {}).get("daily", []) or []
    for e in daily:
        ep = e.get("day_start_local")
        if ep is None:
            continue
        try:
            target = epoch_to_date(ep)
        except Exception:
            continue
        lead = lead_of(target, capture)
        rec(out, target, lead, "Tempest", "high", e.get("air_temp_high"))
        rec(out, target, lead, "Tempest", "low", e.get("air_temp_low"))
        rec(out, target, lead, "Tempest", "pop", e.get("precip_probability"))
    return out

def parse_openmeteo(j, capture):
    out = []
    daily = ((j or {}).get("data") or {}).get("daily", {}) or {}
    times = daily.get("time") or []
    for model, label in OM_MODELS.items():
        hi = daily.get(f"temperature_2m_max_{model}") or []
        lo = daily.get(f"temperature_2m_min_{model}") or []
        pp = daily.get(f"precipitation_probability_max_{model}") or []
        for i, t in enumerate(times):
            lead = lead_of(t, capture)
            if lead not in LEADS:
                continue
            rec(out, t, lead, label, "high", hi[i] if i < len(hi) else None)
            rec(out, t, lead, label, "low", lo[i] if i < len(lo) else None)
            rec(out, t, lead, label, "pop", pp[i] if i < len(pp) else None)
    return out

def parse_nws(j, capture):
    periods = ((j or {}).get("data") or {}).get("forecast", {}).get("properties", {}).get("periods", []) or []
    slots = {}

    def slot(key):
        return slots.setdefault(key, {"high": None, "low": None, "pops": []})

    for p in periods:
        st = p.get("startTime")
        if not st:
            continue
        try:
            base_date = iso_to_date(st)   # calendar date the period STARTS on
        except Exception:
            continue
        temp, isday = p.get("temperature"), p.get("isDaytime")

        # A1: a night period (startTime ~18:00 on day D, isDaytime=false) forecasts the
        # OVERNIGHT LOW that occurs in the EARLY MORNING of D+1. The old code keyed it to D,
        # so every NWS low was scored against a low that happened ~12-30 h earlier, inflating
        # NWS temp MAE. Attribute night-period temps to D+1 (standard NWS verification
        # convention) and re-derive the lead from that target date.
        if temp is not None:
            if isday:
                temp_target = base_date
            else:
                try:
                    temp_target = (d(base_date) + dt.timedelta(days=1)).isoformat()
                except Exception:
                    temp_target = base_date
            temp_lead = lead_of(temp_target, capture)
            if temp_lead in LEADS:
                s = slot((temp_target, temp_lead))
                if isday:
                    s["high"] = temp
                else:
                    s["low"] = temp

        # PoP convention unchanged: keyed to the calendar date the period TOUCHES (its start
        # date D), max over all periods touching D. Kept distinct from the temp target so the
        # A1 night-low shift does not move precip probability.
        pop = (p.get("probabilityOfPrecipitation") or {}).get("value")
        if pop is not None:
            pop_lead = lead_of(base_date, capture)
            if pop_lead in LEADS:
                slot((base_date, pop_lead))["pops"].append(pop)

    out = []
    for (target, lead), s in slots.items():
        rec(out, target, lead, "NWS", "high", s["high"])
        rec(out, target, lead, "NWS", "low", s["low"])
        if s["pops"]:
            rec(out, target, lead, "NWS", "pop", max(s["pops"]))
    return out


def parse_dawg(j, capture):
    """The house AI forecast (data/<capture>/dawg.json; contract in docs/dawg-source.md).

    Two belt-and-braces gates before a single record is emitted:
      * `kind == "dawg"` — the Mac writes kind "blend" when its LLM call failed and it fell
        back to its own deterministic blend. Scoring that as "Dawg" would credit the AI for
        a forecast it never made, so a fallback day is simply NOT scored as Dawg.
      * `issued_date == capture` — capture.py already refuses a stale file, but a hand-copied
        or re-committed snapshot must not silently score yesterday's call at today's leads.
    Vars: high/low (°F) and pop (already 0-100) from days[]; nulls skipped; leads 1-3 only
    (rec() drops the rest, so the file's leads 0 and 4-7 are captured but never scored)."""
    out = []
    data = (j or {}).get("data") or {}
    # 2026-11-20: the Mac now refreshes `days` through the day (a noon and a 5 PM re-issue, and
    # the live blend in between) and keeps the 05:35 call exactly as issued under `morning`.
    # ONLY the morning call is graded, whatever time this capture ran: a late capture must never
    # score a forecast that had hours of extra information. Older files have no `morning` block
    # and their top-level `days` IS the morning call.
    graded = data.get("morning") if isinstance(data.get("morning"), dict) else data
    if graded.get("kind") != "dawg":
        return out
    if data.get("issued_date") != capture or graded.get("issued_date", capture) != capture:
        return out
    for e in graded.get("days") or []:
        if not isinstance(e, dict):
            continue
        target = e.get("date")
        if not target:
            continue
        lead = lead_of(target, capture)     # derived from the dates, never trusting e["lead"]
        rec(out, target, lead, "Dawg", "high", e.get("high"))
        rec(out, target, lead, "Dawg", "low", e.get("low"))
        rec(out, target, lead, "Dawg", "pop", e.get("pop"))
    return out


def blend_records(records):
    """Deterministic best-source-per-variable baseline -> "Blend" records. PURE function.

    THE RULE (verbatim in docs/dawg-source.md and in the Mac's own blend):
        high/low = NWS value, else NBM, else Tempest;
        pop = mean(ECMWF pop, Tempest pop) when both exist, else whichever exists, else NWS.

    It reads only records already parsed out of the captured files, grouped by
    (target date, lead) — which pins the capture date exactly, since capture = date - lead.
    So it BACK-FILLS across every historical capture day automatically: the baseline lands
    with a full scored history rather than starting at n=0. It measures the RULE against the
    frozen captures, not any live blend the Mac computed that morning."""
    by_key = {}
    for r in records:
        if r["source"] == "Blend":          # never re-blend our own output
            continue
        by_key.setdefault((r["date"], r["lead"]), {}).setdefault(r["source"], {})[r["var"]] = r["value"]

    out = []
    for (target, lead), srcs in sorted(by_key.items()):
        def first_of(var, order):
            for s in order:
                v = srcs.get(s, {}).get(var)
                if v is not None:
                    return v
            return None
        ec = srcs.get("ECMWF", {}).get("pop")
        tp = srcs.get("Tempest", {}).get("pop")
        if ec is not None and tp is not None:
            pop = (ec + tp) / 2.0
        elif ec is not None:
            pop = ec
        elif tp is not None:
            pop = tp
        else:
            pop = srcs.get("NWS", {}).get("pop")
        rec(out, target, lead, "Blend", "high", first_of("high", BLEND_TEMP_PREFERENCE))
        rec(out, target, lead, "Blend", "low", first_of("low", BLEND_TEMP_PREFERENCE))
        rec(out, target, lead, "Blend", "pop", pop)
    return out


# ---------------------------------------------------------------- actuals + health
# Device obs_st positional array indices (raw values are METRIC). WeatherFlow obs_st schema.
OBS_AIRTEMP_C, OBS_BATTERY = 7, 16
OBS_RAIN_DAY_MM, OBS_RAIN_DAY_FINAL_MM = 18, 20  # raw vs RainCheck-corrected daily accum

# device_status.sensor_status bitmask -> hardware fault names (WebSocket-only field).
# Lightning noise/disturber bits (0x2/0x4) are environmental, not faults -> excluded.
SENSOR_FAULTS = [
    (0x00000001, "lightning failed"), (0x00000008, "pressure failed"),
    (0x00000010, "temperature failed"), (0x00000020, "humidity failed"),
    (0x00000040, "wind failed"), (0x00000080, "precip (rain) failed"),
    (0x00000100, "light/UV failed"),
]

def _cell(row, i):
    return row[i] if isinstance(row, (list, tuple)) and len(row) > i else None

def c_to_f(c):
    return c * 9.0 / 5.0 + 32.0

def parse_actuals(device_json):
    """Yesterday's per-minute device obs (obs_st arrays) -> {(date,var): value}.
    Temperature truth = max/min of air_temperature (C->F); precip = corrected daily
    total if present, else raw (mm->in). The Tempest station is the methodology's truth
    source; CoCoRaHS will refine precip amounts later (README open item)."""
    out = {}
    if not device_json:
        return out
    target = device_json.get("for_date")
    obs = ((device_json.get("data") or {}).get("obs")) or []
    if not target or not obs:
        return out
    temps = [_cell(r, OBS_AIRTEMP_C) for r in obs]
    temps = [t for t in temps if isinstance(t, (int, float))]
    if temps:
        out[(target, "high")] = round(c_to_f(max(temps)), 1)
        out[(target, "low")] = round(c_to_f(min(temps)), 1)
    rain_final = [x for x in (_cell(r, OBS_RAIN_DAY_FINAL_MM) for r in obs) if isinstance(x, (int, float))]
    rain_raw = [x for x in (_cell(r, OBS_RAIN_DAY_MM) for r in obs) if isinstance(x, (int, float))]
    series = rain_final or rain_raw   # prefer RainCheck-corrected; either is a daily accumulator
    if series:
        out[(target, "precip_amt")] = round(max(series) / 25.4, 3)  # mm -> in
    return out

def parse_device_health(device_json):
    """Battery voltage from the most recent obs_st row (index 16). Sensor-fault flags
    aren't exposed on personal-token endpoints, so the list stays empty for now."""
    out = {"battery_volts": None, "sensor_faults": []}
    if not device_json:
        return out
    obs = ((device_json.get("data") or {}).get("obs")) or []
    for r in reversed(obs):
        b = _cell(r, OBS_BATTERY)
        if isinstance(b, (int, float)):
            out["battery_volts"] = round(float(b), 3)
            break
    return out

def parse_tempest_rain(device_json):
    """Yesterday's Tempest daily rain totals -> (date, raw_in, corrected_in).
    raw = haptic accumulator (idx 18), corrected = RainCheck/NC (idx 20); mm -> in."""
    if not device_json:
        return None
    target = device_json.get("for_date")
    obs = ((device_json.get("data") or {}).get("obs")) or []
    if not target or not obs:
        return None
    raw = [x for x in (_cell(r, OBS_RAIN_DAY_MM) for r in obs) if isinstance(x, (int, float))]
    cor = [x for x in (_cell(r, OBS_RAIN_DAY_FINAL_MM) for r in obs) if isinstance(x, (int, float))]
    return (target,
            round(max(raw) / 25.4, 3) if raw else None,
            round(max(cor) / 25.4, 3) if cor else None)

def parse_device_status(ds_json):
    """WebSocket device_status/hub_status -> decoded sensor faults + RSSI.
    sensor_faults: list of fault names ([] = all sensors OK), or None if unavailable."""
    out = {"sensor_faults": None, "rssi": None, "hub_rssi": None}
    if not ds_json:
        return out
    data = ds_json.get("data") or {}
    ds = data.get("device_status") or {}
    hs = data.get("hub_status") or {}
    ss = ds.get("sensor_status")
    if ss is not None:
        try:
            out["sensor_faults"] = [name for bit, name in SENSOR_FAULTS if int(ss) & bit]
        except (TypeError, ValueError):
            out["sensor_faults"] = None
    out["rssi"] = ds.get("rssi")
    out["hub_rssi"] = hs.get("rssi")
    return out

def parse_cocorahs(cocorahs_json):
    """CoCoRaHS daily CSV -> {ObservationDate 'YYYY-MM-DD': precip inches}. Trace -> 0.0.
    NOTE on attribution: a CoCoRaHS report dated D is the ~24h total ending at the
    observer's morning reading on D, i.e. mostly calendar day D-1's rain. The caller
    shifts it back one day to align with the Tempest local-calendar-day truth."""
    out = {}
    if not cocorahs_json:
        return out
    text = cocorahs_json.get("csv") or ""
    try:
        for row in csv.DictReader(io.StringIO(text)):
            date = (row.get("ObservationDate") or "").strip()
            amt = (row.get("TotalPrecipAmt") or "").strip()
            if not date:
                continue
            if amt.upper() in ("T", "TRACE"):
                out[date] = 0.0
            elif amt and amt.upper() != "NA":
                try:
                    out[date] = float(amt)
                except ValueError:
                    pass
    except Exception:
        pass
    return out


# ---------------------------------------------------------------- scoring
def temp_errors(records, actuals, src, leads):
    """Combined high+low signed errors for a source over the given lead(s)."""
    leadset = leads if isinstance(leads, (list, tuple, set)) else {leads}
    errs, dates = [], set()
    for r in records:
        if r["source"] == src and r["lead"] in leadset and r["var"] in ("high", "low"):
            key = (r["date"], r["var"])
            if key in actuals:
                errs.append(r["value"] - actuals[key])
                dates.add(r["date"])
    return errs, dates

def temp_errors_keyed(records, actuals, src, lead):
    """{(date,var): error} for paired DM."""
    out = {}
    for r in records:
        if r["source"] == src and r["lead"] == lead and r["var"] in ("high", "low"):
            key = (r["date"], r["var"])
            if key in actuals:
                out[key] = r["value"] - actuals[key]
    return out

def precip_pairs(records, actuals, src, leads, wet):
    leadset = leads if isinstance(leads, (list, tuple, set)) else {leads}
    pop_pairs, yn_pairs = [], []
    for r in records:
        if r["source"] == src and r["lead"] in leadset and r["var"] == "pop" and r["date"] in wet:
            pop_pairs.append((r["value"], wet[r["date"]]))
            yn_pairs.append((r["value"] >= 50, wet[r["date"]]))
    return pop_pairs, yn_pairs

def _finite(x, ndigits):
    """Round x, but collapse None/NaN/inf to None so they never reach json.dump (A3).
    contingency() returns csi=NaN when hits+misses+false_alarms == 0 (an all-dry window);
    a literal NaN poisons scores.json (invalid JSON) and strands the dashboard on sample
    data, so it must become a clean null here."""
    if x is None:
        return None
    try:
        if x != x or x in (float("inf"), float("-inf")):   # NaN or inf
            return None
        return round(x, ndigits)
    except (TypeError, ValueError):
        return None

def source_row(records, actuals, wet, src, leads):
    errs, dates = temp_errors(records, actuals, src, leads)
    if not errs:
        return None, dates
    row = {"source": src,
           "mae": round(verify.mae(errs), 2),
           "pct_within_3f": int(round(verify.pct_within(errs)))}
    pop_pairs, yn_pairs = precip_pairs(records, actuals, src, leads, wet)
    row["csi"] = _finite(verify.contingency(yn_pairs)["csi"], 2) if yn_pairs else None
    row["brier"] = _finite(verify.brier(pop_pairs)["brier"], 3) if pop_pairs else None
    # Additive keys (the pre-existing dashboard ignores unknown keys):
    #   n_days — distinct scored target dates this row rests on. A row that started last week
    #            must not read like one resting on 90 days; the page greys those out.
    #   house  — our own rows (Dawg/Blend); never eligible to be a "public forecast".
    row["n_days"] = len(dates)
    if src in HOUSE_SOURCES:
        row["house"] = True
    return row, dates

def sources_with_all_leads(records):
    """Sources carrying at least one record at EVERY lead in LEADS — the eligibility gate for
    the pooled 1-3 standings row (POOLED_KEY). Pooling a source that only ever had lead 1
    would flatter it against rivals that carry their own lead-3 misses into the same average."""
    have = defaultdict(set)
    for r in records:
        have[r["source"]].add(r["lead"])
    return {s for s, ls in have.items() if all(L in ls for L in LEADS)}

def standings_for(records, actuals, wet, leads, require_all_leads=False):
    rows = []
    eligible = sources_with_all_leads(records) if require_all_leads else None
    for src in SOURCES:
        if eligible is not None and src not in eligible:
            continue
        row, _ = source_row(records, actuals, wet, src, leads)
        if row:
            rows.append(row)
    rows.sort(key=lambda r: r["mae"])
    return rows


# ---------------------------------------------------------------- windows (v2)
def scored_dates(records, actuals):
    """Sorted lead-1 target dates with a scored temp actual (the verdict's date universe)."""
    return sorted({r["date"] for r in records
                   if r["lead"] == 1 and r["var"] in ("high", "low")
                   and (r["date"], r["var"]) in actuals})


def filter_by_dates(records, actuals, wet, lo, hi):
    """Restrict the scoring inputs to target dates lo <= date <= hi (ISO; None = unbounded)."""
    def in_win(ds):
        return (lo is None or ds >= lo) and (hi is None or ds <= hi)
    recs = [r for r in records if in_win(r["date"])]
    acts = {k: v for k, v in actuals.items() if in_win(k[0])}
    w = {ds: v for ds, v in wet.items() if in_win(ds)}
    return recs, acts, w


def temp_verdict(records, actuals, l1, n_days, window_phrase="so far"):
    """Lead-1 temp verdict: MAE ranking + paired Diebold-Mariano (Tempest vs best public).
    `window_phrase` names the window being judged — v2 design: headline copy must say which
    window it speaks for, never an unlabeled pooled average."""
    tempest = next((r for r in l1 if r["source"] == "Tempest"), None)
    # PUBLIC_SOURCES allowlist, NOT "anything that isn't Tempest": since the house rows
    # (Dawg/Blend) joined the same standings table, a "not Tempest" filter would let one of
    # OUR OWN forecasts become the `best_public` in the verdict sentence and in
    # verdict_history — turning "beats the best public forecast" into a claim about a row we
    # wrote ourselves. The leader of the field may be any source; the RIVAL must be public.
    publics = [r for r in l1 if r["source"] in PUBLIC_SOURCES]
    best = publics[0] if publics else None   # l1 already sorted by mae

    verdict = {"status": "TOO EARLY", "headline": "", "n_days": n_days,
               "dm_p_value": None, "best_public": best["source"] if best else None}

    if tempest and best and n_days >= MIN_VERDICT_N:
        # A6: DM on per-date collapsed losses (mean of |high|,|low|) — one obs per date,
        # not two correlated ones — with the HLN small-sample correction inside verify.
        loss = verify.per_date_losses(records, actuals, 1)
        ta = loss.get("Tempest", {})
        ba = loss.get(best["source"], {})
        common = sorted(set(ta) & set(ba))
        dm = verify.diebold_mariano([ta[k] for k in common], [ba[k] for k in common], h=1) if len(common) >= 10 else {}
        p = dm.get("p_value")
        verdict["dm_p_value"] = p
        tempest_better = tempest["mae"] <= best["mae"]
        if p is not None and p < 0.05:
            verdict["status"] = "TEMPEST AHEAD" if tempest_better else "TEMPEST BEHIND"
        else:
            verdict["status"] = "TIED"
        verb = {"TEMPEST AHEAD": "ahead of", "TEMPEST BEHIND": "behind", "TIED": "statistically tied with"}[verdict["status"]]
        verdict["headline"] = (f"Tempest is within 3°F on {tempest['pct_within_3f']}% of days vs "
                               f"{best['source']}'s {best['pct_within_3f']}% — {verb} the best public forecast {window_phrase}.")
    else:
        need = max(0, MIN_VERDICT_N - n_days)
        verdict["headline"] = (f"Only {n_days} scored day{'s' if n_days != 1 else ''} {window_phrase} — "
                               f"need ~{need} more for a first verdict (90 for a definitive one). "
                               f"Capture is running; check back as data accrues.")
    return verdict


def winners_panel(l1, best_public):
    """Dual verdict, per-variable winners (equal weight, NO composite — weighting is arguable
    and weakens a claim). For each metric: the field `leader` across every source, plus the
    Tempest-vs-`rival` comparison, where rival = the headline verdict's best public (the
    forecast the claim is actually judged against). Facts only — both are shown."""
    def entry(metric, better_high, extras=()):
        have = [r for r in l1 if r.get(metric) is not None]
        if not have:
            return None
        lead = max(have, key=lambda r: r[metric]) if better_high else min(have, key=lambda r: r[metric])
        t = next((r for r in l1 if r["source"] == "Tempest"), None)
        rv = next((r for r in l1 if r["source"] == best_public), None)
        tv = t.get(metric) if t else None
        rvv = rv.get(metric) if rv else None
        e = {"metric": metric, "better": "high" if better_high else "low",
             "leader": lead["source"], "leader_value": lead[metric],
             "tempest": tv, "rival": best_public, "rival_value": rvv}
        if tv is not None and rvv is not None:
            e["tempest_wins_rival"] = (tv > rvv) if better_high else (tv < rvv)
        for x in extras:
            e["tempest_" + x] = t.get(x) if t else None
            e["rival_" + x] = rv.get(x) if rv else None
        return e
    out = {"temp": entry("mae", False, extras=("pct_within_3f",)),
           "precip_occurrence": entry("csi", True),
           "pop_calibration": entry("brier", False)}
    return {k: v for k, v in out.items() if v}


def window_block(records, actuals, wet, lo, hi, key, label, with_verdict=True,
                 verdict_phrase="so far"):
    """Score one date window into a self-describing block. rolling28 passes
    with_verdict=False BY DESIGN — trend display only, no verdict, no p-value."""
    recs, acts, w = filter_by_dates(records, actuals, wet, lo, hi)
    l1 = standings_for(recs, acts, w, 1)
    win_dates = scored_dates(recs, acts)
    block = {"key": key, "label": label,
             "start": win_dates[0] if win_dates else lo,
             "end": win_dates[-1] if win_dates else hi,
             "n_days": len(win_dates), "standings_lead1": l1}
    if with_verdict:
        block["verdict"] = temp_verdict(recs, acts, l1, len(win_dates), verdict_phrase)
        block["winners"] = winners_panel(l1, block["verdict"]["best_public"])
    return block


def build_windows(records, actuals, wet):
    """The v2 `windows` block. All spans are calendar days ending at the latest scored date."""
    dates = scored_dates(records, actuals)
    if not dates:
        return {}
    first, hi = dates[0], dates[-1]
    r90_lo = (d(hi) - dt.timedelta(days=ROLL90 - 1)).isoformat()
    r28_lo = (d(hi) - dt.timedelta(days=ROLL28 - 1)).isoformat()
    windows = {
        "rolling90": window_block(records, actuals, wet, r90_lo, hi, "rolling90",
                                  "Rolling 90 days", verdict_phrase="over the last 90 days"),
        "since_epoch": window_block(records, actuals, wet, EPOCH, hi, "since_epoch",
                                    "Since Aug 1 · advantage window",
                                    verdict_phrase="since the advantage window opened Aug 1"),
        "rolling28": window_block(records, actuals, wet, r28_lo, hi, "rolling28",
                                  "Last 28 days · trend only", with_verdict=False),
        "all_time": window_block(records, actuals, wet, None, hi, "all_time",
                                 "All-time · context", verdict_phrase="over all scored days"),
    }
    windows["since_epoch"]["epoch"] = EPOCH
    windows["rolling28"]["trend_only"] = True
    # Deliberate early state (labeled, so it can't render like a bug): until the first scored
    # day ages out of the 90-day span, rolling-90 IS all-time. The dashboard shows the honest
    # "currently identical to all-time" note and the date the windows start to diverge.
    windows["rolling90"]["equals_all_time"] = (
        windows["rolling90"]["n_days"] == windows["all_time"]["n_days"])
    windows["rolling90"]["diverges_after"] = (d(first) + dt.timedelta(days=ROLL90)).isoformat()
    return windows


def _pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def nbm_twin(records, actuals):
    """Facts-only NBM-twin panel: is Tempest's HIGH forecast just NBM wearing a hat?
    Paired lead-1 signed high errors: correlation (all-time + last 28 days) and the two
    weekly bias series. If WeatherFlow's assimilation ever kicks in, this is where it
    becomes visible — Tempest's bias line decouples from NBM's. No editorial."""
    errs = {}
    for src in ("Tempest", "NBM"):
        errs[src] = {r["date"]: r["value"] - actuals[(r["date"], "high")]
                     for r in records
                     if r["source"] == src and r["lead"] == 1 and r["var"] == "high"
                     and (r["date"], "high") in actuals}
    common = sorted(set(errs["Tempest"]) & set(errs["NBM"]))
    if len(common) < 3:
        return None
    te = [errs["Tempest"][k] for k in common]
    ne = [errs["NBM"][k] for k in common]
    r28_lo = (d(common[-1]) - dt.timedelta(days=ROLL28 - 1)).isoformat()
    c28 = [k for k in common if k >= r28_lo]
    weekly = defaultdict(lambda: {"Tempest": [], "NBM": []})
    for k in common:
        weekly[monday_of(k)]["Tempest"].append(errs["Tempest"][k])
        weekly[monday_of(k)]["NBM"].append(errs["NBM"][k])
    series = [{"week": wk,
               "tempest_bias": round(mean_of(v["Tempest"]), 2),
               "nbm_bias": round(mean_of(v["NBM"]), 2)}
              for wk, v in sorted(weekly.items())]
    return {
        "n_days": len(common),
        "r_all_time": _finite(_pearson(te, ne), 2),
        "r_28d": _finite(_pearson([errs["Tempest"][k] for k in c28],
                                  [errs["NBM"][k] for k in c28]), 2) if len(c28) >= 3 else None,
        "bias_all_time": {"tempest": round(mean_of(te), 2), "nbm": round(mean_of(ne), 2)},
        "bias_28d": ({"tempest": round(mean_of([errs["Tempest"][k] for k in c28]), 2),
                      "nbm": round(mean_of([errs["NBM"][k] for k in c28]), 2)}
                     if c28 else None),
        "weekly": series,
    }


def mean_of(xs):
    return sum(xs) / len(xs)


def update_verdict_history(win90):
    """Append today's rolling-90 verdict row to verdict_history.json (committed by the
    workflow = the durable evidence record) and return the recent rows for embedding.
    One row per calendar day; a same-day re-run overwrites its own row (idempotent), so a
    filing date can be chosen against STABILITY, not one good morning."""
    if not win90:
        return []
    hist = load(HISTORY_OUT)
    if not isinstance(hist, list):
        hist = []
    v = win90.get("verdict") or {}
    l1 = win90.get("standings_lead1") or []
    t = next((r for r in l1 if r["source"] == "Tempest"), None)
    best = next((r for r in l1 if r["source"] == v.get("best_public")), None)
    today = dt.datetime.now(NY).date().isoformat()
    row = {"date": today,
           "window_n": win90.get("n_days"),
           "tempest_mae": t["mae"] if t else None,
           "best_public": v.get("best_public"),
           "best_mae": best["mae"] if best else None,
           "dm_p": v.get("dm_p_value"),
           "status": v.get("status")}
    hist = [h for h in hist if isinstance(h, dict) and h.get("date") != today] + [row]
    hist.sort(key=lambda h: h.get("date", ""))
    try:
        with open(HISTORY_OUT, "w") as f:
            f.write(json.dumps(hist, indent=2, allow_nan=False))
    except Exception as e:                                 # noqa: BLE001 — history is additive,
        print(f"[warn] verdict history write failed (non-fatal): {e}", file=sys.stderr)
    return hist[-VERDICT_HISTORY_EMBED:]


def sources_block(records, actuals):
    """Self-describing roster of every source that has records, in display order — so the
    page can derive its legend/colour order and its public-vs-house labelling FROM THE DATA
    instead of a second hardcoded list drifting out of sync with this one.
      public     — eligible to be the verdict's `best_public` rival
      house      — ours (Dawg/Blend)
      first_date — earliest target date this source ever forecast
      n_days     — distinct lead-1 target dates with a scored temp actual (the "is this row
                   old enough to read?" number; matches standings.lead1[].n_days)"""
    out = {}
    for src in SOURCES:
        dates = sorted({r["date"] for r in records if r["source"] == src})
        if not dates:
            continue
        _, scored = temp_errors(records, actuals, src, 1)
        out[src] = {"public": src in PUBLIC_SOURCES,
                    "house": src in HOUSE_SOURCES,
                    "first_date": dates[0],
                    "n_days": len(scored)}
    return out


# ---------------------------------------------------------------- assemble
def build(records, actuals, wet):
    standings = {f"lead{L}": standings_for(records, actuals, wet, L) for L in LEADS}
    # POOLED_KEY ("blend") = the lead-1-2-3 POOLED rows. Not the "Blend" source; a source only
    # earns a pooled row when it actually forecast at every lead (sources_with_all_leads).
    standings[POOLED_KEY] = standings_for(records, actuals, wet, LEADS, require_all_leads=True)

    l1 = standings["lead1"]
    _, t_dates = temp_errors(records, actuals, "Tempest", 1)
    n_days = len(t_dates)

    # v2: the windows block; ROLLING-90 CARRIES THE HEADLINE VERDICT (it is the guarantee's
    # own claim window). The pooled all-time verdict lives on in windows.all_time as context.
    windows = build_windows(records, actuals, wet)
    verdict = ((windows.get("rolling90") or {}).get("verdict")
               or temp_verdict(records, actuals, l1, n_days))

    # weekly MAE trend per provider at lead1
    trend = {}
    for r in records:
        if r["lead"] == 1 and r["var"] in ("high", "low") and (r["date"], r["var"]) in actuals:
            wk = monday_of(r["date"])
            trend.setdefault(wk, defaultdict(list))[r["source"]].append(abs(r["value"] - actuals[(r["date"], r["var"])]))
    trend_rows = []
    for wk in sorted(trend):
        row = {"week": wk}
        for src in SOURCES:
            vals = trend[wk].get(src)
            if vals:
                row[src] = round(sum(vals) / len(vals), 2)
        trend_rows.append(row)

    # biggest high-temp busts across the most recent 7 scored target dates
    scored_dates = sorted({r["date"] for r in records
                           if r["lead"] == 1 and r["var"] == "high" and (r["date"], "high") in actuals})
    recent = set(scored_dates[-7:])
    cand = []
    for r in records:
        if r["lead"] == 1 and r["var"] == "high" and r["date"] in recent and (r["date"], "high") in actuals:
            a = actuals[(r["date"], "high")]
            cand.append((abs(r["value"] - a), {"date": r["date"], "source": r["source"], "var": "high",
                                               "forecast": round(r["value"]), "actual": round(a)}))
    cand.sort(key=lambda x: -x[0])
    busts = [c[1] for c in cand[:3] if c[0] >= 3]   # only list genuine misses (>=3 F off)

    return standings, verdict, trend_rows, busts, n_days, windows


def data_health(day_dirs, latest_device, cocorahs_ok, hub_online, latest_ds):
    # A2 / audit M7: count misses against the EXPECTED calendar span, not just the
    # directories that happen to exist. Days the workflow never ran leave no directory at
    # all, so the old `sum over day_dirs` could never see them — the miss count and streak
    # stayed green through a total outage. Build the set of dates that DID capture the
    # irreplaceable Tempest snapshot, then measure against first-capture..today inclusive.
    have_tempest = set()
    for dd in day_dirs:
        if os.path.exists(os.path.join(dd, "tempest.json")):
            try:
                have_tempest.add(d(os.path.basename(dd)))
            except Exception:
                pass

    today_local = dt.datetime.now(NY).date()
    capture_dates = []
    for dd in day_dirs:
        try:
            capture_dates.append(d(os.path.basename(dd)))
        except Exception:
            pass
    if capture_dates:
        first = min(capture_dates)
        expected_days = max((today_local - first).days + 1, len(capture_dates))
    else:
        expected_days = 0
    capture_days = expected_days                       # denominator = days we SHOULD have
    misses = max(0, expected_days - len(have_tempest)) # incl. days with no directory at all

    # current streak: consecutive most-recent CALENDAR days (ending today) that captured.
    # A missing day — even one with no directory — now breaks the streak.
    streak = 0
    cur = today_local
    while cur in have_tempest:
        streak += 1
        cur = cur - dt.timedelta(days=1)

    # hours since newest snapshot
    last_hours = None
    if day_dirs:
        newest = sorted(day_dirs)[-1]
        log = load(os.path.join(newest, "_capture_log.json")) or {}
        stamp = (log.get("meta") or {}).get("captured_at_utc")
        try:
            if stamp:
                ts = dt.datetime.fromisoformat(stamp)
            else:
                ts = dt.datetime.fromisoformat(os.path.basename(newest)).replace(tzinfo=dt.timezone.utc)
            last_hours = int((dt.datetime.now(dt.timezone.utc) - ts).total_seconds() // 3600)
        except Exception:
            last_hours = None

    diag = parse_device_health(latest_device)
    batt = diag["battery_volts"]
    dsx = parse_device_status(latest_ds)   # sensor faults + RSSI from WebSocket device_status
    return {
        "capture_days": capture_days,
        "capture_misses": misses,
        "station_online_streak": streak,
        "hub_online": hub_online,       # latest is_station_online from better_forecast (None if unknown)
        "cocorahs_ok": cocorahs_ok,     # True=feed fresh, False=feed seen but stale/empty, None=never captured
        "last_snapshot_hours_ago": last_hours if last_hours is not None else 0,
        "battery_volts": batt,
        "battery_warn": batt is not None and batt <= BATTERY_WARN_V,   # early warning before 2.355 cutoff
        "rain_sensor_ok": (batt is None) or (batt > RAIN_SENSOR_MIN_V),
        # sensor_faults: list of failed sensors ([] = all OK), or None if the WebSocket
        # device_status poll didn't land this run. rssi/hub_rssi in dBm (None if unknown).
        "sensor_faults": dsx["sensor_faults"],
        "rssi": dsx["rssi"],
        "hub_rssi": dsx["hub_rssi"],
    }


GRADES_OUT = os.path.join(BASE, "grades.json")


def rain_call(pop, wet):
    """One PoP vs one day's wet/dry truth, graded the way CSI counts it (PoP >= 50% = 'rain')."""
    if pop is None or wet is None:
        return None
    said = pop >= 50
    if said and wet:
        return "hit"
    if said:
        return "false alarm"
    return "miss" if wet else "correct dry"


def grades_payload(records, actuals, wet, tempest_precip, cocorahs_cal, generated_at):
    """grades.json (2026-11-16): the per-day rows UNDER the standings, so a reader (DD, via the
    Mac's get_forecast_grades tool) can see every graded forecast, not just the averages.

    Built from exactly the inputs build() scores — same records (Blend included), same actuals,
    same wet map, same PoP >= 50% rule — so a mean of these rows reproduces the standings.
    Only target dates with a temp actual or a wet/dry verdict appear; leads 1-3."""
    by_date = defaultdict(lambda: defaultdict(dict))
    for r in records:
        by_date[r["date"]][r["source"]].setdefault(str(r["lead"]), {})[r["var"]] = r["value"]
    days = []
    for date in sorted(by_date):
        hi_a, lo_a = actuals.get((date, "high")), actuals.get((date, "low"))
        w = wet.get(date)
        if hi_a is None and lo_a is None and w is None:
            continue                                  # not graded yet (today / the future)
        tp, cc = tempest_precip.get(date), cocorahs_cal.get(date)
        wet_from = None if w is None else [
            n for n, v in (("tempest_cloud", tp), ("cocorahs", cc)) if v is not None and v >= WET]
        fc = {}
        for src in SOURCES:
            leads = by_date[date].get(src)
            if not leads:
                continue
            out = {}
            for L, v in sorted(leads.items()):
                row = {k: (round(v[k], 1) if v.get(k) is not None else None) for k in ("high", "low", "pop")}
                row["err_high"] = (round(v["high"] - hi_a, 1)
                                   if v.get("high") is not None and hi_a is not None else None)
                row["err_low"] = (round(v["low"] - lo_a, 1)
                                  if v.get("low") is not None and lo_a is not None else None)
                row["rain"] = rain_call(v.get("pop"), w)
                out[L] = row
            fc[src] = out
        days.append({"date": date,
                     "actual": {"high": hi_a, "low": lo_a, "wet": w, "wet_from": wet_from,
                                "rain_in_tempest_cloud": tp, "rain_in_cocorahs": cc,
                                "rain_in_scored": actuals.get((date, "precip_amt"))},
                     "forecasts": fc})
    return {
        "generated_at": generated_at,
        "how": {
            "lead": "1 = issued the day before the target day (capture date + 1); 2 and 3 likewise. "
                    "Same-day (lead 0) forecasts are never graded.",
            "temps": "err_high / err_low = forecast minus the station's measured high/low for the "
                     "target day (°F; the cloud's per-minute copy of the backyard Tempest). "
                     "Standings MAE = mean of |err| over high AND low.",
            "rain": "rain = 'hit' | 'miss' | 'false alarm' | 'correct dry': PoP >= 50% counts as calling "
                    "rain; the day is wet when the Tempest cloud day total (the app's NC Rain) OR the "
                    "CoCoRaHS GA-OC-20 gauge (~2.6 mi away, report shifted back a day) reached 0.01\". "
                    "CSI = hits / (hits + misses + false alarms).",
            "sources": "PUBLIC: NBM, NWS, ECMWF, GFS. HOUSE: Dawg (the 05:35 AI call; fallback-blend days "
                       "are not scored as Dawg) and Blend (the deterministic rule, back-filled). "
                       "Tempest = the subject.",
        },
        "days": days,
    }


def write_grades(payload):
    """String-first like scores.json, so a bad value can never truncate a good file."""
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    with open(GRADES_OUT, "w") as f:
        f.write(text)


def empty_scores(note=""):
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "install_date": INSTALL_DATE, "milestones": MILESTONES,
        "verdict": {"status": "TOO EARLY",
                    "headline": "No scored data yet — daily capture is running; the first verdict appears once "
                                "forecasts can be checked against observed actuals." + (f" ({note})" if note else ""),
                    "n_days": 0, "dm_p_value": None, "best_public": None},
        "standings": {"lead1": [], "lead2": [], "lead3": [], "blend": []},
        "trend": [], "busts": [], "rain_compare": [],
        "windows": {}, "verdict_history": [], "nbm_twin": None, "sources": {},
        "data_health": {"capture_days": 0, "capture_misses": 0, "station_online_streak": 0,
                        "hub_online": None, "cocorahs_ok": None, "last_snapshot_hours_ago": 0,
                        "battery_volts": None, "battery_warn": False, "rain_sensor_ok": True,
                        "sensor_faults": None, "rssi": None, "hub_rssi": None},
    }


def main():
    day_dirs = sorted(g for g in glob.glob(os.path.join(DATA, "*")) if os.path.isdir(g))
    records, actuals, latest_device, latest_ds = [], {}, None, None
    cocorahs, cocorahs_seen, hub_online = {}, False, None
    tempest_rain = {}   # date -> {raw, corrected} daily totals (inches)
    for dd in day_dirs:
        capture = os.path.basename(dd)
        tj = load(os.path.join(dd, "tempest.json"))
        records += parse_tempest(tj, capture)
        if tj:
            online = ((tj.get("data") or {}).get("station") or {}).get("is_station_online")
            if online is not None:
                hub_online = bool(online)
        records += parse_openmeteo(load(os.path.join(dd, "openmeteo.json")), capture)
        records += parse_nws(load(os.path.join(dd, "nws.json")), capture)
        # dawg.json is OPTIONAL — it only exists from the day the Mac's publisher went live,
        # and capture.py deliberately writes no file on a stale/missing/unparseable fetch.
        records += parse_dawg(load(os.path.join(dd, "dawg.json")), capture)
        dev = load(os.path.join(dd, "tempest_device_yesterday.json"))
        actuals.update(parse_actuals(dev))
        if dev:
            latest_device = dev
        tr = parse_tempest_rain(dev)
        if tr and (tr[1] is not None or tr[2] is not None):
            tempest_rain[tr[0]] = {"raw": tr[1], "corrected": tr[2]}
        ds = load(os.path.join(dd, "device_status.json"))
        if ds:
            latest_ds = ds
        cj = load(os.path.join(dd, "cocorahs.json"))
        if cj is not None:
            cocorahs_seen = True
            cocorahs.update(parse_cocorahs(cj))

    # Historical device-obs backfill (e.g. the install gap before daily capture began).
    # Folded into actuals + rain totals, but NOT counted as daily captures / health.
    for bf in sorted(glob.glob(os.path.join(BASE, "backfill", "*.json"))):
        bj = load(bf)
        actuals.update(parse_actuals(bj))
        tr = parse_tempest_rain(bj)
        if tr and (tr[1] is not None or tr[2] is not None):
            tempest_rain[tr[0]] = {"raw": tr[1], "corrected": tr[2]}

    # A7: snapshot the Tempest device-obs precip occurrence BEFORE CoCoRaHS overrides the
    # amounts, so the wet/dry truth can be Tempest OR CoCoRaHS rather than CoCoRaHS alone.
    tempest_precip = {dte: v for (dte, var), v in actuals.items() if var == "precip_amt"}

    # CoCoRaHS is the precip-AMOUNT truth (Tempest haptic under-reports). Attribute a
    # report dated D back to calendar day D-1, and override the Tempest precip AMOUNT there.
    cocorahs_cal = {}
    for obsdate, amt in cocorahs.items():
        try:
            cal = (d(obsdate) - dt.timedelta(days=1)).isoformat()
        except Exception:
            continue
        cocorahs_cal[cal] = amt
        actuals[(cal, "precip_amt")] = amt
    today = dt.datetime.now(NY).date()
    fresh = any((today - d(x)).days <= 8 for x in cocorahs_cal)   # keys are valid ISO dates
    cocorahs_ok = True if fresh else (False if cocorahs_seen else None)

    # A7: occurrence (wet/dry) truth = Tempest device-obs OR CoCoRaHS gauge. The haptic can
    # miss light rain; the gauge sits ~2.6 mi away and can miss a convective cell over the
    # station — OR-ing them is the conservative occurrence map. Amounts stay CoCoRaHS-truth
    # (set in actuals above); this only drives the wet/dry classification used for CSI/Brier.
    wet = {dte: (v >= WET) for (dte, var), v in actuals.items() if var == "precip_amt"}
    for dte, v in tempest_precip.items():
        if v is not None and v >= WET:
            wet[dte] = True

    # Rain comparison: Tempest (raw haptic vs RainCheck-corrected) vs the CoCoRaHS gauge.
    # Tests the known haptic under-reporting and whether RainCheck helps or hurts here.
    # A7: surface (don't silently resolve) any wet/dry DISAGREEMENT via a `flag` field.
    rain_compare = []
    for dd_ in sorted(set(tempest_rain) | set(cocorahs_cal))[-21:]:
        tr = tempest_rain.get(dd_, {})
        t_amt = tr.get("corrected") if tr.get("corrected") is not None else tr.get("raw")
        c_amt = cocorahs_cal.get(dd_)
        flag = None
        if t_amt is not None and c_amt is not None and (t_amt >= WET) != (c_amt >= WET):
            flag = "disagree"
        rain_compare.append({
            "date": dd_,
            "tempest_raw": tr.get("raw"),
            "tempest_corrected": tr.get("corrected"),
            "cocorahs": c_amt,
            "flag": flag,
        })

    # The deterministic baseline is derived from everyone ELSE's already-parsed records, so it
    # is appended once, after every capture day is loaded and before anything is scored.
    records += blend_records(records)

    standings, verdict, trend, busts, n_days, windows = build(records, actuals, wet)
    scores = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "install_date": INSTALL_DATE, "milestones": MILESTONES,
        "verdict": verdict, "standings": standings, "trend": trend, "busts": busts,
        "rain_compare": rain_compare,
        # v2 additive keys (never-break: the pre-v2 dashboard ignores them cleanly)
        "windows": windows,
        "verdict_history": update_verdict_history(windows.get("rolling90")),
        "nbm_twin": nbm_twin(records, actuals),
        "sources": sources_block(records, actuals),
        "data_health": data_health(day_dirs, latest_device, cocorahs_ok, hub_online, latest_ds),
    }
    # A3: serialize to a string with allow_nan=False FIRST, so a stray NaN/inf raises
    # before we truncate the existing good file (and fails loudly rather than emitting
    # invalid JSON that would strand the dashboard on baked-in sample data).
    payload = json.dumps(scores, indent=2, allow_nan=False)
    with open(OUT, "w") as f:
        f.write(payload)
    # The per-day rows under the standings. Its own try: grades.json must never cost us scores.json.
    try:
        write_grades(grades_payload(records, actuals, wet, tempest_precip, cocorahs_cal,
                                    scores["generated_at"]))
    except Exception as e:                                   # noqa: BLE001
        print(f"extract.py: grades.json not written: {e}", file=sys.stderr)
    print(f"[ok] scores.json  status={verdict['status']}  n_days={n_days}  "
          f"records={len(records)}  actuals={len(actuals)}  days={len(day_dirs)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # A4: never crash the daily run, and never clobber a known-good scores.json. Only
        # write the empty TOO EARLY fallback when no scores.json exists yet; otherwise leave
        # the last good file in place and just stamp it `degraded` so the failure is visible.
        print(f"extract.py: unexpected error, preserving last good scores.json: {e}", file=sys.stderr)
        stamp = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        try:
            if not os.path.exists(OUT):
                payload = json.dumps(empty_scores(note="extract recovered from an error"),
                                     indent=2, allow_nan=False)
                with open(OUT, "w") as f:
                    f.write(payload)
            else:
                # Stamp the retained good file (string-first so a failed write can't corrupt it).
                existing = json.load(open(OUT))
                existing["degraded"] = True
                existing["degraded_at"] = stamp
                existing["degraded_reason"] = str(e)
                payload = json.dumps(existing, indent=2, allow_nan=False)
                with open(OUT, "w") as f:
                    f.write(payload)
        except Exception as e2:
            print(f"extract.py: could not update scores.json fallback: {e2}", file=sys.stderr)
        sys.exit(0)
