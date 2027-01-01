import json
import os
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from test_vault import DAY, sample, v


class BaselineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.folder = self.home / "Library/Application Support/PaceVaultCoach"
        self.db = v.connect(self.folder.with_name("PaceVault"))
        self.addCleanup(self.db.close)
        stub = self.home / "codex"
        stub.write_text("#!/bin/sh\necho launched\n")
        stub.chmod(0o700)

    def cli(self, *args, success=True, answer=""):
        result = subprocess.run(
            [str(Path(__file__).resolve().with_name("pv")), *args],
            env=dict(HOME=str(self.home), PATH=f"{self.home}:/usr/bin:/bin"),
            capture_output=True, text=True, input=answer,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def query(self, *args):
        return json.loads(self.cli("query", *args).stdout)

    def test_history(self):
        data = v.parse(sample())
        with self.db:
            for i, day in enumerate(["2026-07-31", "2026-08-01", "2026-12-04",
                                     "2026-12-05", "2026-12-31", "2027-01-01",
                                     "2027-01-02", "2026-10-01"]):
                sport = "climb" if i == 7 else "run"
                summary = dict(data["summary"], day=day, sport=sport)
                self.db.execute(
                    "insert into runs(id,start,day,sport,summary,laps,samples) values(?,?,?,?,?,?,?)",
                    (i, i, day, sport, v.dump(summary), v.dump(data["laps"] * 4), b"raw-stream"),
                )
                self.db.execute("insert into feedback values(?,5,1,'hidden-note')", (i,))
        self.cli("prepare", "--baseline", "--end", str(DAY))
        history = self.query("baseline")
        self.assertEqual([m["runs"] for m in history["monthly"]], [1, 0, 0, 0, 3, 1])
        self.assertEqual(sum(w["m"] for w in history["weekly"]), 5 * 2550)
        self.assertEqual(history["weekly"][-1]["runs"], 2)
        self.assertEqual(history["runs"][0]["candidate_400m"]["mean_s"], 95.5)
        self.assertNotIn("laps", v.dump(history))
        self.assertEqual(len(self.query("all")["sessions"]), 3)
        self.assertEqual(len(self.query("laps", "1")["laps"]), 48)
        self.assertNotIn("baseline", self.query("overview"))
        month = self.query("baseline", "--month", "2027-01")
        self.assertEqual(len(month["runs"]), 1)
        self.assertEqual(month["weekly"][0]["start"], str(DAY))
        self.assertEqual(self.query("baseline", "--month", "2026-09")["runs"], [])
        for key in ["2026-07", "2027-1", ""]:
            self.cli("query", "baseline", "--month", key, success=False)
        for secret in [b"hidden-note", b"raw-stream", b"123456789"]:
            self.assertNotIn(secret, (self.folder / "coaching.sqlite").read_bytes())
        self.cli("prepare", "--end", str(DAY))
        self.cli("query", "baseline", success=False)
        self.assertEqual(len(self.query("laps", "1")["laps"]), 40)

    def test_planning_dates(self):
        for delta in [-1, 1]:
            end = v.today() + timedelta(days=delta)
            v.prepare(self.db, end, self.folder, baseline=True)
            for mode in ["coach", "draft"]:
                result = self.cli(mode, success=False)
                self.assertNotIn("launched", result.stdout)
                self.assertIn("Singapore", result.stderr)
            self.assertEqual(self.query("baseline")["as_of"], str(end))
        self.cli("prepare")
        self.assertIn("launched", self.cli("coach").stdout)

    def test_coach_acceptance(self):
        import sys

        self.cli("prepare", "--baseline")
        stub = self.home / "codex"
        stub.write_text(f"#!{sys.executable}\n" + """
import sys, tomllib, json, subprocess
config = tomllib.loads(sys.argv[2])['mcp_servers']['pacevault']
assert 'read-only' in sys.argv
cmd = [config['command'], *config['args']]
p = dict(parent=0, week=cmd[-2], phase='Training', reason='A | B',
         next='Check <feedback>', sessions=['Easy | rest'] * 7)
messages = [
    ('initialize', {}), ('tools/list', {}),
    ('tools/call', dict(name='stage_plan', arguments=dict(p, parent=8))),
    ('tools/call', dict(name='stage_plan', arguments=p)),
]
body = ''.join(json.dumps(dict(jsonrpc='2.0', id=i, method=m, params=a)) + '\\n'
               for i, (m, a) in enumerate(messages))
result = subprocess.check_output(cmd, input=body, text=True)
responses = [json.loads(line)['result'] for line in result.splitlines()]
assert responses[1]['tools'][0]['name'] == 'stage_plan'
assert responses[2]['isError'] and not responses[3]['isError']
""")
        self.cli("coach", answer="n\n")
        self.assertEqual(v.latest(self.db)[0], 0)
        result = self.cli("coach", "Plan next week", answer="yes\n")
        self.assertIn("Accepted plan revision 1", result.stdout)
        self.assertEqual(self.query("overview")["revision"], 1)
        root = self.folder.with_name("PaceVault")
        md, = root.glob("*.md")
        body = md.read_text()
        self.assertEqual(body.count(r"Easy \| rest"), 7)
        self.assertIn("&lt;feedback&gt;", body)
        self.assertTrue((root / "review.html").is_file())
        md.unlink()
        self.cli("report")
        self.assertEqual(md.read_text(), body)

    def test_plan_filenames(self):
        from test_vault import example
        for week, name in [("2027-01-04", "04-10 JAN 2027.md"),
                           ("2027-03-29", "29 MAR-04 APR 2027.md"),
                           ("2026-12-28", "28 DEC 2026-03 JAN 2027.md")]:
            self.assertEqual(v.weekly_markdown(dict(example(), week=week))[0], name)
