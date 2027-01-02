import datetime as dt
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from ops.homepage_watchdog import CheckError, HTTP, check, current_date, is_live
from ops.publication_gate import main as gate_main

UTC = dt.timezone.utc
NOW = dt.datetime(2027, 1, 3, 5, 30, tzinfo=UTC)


def edition(day="2027-01-03"):
    return {"edition_id": day, "status": "generated", "generated_at": day + "T05:20:00Z",
            "selected_by_section": {"politics": ["p"], "culture": ["c"], "literature": ["l"]},
            "selected_ids": ["p", "c", "l"]}


class FakeHTTP:
    def __init__(self, fresh=False, active=False):
        self.fresh, self.busy = fresh, active
        self.dispatches = self.requests = 0

    def live(self, now):
        self.requests += 1
        return edition() if self.fresh else edition("2027-01-02")

    def active(self):
        self.requests += 1
        return self.busy

    def dispatch(self):
        self.dispatches += 1


class WatchdogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "state.json"

    def test_fresh_stops_all_requests_for_day_and_survives_restart(self):
        http = FakeHTTP(fresh=True)
        self.assertIn("confirmed", check(http, self.state, NOW))
        self.assertEqual(http.requests, 1)
        self.assertIn("no requests", check(FakeHTTP(), self.state, NOW))
        self.assertEqual(http.dispatches, 0)

    def test_stale_dispatch_then_cooldown_and_confirm(self):
        http = FakeHTTP()
        self.assertIn("accepted", check(http, self.state, NOW))
        self.assertEqual(http.dispatches, 1)
        self.assertIn("cooldown", check(http, self.state, NOW + dt.timedelta(minutes=15)))
        http.fresh = True
        self.assertIn("confirmed", check(http, self.state, NOW + dt.timedelta(minutes=30)))
        self.assertEqual(http.dispatches, 1)

    def test_failed_or_completed_but_stale_can_retry_boundedly(self):
        http = FakeHTTP()
        for n in range(4):
            check(http, self.state, NOW + dt.timedelta(minutes=30*n))
        self.assertEqual(http.dispatches, 4)
        with self.assertRaises(CheckError):
            check(http, self.state, NOW + dt.timedelta(hours=3))
        self.assertIn('accepted', check(http, self.state, NOW + dt.timedelta(hours=6)))
        self.assertEqual(http.dispatches, 5)
        with self.assertRaises(CheckError):
            check(http, self.state, NOW + dt.timedelta(hours=7))

    def test_queued_running_waiting_states_and_no_duplicate(self):
        for status in ("queued", "in_progress", "waiting", "pending", "requested"):
            http = HTTP("fake")
            http.request = lambda *a, **k: {"workflow_runs": [{"status": status}]}
            self.assertTrue(http.active())
        fake = FakeHTTP(active=True)
        self.assertIn("no duplicate", check(fake, self.state, NOW))
        self.assertEqual(fake.dispatches, 0)

    def test_race_recheck_and_dry_run(self):
        fake = FakeHTTP()
        values = iter([False, True])
        fake.active = lambda: next(values)
        self.assertIn("appeared", check(fake, self.state, NOW))
        self.assertFalse(self.state.exists())
        self.assertIn("WOULD", check(FakeHTTP(), self.state, NOW, dry_run=True))
        self.assertFalse(self.state.exists())

    def test_post_failure_never_automatically_reposts(self):
        http = HTTP("fake", sleep=lambda _: None)
        http.opener.open = unittest.mock.Mock(side_effect=OSError("secret not for logging"))
        with self.assertRaisesRegex(CheckError, "network"):
            http.dispatch()
        self.assertEqual(http.opener.open.call_count, 1)

    def test_get_retry_bounded_and_authorization_host_restricted(self):
        http = HTTP("fake", sleep=lambda _: None)
        http.opener.open = unittest.mock.Mock(side_effect=urllib.error.HTTPError("hidden", 503, "down", {}, None))
        with self.assertRaisesRegex(CheckError, "503"):
            http.live(NOW)
        self.assertEqual(http.opener.open.call_count, 3)
        with self.assertRaisesRegex(CheckError, "destination"):
            http.request("https://other.invalid/", authenticated=True)

    def test_workflow_gate_noop_and_unreachable_public(self):
        output = Path(self.temp.name) / 'outputs'
        with patch.dict('os.environ', {'GITHUB_OUTPUT': str(output)}), patch('sys.argv', ['gate']):
            with patch('ops.publication_gate.current_date', return_value='2027-01-03'):
                with patch('ops.publication_gate.HTTP.live', return_value=edition()):
                    gate_main()
                self.assertEqual(output.read_text(), 'publish=false\n')
                output.write_text('')
                with patch('ops.publication_gate.HTTP.live', side_effect=CheckError('offline')):
                    gate_main()
                self.assertEqual(output.read_text(), 'publish=true\n')

    def test_force_release_gate_is_explicit(self):
        output = Path(self.temp.name) / 'outputs'
        with patch.dict('os.environ', {'GITHUB_OUTPUT': str(output)}), patch('sys.argv', ['gate', '--force']):
            with patch('ops.publication_gate.HTTP.live') as live:
                gate_main()
            live.assert_not_called()
        self.assertEqual(output.read_text(), 'publish=true\n')

    def test_dst_paris_date_and_indicator_validation(self):
        self.assertEqual(current_date(dt.datetime(2027, 3, 28, 22, 30, tzinfo=UTC)), "2027-03-29")
        self.assertEqual(current_date(dt.datetime(2027, 10, 31, 23, 30, tzinfo=UTC)), "2027-11-01")
        self.assertTrue(is_live(edition(), "2027-01-03"))
        self.assertFalse(is_live({"edition_id": "2027-01-03"}, "2027-01-03"))
        bad = edition(); bad["selected_ids"] = ["p", "p", "l"]
        self.assertFalse(is_live(bad, "2027-01-03"))
        self.assertFalse(is_live(edition(), "2027-01-04"))


if __name__ == "__main__":
    unittest.main()
