# FireFusion MediaEval multimodal datasets

Use MediaEval 2015 to train and compare models, then use MediaEval 2016 to evaluate how well the selected models generalise to new posts and images. The label applies to the post and its images together. For example, a genuine photograph of an earlier storm can receive the `fake` label when the post presents it as a current event.

## Dataset splits

| Release and split | Posts | Real (0) | Fake (1) | Distinct images |
| --- | ---: | ---: | ---: | ---: |
| 2015 [Training](mediaeval/train.jsonl) | 10,185 | 4,003 | 6,182 | 263 |
| 2015 [Validation](mediaeval/validation.jsonl) | 1,553 | 987 | 566 | 70 |
| 2015 [Test](mediaeval/test.jsonl) | 1,932 | 1,215 | 717 | 48 |
| 2016 [External test](mediaeval2016/test.jsonl) | 1,117 | 474 | 643 | 104 |

Use the same split for text-only, image-only and combined models. Posts that share an image, the same non-empty normalised text, or a confirmed variant of a photograph stay together. The test split preserves the published test assignment for the included still-image posts.

### MediaEval 2016 external evaluation

Keep the 2016 test set separate. Select models and thresholds on 2015 validation data, then report the two test results separately. The 2016 development set reuses 2015 posts, including the entire packaged 2015 test split. It is excluded.

Of the 2,228 labelled 2016 test posts, 1,117 reference a local still image. The remaining 1,111 reference 26 external media links and are excluded. Scores apply to the still-image subset.

- Each retained post has one [image](mediaeval2016/images/). URLs are removed, HTML entities decoded and escaped line breaks converted to spaces. Four posts have empty text after cleaning. Keep those posts in all comparisons and use a consistent empty-text policy.
- The 104 images form 102 groups through shared images or matching non-empty normalised text. Score each post once and account for repeated observations by `group_id` when estimating uncertainty.
- Use the [image index](mediaeval2016/image_sources.jsonl) for source filenames, SHA-256 hashes and dimensions. Keep IDs, filenames and provenance out of model inputs.

## Read a post

Each line in a split file is a UTF-8 JSON object. Keep `post_id` and `group_id` as strings. Use `text` and the pixels referenced by `image_paths` as inputs. Use `label` as the target and `media_use_label` for its readable name.

Run this example from the repository root. Image paths resolve relative to the directory containing the JSONL file. For 2015 training, change `mediaeval2016` to `mediaeval` and `test.jsonl` to `train.jsonl`.

```python
import json
from pathlib import Path
from PIL import Image

dataset = Path("ai-modelling/src/data/misinformation/multi-modal/mediaeval2016")
with (dataset / "test.jsonl").open(encoding="utf-8") as records:
    post = json.loads(next(records))

print(post["text"], post["media_use_label"])
for path in post["image_paths"]:
    with Image.open(dataset / path) as image:
        print(image.size, image.mode)
```

- Both releases use full-resolution RGB PNGs. Apply the resize and normalisation settings required by your image encoder when loading them. The [2015 image index](mediaeval/image_sources.jsonl) records image dimensions and provenance for auditing.
- The 140 MediaEval 2015 posts with multiple images retain their ordered image lists. Score each post once. One training post has an empty text field after URL removal and still has an image and a label.
- The benchmark covers international news events. Its scores describe performance on those events. Australian bushfire claim verification needs its own evaluation set.

## Prepare MediaEval 2015

The bundled files are ready to use. To rebuild them, run the [preparation script](prepare_mediaeval.py) from the repository root with Python 3.10+ and Pillow. Choose a new output folder.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_mediaeval.py --project-root ./FireFusion --output ./mediaeval2015-rebuilt
```

Replace `./FireFusion` with the workspace containing the original images and the two review files under `data/processed/sprint1_review/multimodal-claim-image/`. The review files and source images are separate from the bundled dataset.

- `mediaeval_verified_pairs.jsonl` supplies the posts, labels and image paths relative to the workspace.
- `mediaeval_comparison_splits.jsonl` supplies the split and group for each post ID.

The script skips duplicate IDs, invalid labels and posts without image references. It decodes HTML, removes links, cleans up spacing and converts images to RGB PNGs. Two pairs of Hurricane Sandy photos show the same scenes in different versions. To keep each pair together, 336 posts move from validation to the matching training groups. The official test posts stay in the test set.

The output contains `train.jsonl`, `validation.jsonl`, `test.jsonl`, `image_sources.jsonl` and an `images/` folder.

## Prepare MediaEval 2016

Use Python 3.10+ with Pillow. The packaged data is ready to use. To rebuild it, download the [2016 test directory](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016/testset) and extract the images first. The test directory should contain `posts_groundtruth.txt` and `Mediaeval2016_TestSet_Images/`. Run this from the repository root with a new output folder.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_mediaeval2016.py --testset ./image-verification-corpus/mediaeval2016/testset --output ./mediaeval2016-rebuilt
```

The [script](prepare_mediaeval2016.py) converts local images to PNG, cleans the text and skips repeated post IDs, invalid labels and posts without a local image. Different posts with the same image or caption keep their own IDs and share a group. It writes `test.jsonl`, `image_sources.jsonl` and `images/`.

## Attribution

The datasets come from the [MediaEval 2015](https://www.multimediaeval.org/mediaeval2015/verifyingmultimediause/) and [MediaEval 2016](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016) *Verifying Multimedia Use* benchmarks. The requested research citation is Boididou et al. (2018), *Detection and visualization of misleading content on Twitter*, International Journal of Multimedia Information Retrieval, 7, 71–86. [Research paper](https://doi.org/10.1007/s13735-017-0143-x)
