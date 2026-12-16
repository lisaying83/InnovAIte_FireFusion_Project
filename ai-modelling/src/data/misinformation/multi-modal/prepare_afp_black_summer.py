"""Prepare or verify nine AFP Black Summer case studies for evidence review."""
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
ORIGINAL_CASES = {
    "regrowth": ("2020-01-07", "2020-01-28", "misleading"),
    "doctored-news": ("2020-01-06", "2020-01-16", "false"),
    RAIN: ("2020-01-06", "2020-01-07", "misleading"),
}
REVIEW_CASES = {
    "koala-dog": ("2020-01-05", "2020-01-07", "misleading"),
    "kangaroo-rain": ("2020-01-06", "2020-01-16", "misleading"),
    "kangaroo-hugs": ("2020-01-07", "2020-01-08", "false"),
    "greens-screenshot": ("2020-01-01", "2020-01-16", "misleading"),
    "wombat-burrows": ("2020-01-11", "2020-01-20", "misleading"),
    "nsw-ribbons": ("2020-01-05", "2020-01-14", "false"),
}
REVIEW_IMAGES = {
    "koala-dog": ("koala-asha.jpg", "koala-asha-alt.jpg"),
    "kangaroo-rain": ("kangaroos-davis.jpg",),
    "kangaroo-hugs": ("abi-sanctuary.jpg",),
}
CASES = ORIGINAL_CASES | REVIEW_CASES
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


def add_review_cases(tables, review):
    """Append the six selected Black Summer reports, excluding other events and pilot captions."""
    if review is None:
        # The original download manifest covers only the first three cases.
        for key in ("cases", "evidence"):
            tables[key].extend(row for row in read_rows(BUNDLED / f"{key}.jsonl")
                               if row["case_id"] in REVIEW_CASES)
        return

    selected = {}
    for row in read_rows(review / "candidates.jsonl"):
        key = row["case_id"]
        if key not in REVIEW_CASES:
            continue
        if key in selected or row["region"] != "Black Summer":
            raise ValueError(f"Duplicate or misclassified review case: {key}")
        selected[key] = row

    missing = REVIEW_CASES.keys() - selected.keys()
    if missing:
        raise ValueError(f"Missing Black Summer review cases: {sorted(missing)}")
    for key, (posted, _, _) in REVIEW_CASES.items():
        row = selected[key]
        archives = row["archive_links"]
        case = {
            "case_id": key, "claim_summary": row["claim_summary"],
            "publisher_verdict": row["review_category"], "factcheck_url": row["afp_url"],
            "example_post_date": posted, "factcheck_date": row["afp_publication_date"],
            "evidence_summary": row["evidence_summary"], "original_post_available_locally": False,
            "archived_post_url": archives[0],
        }
        if key == "kangaroo-hugs":
            case["additional_archived_post_urls"] = archives[1:]
            case["evidence_summary"] = (
                "The Alice Springs sanctuary published both clips, one in 2016. "
                "The bundled photograph shows a related scene and is not a verified video frame."
            )
        elif key == "nsw-ribbons":
            case["claim_summary"] = (
                "NSW fire agencies asked residents to stop displaying ribbons because crews "
                "relied on them to locate people in distress and hydrants."
            )
            case["evidence_summary"] = (
                "Both NSW agencies disputed that practice. AFP distinguished NSW from other states."
            )
        tables["cases"].append(case)

        for asset in row["local_assets"]:
            # Keep the source link for the screenshot containing unrelated public comments.
            if key == "kangaroo-hugs" and asset["path"] == "images/abi-claim.jpg":
                case["related_article_url"] = asset["source"]
                continue
            relative = Path(asset["path"])
            if relative.parent != Path("images") or relative.name not in REVIEW_IMAGES.get(key, ()):
                raise ValueError(f"Unexpected review image for {key}: {relative}")
            with Image.open(review / relative) as image:
                fingerprint = image_hash(image)
            tables["evidence"].append({
                "case_id": key, "raw_path": relative.as_posix(),
                "role": "related photograph" if key == "kangaroo-hugs" else "reference photograph",
                "source_url": asset["download_url"], "article_url": asset["source"],
                "credit": asset["credit"], "sha256": asset["sha256"],
                "width": asset["width"], "height": asset["height"], "dhash": fingerprint,
                "image_path": f"images/{key}/{relative.name}",
            })


