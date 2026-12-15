"""Validate the bundled MediaEval dataset, export it, or rebuild it from review inputs."""
import argparse
import hashlib
import html
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps


HERE = Path(__file__).resolve().parent
REVIEW = Path("data/processed/sprint1_review/multimodal-claim-image")
LABELS = {"real": 0, "fake": 1}
URL = re.compile(r"https?://\S+", re.IGNORECASE)
# Visually matched photographs. These filenames identify source assets only.
REVIEWED_PAIRS = [
    ("sandyA_fake_01.jpg", "sandyA_fake_49.jpg"),
    ("sandyB_real_39.jpg", "sandyB_real_91.jpg"),
]


def read_rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=stream)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_inventory(directory):
    return {p.relative_to(directory): digest(p)
            for p in directory.rglob("*") if p.is_file()}


def save_image(im, dest):
    """Write the first frame as an oriented RGB PNG, keyed by size and pixels."""
    im.seek(0)
    rgba = ImageOps.exif_transpose(im).convert("RGBA")
    background = Image.new("RGBA", rgba.size, "white")
    background.alpha_composite(rgba)
    rgb = background.convert("RGB")
    pixels = hashlib.sha256(f"{rgb.width}x{rgb.height}:".encode() + rgb.tobytes()).hexdigest()
    path = f"images/{pixels}.png"
    if not (dest / path).exists():
        rgb.save(dest / path, format="PNG", compress_level=3)
    return {"image_path": path, "width": rgb.width, "height": rgb.height,
            "source_frames": getattr(im, "n_frames", 1)}


def validate_images(dataset):
    """Check that the index describes exactly the packaged PNGs and their pixels."""
    image_sizes = {}
    for entry in read_rows(dataset / "image_sources.jsonl"):
        path = entry["image_path"]
        if not re.fullmatch(r"images/[0-9a-f]{64}\.png", path) or path in image_sizes:
            raise ValueError(f"Invalid or repeated image path: {path}")
        image_sizes[path] = (entry["width"], entry["height"])
    files = {(p.relative_to(dataset)).as_posix() for p in (dataset / "images").iterdir()}
    if files != set(image_sizes):
        raise ValueError("The images folder and image index disagree.")
    for path, size in image_sizes.items():
        with Image.open(dataset / path) as image:
            if (image.format, image.mode, image.size) != ("PNG", "RGB", size):
                raise ValueError(f"Invalid image format or dimensions: {path}")
            header = f"{image.width}x{image.height}:".encode()
            if hashlib.sha256(header + image.tobytes()).hexdigest() != Path(path).stem:
                raise ValueError(f"Pixel hash mismatch: {path}")

    return set(image_sizes)


def validate(dataset):
    """Check packaged records and images independently of their preparation inputs."""
    image_paths = validate_images(dataset)
    post_ids = set()
    used_images = set()
    owners = {}
    for split in ("train", "validation", "test"):
        counts = Counter()
        for row in read_rows(dataset / f"{split}.jsonl"):
            post = row["post_id"]
            if not isinstance(post, str) or not post or post in post_ids:
                raise ValueError(f"Invalid or repeated post ID: {post}")
            post_ids.add(post)
            label = row["media_use_label"]
            if label not in LABELS or row["label"] != LABELS[label]:
                raise ValueError(f"Inconsistent label on {post}")
            images = row["image_paths"]
            if not images or not all(p in image_paths for p in images):
                raise ValueError(f"Missing image reference on {post}")
            used_images.update(images)
            keys = [("group", row["group_id"])] + [("image", p) for p in images]
            text = " ".join(row["text"].casefold().split())
            if text:
                keys.append(("text", text))
            for key in keys:
                if owners.setdefault(key, split) != split:
                    raise ValueError(f"{key[0]} crosses splits on post {post}")
            counts[label] += 1
        if not counts:
            raise ValueError(f"Empty split: {split}")
        print(split, sum(counts.values()), dict(counts))
    if used_images != image_paths:
        raise ValueError("The image index includes unreferenced images.")
    print(f"Verified {len(post_ids)} posts and {len(image_paths)} images.")


