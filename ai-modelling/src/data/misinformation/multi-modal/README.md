# FireFusion multimodal datasets

The prepared files are ready to use. Each line in a JSONL file is one record. Image paths are relative to the JSONL file's folder.

To rebuild a dataset, run its command from this folder with Python 3.10+. Replace the input paths with your local folders and choose a new output folder. For scripts that process images, install Pillow with `python -m pip install Pillow`.

## MediaEval 2015

[MediaEval 2015](https://www.multimediaeval.org/mediaeval2015/verifyingmultimediause/) has 13,670 posts split into [training](mediaeval/train.jsonl), [validation](mediaeval/validation.jsonl) and [test](mediaeval/test.jsonl) sets. Each post pairs `text` with `image_paths`. The `label` describes how the post uses its images (`0` real, `1` fake). Cite [Boididou et al. (2018)](https://doi.org/10.1007/s13735-017-0143-x).

**Does combining text and images improve misinformation detection?**

A genuine photo can be misleading if the caption describes a different event. Compare three models on the same posts to see whether combining the two helps.

| Model | Inputs |
| --- | --- |
| Text only | The post's `text` |
| Image only | The images listed in `image_paths` |
| Multimodal | The text and images from the same post |

1. Keep the supplied splits. Train each model on the training set and choose its decision threshold on the validation set.
2. Predict once per test post, even when it has several images. Use `label` as the target. Keep labels, IDs and filenames out of the model inputs.
3. Report precision, recall and F1 for the fake class. Compare the multimodal F1 with the higher of the text-only and image-only F1 scores. Review cases where adding images corrected a prediction or introduced an error.

**Preparation**

The script cleans posts, skips duplicate IDs and saves images as PNGs. Set `--project-root` to the workspace with the original images and these two local review files under `data/processed/sprint1_review/multimodal-claim-image/`.

- `mediaeval_verified_pairs.jsonl`
- `mediaeval_comparison_splits.jsonl`

```powershell
python prepare_mediaeval.py --project-root ./FireFusion --output ./mediaeval2015-rebuilt
```

## MediaEval 2016

**Does the model work on new posts and images?**

Run all three models on the [1,117 posts with still images](mediaeval2016/test.jsonl) using the thresholds chosen on the 2015 validation set. Keep the models unchanged. Skip the 2016 development set because it repeats 2015 posts.

Report the same metrics for each year separately. Check whether the combined model beats both single-input models on the 2016 posts.

**Preparation**

Extract the [MediaEval 2016 test images](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016/testset) first. The script reads `posts_groundtruth.txt` and `Mediaeval2016_TestSet_Images/` from the test folder and keeps posts with a valid label and a local image.

```powershell
python prepare_mediaeval2016.py --testset ./testset --output ./mediaeval2016-rebuilt
```

## AFP Black Summer case studies

**Can the model spot a photo used out of context?**

Use the [nine AFP fact checks](afp_black_summer/cases.jsonl) for manual review. Match claims to [evidence](afp_black_summer/evidence.jsonl) by `case_id`. Where photos are available, compare the model's explanation for `claim_summary` alone with its explanation after adding the photos. Hide AFP's verdict, evidence summary and comparison screenshots until you review the answers.

One claim says six photos show regrowth after the Black Summer fires. Show the model the two bundled [regrowth photos](afp_black_summer/regrowth_photos.jsonl). Does it ask for dates before accepting the claim? The Waroona palm photo appeared in 2016. Keep these case studies separate from MediaEval scores.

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

The script cleans [CrisisLexT26](https://crisislex.org/data-collections.html) posts and matches them to [ERA5-Land weather from Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) by place and UTC hour.

**Does weather data help assess a claim?**

For weather claims in the [209 posts](nsw_claim_weather/posts.jsonl), compare the model's answer using `text` alone and then with `weather_matches`. Check that the place and hour match the claim. For example, post `390729767609040897` mentions high humidity in Sydney, while the local grid estimate for the posting hour is 29%. Check whether the model flags this discrepancy without declaring the whole post false.

After prediction, join [claim reviews](nsw_claim_weather/claim_reviews.jsonl) by `post_id` and check the [sources](nsw_claim_weather/review_sources.jsonl). The reviews are provisional and apply to specific claims. CrisisLex provides no true/false labels for whole posts, so keep this analysis separate from MediaEval scores.

**Preparation**

The script copies existing reviews for unchanged posts. Set `--raw-dir` to the folder containing both sources.

- `CrisisLexT26/2013_Australia_bushfire/` with the labelled post and timestamp CSV files
- `ERA5-Land/` with `request.json` and `nsw_2013_hourly.json`

```powershell
python prepare_nsw_claim_weather.py --raw-dir ./raw-data --output ./nsw-rebuilt
```
