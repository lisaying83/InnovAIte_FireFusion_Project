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

## MediaEval attribution

The datasets come from the [MediaEval 2015](https://www.multimediaeval.org/mediaeval2015/verifyingmultimediause/) and [MediaEval 2016](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016) *Verifying Multimedia Use* benchmarks. The requested research citation is Boididou et al. (2018), *Detection and visualization of misleading content on Twitter*, International Journal of Multimedia Information Retrieval, 7, 71–86. [Research paper](https://doi.org/10.1007/s13735-017-0143-x)

## AFP Black Summer case studies

Use these nine Australian examples for evidence review. The [case records](afp_black_summer/cases.jsonl) contain claim summaries, AFP verdicts and links to the fact checks. The summaries paraphrase the claims. The original social posts and videos are unavailable locally. Each `example_post_date` identifies one example covered by AFP.

| Case | AFP verdict | Evidence to review |
| --- | --- | --- |
| [Bushfire regrowth](https://factcheck.afp.com/most-these-photos-were-taken-years-recent-australian-bushfires) | Misleading | Photos 2 and 6 match the season. The other four relate to different events. |
| [Green Wattle Creek news screenshot](https://factcheck.afp.com/image-was-doctored-australian-officials-say-bushfire-was-caused-lightning-not-arson) | False | AFP compared the altered headline and article text with the original reporting. |
| [Firefighters celebrating rain](https://factcheck.afp.com/video-was-filmed-firefighters-australian-state-new-south-wales-during-bushfires-november-2019) | Misleading | The brigade dated the footage to 25 November 2019 in Rollands Plains. The claim places it in January 2020. |
| [Koala on a golden retriever](https://factcheck.afp.com/these-photos-have-circulated-reports-september-2018-one-year-2019-australian-bushfires-began) | Misleading | The photos appeared in September 2018, before Black Summer. |
| [Kangaroos in the rain](https://factcheck.afp.com/photo-was-taken-photographer-australia-2014-he-said-it-was-unrelated-bushfires) | Misleading | Charles Davis dated the photograph to 2014. |
| [Kangaroo hugging volunteers](https://factcheck.afp.com/these-videos-actually-show-kangaroo-wildlife-sanctuary-australias-northern-territory-which-not) | False | An Alice Springs sanctuary published both clips, one in 2016. |
| [Greens backburning policy](https://factcheck.afp.com/australian-bushfires-disinformation-spreads-about-greens-party-policy-backburning) | Misleading | The relevant policy text was already in the March 2019 archive. |
| [Wombats guiding other animals](https://factcheck.afp.com/australian-bushfires-animals-take-refuge-wombat-burrows-usually-uninvited-experts-say) | Misleading | Research documents shared burrows. It does not demonstrate deliberate guidance. |
| [NSW ribbon warning](https://factcheck.afp.com/australian-bushfires-misinformation-circulates-about-how-firefighters-respond-ribbons-hung-outside) | False | Two NSW fire agencies disputed the practice attributed to them. The finding is specific to NSW. |

Keep these cases out of training, threshold selection and benchmark scores. AFP rated six claims misleading and three false. The comparison screenshots can reveal the verdict. The weather estimates provide context. They cannot establish when a video was filmed.

### Explore the evidence

Start with `cases.jsonl` and join evidence by `case_id`. Keep every case even when there is no matching file. Six cases have images. The policy, wombat and NSW ribbon cases link to AFP and archived posts only. Each case has one verdict regardless of the number of images or readings.

- The [evidence index](afp_black_summer/evidence.jsonl) records nine images, a [Bureau of Meteorology report](https://www.bom.gov.au/climate/mwr/aus/mwr-aus-201911.pdf) and two weather extracts. Each record includes a source URL and SHA-256. Images also have dimensions and a 64-bit horizontal difference hash (`dhash`) for visual comparison. Resolve `image_path` relative to `afp_black_summer/`. The source URLs and `raw_path` fields preserve provenance. The PDF stays in the raw collection.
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

All nine JPEGs are included in [`afp_black_summer/images/`](afp_black_summer/images/) and open offline. Each image link below opens the bundled file. The source links lead to the articles that published the images.

| Evidence image | Credit | Published source |
| --- | --- | --- |
| [Lake Innes tree regrowth](afp_black_summer/images/regrowth/08-abc-lake-innes-source.jpg) | Emma Siossian, ABC Mid North Coast | [ABC News, 27 November 2019](https://www.abc.net.au/news/2019-11-27/wildflower-amid-bushfire-devastation-is-a-symbol-of-hope/11738442) |
| [Waroona zamia palm](afp_black_summer/images/regrowth/09-abc-waroona-source.jpg) | Tim Kramer, supplied to ABC News | [ABC News, 4 February 2016](https://www.abc.net.au/news/2016-02-04/underground-storage-helps-bush-recover-after-fire/7139924) |
| [Green Wattle Creek headline comparison](afp_black_summer/images/doctored-news/02-screenshot-comparison.jpg) | AFP Australia, comparing the altered screenshot with 7NEWS reporting. Photo by Kelly Barnes, AAP. | [AFP Fact Check, 16 January 2020](https://factcheck.afp.com/image-was-doctored-australian-officials-say-bushfire-was-caused-lightning-not-arson) |
| [Green Wattle Creek article text comparison](afp_black_summer/images/doctored-news/03-text-comparison.jpg) | AFP Australia, comparing the altered text with 7NEWS reporting | [AFP Fact Check, 16 January 2020](https://factcheck.afp.com/image-was-doctored-australian-officials-say-bushfire-was-caused-lightning-not-arson) |
| [Firefighter video stills](afp_black_summer/images/firefighters-rainfall/03-video-still-comparison.jpg) | AFP Australia, comparing the shared video with footage from Leongatha Fire Brigade | [AFP Fact Check, 7 January 2020](https://factcheck.afp.com/video-was-filmed-firefighters-australian-state-new-south-wales-during-bushfires-november-2019) |
| [Koala on Asha, first view](afp_black_summer/images/koala-dog/koala-asha.jpg) | Caters News Agency report | [Yahoo News Australia](https://au.news.yahoo.com/golden-retriever-saved-life-abandoned-baby-koala-002756640.html) |
| [Koala on Asha, second view](afp_black_summer/images/koala-dog/koala-asha-alt.jpg) | Kerry McKinnon | [Bored Panda](https://www.boredpanda.com/golden-retriever-asha-saving-abandoned-baby-koala-kerry-mckinnon/) |
| [Kangaroos in the rain](afp_black_summer/images/kangaroo-rain/kangaroos-davis.jpg) | Charles Davis | [Yahoo News Australia](https://au.news.yahoo.com/the-true-story-behind-this-heartwarming-photo-of-two-kangaroos-celebrating-rain-020210467.html) |
| [Kangaroo at the sanctuary](afp_black_summer/images/kangaroo-hugs/abi-sanctuary.jpg) | Related sanctuary photograph | [Yahoo UK](https://uk.news.yahoo.com/this-adorable-orphaned-kangaroo-starts-every-day-083105407.html) |

The two koala photos and the kangaroos in the rain are reference copies from other publishers. Their exact correspondence to the archived posts remains unverified. The sanctuary photo illustrates a related scene. The [related claim screenshot](https://www.indiatoday.in/fact-check/story/fact-check-touching-image-of-kangaroo-hugging-woman-has-no-relation-to-australian-bush-fires-1634179-2020-01-05) stays on the publisher's site because it includes reader comments.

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

### Prepare the AFP dataset

The nine cases and their images are ready to use. To rebuild them, run the [script](prepare_afp_black_summer.py) with Python 3.10+ and Pillow from the repository root. Choose a new output folder and replace the two input paths with your local folders.

- `--raw-dir` contains `multimodal-downloads.json` and `AFP Black Summer/` with `source_references.json` and `cases/`.
- `--review-dir` contains `candidates.jsonl` and `images/` for the additional six Black Summer cases.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_afp_black_summer.py --raw-dir ./raw-data --review-dir ./afp-review --output ./afp-rebuilt
```

The script combines the two collections by case ID, skips duplicate cases and unrelated events, copies the photos and pairs hourly weather readings. It writes four JSONL files and an `images/` folder.
