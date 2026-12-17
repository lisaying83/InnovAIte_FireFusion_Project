"""Clean NSW bushfire posts and match them to hourly weather readings."""
import argparse
import csv
import hashlib
import html
import json
import re
import shutil
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

EVENT = "2013_Australia_bushfire"
# Unrelated jobs, sports and other posts found during the scope review.
EXCLUDED = {
    "389572273926963200", "390614441005703169", "391173810176548864",
    "390753238930059264", "390968327037677569", "391445835948380160",
    "394258586559193088", "396421882724888576", "394470717653143552",
}


def read_csv(file):
    with file.open(encoding="utf-8-sig", newline="") as data:
        return list(csv.DictReader(data, skipinitialspace=True))


def write_rows(file, rows):
    with file.open("w", encoding="utf-8", newline="\n") as data:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=data)


def clean_text(text):
    text = html.unescape(text).strip()
    text = re.sub(r"^RT\s+@\w+:\s*", "", text, flags=re.I)
    text = re.sub(r"https?://\S+", " ", text, flags=re.I)
    # Some tweets end in a cut-off link.
    text = re.sub(r"\b(ht|htt|https?:?/?)…$", "", text, flags=re.I)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.\w+", "[email]", text)
    text = re.sub(r"@(\w+|…)?", "[user]", text)
    return " ".join(text.split())


def read_weather(folder):
    request = json.loads((folder / "request.json").read_text(encoding="utf-8-sig"))
    data = json.loads((folder / "nsw_2013_hourly.json").read_text(encoding="utf-8-sig"))
    weather = {}
    for station in data:
        if station["utc_offset_seconds"] != 0:
            raise ValueError("Weather times must be in UTC to match the posts.")
        lat = round(station["latitude"], 1)
        lon = round(station["longitude"], 1)
        hourly = station["hourly"]
        for i, time in enumerate(hourly["time"]):
            hour = time + "Z"
            # Winmalee and Springwood share a grid, so store each hour once.
            key = (lat, lon, hour)
            if key in weather:
                continue
            weather[key] = {
                "grid_lat": lat, "grid_lon": lon, "hour_utc": hour,
                "temperature_2m_c": hourly["temperature_2m"][i],
                "dew_point_2m_c": hourly["dew_point_2m"][i],
                "relative_humidity_2m_pct": hourly["relative_humidity_2m"][i],
            }
    return request["site_order"], weather


def prepare_posts(folder, sites, weather):
    dates = {}
    for row in read_csv(folder / f"{EVENT}-tweetids_entire_period.csv"):
        try:
            date = parsedate_to_datetime(row["Timestamp"])
        except (TypeError, ValueError):
            continue
        if date.tzinfo is not None:
            dates[row["Tweet-ID"]] = date.astimezone(timezone.utc)

    posts = []
    seen = set()
    for row in read_csv(folder / f"{EVENT}-tweets_labeled.csv"):
        post_id = row["Tweet ID"]
        if not post_id or not post_id.isdigit() or post_id in seen or post_id in EXCLUDED:
            continue
        if post_id not in dates or not row["Tweet Text"]:
            continue

        text = clean_text(row["Tweet Text"])
        date = dates[post_id]
        hour = date.strftime("%Y-%m-%dT%H:00Z")
        matches = []
        for site in sites:
            place = site["place"]
            key = (site["grid_lat"], site["grid_lon"], hour)
            if key in weather and re.search(r"\b" + place + r"\b", text, re.I):
                match = {"place": place}
                match.update(weather[key])
                matches.append(match)

        if matches:
            posts.append({
                "post_id": post_id, "created_utc": date.isoformat(), "text": text,
                "information_source": row["Information Source"],
                "information_type": row["Information Type"],
                "informativeness": row["Informativeness"],
                "weather_matches": matches, "veracity": None,
            })
            seen.add(post_id)

    return sorted(posts, key=lambda post: (post["created_utc"], post["post_id"]))


def copy_reviews(posts, output):
    # A review only applies to the exact post text and date that were checked.
    folder = Path(__file__).parent / "nsw_claim_weather"
    fingerprints = {}
    for post in posts:
        content = "\n".join([post["post_id"], post["created_utc"], post["text"]])
        fingerprints[post["post_id"]] = hashlib.sha256(content.encode()).hexdigest()

    reviews = []
    with (folder / "claim_reviews.jsonl").open(encoding="utf-8") as file:
        for line in file:
            review = json.loads(line)
            if fingerprints.get(review["post_id"]) == review["post_sha256"]:
                reviews.append(review)

    write_rows(output / "claim_reviews.jsonl", reviews)
    shutil.copyfile(folder / "review_sources.jsonl", output / "review_sources.jsonl")
    print("Kept", len(reviews), "matching reviews.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    sites, weather = read_weather(args.raw_dir / "ERA5-Land")
    posts = prepare_posts(args.raw_dir / "CrisisLexT26" / EVENT, sites, weather)
    args.output.mkdir(parents=True)
    write_rows(args.output / "posts.jsonl", posts)
    write_rows(args.output / "sites.jsonl", sites)
    write_rows(args.output / "weather.jsonl", [weather[key] for key in sorted(weather)])
    print("Saved", len(posts), "posts and", len(weather), "hourly readings.")
    copy_reviews(posts, args.output)
