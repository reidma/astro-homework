"""Tests for polygon regions on HR diagram questions.

Regions can be rectangles (teff/lum ranges) or arbitrary polygons (a list of
[teff, lum] vertices). All geometry is done in log-log coordinates, matching
how the pretty-hr-diagram library draws polygon edges. These tests cover the
point sampling, the overlap warning across every combination of shapes, and
the validation of malformed regions.
"""

import math
import random
import warnings

import pytest

from astro_homework.question_types import (
    diagram_point_log_shape,
    draw_position_in_region,
    hr_diagram_question,
    point_in_polygon,
    polygons_overlap,
    warn_about_overlapping_regions,
)

# A triangle along the main sequence, roughly: hot/bright, cool/faint corners.
TRIANGLE = [[30000, 100000], [3000, 0.001], [30000, 0.001]]

FAST_DIAGRAM = {"show_nearest": False, "show_brightest": False, "show_gaia_sample": False,
                "show_star_groups": False, "dpi": 40}


# --- sampling ---

def test_sampled_positions_land_inside_the_polygon():
    random.seed(11)
    log_vertices = [(math.log10(t), math.log10(l)) for t, l in TRIANGLE]
    for _ in range(200):
        teff, lum = draw_position_in_region({"region": TRIANGLE}, "stem")
        assert point_in_polygon(math.log10(teff), math.log10(lum), log_vertices)

def test_rectangle_sampling_is_unchanged():
    # Rectangles must keep their original behaviour (the golden test depends on it):
    # teff uniform in its range, lum log-uniform.
    random.seed(5)
    a = (random.uniform(3000, 4000), 10**random.uniform(math.log10(1.0), math.log10(100.0)))
    random.seed(5)
    b = draw_position_in_region({"teff": [3000, 4000], "lum": [1.0, 100.0]}, "stem")
    assert a == b


# --- overlap detection across shape combinations ---

def overlaps(point_a, point_b):
    return polygons_overlap(diagram_point_log_shape(point_a, "s"),
                            diagram_point_log_shape(point_b, "s"))

def test_disjoint_polygon_and_rectangle_do_not_overlap():
    rectangle = {"teff": [4000, 5000], "lum": [1e-4, 1e-3]}
    far_polygon = {"region": [[20000, 1000], [30000, 10000], [25000, 100000]]}
    assert not overlaps(rectangle, far_polygon)

def test_polygon_overlapping_rectangle_is_detected():
    rectangle = {"teff": [4000, 5000], "lum": [0.01, 1.0]}
    crossing_polygon = {"region": [[3000, 0.1], [10000, 0.1], [10000, 0.2]]}
    assert overlaps(rectangle, crossing_polygon)

def test_polygon_containing_rectangle_is_detected():
    # No edges cross, but one shape is entirely inside the other.
    rectangle = {"teff": [4000, 5000], "lum": [0.01, 0.1]}
    surrounding_polygon = {"region": [[3000, 0.001], [10000, 0.001], [10000, 10], [3000, 10]]}
    assert overlaps(rectangle, surrounding_polygon)

def test_touching_polygons_are_detected():
    triangle_a = {"region": [[3000, 1], [5000, 1], [5000, 100]]}
    triangle_b = {"region": [[5000, 1], [8000, 1], [8000, 100]]}   # shares the vertex (5000, 1)
    assert overlaps(triangle_a, triangle_b)

def test_overlap_warning_fires_for_polygons():
    points = [{"region": [[3000, 1], [6000, 1], [6000, 100]]},
              {"teff": [5000, 8000], "lum": [0.5, 2]}]
    with pytest.warns(UserWarning, match="overlap or touch"):
        warn_about_overlapping_regions(points, "test stem")

def test_no_warning_for_separated_shapes():
    points = [{"region": [[3000, 1], [4000, 1], [4000, 10]]},
              {"teff": [8000, 9000], "lum": [100, 1000]}]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        warn_about_overlapping_regions(points, "test stem")
    assert caught == []


# --- a full question generated from polygon regions ---

def test_question_with_polygon_regions_generates(tmp_path):
    random.seed(9)
    diagram_points = [
        {"region": [[2600, 0.003], [4200, 0.25], [4200, 0.025], [2600, 0.0003]], "correct": True},
        {"teff": [5000, 6500], "lum": [0.5, 3]},
        {"region": [[20000, 6000], [40000, 800000], [40000, 110000], [20000, 660]]},
        {"teff": [3500, 4800], "lum": [100, 1000]},
        {"region": [[6000, 0.0003], [25000, 0.03], [25000, 0.003], [6000, 0.00003]]},
    ]
    versions = hr_diagram_question(1, "Which star lives longest?", 2, True, diagram_points,
                                   "tagged_correct", FAST_DIAGRAM, str(tmp_path), True)
    assert len(versions) == 2
    assert len(list(tmp_path.glob("*_region_preview.png"))) == 1


# --- validation ---

def test_polygon_with_too_few_vertices_is_an_error(tmp_path):
    points = [{"region": [[3000, 1], [4000, 1]], "correct": True}] + \
             [{"teff": [5000 + 1000*k, 5500 + 1000*k], "lum": [1, 2]} for k in range(4)]
    with pytest.raises(Exception, match="at least three"):
        hr_diagram_question(1, "stem", 1, True, points, "tagged_correct", {}, str(tmp_path))

def test_point_without_region_or_ranges_is_an_error(tmp_path):
    points = [{"lum": [1, 2], "correct": True}] + \
             [{"teff": [5000 + 1000*k, 5500 + 1000*k], "lum": [1, 2]} for k in range(4)]
    with pytest.raises(Exception, match='either "teff" and "lum"'):
        hr_diagram_question(1, "stem", 1, True, points, "tagged_correct", {}, str(tmp_path))

def test_non_positive_vertex_is_an_error(tmp_path):
    points = [{"region": [[3000, 1], [4000, 1], [4000, -5]], "correct": True}] + \
             [{"teff": [5000 + 1000*k, 5500 + 1000*k], "lum": [1, 2]} for k in range(4)]
    with pytest.raises(Exception, match="positive temperature and luminosity"):
        hr_diagram_question(1, "stem", 1, True, points, "tagged_correct", {}, str(tmp_path))
