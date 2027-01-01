"""One-shot FIT reader. Only normalized observations go back to the parent."""

import io, json, resource, sys, zipfile, math
from datetime import timedelta, timezone
from pathlib import PurePosixPath
from garmin_fit_sdk import Stream, Decoder

MAX = 12 * 1024**2


def require(ok):
    if not ok:
        raise ValueError()


def unpack(blob):
    require(0 < len(blob) <= MAX)
    if not blob.startswith(b"PK"):
        return blob
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        files = z.infolist()
        require(len(files) <= 12)
        for f in files:
            p = PurePosixPath(f.filename)
            require(
                not p.is_absolute() and ".." not in p.parts and "\\" not in f.filename
            )
        fits = [f for f in files if f.filename.lower().endswith(".fit")]
        require(len(fits) == 1)
        f = fits[0]
        require(
            0 < f.file_size <= MAX and f.compress_type in (0, 8) and not f.flag_bits & 1
        )
        with z.open(f) as src:
            data = src.read(MAX + 1)
            require(len(data) == f.file_size)
            return data


def num(m, k, hi=1000000):
    x = m.get(k)
    if type(x) in (int, float) and math.isfinite(x) and 0 <= x <= hi:
        return round(x, 3)


def decode(blob):
    raw = bytearray(unpack(blob))
    d = Decoder(Stream.from_byte_array(raw))
    require(d.is_fit() and d.check_integrity())
    # Integrity checking consumes the stream. Decode from the start.
    d = Decoder(Stream.from_byte_array(raw))
    messages, errors = d.read(enable_crc_check=True)
    require(not errors and len(messages["session_mesgs"]) == 1)
    s = messages["session_mesgs"][0]
    sport = {
        "running": "run",
        "rock_climbing": "climb",
        "fitness_equipment": "gym",
        "cycling": "cycle",
        "walking": "walk",
    }.get(s.get("sport"), "other")
    start = s["start_time"]

    def row(m):
        return dict(
            m=num(m, "total_distance"),
            seconds=num(m, "total_timer_time", 172800),
            hr=num(m, "avg_heart_rate", 250),
            peak=num(m, "max_heart_rate", 250),
        )

    a = row(s)
    require(a["seconds"] and (sport != "run" or a["m"] is not None))
    a.update(
        day=start.astimezone(timezone(timedelta(hours=8))).date().isoformat(),
        sport=sport,
    )
    laps = []
    for l in messages.get("lap_mesgs", []):
        item = row(l)
        k = l.get("intensity")
        item["type"] = (
            k
            if k
            in ("active", "rest", "warmup", "cooldown", "recovery", "interval", "other")
            else "unknown"
        )
        item["step"] = num(l, "wkt_step_index", 65535)
        item["gct_ms"] = num(l, "avg_stance_time", 2000)
        item["cadence_raw"] = num(l, "avg_cadence", 300)
        if l.get("start_time"):
            item["offset_s"] = (l["start_time"] - start).total_seconds()
        laps.append(item)
    require(len(laps) <= 3000)
    # Fixed column order. Never persist GPS, device IDs, activity titles or developer fields.
    samples = []
    for r in messages.get("record_mesgs", []):
        if not r.get("timestamp"):
            continue
        samples.append(
            [
                (r["timestamp"] - start).total_seconds(),
                num(r, "heart_rate", 250),
                num(r, "distance"),
                num(r, "enhanced_speed", 100) or num(r, "speed", 100),
                num(r, "cadence", 300),
                num(r, "stance_time", 2000),
                num(r, "step_length", 5000),
            ]
        )
    # Recovery only for explicit rest laps that lasted a full minute.
    hr = {int(r[0]): r[1] for r in samples if r[1]}
    for l in laps:
        if (
            l["type"] in ("rest", "recovery")
            and (l["seconds"] or 0) >= 60
            and "offset_s" in l
        ):
            t = int(l["offset_s"])
            if t in hr and t + 60 in hr:
                l["hr_drop_60s"] = hr[t] - hr[t + 60]
    return dict(summary=a, laps=laps, samples=samples, start=int(start.timestamp()))


if __name__ == "__main__":
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
        if sys.platform == "linux":
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
        print(json.dumps(decode(sys.stdin.buffer.read(MAX + 1)), allow_nan=False))
    except Exception:
        sys.exit(1)
