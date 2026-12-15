"""Build or verify the MediaEval 2016 external still-image test set."""
import argparse
import hashlib
import html
import io
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image

from prepare_mediaeval import (
    HERE, LABELS, URL, file_inventory, read_rows, save_image, validate_images, write_rows,
)

ASSETS = "Mediaeval2016_TestSet_Images"
BUNDLED = HERE / "mediaeval2016"
REFERENCE = HERE / "mediaeval"


def assets(testset):
    """Read the extracted publisher folder or stream the same files from the ZIP."""
    folder = testset / ASSETS
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            if path.is_file():
                yield path.name, path.read_bytes()
    else:
        with ZipFile(testset / f"{ASSETS}.zip") as archive:
            for name in sorted(archive.namelist()):
                path = Path(name)
                if path.parent == Path(ASSETS):
                    yield path.name, archive.read(name)


def groups(rows):
    """Connect posts sharing an image or non-empty text, even across images."""
    # Each post has one image. Merge image components when a caption repeats.
    parent = {}
    for row in rows:
        image = row["image_paths"][0]
        parent[image] = min(parent.get(image, row["post_id"]), row["post_id"])
    captions = {}
    for row in rows:
        text = row["text"].casefold()
        if not text:
            continue
        image = row["image_paths"][0]
        other = captions.setdefault(text, image)
        a, b = parent[image], parent[other]
        if a != b:
            for path, group in parent.items():
                if group == max(a, b):
                    parent[path] = min(a, b)
    return parent


def prepare(testset, dest):
    (dest / "images").mkdir(parents=True)
    images = {}
    links = set()
    sources = []
    for name, data in assets(testset):
        key = Path(name).stem
        if key in images or key in links:
            raise ValueError(f"Repeated media ID: {key}")
        if name.endswith(".txt"):
            if b"http" not in data:
                raise ValueError(f"Invalid external media reference: {name}")
            links.add(key)
            continue
        with Image.open(io.BytesIO(data)) as image:
            info = save_image(image, dest)
        images[key] = info["image_path"]
        sources.append({**info, "source_path": f"{ASSETS}/{name}",
                        "source_sha256": hashlib.sha256(data).hexdigest()})

    rows = []
    seen = set()
    excluded = 0
    with (testset / "posts_groundtruth.txt").open(encoding="utf-8-sig") as stream:
        header = next(stream).rstrip("\n").split("\t")
        if header != ["post_id", "post_text", "user_id", "username", "image_id", "timestamp", "label"]:
            raise ValueError("Expected the MediaEval 2016 test ground-truth header.")
        for line in stream:
            post, text, _, _, key, _, label = line.rstrip("\n").split("\t")
            if not post.isdecimal() or post in seen or label not in LABELS:
                raise ValueError(f"Invalid or duplicate source record: {post}")
            seen.add(post)
            if key in links:
                excluded += 1
                continue
            if key not in images:
                raise ValueError(f"Missing source image {key} on post {post}")
            text = html.unescape(text.replace("\\n", " "))
            rows.append({"post_id": post, "group_id": None,
                         "text": " ".join(URL.sub(" ", text).split()),
                         "image_paths": [images[key]], "media_use_label": label,
                         "label": LABELS[label]})
    if (len(seen), len(links), excluded) != (2228, 26, 1111):
        raise ValueError("Unexpected 2016 source or external media counts.")
    rows.sort(key=lambda row: row["post_id"])
    by_image = groups(rows)
    for row in rows:
        row["group_id"] = by_image[row["image_paths"][0]]
    write_rows(dest / "test.jsonl", rows)
    write_rows(dest / "image_sources.jsonl", sources)


def validate(dataset):
    images = validate_images(dataset)
    rows = read_rows(dataset / "test.jsonl")
    counts = Counter(row["media_use_label"] for row in rows)
    if len(images) != 104 or counts != {"fake": 643, "real": 474}:
        raise ValueError("Unexpected MediaEval 2016 image or label totals.")
    ids = set()
    texts = set()
    used = set()
    for row in rows:
        post = row["post_id"]
        if not isinstance(post, str) or not post.isdecimal() or post in ids:
            raise ValueError(f"Invalid or duplicate post ID: {post}")
        ids.add(post)
        if row["label"] != LABELS[row["media_use_label"]]:
            raise ValueError(f"Inconsistent label on post {post}")
        paths = row["image_paths"]
        if len(paths) != 1 or paths[0] not in images:
            raise ValueError(f"Invalid image reference on post {post}")
        used.add(paths[0])
        text = row["text"]
        if URL.search(text) or "\\n" in text or text != " ".join(text.split()):
            raise ValueError(f"Unclean text on post {post}")
        if text:
            texts.add(text.casefold())
    if used != images:
        raise ValueError("The image index includes unreferenced images.")
    by_image = groups(rows)
    for row in rows:
        if row["group_id"] != by_image[row["image_paths"][0]]:
            raise ValueError(f"Invalid group on post {row['post_id']}")

    # Both releases name PNGs by the SHA-256 of their dimensions and RGB pixels.
    for split in ("train", "validation", "test"):
        for row in read_rows(REFERENCE / f"{split}.jsonl"):
            text = " ".join(row["text"].replace("\\n", " ").casefold().split())
            if (row["post_id"] in ids or text in texts or images.intersection(row["image_paths"])):
                raise ValueError(f"Overlap with 2015 {split} on post {row['post_id']}")
    print(f"Verified {len(ids)} posts {dict(counts)}, {len(images)} images, "
          f"{len(set(by_image.values()))} groups. No exact overlap with MediaEval 2015.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--testset", type=Path, help="Publisher's mediaeval2016/testset folder")
    parser.add_argument("--output", type=Path, help="Destination for an export or rebuild")
    args = parser.parse_args()
    if args.testset is None and args.output is None:
        validate(BUNDLED)
        return
    output = (args.output or BUNDLED).resolve()
    if output.is_relative_to(REFERENCE) or (output != BUNDLED and output.is_relative_to(BUNDLED)):
        parser.error("Choose an output directory outside the bundled datasets.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".mediaeval2016-", dir=output.parent) as temp:
        stage = Path(temp) / "mediaeval2016"
        if args.testset is None:
            shutil.copytree(BUNDLED, stage)
        else:
            prepare(args.testset, stage)
        validate(stage)
        if output.exists():
            if file_inventory(output) != file_inventory(stage):
                raise FileExistsError("Existing output differs. Choose a fresh --output directory.")
            print("Existing output matches.")
        else:
            stage.rename(output)


if __name__ == "__main__":
    main()
