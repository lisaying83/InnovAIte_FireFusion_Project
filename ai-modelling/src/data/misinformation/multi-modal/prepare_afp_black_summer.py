"""Prepare or verify three AFP Black Summer case studies for evidence review."""
import argparse
import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from prepare_mediaeval import HERE, read_rows, write_rows

BUNDLED = HERE / "afp_black_summer"
RAIN = "firefighters-rainfall"
# Dates of the example post and the fact check, respectively, from each AFP article.
CASES = {
    "regrowth": ("2020-01-07", "2020-01-28", "misleading"),
    "doctored-news": ("2020-01-06", "2020-01-16", "false"),
    RAIN: ("2020-01-06", "2020-01-07", "misleading"),
}
FILES = ("cases", "evidence", "regrowth_photos", "weather")
START = datetime.fromisoformat("2019-11-24T00:00+11:00")
UNITS = {
    "temperature_2m": "°C", "relative_humidity_2m": "%", "dew_point_2m": "°C",
    "precipitation": "mm", "wind_speed_10m": "km/h", "wind_direction_10m": "°",
}
LAND_MISSING = {"precipitation", "wind_speed_10m", "wind_direction_10m"}


def image_hash(image):
    """64-bit horizontal difference hash for comparing local evidence images."""
    pixels = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    bits = 0
    for i in range(72):
        if i % 9 != 8:
            bits = (bits << 1) | (pixels[i] > pixels[i + 1])
    return f"{bits:016x}"


def weather_rows(series):
    """Align by local hour while keeping the grids and missing readings separate."""
    times = [START + timedelta(hours=i) for i in range(96)]
    if set(series) != {"era5", "era5_land"}:
        raise ValueError("Both weather models are required.")
    for model, data in series.items():
        if (data["timezone"] != "Australia/Sydney" or data["utc_offset_seconds"] != 39600
                or data["hourly_units"] != {"time": "iso8601", **UNITS}
                or data["hourly"]["time"] != [t.strftime("%Y-%m-%dT%H:%M") for t in times]
                or any(len(data["hourly"][key]) != len(times) for key in UNITS)):
            raise ValueError(f"Unexpected units, hours or timezone in {model}")
    rows = []
    for i, time in enumerate(times):
        row = {"case_id": RAIN, "time_local": time.isoformat(timespec="minutes")}
        for model in ("era5", "era5_land"):
            row[model] = {key: series[model]["hourly"][key][i] for key in UNITS}
        rows.append(row)
    return rows


def prepare(raw):
    manifest = json.loads((raw / "multimodal-downloads.json").read_text("utf-8-sig"))
    root = (raw / "AFP Black Summer").resolve()
    refs = json.loads((root / "source_references.json").read_text("utf-8-sig"))
    cases = {}
    for key, (posted, checked, _) in CASES.items():
        source = manifest["cases"][key]
        cases[key] = {
            "case_id": key, "claim_summary": source["claim"],
            "publisher_verdict": source["publisher_verdict"],
            "factcheck_url": source["source"], "example_post_date": posted,
            "factcheck_date": checked, "evidence_summary": source["note"],
            "original_post_available_locally": False,
        }
    regrowth = cases["regrowth"]
    if (refs["factcheck_url"], refs["post_verdict"], refs["post_date"], refs["published"]) != (
            regrowth["factcheck_url"], regrowth["publisher_verdict"], *CASES["regrowth"][:2]):
        raise ValueError("Regrowth references disagree with the case record.")
    regrowth["archived_post_url"] = refs["archived_post_url"]
    cases[RAIN].update(filmed_on="2019-11-25", place="Rollands Plains, NSW",
                       weather_timezone="Australia/Sydney", weather_units=UNITS)

    evidence = []
    series = {}
    for item in manifest["downloaded_files"]:
        key = item.get("case")
        if key not in CASES:
            continue
        relative = Path(item["path"]).relative_to("data/raw data/AFP Black Summer")
        path = (root / relative).resolve()
        if path.parent != root / "cases" / key:
            raise ValueError(f"Unexpected source location for {key}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Source checksum mismatch for {relative}")
        entry = {"case_id": key, "raw_path": relative.as_posix(), "role": item["role"],
                 "source_url": item["source_url"], "sha256": item["sha256"]}
        if path.suffix == ".jpg":
            with Image.open(path) as image:
                if image.size != (item["width_px"], item["height_px"]):
                    raise ValueError(f"Image size mismatch for {relative}")
                entry.update(width=image.width, height=image.height, dhash=image_hash(image))
            entry["image_path"] = f"images/{key}/{path.name}"
            if "article_url" in item:
                entry["article_url"] = item["article_url"]
        elif path.suffix == ".json":
            model = parse_qs(urlsplit(item["source_url"]).query)["models"][0]
            data = json.loads(path.read_text("utf-8-sig"))
            series[model] = data
            entry.update(model=model, grid_lat=data["latitude"], grid_lon=data["longitude"])
        elif path.suffix != ".pdf":
            raise ValueError(f"Unknown evidence type for {relative}")
        evidence.append(entry)

    # A source photograph is evidence for one position in the six-photo post.
    by_article = {e["article_url"]: e["image_path"] for e in evidence if "article_url" in e}
    photos = [{"case_id": "regrowth", **ref, "image_path": by_article.get(ref["evidence_url"])}
              for ref in refs["references"]]
    return {"cases": list(cases.values()), "evidence": sorted(evidence, key=lambda e: e["raw_path"]),
            "regrowth_photos": photos, "weather": weather_rows(series)}


