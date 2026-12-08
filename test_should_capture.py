#!/usr/bin/env python3
"""
test_should_capture.py - tests for the capture gate (should_capture.py) and the Mac's start
script (tools/start-capture.sh). Stdlib unittest; everything happens in temporary folders and
nothing calls GitHub (the script tests use --dry-run or a fake gh).
Run: `python -m unittest test_should_capture -v`.
"""
import datetime as dt, io, json, os, shutil, stat, subprocess, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from zoneinfo import ZoneInfo

import should_capture as sc

ET = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "tools", "start-capture.sh")


def write_snapshot(data_dir, day, content=None):
    d = os.path.join(data_dir, day)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "tempest.json"), "w") as f:
        if content is None:
            json.dump({"meta": {}, "data": {"forecast": {"daily": [{}]}}}, f)
        else:
            f.write(content)


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def gate(self, event, oim, now):
        return sc.gate(event, oim, self.data, now)

    def run_cli(self, args, event):
        gho = os.path.join(self.tmp, "out")
        ghs = os.path.join(self.tmp, "summary")
        for p in (gho, ghs):
            if os.path.exists(p):
                os.remove(p)
        env = {"GITHUB_OUTPUT": gho, "GITHUB_STEP_SUMMARY": ghs}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        buf = io.StringIO()
        try:
            with redirect_stdout(buf), open(os.devnull, "w") as devnull, \
                    redirect_stderr(devnull):
                rc = sc.main(["--event", event, "--data-dir", self.data] + args)
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertEqual(rc, 0)
        return {"stdout": buf.getvalue(), "capture": open(gho).read(), "summary": open(ghs).read()}


class TestRules(GateTest):
    WINTER = dt.datetime(2026, 12, 8, 6, 23, tzinfo=ET)    # EST, UTC-5
    SUMMER = dt.datetime(2026, 7, 15, 6, 23, tzinfo=ET)    # EDT, UTC-4

    def test_manual_run_always_captures(self):
        for oim in ("", "false", False, None):
            self.assertTrue(self.gate("workflow_dispatch", oim, self.WINTER)[0])
        write_snapshot(self.data, "2026-12-08")
        for oim in ("", "false", False, None):
            ok, why = self.gate("workflow_dispatch", oim, self.WINTER)
            self.assertTrue(ok)
            self.assertIn("by hand", why)

    def test_morning_start_captures_when_missing(self):
        ok, why = self.gate("workflow_dispatch", "true", self.WINTER)
        self.assertTrue(ok)
        self.assertIn("2026-12-08", why)

    def test_morning_start_skips_when_captured(self):
        write_snapshot(self.data, "2026-12-08")
        ok, why = self.gate("workflow_dispatch", "true", self.WINTER)
        self.assertFalse(ok)
        self.assertIn("already captured", why)

    def test_morning_start_waits_for_six_too(self):
        # The Mac's start firing early (clock change, a test at 5 AM) waits like the timer does.
        # Only a plain hand start ignores the clock.
        early = dt.datetime(2026, 12, 8, 5, 0, tzinfo=ET)
        self.assertFalse(self.gate("workflow_dispatch", "true", early)[0])
        self.assertTrue(self.gate("workflow_dispatch", "", early)[0])

    def test_only_if_missing_parsing(self):
        write_snapshot(self.data, "2026-12-08")
        for v in ("true", "True", " TRUE ", True, "1", "yes"):
            self.assertFalse(self.gate("workflow_dispatch", v, self.WINTER)[0], v)

    def test_schedule_captures_when_missing_after_six(self):
        ok, why = self.gate("schedule", "", dt.datetime(2026, 12, 8, 17, 40, tzinfo=ET))
        self.assertTrue(ok)
        self.assertIn("backup timer", why)

    def test_schedule_skips_when_captured(self):
        write_snapshot(self.data, "2026-12-08")
        ok, why = self.gate("schedule", "", dt.datetime(2026, 12, 8, 17, 40, tzinfo=ET))
        self.assertFalse(ok)
        self.assertIn("already captured", why)

    def test_schedule_six_am_boundary(self):
        before = dt.datetime(2026, 12, 8, 5, 59, 59, tzinfo=ET)
        at = dt.datetime(2026, 12, 8, 6, 0, 0, tzinfo=ET)
        ok, why = self.gate("schedule", "", before)
        self.assertFalse(ok)
        self.assertIn("before 6:00 AM", why)
        self.assertTrue(self.gate("schedule", "", at)[0])

    def test_schedule_after_midnight_does_nothing(self):
        # A delayed run landing at 00:01-05:59 ET: too early, even though today is missing.
        for h in (0, 3, 5):
            self.assertFalse(self.gate("schedule", "", dt.datetime(2026, 12, 8, h, 1, tzinfo=ET))[0])

    def test_unknown_event_captures(self):
        for ev in ("push", "", None, "repository_dispatch"):
            ok, why = self.gate(ev, "", self.WINTER)
            self.assertTrue(ok, ev)
        write_snapshot(self.data, "2026-12-08")
        self.assertTrue(self.gate("push", "true", self.WINTER)[0])

    def test_both_halves_of_the_year(self):
        # 6:23 local in both EST and EDT; UTC inputs convert to the right Eastern date/time.
        for local, utc in ((self.WINTER, dt.datetime(2026, 12, 8, 11, 23, tzinfo=UTC)),
                           (self.SUMMER, dt.datetime(2026, 7, 15, 10, 23, tzinfo=UTC))):
            day = local.date().isoformat()
            self.assertTrue(self.gate("schedule", "", utc)[0])
            self.assertTrue(self.gate("workflow_dispatch", "true", utc)[0])
            write_snapshot(self.data, day)
            self.assertFalse(self.gate("schedule", "", utc)[0])
            self.assertFalse(self.gate("workflow_dispatch", "true", utc)[0])
        # 11:23 UTC in summer is 7:23 EDT; 10:23 UTC in winter is 5:23 EST (too early).
        self.assertFalse(self.gate("schedule", "", dt.datetime(2026, 12, 9, 10, 23, tzinfo=UTC))[0])
        self.assertTrue(self.gate("schedule", "", dt.datetime(2026, 7, 16, 11, 23, tzinfo=UTC))[0])