def prepare(raw, review=None):
    manifest = json.loads((raw / "multimodal-downloads.json").read_text("utf-8-sig"))
    root = (raw / "AFP Black Summer").resolve()
    refs = json.loads((root / "source_references.json").read_text("utf-8-sig"))
    cases = {}
    for key, (posted, checked, _) in ORIGINAL_CASES.items():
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
        if key not in ORIGINAL_CASES:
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
    tables = {"cases": list(cases.values()), "evidence": sorted(evidence, key=lambda e: e["raw_path"]),
              "regrowth_photos": photos, "weather": weather_rows(series)}
    add_review_cases(tables, review)
    return tables


def validate(tables):
    cases, evidence, photos, weather = (tables[key] for key in FILES)
    if len(cases) != len(CASES) or {c["case_id"] for c in cases} != CASES.keys():
        raise ValueError("Expected all nine distinct Black Summer cases.")
    if len({case["factcheck_url"] for case in cases}) != len(cases):
        raise ValueError("Repeated fact check across cases.")
    for case in cases:
        if ((case["example_post_date"], case["factcheck_date"], case["publisher_verdict"])
                != CASES[case["case_id"]] or not case["claim_summary"].strip()
                or not case["factcheck_url"].startswith("https://factcheck.afp.com/")
                or case["original_post_available_locally"] is not False):
            raise ValueError(f"Invalid case metadata for {case['case_id']}")
        if (case["case_id"] in REVIEW_CASES
                and not case["archived_post_url"].startswith("https://perma.cc/")):
            raise ValueError(f"Missing archived post for {case['case_id']}")
    paths = set()
    for entry in evidence:
        key = entry["case_id"]
        path = Path(entry["raw_path"])
        if key in REVIEW_CASES:
            if (path.parent != Path("images") or path.name not in REVIEW_IMAGES.get(key, ())
                    or not entry["article_url"].startswith("https://") or not entry["credit"]):
                raise ValueError(f"Invalid review evidence for {key}")
        elif key not in ORIGINAL_CASES or path.parent != Path("cases") / key:
            raise ValueError(f"Unexpected evidence path: {path}")
        if (path in paths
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
    expected.update({(key, ".jpg"): len(files) for key, files in REVIEW_IMAGES.items()})
    if Counter((e["case_id"], Path(e["raw_path"]).suffix) for e in evidence) != expected:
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


def read_images(tables, root, *, raw=False, review=None):
    """Verify each original JPEG before using it or copying it into a new package."""
    images = {}
    for entry in tables["evidence"]:
        if "image_path" not in entry:
            continue
        relative = entry["image_path"]
        if raw and entry["case_id"] in REVIEW_CASES:
            source = review / entry["raw_path"] if review else BUNDLED / relative
        else:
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
    parser.add_argument("--review-dir", type=Path, help="Directory containing candidates.jsonl and images/")
    parser.add_argument("--output", type=Path, help="Destination for the four tables and nine JPEGs")
    parser.add_argument("--images-from", type=Path,
                        help="Restore original JPEGs from the AFP Black Summer source directory")
    args = parser.parse_args()
    if args.images_from and args.raw_dir:
        parser.error("Use --images-from for images only or --raw-dir to rebuild all records.")
    if args.review_dir and not args.raw_dir:
        parser.error("Use --review-dir together with --raw-dir for a full rebuild.")
    tables = prepare(args.raw_dir, args.review_dir) if args.raw_dir else load(BUNDLED)
    validate(tables)
    output = args.output or BUNDLED
    source = args.images_from or (args.raw_dir / "AFP Black Summer" if args.raw_dir else None)
    if source:
        images = read_images(tables, source, raw=True, review=args.review_dir)
    else:
        images = read_images(tables, BUNDLED)
    if output.exists():
        if (args.raw_dir or args.output) and load(output) != tables:
            raise FileExistsError("Output differs. Choose a new --output directory.")
    else:
        output.mkdir(parents=True)
        for key in FILES:
            write_rows(output / f"{key}.jsonl", tables[key])
    if args.output or args.images_from:
        save_images(output, images)
    elif args.raw_dir:
        read_images(tables, output)
    print(f"Verified {len(tables['cases'])} cases, {len(tables['evidence'])} evidence records, "
          f"{len(images)} JPEGs, 6 regrowth photo references and 96 paired hours.")


if __name__ == "__main__":
    main()
