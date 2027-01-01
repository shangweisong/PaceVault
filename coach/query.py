"""Read only the published, filtered snapshot. No arbitrary SQL interface."""

import argparse, sqlite3, json
from datetime import datetime, timezone, timedelta
from pathlib import Path


def query(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-date", help="Require today's Singapore snapshot for planning")
    b = sub.add_parser("baseline", help="Historical running totals, runs and candidate intervals")
    b.add_argument("--month", metavar="YYYY-MM")
    sub.add_parser("overview", help="Goal, plan, revision, dates and 12 rolling weeks")
    s = sub.add_parser("sessions", help="Dated sessions, newest first")
    s.add_argument("--days", type=int, choices=range(1, 29), metavar="1..28", default=7)
    s = sub.add_parser(
        "intervals",
        help="Recent candidate 400 m sets with mean and last minus first in seconds",
    )
    s.add_argument("--last", type=int, choices=range(1, 13), default=5)
    s = sub.add_parser(
        "laps", help="Use the snapshot number from sessions or intervals"
    )
    s.add_argument("number", type=int)
    sub.add_parser("all", help="Preview every published value")
    a = parser.parse_args(args)
    if a.cmd == "baseline" and a.month == "":
        parser.error("Expected YYYY-MM.")
    path = Path(__file__).resolve().with_name("coaching.sqlite")
    if path.is_symlink() or not path.is_file():
        parser.error("No snapshot. Run ./pv prepare from PaceVault.")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    db.execute("pragma query_only=on")
    db.execute("pragma trusted_schema=off")
    meta = json.loads(db.execute("select body from overview").fetchone()[0])
    if a.cmd == "check-date":
        db.close()
        today = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        if meta.get("as_of") != today:
            parser.error(f"Planning requires today's Singapore snapshot ({today}). Run ./pv prepare.")
        return today
    history = None
    if a.cmd in ("baseline", "all"):
        if db.execute("select 1 from sqlite_master where type='table' and name='baseline'").fetchone():
            row = db.execute("select body from baseline where month=?",
                             (getattr(a, "month", None) or "",)).fetchone()
            if not row:
                parser.error("Choose a YYYY-MM within the six baseline months.")
            history = json.loads(row[0])
        if a.cmd == "baseline":
            db.close()
            if history is None:
                parser.error("No baseline. Run ./pv prepare --baseline.")
            return history
        if history is not None:
            meta["baseline"] = history
    rows = [
        json.loads(r[0])
        for r in db.execute("select body from sessions order by number desc")
    ]
    db.close()
    if a.cmd == "overview":
        return meta
    if a.cmd == "all":
        return dict(**meta, sessions=rows)
    if a.cmd == "sessions":
        return [
            {k: v for k, v in r.items() if k not in ("laps", "candidate_400m")}
            for r in rows
            if r["days_ago"] < a.days
        ]
    if a.cmd == "intervals":
        return [
            dict(number=r["number"], day=r["day"], **r["candidate_400m"])
            for r in rows
            if r.get("candidate_400m")
        ][: a.last]
    for r in rows:
        if r["number"] == a.number:
            return r
    parser.error("Unknown snapshot number. Run sessions --days 28.")


if __name__ == "__main__":
    print(json.dumps(query(), indent=2, allow_nan=False))
