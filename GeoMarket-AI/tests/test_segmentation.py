import numpy as np
import pytest

from models.computer_vision.segmentation import postprocess, summarise, zone_of


def test_zone_grouping_by_class_name():
    assert zone_of("building") == "built" and zone_of("Skyscraper") == "built"
    assert zone_of("road") == "road" and zone_of("sidewalk") == "road"
    assert zone_of("grass") == "green" and zone_of("river") == "water" and zone_of("sky") == "other"


def test_summary_shares_sum_to_one():
    cm = np.zeros((10, 10), dtype=int)
    cm[:, :3] = 1
    cm[:2, 3:] = 2
    s = summarise(cm, {0: "grass", 1: "building", 2: "road"})
    assert s["classes"] == {"grass": 0.56, "building": 0.3, "road": 0.14}
    assert s["zones"]["built"] == 0.3 and sum(s["zones"].values()) == pytest.approx(1.0)


def test_postprocess_upsamples_logits_to_the_image_size():
    logits = np.zeros((3, 4, 4))
    logits[1, :2, :] = 5  # top half class 1
    logits[2, 2:, :] = 5  # bottom half class 2
    out = postprocess(logits, {0: "grass", 1: "building", 2: "road"}, out_hw=(8, 8))
    assert (out["height"], out["width"]) == (8, 8)
    assert out["classes"] == {"building": 0.5, "road": 0.5}
