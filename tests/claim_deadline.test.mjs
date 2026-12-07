// node tests/claim_deadline.test.mjs — the verdict card's "Claim by …" line (claim_deadline.js).
// Covers the three required states (claimable / nothing to claim / deadline passed) plus the
// edges: last day, not-yet-open, too early, missing deadline, and that the date really comes
// from the feed (scores.json milestones) rather than anything baked in.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const CD = require("../claim_deadline.js");

const M = { window_opens: "2026-08-01", five_month: "2026-10-31", claim_deadline: "2027-01-25" };
const feed = (status, milestones = M) => ({ milestones, verdict: { status } });

// 1 · claimable — Tempest behind (or tied) after the 5-month mark, before the deadline
let r = CD.line(feed("TEMPEST BEHIND"), "2026-12-07");
assert.equal(r.state, "claimable");
assert.equal(r.days_left, 49);
assert.equal(r.html, 'Claim by <b>Jan 25</b> · <span class="num">49</span> days left');
assert.equal(CD.line(feed("TIED"), "2026-12-07").state, "claimable", "TIED = not measurably superior");
assert.equal(CD.line(feed("TEMPEST_BEHIND"), "2026-12-07").state, "claimable");
assert.match(CD.line(feed("TIED"), "2027-01-24").html, /<span class="num">1<\/span> day left$/);
r = CD.line(feed("TIED"), "2027-01-25");   // the deadline day itself still counts
assert.equal(r.state, "claimable");
assert.equal(r.html, "Claim by <b>Jan 25</b> · last day to file");

// 2 · nothing to claim — Tempest ahead
r = CD.line(feed("TEMPEST AHEAD"), "2026-12-07");
assert.equal(r.state, "nothing");
assert.equal(r.html, 'Nothing to claim while Tempest leads · window closes <b>Jan 25</b> · <span class="num">49</span> days left');

// 3 · deadline passed — whatever the verdict
for (const s of ["TEMPEST BEHIND", "TIED", "TEMPEST AHEAD", "TOO EARLY"]) {
  r = CD.line(feed(s), "2027-01-26");
  assert.equal(r.state, "passed", s);
  assert.equal(r.html, "Claim window closed <b>Jan 25, 2027</b>");
}

// edges
assert.equal(CD.line(feed("TEMPEST BEHIND"), "2026-10-30").state, "not_open");
assert.match(CD.line(feed("TEMPEST BEHIND"), "2026-10-30").html, /^Claims open <b>Oct 31<\/b>.*file by <b>Jan 25<\/b>$/);
assert.equal(CD.line(feed("TEMPEST BEHIND"), "2026-10-31").state, "claimable", "5-month day opens claims");
assert.equal(CD.line(feed("TOO EARLY"), "2026-10-30").state, "too_early", "before the 5-month mark");
assert.equal(CD.line(feed("TOO EARLY"), "2026-12-07").state, "no_verdict", "claims open: a data gap must not say 'too early'");
assert.match(CD.line(feed("TOO EARLY"), "2026-12-07").html, /^No verdict yet · claim window closes <b>Jan 25<\/b>/);
assert.equal(CD.line(feed("something new"), "2026-12-07").state, "no_verdict", "unknown status never says claimable");
assert.equal(CD.line(feed(" tied "), "2026-12-07").state, "claimable", "stray whitespace/case");
assert.equal(CD.line(feed("NOT AHEAD"), "2026-12-07").state, "no_verdict", "loose match never says nothing-to-claim");
assert.equal(CD.line(feed("TIED", { ...M, claim_deadline: "2027-13-45" }), "2026-12-07"), null, "impossible date → no line");
assert.equal(CD.line(feed("TIED", { ...M, claim_deadline: "2027-02-30" }), "2026-12-07"), null, "rolled-over date → no line");
// page wiring: the script tag, the slot in the card, and the sample-data guard
const page = readFileSync(new URL("../dashboard.html", import.meta.url), "utf8");
assert.ok(page.includes('<script src="./claim_deadline.js"></script>'), "page loads claim_deadline.js");
assert.ok(page.includes("${claimNote}"), "verdict card renders the line");
assert.ok(page.includes("!d.__sample"), "no countdown on built-in sample data");
assert.equal(CD.line({ verdict: { status: "TIED" } }, "2026-12-07"), null, "no milestones → no line");
assert.equal(CD.line(feed("TIED", { ...M, claim_deadline: "soon" }), "2026-12-07"), null, "malformed date → no line");
assert.equal(CD.line(feed("TIED"), undefined), null);

// the date follows the feed, not a constant
assert.equal(CD.line(feed("TIED", { ...M, claim_deadline: "2026-12-12" }), "2026-12-07").html,
  'Claim by <b>Dec 12</b> · <span class="num">5</span> days left');

// and the real feed in this repo renders a line
const live = JSON.parse(readFileSync(new URL("../scores.json", import.meta.url)));
assert.ok(CD.line(live, live.generated_at.slice(0, 10)), "live scores.json yields a claim line");

// Eastern "today": 03:30 UTC on Dec 8 is still Dec 7 in Statham
assert.equal(CD.todayET(new Date("2026-12-08T03:30:00Z")), "2026-12-07");
assert.equal(CD.todayET(new Date("2026-12-08T05:30:00Z")), "2026-12-08");

console.log("claim_deadline: all states OK (claimable / nothing / passed + edges)");
