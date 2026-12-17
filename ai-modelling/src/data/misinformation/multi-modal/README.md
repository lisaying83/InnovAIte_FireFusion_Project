# FireFusion multimodal misinformation datasets

Use MediaEval 2015 to train and compare models, then use MediaEval 2016 to evaluate how well the selected models generalise to new posts and images. The label applies to the post and its images together. For example, a genuine photograph of an earlier storm can receive the `fake` label when the post presents it as a current event.

The [AFP Black Summer case studies](#afp-black-summer-case-studies) illustrate evidence review for Australian bushfire claims. The [NSW post and weather dataset](#nsw-bushfire-posts-and-era5-land-weather) provides candidates for further review.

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

- The [evidence index](afp_black_summer/evidence.jsonl) records two ABC photos, three AFP comparison images, a [Bureau of Meteorology report](https://www.bom.gov.au/climate/mwr/aus/mwr-aus-201911.pdf) and two weather extracts. Each record includes a source URL and SHA-256. Images also have dimensions and a 64-bit horizontal difference hash (`dhash`) for visual comparison. The images and PDF stay local. Resolve `raw_path` under the source collection's `AFP Black Summer` directory.
- The [six photo references](afp_black_summer/regrowth_photos.jsonl) preserve the order in the regrowth post. Match `evidence_url` to `article_url` in the evidence index to locate the two available source photos, numbers 2 and 3.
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

### Verify or rebuild the AFP tables

The [preparation script](prepare_afp_black_summer.py) uses Python 3.10+ and Pillow. Run the first command to validate the bundled tables offline. The second rebuilds them from the raw collection, verifying the original file hashes. Replace `./raw-data` with the directory containing `multimodal-downloads.json` and `AFP Black Summer/` (including `source_references.json` and `cases/`).

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_afp_black_summer.py
python ai-modelling/src/data/misinformation/multi-modal/prepare_afp_black_summer.py --raw-dir ./raw-data --output ./afp-rebuilt
```

Omit `--output` when rebuilding to compare against the bundled records. An existing destination must contain matching records. No source media is downloaded or copied.

## NSW bushfire posts and ERA5-Land weather

Use this collection to find claims for manual review. It pairs **209 CrisisLexT26 posts with 223 place mentions** during the 2013 NSW bushfires. A place mention may refer to another day, a forecast, or an area wider than the model grid. Check the claim's actual time and location before using weather as evidence.

CrisisLex annotators classified source, information type and informativeness. They did not assess factual accuracy. The original `veracity` field stays `null`. A separate [claim review](#nsw-claim-review) records provisional findings against external evidence.

| File | Contents |
| --- | --- |
| [posts.jsonl](nsw_claim_weather/posts.jsonl) | One row per string `post_id`, with cleaned text, UTC posting time, three CrisisLex annotations and a list of `weather_matches`. |
| [sites.jsonl](nsw_claim_weather/sites.jsonl) | Requested coordinates and returned grid centres for Katoomba, Lithgow, Penrith, Springwood, Sydney and Winmalee. |
| [weather.jsonl](nsw_claim_weather/weather.jsonl) | 552 consecutive UTC hours for each of five grids, from 12 October through 3 November 2013. Values are 2 m temperature and dew point in °C and relative humidity in percent. |
| [claim_reviews.jsonl](nsw_claim_weather/claim_reviews.jsonl) | One assessment per `post_id`, with the claim checked, verdict, reasoning and source IDs. |
| [review_sources.jsonl](nsw_claim_weather/review_sources.jsonl) | Publisher, reference description and URL for each `source_id`. Some entries point to different sections of one publication. |

### How the matches work

1. Join the 1,199 labelled posts to their timestamps by ID. Decode HTML entities, remove links and leading retweet headers, mask handles and email addresses, and collapse whitespace.
2. Match each place once per post as a whole word, ignoring case. For example, `#Sydney` matches and `#SydneyFires` does not. The scope review excluded nine of the 218 original matches, including job adverts and sports posts. The preparation script keeps those IDs out of rebuilds. The remaining posts retain their original informativeness labels, including seven marked `Not related`.
3. Use the UTC hour containing the post and the grid for the named place. Fourteen posts mention two places. Springwood and Winmalee share a grid, so two mentions can point to the same estimate. The 223 matches use 143 distinct grid-hour combinations.

For example, this selects 37 informative caution and advice posts for review. Read the text before deciding whether a warning makes a weather claim. A fire ban announced today for tomorrow needs evidence for tomorrow.

```python
import json
from pathlib import Path

folder = Path("ai-modelling/src/data/misinformation/multi-modal/nsw_claim_weather")
with (folder / "posts.jsonl").open(encoding="utf-8") as stream:
    candidates = [
        post for post in map(json.loads, stream)
        if post["informativeness"] == "Related and informative"
        and post["information_type"] == "Caution and advice"
    ]

print(len(candidates), candidates[0]["text"])
for match in candidates[0]["weather_matches"]:
    print(match["place"], match["hour_utc"], match["temperature_2m_c"])
```

### NSW claim review

The review covers the text of 209 posts as of 17 December 2026. Original images, deleted links and individual experiences could not be authenticated. The review uses Sydney local dates (AEDT, UTC+11) and distinguishes information available at posting time from later updates. For example, an initial damage assessment can be accurate as reported even if the final total changes.

| Review status | Posts | How to read the result |
| --- | ---: | --- |
| `supported` | 45 | The evidence supports the stated claim. These posts cover 30 groups of related claims. |
| `mixed` | 3 | The post combines a disputed assertion with supported information. |
| `partial` | 1 | One interpretation conflicts with the official record. Other assertions remain unresolved. |
| `unverified` | 111 | The sources are insufficient for the specific time, place, attribution, image or full statement. |
| `no_claim` | 49 | No clear assertion to check, for example a question or expression of sympathy. |

**Claim detection.** Keep all 209 posts to check whether a model recognises a claim. The 49 `no_claim` posts are negative examples for this task. The other 160 contain a claim for review.

**Claim verification.** Filter on `claim_verdict is not None` in Python. This excludes the 49 `no_claim` and 111 `unverified` posts. The 49 remaining verdicts apply only to the proposition in `claim`. There are 45 supported claims and four contradicted portions of posts. All verdicts need independent human review before use as evaluation labels.

The four disagreements warrant particular attention.

- **Humidity** — The [Bureau of Meteorology briefing](https://www.bom.gov.au/water/newEvents/presentations/presentations/national_climate_water_briefing_oct2013.pdf#page=14) describes exceptionally dry conditions on 17 October. The heat and wind claims are consistent with the reports.
- **Temperature record** — The [official Sydney record](https://www.bom.gov.au/climate/current/annual/nsw/archive/2013.sydney.shtml) conflicts with the claim that 48 °C in 1908 was the city record. An unofficial George Street reading remains unresolved.
- **Fire size** — Interpreting “largest” as area burned, the [NSW figures](https://www.rfs.nsw.gov.au/__data/assets/pdf_file/0008/28286/NSW-RFS-Annual-Report-2013-14-Introduction.pdf#page=5) fall below [Victoria's 2006–07 Great Divide fires](https://www.ffm.vic.gov.au/history-and-incidents/past-bushfires). The post does not define its metric.
- **Fire width** — An [RFS expert's explanation, reproduced in a 2013 newsletter](https://files.scriptum.cz/scriptum/vestnik-sokol-sydney/vestnik-sokol-sydney_2013_06_txt.pdf#page=27), identifies 300 km as the perimeter. The [state of emergency](https://naturalhazards.com.au/crc-collection/downloads/nsw_rfs_october_2013_fires_report_part_1_final_version.pdf#page=51) was real.

**Evaluation limits.** No post was established as wholly false. Do not convert mixed or unverified rows into false examples. These records cannot support a reliable binary post-level misinformation score. For exploratory claim analysis, count repeats within each `claim_group` together and keep related examples in one split. Reserve review text, verdicts, groups and references for auditing. Keep these findings separate from MediaEval scores.

### Verify or rebuild the NSW dataset

The [preparation script](prepare_nsw_claim_weather.py) uses only the Python 3.10+ standard library. The first command checks the five tables offline, including review coverage, source references and fingerprints of the reviewed post IDs, dates and texts. The second rebuilds posts, sites and weather from raw inputs and carries over the two curated review tables. Both commands check consistency only. They do not fetch articles or independently verify the judgements.

```powershell
python ai-modelling/src/data/misinformation/multi-modal/prepare_nsw_claim_weather.py
python ai-modelling/src/data/misinformation/multi-modal/prepare_nsw_claim_weather.py --raw-dir ./raw-data --output ./nsw-rebuilt
```

Replace `./raw-data` with the directory containing both source folders.

- `CrisisLexT26/2013_Australia_bushfire/` contains `2013_Australia_bushfire-tweets_labeled.csv` and `2013_Australia_bushfire-tweetids_entire_period.csv`.
- `ERA5-Land/` contains `request.json` with the ordered site mappings and `nsw_2013_hourly.json` with the [archived weather query](https://archive-api.open-meteo.com/v1/archive?latitude=-33.48,-33.70,-33.71,-33.75,-33.87,-33.67&longitude=150.15,150.56,150.31,150.69,151.21,150.61&start_date=2013-10-12&end_date=2013-11-03&hourly=temperature_2m,dew_point_2m,relative_humidity_2m&models=era5_land&timezone=GMT&elevation=nan,nan,nan,nan,nan,nan) response.

Use `--raw-dir` alone to compare a rebuild with the bundled records or `--output` alone to export a copy. The script refuses to overwrite different records.

**Sources**

[Olteanu, Vieweg and Castillo (2015), CrisisLexT26](https://crisislex.org/data-collections.html), *What to Expect When the Unexpected Happens: Social Media Communications Across Crises*. Weather estimates come from ECMWF ERA5-Land via the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api). Grid coordinates are rounded to one decimal place to match the site mappings.
