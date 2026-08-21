"""Tests for the hr_diagram region preview (an authoring aid).

When region_preview is enabled, one extra diagram is produced per question,
showing the author's regions with every drawn point on it. It must exist as a
file but never be referenced by the generated question text, because it gives
away the answer.
"""

import random

import pytest

from astro_homework.question_types import hr_diagram_question

DIAGRAM_POINTS = [
    {"teff": [3000, 4500], "lum": [10000, 300000], "correct": True},
    {"teff": [8000, 20000], "lum": [0.0001, 0.01]},
    {"teff": [2600, 3800], "lum": [0.0001, 0.01]},
    {"teff": [5000, 6500], "lum": [0.3, 3]},
    {"teff": [22000, 40000], "lum": [1000, 100000]},
]

# Keep the test fast: skip the star catalogues and render small.
FAST_DIAGRAM = {"show_nearest": False, "show_brightest": False, "show_gaia_sample": False,
                "show_star_groups": False, "dpi": 40}


def generate(tmp_path, region_preview):
    random.seed(7)
    return hr_diagram_question(1, "Which point could be a red supergiant?", 2, True,
                               DIAGRAM_POINTS, "tagged_correct", FAST_DIAGRAM,
                               str(tmp_path), region_preview)


def test_preview_file_is_created_when_requested(tmp_path):
    generate(tmp_path, region_preview=True)
    previews = list(tmp_path.glob("*_region_preview.png"))
    question_images = [f for f in tmp_path.glob("*.png") if "region_preview" not in f.name]
    assert len(previews) == 1
    assert len(question_images) == 2   # one image per version, plus the single preview


def test_no_preview_file_by_default(tmp_path):
    generate(tmp_path, region_preview=False)
    assert list(tmp_path.glob("*_region_preview.png")) == []


def test_preview_is_not_referenced_by_the_questions(tmp_path):
    versions = generate(tmp_path, region_preview=True)
    for version in versions:
        assert "region_preview" not in version
