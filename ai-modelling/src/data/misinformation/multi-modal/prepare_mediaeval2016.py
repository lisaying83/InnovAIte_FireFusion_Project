"""Clean MediaEval 2016 posts and convert the local images to PNG."""
import argparse
import csv
import html
from pathlib import Path

from PIL import Image

from prepare_mediaeval import LABELS, URL, digest, save_image, write_rows


def prepare_images(folder, output):
    paths = {}
    sources = []
    (output / "images").mkdir(parents=True)

    for file in sorted(folder.iterdir()):
        # The .txt files only contain external links.
        if file.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        with Image.open(file) as image:
            info = save_image(image, output)
        paths[file.stem] = info["image_path"]
        info["source_path"] = folder.name + "/" + file.name
        info["source_sha256"] = digest(file)
        sources.append(info)

    write_rows(output / "image_sources.jsonl", sources)
    return paths


def read_posts(file, images):
    posts = []
    seen = set()
    with file.open(encoding="utf-8-sig", newline="") as data:
        # Quotes are part of the post text in this tab-separated file.
        for row in csv.DictReader(data, delimiter="\t", quoting=csv.QUOTE_NONE):
            post_id = row["post_id"]
            label = row["label"]
            image_id = row["image_id"]
            if not post_id.isdigit() or post_id in seen:
                continue
            if label not in LABELS or image_id not in images:
                continue

            text = html.unescape(row["post_text"].replace("\\n", " "))
            text = URL.sub(" ", text)
            posts.append({
                "post_id": post_id,
                "group_id": post_id,
                "text": " ".join(text.split()),
                "image_paths": [images[image_id]],
                "media_use_label": label,
                "label": LABELS[label],
            })
            seen.add(post_id)

    return sorted(posts, key=lambda post: post["post_id"])


def group_posts(posts):
    # Posts are sorted, so the first ID for an image is the smallest.
    groups = {}
    captions = {}
    for post in posts:
        image = post["image_paths"][0]
        if image not in groups:
            groups[image] = post["post_id"]

        # A repeated caption can link two different images.
        text = post["text"].casefold()
        if not text:
            continue
        if text in captions:
            first = groups[captions[text]]
            second = groups[image]
            if first != second:
                for path in groups:
                    if groups[path] in (first, second):
                        groups[path] = min(first, second)
        captions[text] = image

    for post in posts:
        post["group_id"] = groups[post["image_paths"][0]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--testset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    images = prepare_images(args.testset / "Mediaeval2016_TestSet_Images", args.output)
    posts = read_posts(args.testset / "posts_groundtruth.txt", images)
    group_posts(posts)
    write_rows(args.output / "test.jsonl", posts)
    print("Saved", len(posts), "posts and", len(images), "images.")
