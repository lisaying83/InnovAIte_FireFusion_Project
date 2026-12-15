"""Offline checks for the AFP Black Summer evidence package."""
import sys
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "src/data/misinformation/multi-modal"
sys.path.insert(0, str(DATA))
try:
    import prepare_afp_black_summer as afp
finally:
    sys.path.pop(0)


@pytest.fixture
def tables():
    return afp.load(afp.BUNDLED)


def test_bundled_evidence(tables):
    afp.validate(tables)
    assert all("label" not in case for case in tables["cases"])
    assert sum("dhash" in entry for entry in tables["evidence"]) == 5


def test_photo_attributions_stay_with_their_photos(tables):
    # Swapping the two relations preserves the totals but changes the evidence.
    first, second = tables["regrowth_photos"][:2]
    first["relation_to_claimed_event"] = "matches_event"
    second["relation_to_claimed_event"] = "other_event"
    with pytest.raises(ValueError, match="photo attribution"):
        afp.validate(tables)


def test_reject_duplicate_hour(tables):
    tables["weather"][1] = tables["weather"][0]
    with pytest.raises(ValueError, match="hour"):
        afp.validate(tables)


@pytest.mark.parametrize(("model", "reading"), [("era5_land", 0.0), ("era5", None)])
def test_missing_rainfall_is_distinct_from_zero(tables, model, reading):
    tables["weather"][0][model]["precipitation"] = reading
    with pytest.raises(ValueError, match="precipitation"):
        afp.validate(tables)


def test_export_preserves_existing_edits(tmp_path, monkeypatch):
    dest = tmp_path / "export"
    monkeypatch.setattr(sys, "argv", ["prepare_afp_black_summer.py", "--output", str(dest)])
    afp.main()
    for name in afp.FILES:
        file = dest / f"{name}.jsonl"
        assert file.read_bytes() == (afp.BUNDLED / file.name).read_bytes()
    edited = dest / "cases.jsonl"
    edited.write_text("{}\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        afp.main()
    assert edited.read_text(encoding="utf-8") == "{}\n"
