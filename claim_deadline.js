/* claim_deadline.js — the one "Claim by …" line inside the verdict card (2026-12-07).
   Pure logic, no DOM: the same file runs in the browser (dashboard.html renderVerdict) and in
   the Node test (tests/claim_deadline.test.mjs). No dependencies.

   Where the date comes from: scores.json → milestones.claim_deadline, which extract.py
   publishes from its MILESTONES constant (the guarantee's "no later than 8 months after the
   date of purchase" — docs/guarantee-terms-2026-08-08.md). Nothing here is hard-coded.

   The rule (guarantee terms): a refund can be requested when Tempest's forecast is NOT
   measurably superior over the preceding 3 months — i.e. the rolling-90 verdict reads TIED or
   TEMPEST BEHIND — once the station has reported for 5 months (milestones.five_month), and no
   later than the claim deadline. States, checked in this order:
     passed     today (Eastern) is after the deadline         → "Claim window closed …"
     nothing    verdict TEMPEST AHEAD                         → "Nothing to claim while Tempest leads …"
     too_early  verdict TOO EARLY / unknown                   → "Too early to claim yet …"
     not_open   TIED/BEHIND but before the 5-month mark       → "Claims open … · file by …"
     claimable  TIED/BEHIND, 5-month mark reached, in time    → "Claim by … · N days left"
   No claim_deadline in the feed → null (the line simply doesn't render). */
(function (root, factory) {
  const api = factory();
  root.ClaimDeadline = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const dayNum = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / 86400000;
  const fmt = (iso, withYear) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-US",
    withYear ? { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }
             : { month: "short", day: "numeric", timeZone: "UTC" });

  // Today's calendar date at the station (America/New_York) as YYYY-MM-DD.
  function todayET(now) {
    const p = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York",
      year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(now || new Date());
    const g = (t) => p.find(x => x.type === t).value;
    return `${g("year")}-${g("month")}-${g("day")}`;
  }

  function verdictKind(status) {
    const s = String(status || "").toUpperCase().replace(/_/g, " ");
    if (s.includes("AHEAD")) return "ahead";
    if (s.includes("BEHIND") || s === "TIED") return "claimable";
    return "too_early";
  }

  const left = (n) => n === 0 ? "last day to file"
                              : `<span class="num">${n}</span> day${n === 1 ? "" : "s"} left`;

  // d = the scores.json payload; today = "YYYY-MM-DD" (Eastern). Returns {state, days_left, html} or null.
  function line(d, today) {
    const m = d && d.milestones;
    const deadline = m && m.claim_deadline;
    if (!deadline || !ISO.test(deadline) || !ISO.test(String(today || ""))) return null;
    const daysLeft = dayNum(deadline) - dayNum(today);
    const by = fmt(deadline, false);
    if (daysLeft < 0) {
      return { state: "passed", days_left: daysLeft,
               html: `Claim window closed <b>${fmt(deadline, true)}</b>` };
    }
    const kind = verdictKind(d.verdict && d.verdict.status);
    if (kind === "ahead") {
      return { state: "nothing", days_left: daysLeft,
               html: `Nothing to claim while Tempest leads · window closes <b>${by}</b> · ${left(daysLeft)}` };
    }
    if (kind === "too_early") {
      return { state: "too_early", days_left: daysLeft,
               html: `Too early to claim yet · window closes <b>${by}</b> · ${left(daysLeft)}` };
    }
    const opens = m.five_month;
    if (opens && ISO.test(opens) && dayNum(today) < dayNum(opens)) {
      return { state: "not_open", days_left: daysLeft,
               html: `Claims open <b>${fmt(opens, false)}</b> (after 5 months of reporting) · file by <b>${by}</b>` };
    }
    return { state: "claimable", days_left: daysLeft,
             html: `Claim by <b>${by}</b> · ${left(daysLeft)}` };
  }

  return { line, todayET, verdictKind };
});
