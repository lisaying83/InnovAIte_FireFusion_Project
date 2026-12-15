"""Build or validate the 2013 NSW CrisisLexT26 and ERA5-Land review dataset."""
import argparse
import csv
import html
import json
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

BUNDLED = Path(__file__).resolve().parent / "nsw_claim_weather"
EVENT = "2013_Australia_bushfire"
START = datetime(2013, 10, 12, tzinfo=timezone.utc)
HOURS = [(START + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00Z") for i in range(23 * 24)]
PLACES = {"Lithgow", "Springwood", "Katoomba", "Penrith", "Sydney", "Winmalee"}
UNITS = {"time": "iso8601", "temperature_2m": "°C", "dew_point_2m": "°C",
         "relative_humidity_2m": "%"}
TABLES = ("posts", "sites", "weather")


def clean_text(text):
    text = html.unescape(text).strip()
    text = re.sub(r"^RT\s+@\w+:\s*", "", text, flags=re.I)
    text = re.sub(r"https?://\S+|\b(?:ht|htt|https?(?::/?)?)…$", " ", text, flags=re.I)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.\w+", "[email]", text)
    text = re.sub(r"@(?:\w+|…)?", "[user]", text)
    return " ".join(text.split())


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream, skipinitialspace=True)


def grid(row):
    return row["grid_lat"], row["grid_lon"]


def read_weather(folder):
    request = json.loads((folder / "request.json").read_text("utf-8-sig"))
    data = json.loads((folder / "nsw_2013_hourly.json").read_text("utf-8-sig"))
    sites = request["site_order"]
    if request["timezone"] != "UTC" or "models=era5_land" not in request["url"]:
        raise ValueError("Expected the NSW ERA5-Land request in UTC.")
    weather = {}
    for site, series in zip(sites, data, strict=True):
        # The provider returns small floating-point differences, e.g. 150.20001.
        coords = (round(series["latitude"], 1), round(series["longitude"], 1))
        if (coords != grid(site) or series["utc_offset_seconds"] != 0
                or series["hourly_units"] != UNITS):
            raise ValueError(f"Unexpected weather metadata for {site['place']}")
        hourly = series["hourly"]
        for time, temp, dew, rh in zip(*(hourly[key] for key in UNITS), strict=True):
            row = {"grid_lat": coords[0], "grid_lon": coords[1], "hour_utc": time + "Z",
                   "temperature_2m_c": temp, "dew_point_2m_c": dew, "relative_humidity_2m_pct": rh}
            key = (*coords, row["hour_utc"])
            # Springwood and Winmalee resolve to one grid. Their readings must agree.
            if weather.setdefault(key, row) != row:
                raise ValueError(f"Conflicting readings for {key}")
        if [time + "Z" for time in hourly["time"]] != HOURS:
            raise ValueError(f"Incomplete weather timeline for {site['place']}")
    return sites, [weather[key] for key in sorted(weather)]


def weather_matches(text, created, sites, index):
    hour = created.strftime("%Y-%m-%dT%H:00Z")
    return [{"place": site["place"], **index[(*grid(site), hour)]}
            for site in sites if re.search(r"\b" + re.escape(site["place"]) + r"\b", text, re.I)]


def prepare(raw):
    folder = raw / "CrisisLexT26" / EVENT
    timestamps = {}
    for row in read_csv(folder / f"{EVENT}-tweetids_entire_period.csv"):
        post = row["Tweet-ID"]
        timestamp = parsedate_to_datetime(row["Timestamp"])
        if timestamp.tzinfo is None:
            raise ValueError(f"Missing timezone for {post}")
        created = timestamp.astimezone(timezone.utc)
        if timestamps.setdefault(post, created) != created:
            raise ValueError(f"Conflicting timestamps for {post}")

    sites, weather = read_weather(raw / "ERA5-Land")
    index = {(*grid(row), row["hour_utc"]): row for row in weather}
    posts = []
    seen = set()
    for row in read_csv(folder / f"{EVENT}-tweets_labeled.csv"):
        post = row["Tweet ID"]
        if post in seen or post not in timestamps:
            raise ValueError(f"Duplicate or undated CrisisLex post {post}")
        seen.add(post)
        text = clean_text(row["Tweet Text"])
        created = timestamps[post]
        matches = weather_matches(text, created, sites, index)
        if matches:
            posts.append({"post_id": post, "created_utc": created.isoformat(), "text": text,
                          "information_source": row["Information Source"],
                          "information_type": row["Information Type"],
                          "informativeness": row["Informativeness"],
                          "weather_matches": matches, "veracity": None})
    if len(seen) != 1199:
        raise ValueError("Expected 1,199 labelled posts in the NSW source.")
    posts.sort(key=lambda row: (row["created_utc"], row["post_id"]))
    return {"posts": posts, "sites": sites, "weather": weather}


def validate(tables):
    sites, weather, posts = tables["sites"], tables["weather"], tables["posts"]
    grids = {grid(s) for s in sites}
    if len(sites) != 6 or {s["place"] for s in sites} != PLACES or len(grids) != 5:
        raise ValueError("Expected six distinct NSW places and five ERA5-Land grid cells.")
    index = {(*grid(row), row["hour_utc"]): row for row in weather}
    if len(index) != len(weather) or index.keys() != {(*g, h) for g in grids for h in HOURS}:
        raise ValueError("Expected one reading for every grid cell and hour.")
    for row in weather:
        values = (row["temperature_2m_c"], row["dew_point_2m_c"], row["relative_humidity_2m_pct"])
        if (not all(type(v) in (int, float) and math.isfinite(v) for v in values)
                or not 0 <= values[2] <= 100):
            raise ValueError(f"Invalid weather values at {row['hour_utc']}")

    seen = set()
    counts = Counter()
    for row in posts:
        post = row["post_id"]
        if not isinstance(post, str) or not post.isdecimal() or post in seen:
            raise ValueError(f"Invalid or duplicate post ID {post}")
        seen.add(post)
        if (row["veracity"] is not None or not row["text"] or clean_text(row["text"]) != row["text"]
                or not all(row[k] for k in ("information_source", "information_type", "informativeness"))):
            raise ValueError(f"Invalid text or labels on post {post}")
        created = datetime.fromisoformat(row["created_utc"])
        if created.utcoffset() != timedelta(0) or not START <= created < START + timedelta(days=23):
            raise ValueError(f"Invalid UTC timestamp on post {post}")
        expected = weather_matches(row["text"], created, sites, index)
        if not expected or row["weather_matches"] != expected:
            raise ValueError(f"Place, time or readings disagree on post {post}")
        counts[len(expected)] += 1
    if counts != {1: 204, 2: 14}:
        raise ValueError("Expected 204 single-place and 14 two-place posts.")


def load(folder):
    tables = {}
    for key in TABLES:
        with (folder / f"{key}.jsonl").open(encoding="utf-8") as stream:
            tables[key] = [json.loads(line) for line in stream]
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, help="Directory containing CrisisLexT26 and ERA5-Land")
    parser.add_argument("--output", type=Path, help="Destination for a rebuild or export")
    args = parser.parse_args()
    tables = prepare(args.raw_dir) if args.raw_dir else load(BUNDLED)
    validate(tables)
    output = args.output or BUNDLED
    if output.exists():
        if (args.raw_dir or args.output) and load(output) != tables:
            raise FileExistsError("Existing records differ. Select a new --output directory.")
    else:
        output.mkdir(parents=True)
        for key, rows in tables.items():
            with (output / f"{key}.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
                for row in rows:
                    print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=stream)
    print("Verified 218 posts, 232 place matches and 2,760 hourly weather records.")


if __name__ == "__main__":
    main()
