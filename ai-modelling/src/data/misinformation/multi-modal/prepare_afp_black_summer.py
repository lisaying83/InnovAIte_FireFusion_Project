"""Prepare the Black Summer fact checks, photos and hourly weather."""
import argparse
import json
import shutil
from pathlib import Path

from PIL import Image

from prepare_mediaeval import digest, read_rows, write_rows

# Dates from the AFP articles. The first three cases come from the download list.
RAIN = "firefighters-rainfall"
POST_DATES = {
    "regrowth": "2020-01-07", "doctored-news": "2020-01-06", RAIN: "2020-01-06",
    "koala-dog": "2020-01-05", "kangaroo-rain": "2020-01-06", "kangaroo-hugs": "2020-01-07",
    "greens-screenshot": "2020-01-01", "wombat-burrows": "2020-01-11", "nsw-ribbons": "2020-01-05",
}
CHECK_DATES = {"regrowth": "2020-01-28", "doctored-news": "2020-01-16", RAIN: "2020-01-07"}


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def save_photo(file, entry, output):
    path = Path("images") / entry["case_id"] / file.name
    (output / path).parent.mkdir(parents=True, exist_ok=True)
    with Image.open(file) as image:
        entry["width"], entry["height"] = image.size
        # Compare neighbouring pixels to make the 64-bit photo fingerprint.
        grey = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        bits = ""
        for y in range(8):
            for x in range(8):
                bits += "1" if grey.getpixel((x, y)) > grey.getpixel((x + 1, y)) else "0"
        entry["dhash"] = format(int(bits, 2), "016x")
    entry["image_path"] = path.as_posix()
    shutil.copyfile(file, output / path)


def prepare_weather(models):
    # Pair the two estimates by Sydney time. Keep missing readings as null.
    if models["era5"]["hourly"]["time"] != models["era5_land"]["hourly"]["time"]:
        raise ValueError("The two weather files cover different hours.")
    hours = {}
    for model in ("era5", "era5_land"):
        data = models[model]["hourly"]
        for i, time in enumerate(data["time"]):
            if time not in hours:
                hours[time] = {"case_id": RAIN, "time_local": time + "+11:00"}
            readings = {}
            for field in data:
                if field != "time":
                    readings[field] = data[field][i]
            hours[time][model] = readings
    return list(hours.values())


def prepare_evidence(files, folder, output):
    evidence = []
    models = {}
    seen = set()
    for item in files:
        case_id = item.get("case")
        if case_id not in CHECK_DATES:
            continue
        name = Path(item["path"]).name
        path = Path("cases") / case_id / name
        if path in seen or path.suffix not in (".jpg", ".json", ".pdf"):
            continue
        seen.add(path)
        file = folder / path
        entry = {
            "case_id": case_id, "raw_path": path.as_posix(), "role": item["role"],
            "source_url": item["source_url"], "sha256": digest(file),
        }
        if file.suffix == ".jpg":
            save_photo(file, entry, output)
            if "article_url" in item:
                entry["article_url"] = item["article_url"]
        elif file.suffix == ".json":
            model = "era5_land" if name.startswith("era5-land") else "era5"
            data = read_json(file)
            models[model] = data
            entry["model"] = model
            entry["grid_lat"] = data["latitude"]
            entry["grid_lon"] = data["longitude"]
        evidence.append(entry)

    evidence.sort(key=lambda row: row["raw_path"])
    return evidence, models


def add_review_cases(folder, cases, evidence, output):
    for row in read_rows(folder / "candidates.jsonl"):
        key = row["case_id"]
        if row["region"] != "Black Summer" or key in cases or key not in POST_DATES:
            continue
        if not row["claim_summary"].strip() or not row["archive_links"]:
            continue
        case = {
            "case_id": key, "claim_summary": row["claim_summary"],
            "publisher_verdict": row["review_category"], "factcheck_url": row["afp_url"],
            "example_post_date": POST_DATES[key], "factcheck_date": row["afp_publication_date"],
            "evidence_summary": row["evidence_summary"], "original_post_available_locally": False,
            "archived_post_url": row["archive_links"][0],
        }
        # Keep the reviewed wording for these two claims.
        if key == "kangaroo-hugs":
            case["additional_archived_post_urls"] = row["archive_links"][1:]
            case["evidence_summary"] = (
                "The Alice Springs sanctuary published both clips, one in 2016. "
                "The bundled photograph shows a related scene and is not a verified video frame."
            )
        if key == "nsw-ribbons":
            case["claim_summary"] = (
                "NSW fire agencies asked residents to stop displaying ribbons because crews "
                "relied on them to locate people in distress and hydrants."
            )
            case["evidence_summary"] = (
                "Both NSW agencies disputed that practice. AFP distinguished NSW from other states."
            )
        cases[key] = case

        seen = set()
        for photo in row["local_assets"]:
            # Keep only the article link for the screenshot with reader comments.
            if photo["path"] == "images/abi-claim.jpg":
                case["related_article_url"] = photo["source"]
                continue
            file = folder / "images" / Path(photo["path"]).name
            if file in seen or file.suffix != ".jpg":
                continue
            seen.add(file)
            entry = {
                "case_id": key, "raw_path": photo["path"], "role": photo["role"].split(",")[0],
                "source_url": photo["download_url"], "article_url": photo["source"],
                "credit": photo["credit"], "sha256": digest(file),
            }
            save_photo(file, entry, output)
            evidence.append(entry)


def prepare(raw, review, output):
    downloads = read_json(raw / "multimodal-downloads.json")
    folder = raw / "AFP Black Summer"
    refs = read_json(folder / "source_references.json")
    output.mkdir(parents=True)
    evidence, models = prepare_evidence(downloads["downloaded_files"], folder, output)

    cases = {}
    for key in CHECK_DATES:
        row = downloads["cases"][key]
        cases[key] = {
            "case_id": key, "claim_summary": row["claim"],
            "publisher_verdict": row["publisher_verdict"], "factcheck_url": row["source"],
            "example_post_date": POST_DATES[key], "factcheck_date": CHECK_DATES[key],
            "evidence_summary": row["note"], "original_post_available_locally": False,
        }
    cases["regrowth"]["archived_post_url"] = refs["archived_post_url"]
    cases[RAIN]["filmed_on"] = "2019-11-25"
    cases[RAIN]["place"] = "Rollands Plains, NSW"
    cases[RAIN]["weather_timezone"] = models["era5"]["timezone"]
    units = models["era5"]["hourly_units"].copy()
    del units["time"]
    cases[RAIN]["weather_units"] = units
    add_review_cases(review, cases, evidence, output)

    # Only two of the six original photos have local copies.
    photos = []
    for ref in refs["references"]:
        photo = {"case_id": "regrowth"}
        photo.update(ref)
        photo["image_path"] = None
        for item in evidence:
            if item.get("article_url") == ref["evidence_url"]:
                photo["image_path"] = item["image_path"]
        photos.append(photo)

    write_rows(output / "cases.jsonl", cases.values())
    write_rows(output / "evidence.jsonl", evidence)
    write_rows(output / "regrowth_photos.jsonl", photos)
    write_rows(output / "weather.jsonl", prepare_weather(models))
    print("Saved", len(cases), "cases and", len(evidence), "evidence records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--review-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.raw_dir, args.review_dir, args.output)