def validate(tables):
    cases, evidence, photos, weather = (tables[key] for key in FILES)
    if len(cases) != 3 or {c["case_id"] for c in cases} != CASES.keys():
        raise ValueError("Expected all three distinct Black Summer cases.")
    for case in cases:
        if ((case["example_post_date"], case["factcheck_date"], case["publisher_verdict"])
                != CASES[case["case_id"]] or not case["claim_summary"].strip()
                or not case["factcheck_url"].startswith("https://factcheck.afp.com/")
                or case["original_post_available_locally"] is not False):
            raise ValueError(f"Invalid case metadata for {case['case_id']}")
    paths = set()
    for entry in evidence:
        path = Path(entry["raw_path"])
        if (path.parent != Path("cases") / entry["case_id"] or path in paths
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
                or not entry["source_url"].startswith("https://")):
            raise ValueError(f"Invalid or duplicate evidence record for {path}")
        paths.add(path)
        if path.suffix == ".jpg":
            if (entry["image_path"] != f"images/{entry['case_id']}/{path.name}"
                    or not re.fullmatch(r"[0-9a-f]{16}", entry["dhash"])):
                raise ValueError(f"Invalid image path or fingerprint for {path}")
        elif "image_path" in entry:
            raise ValueError(f"Unexpected image path for {path}")
    expected = {("regrowth", ".jpg"): 2, ("doctored-news", ".jpg"): 2,
                (RAIN, ".jpg"): 1, (RAIN, ".pdf"): 1, (RAIN, ".json"): 2}
    if Counter((path.parent.name, path.suffix) for path in paths) != expected:
        raise ValueError("Incomplete or misassigned supporting evidence.")
    if {e["model"] for e in evidence if "model" in e} != {"era5", "era5_land"}:
        raise ValueError("Missing weather source.")
    articles = {e["article_url"]: e["image_path"] for e in evidence if e["case_id"] == "regrowth"}
    if (len(photos) != 6 or {p["photo_number"] for p in photos} != set(range(1, 7))
            or len(articles) != 2
            or articles.keys() != {p["evidence_url"] for p in photos if p["photo_number"] in (2, 3)}):
        raise ValueError("Invalid regrowth photo references.")
    for photo in photos:
        relation = "matches_event" if photo["photo_number"] in (2, 6) else "other_event"
        if (photo["case_id"] != "regrowth" or photo["relation_to_claimed_event"] != relation
                or photo["image_path"] != articles.get(photo["evidence_url"])):
            raise ValueError("Unexpected regrowth photo attribution.")

    rain = next(c for c in cases if c["case_id"] == RAIN)
    if (len(weather) != 96 or rain["weather_units"] != UNITS
            or rain["weather_timezone"] != "Australia/Sydney" or rain["filmed_on"] != "2019-11-25"):
        raise ValueError("Invalid weather context.")
    for i, row in enumerate(weather):
        hour = (START + timedelta(hours=i)).isoformat(timespec="minutes")
        if row["case_id"] != RAIN or row["time_local"] != hour:
            raise ValueError(f"Missing or misassigned hour {hour}")
        for model in ("era5", "era5_land"):
            for key in UNITS:
                value = row[model][key]
                missing = model == "era5_land" and key in LAND_MISSING
                if missing and value is not None:
                    raise ValueError(f"Expected null for {model} {key} at {hour}")
                if not missing and (type(value) not in (int, float) or not math.isfinite(value)):
                    raise ValueError(f"Missing or invalid {model} {key} at {hour}")


def load(folder):
    return {key: read_rows(folder / f"{key}.jsonl") for key in FILES}


def read_images(tables, root, *, raw=False):
    """Verify each original JPEG before using it or copying it into a new package."""
    images = {}
    for entry in tables["evidence"]:
        if "image_path" not in entry:
            continue
        relative = entry["image_path"]
        source = root / (entry["raw_path"] if raw else relative)
        content = source.read_bytes()
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError(f"Image checksum mismatch for {relative}")
        with Image.open(BytesIO(content)) as image:
            if (image.format != "JPEG" or image.size != (entry["width"], entry["height"])
                    or image_hash(image) != entry["dhash"]):
                raise ValueError(f"Invalid image or fingerprint for {relative}")
        images[relative] = content
    return images


def save_images(folder, images):
    for relative, content in images.items():
        path = folder / relative
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError(f"Image outside the package: {relative}")
        if path.exists():
            if path.read_bytes() != content:
                raise FileExistsError(f"Existing image differs: {relative}")
            continue
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as stream:
            stream.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, help="Directory containing multimodal-downloads.json")
    parser.add_argument("--output", type=Path, help="Destination for processed tables and available images")
    parser.add_argument("--images-from", type=Path,
                        help="Copy five verified JPEGs from the AFP Black Summer source directory")
    args = parser.parse_args()
    if args.images_from and args.raw_dir:
        parser.error("Use --images-from for images only or --raw-dir to rebuild all records.")
    tables = prepare(args.raw_dir) if args.raw_dir else load(BUNDLED)
    validate(tables)
    output = args.output or BUNDLED
    source = args.images_from or (args.raw_dir / "AFP Black Summer" if args.raw_dir else None)
    if source:
        images = read_images(tables, source, raw=True)
    elif (BUNDLED / "images").exists():
        images = read_images(tables, BUNDLED)
    else:
        images = {}
    if output.exists():
        if (args.raw_dir or args.output) and load(output) != tables:
            raise FileExistsError("Output differs. Choose a new --output directory.")
    else:
        output.mkdir(parents=True)
        for key in FILES:
            write_rows(output / f"{key}.jsonl", tables[key])
    if args.output or args.images_from:
        save_images(output, images)
    elif args.raw_dir and (output / "images").exists():
        read_images(tables, output)
    print("Verified 3 cases, 8 evidence records, 6 photo references and 96 paired hours.")
    print("Verified 5 JPEGs." if images else "Tables only. Use --images-from to load local JPEGs.")


if __name__ == "__main__":
    main()
