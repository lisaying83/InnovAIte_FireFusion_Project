"""Clean the MediaEval 2015 posts and save their images as PNG files."""
import argparse
import hashlib
import html
import json
import re
from pathlib import Path

from PIL import Image, ImageOps

LABELS = {"real": 0, "fake": 1}
URL = re.compile(r"https?://\S+", re.I)

# These validation photos are copies of training photos. Move the whole
# validation group to the matching training group so the photos stay together.
TRAINING_GROUPS = {
    "262947730199035905": "262588167918612480",  # sandyA_fake_01 and sandyA_fake_49
    "263066244893261824": "262737562358149120",  # sandyB_real_39 and sandyB_real_91
}


def read_rows(path):
    with path.open(encoding="utf-8-sig") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=file)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_image(image, output):
    # Use the first frame and put transparent pixels on a white background.
    frame = ImageOps.exif_transpose(image).convert("RGBA")
    background = Image.new("RGBA", frame.size, "white")
    background.alpha_composite(frame)
    rgb = background.convert("RGB")

    # Identical images share one filename, even if the original names differ.
    size = f"{rgb.width}x{rgb.height}:".encode()
    name = hashlib.sha256(size + rgb.tobytes()).hexdigest()
    path = f"images/{name}.png"
    if not (output / path).exists():
        rgb.save(output / path, compress_level=3)
    return {
        "image_path": path, "width": rgb.width, "height": rgb.height,
        "source_frames": getattr(image, "n_frames", 1),
    }


def clean_posts(folder):
    assignments = {}
    for row in read_rows(folder / "mediaeval_comparison_splits.jsonl"):
        assignments[row["post_id"]] = row

    posts = []
    seen = set()
    for row in read_rows(folder / "mediaeval_verified_pairs.jsonl"):
        post_id = row["post_id"]
        label = row["media_use_label"]
        if not post_id.isdigit() or post_id in seen or post_id not in assignments:
            continue
        if label not in LABELS or not row["image_paths"]:
            continue

        assignment = assignments[post_id]
        split = assignment["split"]
        group = assignment["group_id"]
        if split not in ("train", "validation", "test") or label != assignment["media_use_label"]:
            continue
        if (split == "test") != (row["split"] == "2015_test"):
            raise ValueError(f"Check the official test assignment for {post_id}")
        if split == "validation" and group in TRAINING_GROUPS:
            split = "train"
            group = TRAINING_GROUPS[group]

        text = html.unescape(row["text"])
        text = URL.sub(" ", text)
        posts.append({
            "post_id": post_id, "group_id": group, "split": split,
            "text": " ".join(text.split()), "image_paths": row["image_paths"],
            "media_use_label": label, "label": LABELS[label],
        })
        seen.add(post_id)

    return sorted(posts, key=lambda post: post["post_id"])


def prepare_images(root, posts, output):
    sources = set()
    for post in posts:
        sources.update(post["image_paths"])

    paths = {}
    records = []
    (output / "images").mkdir(parents=True)
    for source in sorted(sources):
        file = (root / source).resolve()
        if not file.is_relative_to(root):
            raise ValueError(f"Image outside the project folder: {source}")
        with Image.open(file) as image:
            info = save_image(image, output)
        paths[source] = info["image_path"]
        records.append({
            "image_path": info["image_path"], "source_path": source,
            "source_sha256": digest(file), "width": info["width"],
            "height": info["height"], "source_frames": info["source_frames"],
        })

    write_rows(output / "image_sources.jsonl", records)
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    root = args.project_root.resolve()
    posts = clean_posts(root / "data/processed/sprint1_review/multimodal-claim-image")
    images = prepare_images(root, posts, args.output)

    splits = {"train": [], "validation": [], "test": []}
    for post in posts:
        split = post.pop("split")
        post["image_paths"] = [images[path] for path in post["image_paths"]]
        splits[split].append(post)

    for split, rows in splits.items():
        write_rows(args.output / f"{split}.jsonl", rows)
        print(split, len(rows), "posts")
    print("Saved", len(images), "images.")
