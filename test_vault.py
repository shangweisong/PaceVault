import sys, os, io, tempfile, zipfile, unittest, json, importlib.util
from pathlib import Path
from unittest.mock import patch
from datetime import date, datetime, timezone
from garmin_fit_sdk import Encoder

spec = importlib.util.spec_from_file_location(
    "vault", Path(__file__).with_name("sync.py")
)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
DAY = date(2027, 1, 1)


def example():
    return json.loads(Path(__file__).with_name("example-plan.json").read_text())


def sample():
    e = Encoder()
    t = int(datetime(2027, 1, 1, 10, tzinfo=timezone.utc).timestamp()) - 631065600
    e.on_mesg(0, dict(type="activity", serial_number=91928283))
    off = 0
    for j in range(6):
        for typ, seconds, m, step in [("active", 93 + j, 400, 1), ("rest", 60, 25, 2)]:
            e.on_mesg(
                19,
                dict(
                    start_time=t + off,
                    timestamp=t + off + seconds,
                    total_timer_time=seconds,
                    total_elapsed_time=seconds,
                    total_distance=m,
                    intensity=typ,
                    wkt_step_index=step,
                    avg_heart_rate=160,
                    avg_cadence=89,
                    avg_stance_time=220,
                ),
            )
            e.on_mesg(
                20,
                dict(
                    timestamp=t + off,
                    heart_rate=170,
                    position_lat=123456789,
                    position_long=987654321,
                ),
            )
            off += seconds
    e.on_mesg(
        18,
        dict(
            start_time=t,
            timestamp=t + off,
            total_timer_time=off,
            total_distance=2550,
            sport="running",
        ),
    )
    return bytes(e.close())


def archive(name="sample.fit"):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=8) as z:
        z.writestr(name, sample())
    return out.getvalue()


