from pathlib import Path

import pytest

from larpcam.domain.larps import LARPS, QUIRKS, build_prompt


def test_surprise_is_a_random_larp_with_a_quirk():
    edits = {k: v["prompt"] for k, v in LARPS.items() if k != "surprise"}
    for _ in range(50):
        prompt = build_prompt("surprise", "hats")
        assert sum(e in prompt for e in edits.values()) == 1
        assert sum(q in prompt for q in QUIRKS) == 1
        assert "hats" in prompt


@pytest.mark.parametrize("larp_id", LARPS)
def test_every_larp_protects_complexion(larp_id):
    assert "never change anyone's complexion, ethnicity or facial features" in build_prompt(larp_id)


@pytest.mark.parametrize("larp_id", LARPS)
def test_every_larp_has_an_icon(larp_id):
    assert (Path(__file__).parents[2] / "static" / "icons" / f"{larp_id}.svg").exists()


@pytest.mark.parametrize("larp_id", LARPS)
def test_every_larp_looks_like_an_iphone_photo_except_the_photo_shoot(larp_id):
    for _ in range(30 if larp_id == "surprise" else 1):
        prompt = build_prompt(larp_id)
        assert ("unedited iPhone photo" in prompt) != ("85mm" in prompt)
        assert "35mm" not in prompt


def test_business_class_is_a_selfie():
    prompt = build_prompt("business-class")
    assert "from the front camera" in prompt and "main camera" not in prompt