def prepare(root, dest):
    rows = read_rows(root / REVIEW / "mediaeval_verified_pairs.jsonl")
    assignments = read_rows(root / REVIEW / "mediaeval_comparison_splits.jsonl")
    splits = {r["post_id"]: r for r in assignments}
    if (len(rows) != len(splits) or len(assignments) != len(splits)
            or set(splits) != {r["post_id"] for r in rows}):
        raise ValueError("The two inputs must contain the same unique post IDs.")

    image_groups = defaultdict(set)
    group_votes = defaultdict(Counter)
    for row in rows:
        entry = splits[row["post_id"]]
        split = entry["split"]
        if (entry["media_use_label"] != row["media_use_label"]
                or split not in {"train", "validation", "test"}
                or row["split"] != ("2015_test" if split == "test" else "2015_dev")
                or not row["image_paths"]):
            raise ValueError(f"Invalid split, label or image list for {row['post_id']}")
        group_votes[entry["group_id"]][split] += 1
        for source in row["image_paths"]:
            image_groups[source].add(entry["group_id"])

    canonical = {group: group for group in group_votes}
    for a, b in REVIEWED_PAIRS:
        merged = set()
        for name in (a, b):
            matches = [p for p in image_groups if Path(p).name == name]
            if len(matches) != 1:
                raise ValueError(f"Expected exactly one source path for {name}")
            merged.update(canonical[g] for g in image_groups[matches[0]])
        for group, current in canonical.items():
            if current in merged:
                canonical[group] = min(merged)
    votes = defaultdict(Counter)
    for group, counts in group_votes.items():
        votes[canonical[group]].update(counts)
    if any("test" in c and len(c) > 1 for c in votes.values()):
        raise ValueError("A group crosses the official test boundary.")
    assigned_split = {g: c.most_common(1)[0][0] for g, c in votes.items()}

    (dest / "images").mkdir(parents=True)
    sources = []
    paths = {}
    for source in sorted(image_groups):
        file = (root / source).resolve()
        if not file.is_relative_to(root):
            raise ValueError(f"Unexpected source path {source}")
        with Image.open(file) as im:
            info = save_image(im, dest)
        path = info["image_path"]
        paths[source] = path
        sources.append({"image_path": path, "source_path": source, "source_sha256": digest(file),
                        "width": info["width"], "height": info["height"],
                        "source_frames": info["source_frames"]})
    write_rows(dest / "image_sources.jsonl", sources)

    exported = defaultdict(list)
    ownership = {}
    for row in sorted(rows, key=lambda r: r["post_id"]):
        group = canonical[splits[row["post_id"]]["group_id"]]
        split = assigned_split[group]
        text = " ".join(URL.sub(" ", html.unescape(row["text"])).split())
        images = [paths[source] for source in row["image_paths"]]
        keys = [("image", p) for p in images]
        if text:
            keys.append(("text", text.casefold()))
        for key in keys:
            if ownership.setdefault(key, split) != split:
                raise ValueError(f"Repeated input crosses split boundaries at {row['post_id']}")
        label = row["media_use_label"]
        exported[split].append({"post_id": row["post_id"], "group_id": group,
                                "text": text, "image_paths": images,
                                "media_use_label": label, "label": LABELS[label]})
    for split in ("train", "validation", "test"):
        write_rows(dest / f"{split}.jsonl", exported[split])
        print(split, len(exported[split]), dict(Counter(r["media_use_label"] for r in exported[split])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path,
                        help="Optional FireFusion workspace with the review inputs for rebuilding")
    parser.add_argument("--output", type=Path, help="Destination directory for an export or rebuild")
    args = parser.parse_args()
    bundled = HERE / "mediaeval"
    if args.project_root is None and args.output is None:
        validate(bundled)
        return
    output = (args.output or bundled).resolve()
    if output.is_relative_to(bundled) and output != bundled:
        parser.error("Use an output directory outside the bundled dataset.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".mediaeval-build-", dir=output.parent) as temp:
        stage = Path(temp) / "mediaeval"
        if args.project_root is None:
            shutil.copytree(bundled, stage)
        else:
            prepare(args.project_root.resolve(), stage)
        validate(stage)
        if output.exists():
            if file_inventory(stage) != file_inventory(output):
                raise FileExistsError("Existing output differs. Select a fresh directory with --output.")
            print("Existing output matches the rebuild.")
        else:
            stage.rename(output)


if __name__ == "__main__":
    main()
