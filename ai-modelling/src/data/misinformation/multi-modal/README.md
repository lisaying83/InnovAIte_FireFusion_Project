# FireFusion multimodal misinformation datasets

Use MediaEval 2015 to train and compare models, then use MediaEval 2016 to evaluate how well the selected models generalise to new posts and images. The label applies to the post and its images together. For example, a genuine photograph of an earlier storm can receive the `fake` label when the post presents it as a current event.

The [AFP Black Summer case studies](#afp-black-summer-case-studies) illustrate evidence review for Australian bushfire claims.

## MediaEval dataset splits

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

## Read a MediaEval post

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

## Verify or export MediaEval

Use Python 3.10+ with Pillow. Run both validators from the repository root to check labels, image references, PNG dimensions and pixel hashes. The [2016 script](prepare_mediaeval2016.py) also checks for shared post IDs, normalised non-empty text and pixel hashes across the two releases. These checks do not rule out crops or other visual variants.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_mediaeval.py
python ai-modelling/src/data/misinformation/multi-modal/prepare_mediaeval2016.py
```

Add `--output` to either script to export a verified copy. This command exports the 2016 test set.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_mediaeval2016.py --output ./mediaeval2016-export
```

## Rebuild the 2016 subset

Use the [2016 test directory](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016/testset) from a checkout of `image-verification-corpus`. The script reads `posts_groundtruth.txt` and the extracted `Mediaeval2016_TestSet_Images/` directory if present. Otherwise it reads `Mediaeval2016_TestSet_Images.zip` directly. No external media is downloaded.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_mediaeval2016.py --testset ./image-verification-corpus/mediaeval2016/testset --output ./mediaeval2016-rebuilt
```

Omit `--output` to compare the rebuild with the bundled 2016 files. An existing destination must match byte for byte. The script never overwrites a differing package.

## MediaEval attribution

The datasets come from the [MediaEval 2015](https://www.multimediaeval.org/mediaeval2015/verifyingmultimediause/) and [MediaEval 2016](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016) *Verifying Multimedia Use* benchmarks. The requested research citation is Boididou et al. (2018), *Detection and visualization of misleading content on Twitter*, International Journal of Multimedia Information Retrieval, 7, 71–86. [Research paper](https://doi.org/10.1007/s13735-017-0143-x)

## AFP Black Summer case studies

Use these three Australian examples for evidence review. The [case records](afp_black_summer/cases.jsonl) contain claim summaries, AFP verdicts and links to the fact checks. The summaries paraphrase the claims. The original posts and video are unavailable locally.

| Case | AFP verdict | Evidence to review |
| --- | --- | --- |
| [Bushfire regrowth](https://factcheck.afp.com/most-these-photos-were-taken-years-recent-australian-bushfires) | Misleading | Photos 2 and 6 match the season. The other four relate to different events. |
| [Green Wattle Creek news screenshot](https://factcheck.afp.com/image-was-doctored-australian-officials-say-bushfire-was-caused-lightning-not-arson) | False | AFP compared the altered headline and article text with the original reporting. |
| [Firefighters celebrating rain](https://factcheck.afp.com/video-was-filmed-firefighters-australian-state-new-south-wales-during-bushfires-november-2019) | Misleading | The brigade dated the footage to 25 November 2019 in Rollands Plains. The claim places it in January 2020. |

Keep these cases out of training, threshold selection and benchmark scores. All three claims are false or misleading, and AFP's comparison screenshots can reveal the verdict. The weather estimates provide context. They cannot establish when a video was filmed.

### Explore the evidence

Join the tables using `case_id`. Each case has a single verdict, regardless of how many files, photos or weather readings support it.

- The [evidence index](afp_black_summer/evidence.jsonl) records two ABC photos, three AFP comparison images, a [Bureau of Meteorology report](https://www.bom.gov.au/climate/mwr/aus/mwr-aus-201911.pdf) and two weather extracts. Each record includes a source URL and SHA-256. Images also have dimensions and a 64-bit horizontal difference hash (`dhash`) for visual comparison. Resolve `image_path` relative to `afp_black_summer/`. The source URLs and `raw_path` fields preserve provenance. The PDF stays in the raw collection.
- The [six photo references](afp_black_summer/regrowth_photos.jsonl) preserve the order in the regrowth post. Photos 2 (Lake Innes) and 3 (Waroona) have local image paths. The remaining four references have `image_path` set to `null`.
- [Hourly weather](afp_black_summer/weather.jsonl) covers 24–27 November 2019 in Sydney time (UTC+11). Each hour pairs ECMWF ERA5 and ERA5-Land estimates from [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api). Each model has its own grid coordinates in the evidence index. Units are in the rainfall case. ERA5-Land precipitation and wind are missing throughout this extract and remain `null`.

Run this example from the repository root to inspect the weather on the date reported by the brigade.

```python
import json
from pathlib import Path

folder = Path("ai-modelling/src/data/misinformation/multi-modal/afp_black_summer")
with (folder / "cases.jsonl").open(encoding="utf-8") as stream:
    case = next(c for c in map(json.loads, stream) if c["case_id"] == "firefighters-rainfall")
with (folder / "weather.jsonl").open(encoding="utf-8") as stream:
    hours = [h for h in map(json.loads, stream) if h["time_local"].startswith(case["filmed_on"])]
print(case["place"], case["filmed_on"], len(hours), "hourly estimates")
```

### AFP evidence images and sources

All five JPEGs are included in [`afp_black_summer/images/`](afp_black_summer/images/) and open offline. Each image link below opens the bundled file. The source links lead to the articles that published the images.

| Evidence image | Credit | Published source |
| --- | --- | --- |
| [Lake Innes tree regrowth](afp_black_summer/images/regrowth/08-abc-lake-innes-source.jpg) | Emma Siossian, ABC Mid North Coast | [ABC News, 27 November 2019](https://www.abc.net.au/news/2019-11-27/wildflower-amid-bushfire-devastation-is-a-symbol-of-hope/11738442) |
| [Waroona zamia palm](afp_black_summer/images/regrowth/09-abc-waroona-source.jpg) | Tim Kramer, supplied to ABC News | [ABC News, 4 February 2016](https://www.abc.net.au/news/2016-02-04/underground-storage-helps-bush-recover-after-fire/7139924) |
| [Green Wattle Creek headline comparison](afp_black_summer/images/doctored-news/02-screenshot-comparison.jpg) | AFP Australia, comparing the altered screenshot with 7NEWS reporting. Photo by Kelly Barnes, AAP. | [AFP Fact Check, 16 January 2020](https://factcheck.afp.com/image-was-doctored-australian-officials-say-bushfire-was-caused-lightning-not-arson) |
| [Green Wattle Creek article text comparison](afp_black_summer/images/doctored-news/03-text-comparison.jpg) | AFP Australia, comparing the altered text with 7NEWS reporting | [AFP Fact Check, 16 January 2020](https://factcheck.afp.com/image-was-doctored-australian-officials-say-bushfire-was-caused-lightning-not-arson) |
| [Firefighter video stills](afp_black_summer/images/firefighters-rainfall/03-video-still-comparison.jpg) | AFP Australia, comparing the shared video with footage from Leongatha Fire Brigade | [AFP Fact Check, 7 January 2020](https://factcheck.afp.com/video-was-filmed-firefighters-australian-state-new-south-wales-during-bushfires-november-2019) |

The [evidence index](afp_black_summer/evidence.jsonl) keeps the direct image URLs and checksums. The images retain their original credits and rights.

To open the images using their relative paths, run this example from the repository root.

```python
import json
from pathlib import Path
from PIL import Image

folder = Path("ai-modelling/src/data/misinformation/multi-modal/afp_black_summer")
with (folder / "evidence.jsonl").open(encoding="utf-8") as stream:
    for entry in map(json.loads, stream):
        if entry.get("image_path"):
            with Image.open(folder / entry["image_path"]) as image:
                print(entry["case_id"], entry["role"], image.size)
```

### Verify or rebuild the AFP dataset

The [preparation script](prepare_afp_black_summer.py) uses Python 3.10+ and Pillow. Run the first command to verify all four tables and five JPEGs offline. It checks each image's SHA-256, dimensions and visual fingerprint. The second rebuilds the tables and copies all five verified images to a new destination. Replace `./raw-data` with the directory containing `multimodal-downloads.json` and `AFP Black Summer/` (including `source_references.json` and `cases/`).

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_afp_black_summer.py
python ai-modelling/src/data/misinformation/multi-modal/prepare_afp_black_summer.py --raw-dir ./raw-data --output ./afp-rebuilt
```

Omit `--output` when rebuilding to compare against the bundled records. An existing destination must contain matching records. No source media is downloaded or copied.