class TestEasternDate(GateTest):
    def test_just_before_midnight_uses_that_day(self):
        # 04:59 UTC Dec 8 = 11:59 PM EST Dec 7. A late backup run that day still saves Dec 7.
        now = dt.datetime(2026, 12, 8, 4, 59, tzinfo=UTC)
        ok, why = self.gate("schedule", "", now)
        self.assertTrue(ok)
        self.assertIn("2026-12-07", why)
        write_snapshot(self.data, "2026-12-07")
        self.assertFalse(self.gate("schedule", "", now)[0])
        # Dec 8 being captured does not matter at 11:59 PM Dec 7.
        shutil.rmtree(os.path.join(self.data, "2026-12-07"))
        write_snapshot(self.data, "2026-12-08")
        self.assertTrue(self.gate("schedule", "", now)[0])

    def test_just_after_midnight_is_the_new_day(self):
        # 05:01 UTC Dec 8 = 12:01 AM EST Dec 8: Dec 7 captured or not, the backup waits.
        now = dt.datetime(2026, 12, 8, 5, 1, tzinfo=UTC)
        write_snapshot(self.data, "2026-12-07")
        ok, why = self.gate("schedule", "", now)
        self.assertFalse(ok)
        self.assertIn("2026-12-08", why)
        # The Mac's start at the same instant waits too; a plain hand start captures the new day.
        self.assertFalse(self.gate("workflow_dispatch", "true", now)[0])
        self.assertTrue(self.gate("workflow_dispatch", "", now)[0])

    def test_summer_midnight(self):
        before = dt.datetime(2026, 7, 16, 3, 59, tzinfo=UTC)   # 11:59 PM EDT Jul 15
        after = dt.datetime(2026, 7, 16, 4, 1, tzinfo=UTC)     # 12:01 AM EDT Jul 16
        self.assertIn("2026-07-15", self.gate("schedule", "", before)[1])
        self.assertTrue(self.gate("schedule", "", before)[0])
        self.assertFalse(self.gate("schedule", "", after)[0])

    def test_naive_time_is_taken_as_eastern(self):
        self.assertEqual(sc.eastern(dt.datetime(2026, 12, 8, 6, 0)).utcoffset(),
                         dt.timedelta(hours=-5))