def demo():
    d = Path(tempfile.mkdtemp(prefix="pacevault-demo-"))
    db = v.connect(d)
    with db:
        v.save(db, archive())
        v.plan(db, example())
    r = v.report(db, DAY)
    assert len(r["sessions"][0]["laps"]) == 12
    v.prepare(db, DAY, d / "demo-coach")
    v.output(d, "demo.html", v.render(r))
    v.output(d, "demo.json", json.dumps(r, indent=2))


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = v.connect(Path(self.tmp.name))
        self.addCleanup(self.db.close)

    def test_private(self):
        i = v.save(self.db, archive())
        self.db.execute("insert into feedback values(?,7,0,'private note')", (i,))
        self.assertEqual(v.save(self.db, sample(), "remote", "changed"), i)
        r = v.report(self.db, DAY)
        self.assertEqual(r["sessions"][0]["effort"], 7)
        self.assertEqual(len(r["sessions"][0]["laps"]), 12)
        self.assertEqual(
            r["sessions"][0]["candidate_400m"]["candidate_rep_s"],
            [93, 94, 95, 96, 97, 98],
        )
        for x in [
            "123456789",
            "987654321",
            "91928283",
            "private note",
            "remote",
            "timestamp",
        ]:
            self.assertNotIn(x, v.dump(r))
        self.assertNotIn("123456789", v.dump(v.parse(sample())))

    def test_dashboard(self):
        empty = v.render(v.report(self.db, DAY))
        self.assertIn("No activities logged", empty)
        self.assertIn("No plan saved", empty)
        i = v.save(self.db, sample())
        self.db.execute("insert into feedback values(?,6,0,'hidden note')", (i,))
        end = date(2027, 1, 28)
        compact = v.report(self.db, end)
        self.assertNotIn("laps", compact["sessions"][0])
        page = v.render(v.report(self.db, end, lap_days=28))
        self.assertIn("6:06", page)
        self.assertIn("95.5 s avg", page)
        self.assertIn("0/10", page)
        self.assertEqual(page.count("<tr><td>"), 12)
        self.assertNotIn("hidden note", page)
        self.assertNotIn("<script", page)
        self.assertEqual(v.pace(dict(seconds=60, m=0)), "—")
        self.assertEqual(v.timer(3601), "1:00:01")

    def test_bad_files(self):
        for b in [b"broken", sample()[:-2], archive("../bad.fit"), b"x" * (v.MAX + 1)]:
            with self.assertRaises(ValueError):
                v.parse(b)

    def test_plan(self):
        p = example()
        p["reason"] = "<script>alert(1)</script>"
        v.plan(self.db, p)
        self.assertNotIn("<script>", v.render(v.report(self.db, DAY)))
        with self.assertRaises(ValueError):
            v.plan(self.db, p)

    def test_plan_text_limits(self):
        p = example()
        for key, limit in (("phase", 500), ("reason", 1000), ("next", 1000)):
            with self.assertRaisesRegex(ValueError, key):
                v.plan(self.db, dict(p, **{key: "x" * (limit + 1)}))
            p[key] = "x" * limit
        for invalid in ["x" * 501, "two\nlines"]:
            with self.assertRaisesRegex(ValueError, "session 1"):
                v.plan(self.db, dict(p, sessions=[invalid] * 7))
        v.plan(self.db, p)
        self.assertEqual(v.latest(self.db)[2], p)

    def test_no_redirect(self):
        with patch.object(v.http.client, "HTTPSConnection") as c:
            c.return_value.getresponse.return_value.status = 302
            with self.assertRaises(v.RemoteError):
                v.request("/", "secret")
            self.assertEqual(c.call_count, 1)
            self.assertEqual(c.call_args.args[0], v.HOST)

    def test_interruption(self):
        with patch.object(
            v,
            "request",
            side_effect=[b'[{"activityId":1}]', archive(), v.RemoteError()],
        ):
            with self.assertRaises(v.RemoteError):
                v.sync(self.db, "test", DAY, DAY)
        self.assertIsNone(v.checkpoint(self.db))
        with patch.object(v, "request", side_effect=[b'[{"activityId":1}]', b"[]"]):
            v.sync(self.db, "test", DAY, DAY)
        self.assertEqual(v.checkpoint(self.db), DAY)
        self.assertEqual(self.db.execute("select count(*) from runs").fetchone()[0], 1)

    def test_unsafe_directory(self):
        with tempfile.TemporaryDirectory() as d:
            os.chmod(d, 0o755)
            with self.assertRaises(ValueError):
                v.connect(Path(d))

    def test_network_free(self):
        with patch.object(v.http.client, "HTTPSConnection", side_effect=AssertionError):
            v.save(self.db, sample())
            v.render(v.report(self.db, DAY))

    def test_perms(self):
        root = Path(self.tmp.name)
        v.output(root, "review.html", "test")
        for name in ("review.html", "training.sqlite"):
            self.assertEqual((root / name).stat().st_mode & 0o777, 0o600)

    def test_handoff(self):
        i = v.save(self.db, archive())
        self.db.execute("insert into feedback values(?,6,0,'private note')", (i,))
        with patch.object(v.http.client, "HTTPSConnection", side_effect=AssertionError):
            text = v.handoff(v.report(self.db, DAY))
            self.assertNotIn("private note", text)
            plan = json.loads(text.split("Required JSON shape\n")[1].splitlines()[0])
            self.assertEqual(plan["week"], "2027-01-04")
            v.plan(self.db, plan)
            self.assertEqual(v.latest(self.db)[0], 1)

    def test_snapshot(self):
        import subprocess

        folder = Path(self.tmp.name) / "coach"
        i = v.save(self.db, archive())
        self.db.execute("insert into feedback values(?,6,0,'do not share')", (i,))
        v.prepare(self.db, DAY, folder)

        def query(*args):
            return json.loads(
                subprocess.check_output(
                    [sys.executable, "-I", str(folder / "query.py"), *args]
                )
            )

        self.assertEqual(query("sessions")[0]["effort"], 6)
        self.assertEqual(query("overview")["target_week"], "2027-01-04")
        self.assertEqual(len(query("laps", "1")["laps"]), 12)
        self.assertEqual(query("intervals")[0]["mean_s"], 95.5)
        self.assertNotIn("do not share", v.dump(query("all")))
        self.assertNotIn(b"do not share", (folder / "coaching.sqlite").read_bytes())
        v.prepare(self.db, date(2027, 2, 1), folder)
        self.assertEqual(query("sessions", "--days", "28"), [])
        self.assertEqual(query("intervals"), [])

    def test_login(self):
        with patch.object(v, "request", return_value=b'{"access_token":"abc"}'):
            self.assertEqual(v.login("fake"), "Bearer abc")


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["demo"]:
        demo()
    else:
        unittest.main()
