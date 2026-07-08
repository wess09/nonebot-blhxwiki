from __future__ import annotations

from scripts.generate_ship_labels import Box, detection_score, select_best_detection


def test_select_best_detection_prefers_confidence_over_largest_area():
    image_size = (2048, 1485)
    true_character = Box(898, 511, 1365, 1382, "anime-person", 0.787)
    larger_rigging_box = Box(1329, 153, 2047, 1429, "anime-person", 0.724)

    assert select_best_detection(
        [larger_rigging_box, true_character],
        image_size=image_size,
    ) == true_character


def test_detection_score_penalizes_tiny_render_breaking_box():
    image_size = (2048, 1485)
    normal = Box(898, 511, 1365, 1382, "anime-person", 0.70)
    tiny = Box(1000, 600, 1060, 780, "anime-person", 0.72)

    assert detection_score(tiny, image_size=image_size) < detection_score(
        normal,
        image_size=image_size,
    )