class TestMarker(GateTest):
    NOW = dt.datetime(2026, 12, 8, 9, 0, tzinfo=ET)

    def test_partial_folder_is_not_captured(self):
        # A failed run that saved the other sources but not the Tempest snapshot.
        d = os.path.join(self.data, "2026-12-08")
        os.makedirs(d)
        for name in ("nws.json", "openmeteo.json", "_capture_log.json", "dawg.json"):
            with open(os.path.join(d, name), "w") as f:
                json.dump({"data": {"x": 1}}, f)
        self.assertFalse(sc.is_captured(self.data, "2026-12-08"))
        self.assertTrue(self.gate("schedule", "", self.NOW)[0])
        self.assertTrue(self.gate("workflow_dispatch", "true", self.NOW)[0])

    def test_empty_folder_is_not_captured(self):
        os.makedirs(os.path.join(self.data, "2026-12-08"))
        self.assertFalse(sc.is_captured(self.data, "2026-12-08"))

    def test_bad_snapshot_is_not_captured(self):
        for content in ("", "{trunc", "[]", '{"meta": {}}', '{"meta": {}, "data": null}',
                        '{"meta": {}, "data": {}}'):
            write_snapshot(self.data, "2026-12-08", content)
            self.assertFalse(sc.is_captured(self.data, "2026-12-08"), content)
            self.assertTrue(self.gate("schedule", "", self.NOW)[0], content)

    def test_good_snapshot_is_captured(self):
        write_snapshot(self.data, "2026-12-08")
        self.assertTrue(sc.is_captured(self.data, "2026-12-08"))

    def test_real_snapshot_from_repo(self):
        # Every committed day with a Tempest snapshot reads as captured.
        real = os.path.join(HERE, "data")
        days = sorted(d for d in os.listdir(real)
                      if os.path.isfile(os.path.join(real, d, "tempest.json")))[-3:]
        self.assertTrue(days)
        for d in days:
            self.assertTrue(sc.is_captured(real, d), d)

    def test_missing_data_dir(self):
        self.assertTrue(sc.gate("schedule", "", os.path.join(self.tmp, "nope"), self.NOW)[0])

    def test_snapshot_path_is_a_folder(self):
        os.makedirs(os.path.join(self.data, "2026-12-08", "tempest.json"))
        self.assertFalse(sc.is_captured(self.data, "2026-12-08"))


class TestFailOpen(GateTest):
    def test_exception_captures(self):
        orig = sc.is_captured
        sc.is_captured = lambda *a: (_ for _ in ()).throw(PermissionError("denied"))
        try:
            ok, why = self.gate("schedule", "", dt.datetime(2026, 12, 8, 9, 0, tzinfo=ET))
        finally:
            sc.is_captured = orig
        self.assertTrue(ok)
        self.assertIn("error", why)

    def test_bad_now_value(self):
        ok, why = sc.gate("schedule", "", self.data, "not a time")
        self.assertTrue(ok)
        self.assertIn("error", why)

    def test_cli_bad_args_still_captures(self):
        out = self.run_cli(["--now", "garbage"], event="schedule")
        self.assertEqual(out["capture"], "capture=true\n")
        out = self.run_cli(["--no-such-flag"], event="schedule")
        self.assertEqual(out["capture"], "capture=true\n")

