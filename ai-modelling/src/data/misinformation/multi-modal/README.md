# FireFusion multimodal datasets

The prepared files are ready to use. Each line in a JSONL file is one record. Image paths are relative to the JSONL file's folder.

To rebuild a dataset, run its command from this folder with Python 3.10+. Replace the input paths with your local folders and choose a new output folder. For scripts that process images, install Pillow with `python -m pip install Pillow`.

## MediaEval 2015

[MediaEval 2015](https://www.multimediaeval.org/mediaeval2015/verifyingmultimediause/) has 13,670 posts split into [training](mediaeval/train.jsonl), [validation](mediaeval/validation.jsonl) and [test](mediaeval/test.jsonl) sets. Each post pairs `text` with `image_paths`. The `label` describes how the post uses its images (`0` real, `1` fake). Cite [Boididou et al. (2018)](https://doi.org/10.1007/s13735-017-0143-x).

The script cleans posts, skips duplicate IDs and saves images as PNGs. Set `--project-root` to the workspace with the original images and these two local review files under `data/processed/sprint1_review/multimodal-claim-image/`.

- `mediaeval_verified_pairs.jsonl`
- `mediaeval_comparison_splits.jsonl`

```powershell
python prepare_mediaeval.py --project-root ./FireFusion --output ./mediaeval2015-rebuilt
```

## MediaEval 2016

Use the [1,117 posts with still images](mediaeval2016/test.jsonl) for a separate test after choosing your model on the 2015 validation set. Skip the 2016 development set because it repeats 2015 posts.

Extract the [MediaEval 2016 test images](https://github.com/MKLab-ITI/image-verification-corpus/tree/5a3d0c6b2fb491dbcaea0e6ddba4dca0997e9ad5/mediaeval2016/testset) first. The script reads `posts_groundtruth.txt` and `Mediaeval2016_TestSet_Images/` from the test folder and keeps posts with a valid label and a local image.

```powershell
python prepare_mediaeval2016.py --testset ./testset --output ./mediaeval2016-rebuilt
```
