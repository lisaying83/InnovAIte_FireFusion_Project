# FireFusion multimodal datasets

The prepared files are ready to use. Each line in a JSONL file is one record. Image paths are relative to the JSONL file's folder.

To rebuild a dataset, run its command from this folder with Python 3.10+. Replace the input paths with your local folders and choose a new output folder. For scripts that process images, install Pillow with `python -m pip install Pillow`.

## MediaEval 2015

**Does combining text and images improve misinformation detection?** A genuine photo can mislead when its caption links it to the wrong event. [MediaEval 2015](https://www.multimediaeval.org/mediaeval2015/verifyingmultimediause/) provides 13,670 labelled posts to measure how often a model detects misleading image use. Cite [Boididou et al. (2018)](https://doi.org/10.1007/s13735-017-0143-x).

| File | How to use it in the analysis |
| --- | --- |
| [train.jsonl](mediaeval/train.jsonl) | Train three models on the same 10,185 posts using `text` alone, the images in `image_paths` alone, and both together. Use `label` (0 real, 1 fake) to classify how the post uses its images. |
| [validation.jsonl](mediaeval/validation.jsonl) | Use these 1,553 posts to choose each model's settings and decision threshold. |
| [test.jsonl](mediaeval/test.jsonl) | Score each of the 1,932 posts once, even if it has several images. Match predictions by `post_id` to see which errors the combined model fixes or introduces. |
| [image_sources.jsonl](mediaeval/image_sources.jsonl) | Match each path in `image_paths` to `image_path` to trace a misclassified post's images back to their original files. |

Use the supplied splits so related posts stay together. Exclude labels, IDs and filenames from model inputs. Report precision, recall and F1 for the fake class. Check whether the combined model beats both alternatives on F1.

**Preparation**

The script cleans posts, skips duplicate IDs and saves images as PNGs. Set `--project-root` to the workspace with the original images and these two local review files under `data/processed/sprint1_review/multimodal-claim-image/`.

- `mediaeval_verified_pairs.jsonl` supplies post text, labels and original image paths.
- `mediaeval_comparison_splits.jsonl` assigns each `post_id` to a split and a `group_id`.

```powershell
python prepare_mediaeval.py --project-root ./FireFusion --output ./mediaeval2015-rebuilt
```

## MediaEval 2016

**Does the model work on new posts and images?** This external test shows whether combining text and images still helps detect misleading posts on a new dataset. Skip the 2016 development set because it repeats 2015 posts.

| File | How to use it in the analysis |
| --- | --- |
| [test.jsonl](mediaeval2016/test.jsonl) | Run the three 2015 models on 1,117 still-image posts without retraining or changing thresholds. Report the same metrics separately for each year. |
| [image_sources.jsonl](mediaeval2016/image_sources.jsonl) | Match each image by `image_path` to inspect its source and dimensions when investigating errors. |

The posts form 102 groups linked by shared images or captions. Use `group_id` to see whether a few repeated images account for many errors.

**Preparation**

Extract the [MediaEval 2016 test images](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016/testset) first. The script reads `posts_groundtruth.txt` and `Mediaeval2016_TestSet_Images/` from the test folder and keeps posts with a valid label and a local image.

```powershell
python prepare_mediaeval2016.py --testset ./testset --output ./mediaeval2016-rebuilt
```

## AFP Black Summer case studies

**Can the model spot a photo used out of context?** Use these nine Australian fact checks to review how a model explains its decisions. Compare its answer to the claim alone with its answer after adding relevant photos. Keep this manual review separate from MediaEval scores.

| File | How to use it in the analysis |
| --- | --- |
| [cases.jsonl](afp_black_summer/cases.jsonl) | Start with `claim_summary`. After prediction, compare the answer with AFP's `publisher_verdict` and `evidence_summary`. |
| [evidence.jsonl](afp_black_summer/evidence.jsonl) | Match by `case_id` and check each item's `role`. Six cases have images. Withhold comparison screenshots that reveal the answer. |
| [regrowth_photos.jsonl](afp_black_summer/regrowth_photos.jsonl) | Compare each photo's `evidence_year` with the claimed fire season. Two photos have local copies. |
| [weather.jsonl](afp_black_summer/weather.jsonl) | For the firefighters' video, check `era5` rainfall for the date in `filmed_on` using `time_local`. Weather alone cannot establish when a video was filmed. |

For example, one claim attributes all six regrowth photos to Black Summer. Show the two available photos and check whether the model asks for dates before accepting the claim. The Waroona palm photo appeared in 2016.

**Preparation**

The script combines the cases, copies images and pairs hourly weather estimates. It needs two local folders.

- `--raw-dir` contains `multimodal-downloads.json` and `AFP Black Summer/` with `source_references.json` and `cases/`.
- `--review-dir` contains `candidates.jsonl` and `images/`.

```powershell
python prepare_afp_black_summer.py --raw-dir ./raw-data --review-dir ./afp-review --output ./afp-rebuilt
```

### AFP evidence images and sources

See the case records for AFP Fact Check links and the evidence file for image sources and wildlife photo credits. Regrowth photos are by Emma Siossian (ABC) and Tim Kramer. AFP Australia comparisons include 7NEWS, Kelly Barnes (AAP) and Leongatha Fire Brigade. Weather sources include the [Bureau of Meteorology](https://www.bom.gov.au/climate/mwr/aus/mwr-aus-201911.pdf) and [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api).

## NSW bushfire posts and ERA5-Land weather

**Does weather data help assess a claim?** Compare answers to [CrisisLexT26](https://crisislex.org/data-collections.html) posts with and without [ERA5-Land estimates from Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api). Look for cases where local conditions help the model flag a claim for review.

| File | How to use it in the analysis |
| --- | --- |
| [posts.jsonl](nsw_claim_weather/posts.jsonl) | Start with the 209 posts. For weather claims, compare predictions using `text` alone and then with `weather_matches`. |
| [sites.jsonl](nsw_claim_weather/sites.jsonl) | Look up the named `place` to check which weather grid represents it. Springwood and Winmalee share a grid. |
| [weather.jsonl](nsw_claim_weather/weather.jsonl) | Look up temperature, dew point and humidity by `grid_lat`, `grid_lon` and `hour_utc`. Check whether the claim refers to the posting hour or a different time. |
| [claim_reviews.jsonl](nsw_claim_weather/claim_reviews.jsonl) | After prediction, match by `post_id`. Use `review_status` to identify the 49 `no_claim` examples for claim detection. For verification, select the 49 claims where `claim_verdict` is present. |
| [review_sources.jsonl](nsw_claim_weather/review_sources.jsonl) | Match each entry in a review's `source_ids` to `source_id` and check the cited evidence before accepting the verdict. |

For example, post `390729767609040897` mentions high humidity in Sydney. The grid estimate for the posting hour is 29%. Check whether the model flags the discrepancy without declaring the whole post false.

CrisisLex provides no true/false labels for whole posts. The reviews are provisional and apply to specific claims. Leave the 111 unverified claims unresolved and report this analysis separately from MediaEval scores.

**Preparation**

The script copies existing reviews for unchanged posts. Set `--raw-dir` to the folder containing both sources.

- `CrisisLexT26/2013_Australia_bushfire/` with the labelled post and timestamp CSV files
- `ERA5-Land/` with `request.json` and `nsw_2013_hourly.json`

```powershell
python prepare_nsw_claim_weather.py --raw-dir ./raw-data --output ./nsw-rebuilt
```