class TestCLI(GateTest):
    def test_cli_skip_writes_false_and_reason(self):
        write_snapshot(self.data, "2026-12-08")
        out = self.run_cli(["--only-if-missing", "true", "--now", "2026-12-08T06:23:00-05:00"],
                           event="workflow_dispatch")
        self.assertEqual(out["capture"], "capture=false\n")
        self.assertIn("already captured", out["stdout"])
        self.assertIn("already captured", out["summary"])
        self.assertEqual(len(out["stdout"].strip().splitlines()), 1)

    def test_cli_capture_writes_true(self):
        out = self.run_cli(["--now", "2026-12-08T11:23:00+00:00"], event="schedule")
        self.assertEqual(out["capture"], "capture=true\n")
        self.assertIn("Capturing", out["stdout"])

    def test_cli_empty_only_if_missing_from_schedule(self):
        # What the workflow passes on a scheduled run: inputs.only_if_missing is empty.
        out = self.run_cli(["--only-if-missing", "", "--now", "2026-12-08T10:00:00+00:00"],
                           event="schedule")
        self.assertEqual(out["capture"], "capture=false\n")   # 5:00 AM EST: too early


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class TestStartScript(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.log = os.path.join(self.tmp, "logs", "capture.log")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, args, gh=None):
        env = {"PATH": "/usr/bin:/bin", "HOME": self.tmp,
               "SCOREBOARD_CAPTURE_LOG": self.log, "SCOREBOARD_CAPTURE_DELAY": "0"}
        if gh:
            env["SCOREBOARD_GH"] = gh
        return subprocess.run(["bash", SCRIPT] + args, env=env, capture_output=True,
                              text=True, timeout=30)

    def fake_gh(self, exit_code):
        path = os.path.join(self.tmp, "gh")
        with open(path, "w") as f:
            f.write(f'#!/bin/bash\necho "$@" >> "{self.tmp}/calls"\necho "fake gh says hi"\nexit {exit_code}\n')
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        return path

    def log_lines(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def test_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))

    def test_dry_run_prints_command_and_calls_nothing(self):
        gh = self.fake_gh(0)
        r = self.run_script(["--dry-run"], gh=gh)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("workflow run capture.yml --repo DamnGoodDawg/tempest-forecast-verify "
                      "--ref main -f only_if_missing=true", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "calls")))
        self.assertEqual(len(self.log_lines()), 1)
        self.assertIn("dry run", self.log_lines()[0])

    def test_dry_run_without_override_picks_a_gh(self):
        r = self.run_script(["--dry-run"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("gh workflow run capture.yml", r.stdout)

    def test_success_first_try(self):
        r = self.run_script([], gh=self.fake_gh(0))
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1)
        self.assertIn("attempt 1/3: ok", lines[0])
        with open(os.path.join(self.tmp, "calls")) as f:
            self.assertEqual(f.read().strip(), "workflow run capture.yml --repo "
                             "DamnGoodDawg/tempest-forecast-verify --ref main -f only_if_missing=true")

    def test_three_failures_then_nonzero(self):
        r = self.run_script([], gh=self.fake_gh(4))
        self.assertNotEqual(r.returncode, 0)
        lines = self.log_lines()
        self.assertEqual(len(lines), 3)
        for i, line in enumerate(lines, 1):
            self.assertIn(f"attempt {i}/3: failed (exit 4)", line)
            self.assertRegex(line, r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ")

    def test_bad_argument(self):
        r = self.run_script(["--bogus"], gh=self.fake_gh(0))
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "calls")))



class LateFixes(unittest.TestCase):
    """Review follow-ups: the Mac's start has the 6:00 AM floor too; the marker needs a real forecast."""

    def test_morning_start_before_six_skips(self):
        now = sc.eastern(sc.dt.datetime.fromisoformat("2026-12-08T05:59:00-05:00"))
        go, why = sc.decide("workflow_dispatch", "true", now, False)
        self.assertFalse(go)
        self.assertIn("before 6:00 AM", why)

    def test_morning_start_at_six_captures(self):
        now = sc.eastern(sc.dt.datetime.fromisoformat("2026-12-08T06:00:00-05:00"))
        self.assertTrue(sc.decide("workflow_dispatch", "true", now, False)[0])

    def test_hand_start_before_six_still_captures(self):
        now = sc.eastern(sc.dt.datetime.fromisoformat("2026-12-08T03:00:00-05:00"))
        self.assertTrue(sc.decide("workflow_dispatch", "", now, True)[0])

    def test_snapshot_without_forecast_is_not_captured(self):
        import tempfile, os, json
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "2026-12-08"))
            for body in ({"data": {"status": {"status_code": 401}}},
                         {"data": {"forecast": {"daily": []}}},
                         {"data": "error"}, {"data": {"forecast": None}}):
                with open(os.path.join(d, "2026-12-08", "tempest.json"), "w") as f:
                    json.dump(body, f)
                self.assertFalse(sc.is_captured(d, "2026-12-08"), body)
            with open(os.path.join(d, "2026-12-08", "tempest.json"), "w") as f:
                json.dump({"data": {"forecast": {"daily": [{"day_num": 8}]}}}, f)
            self.assertTrue(sc.is_captured(d, "2026-12-08"))

if __name__ == "__main__":
    unittest.main()
