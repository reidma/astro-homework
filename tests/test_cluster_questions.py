"""Tests for the hr_diagram_clusters question type.

Statements are written about clusters by name, in {curly brace} placeholders;
each version assigns random letters and symbols to a random selection of
clusters, and the same assignment labels the diagram and the statements.
"""

import random
import warnings

import pytest

from astro_homework.question_types import (
    extract_cluster_references,
    hr_diagram_clusters_question,
    substitute_cluster_letters,
)

TRUE_STATEMENTS = [
    "Cluster {hyades} is older than cluster {pleiades}",
    "Cluster {ngc3293} still contains luminous blue main-sequence stars",
    "The main sequence of cluster {47tuc} has lost its most massive stars",
]
FALSE_STATEMENTS = [
    "Cluster {pleiades} is older than cluster {hyades}",
    "Cluster {ngc3293} is the same age as cluster {47tuc}",
    "Cluster {ngc3293} has already lost all of its massive main-sequence stars",
    "Cluster {47tuc} is younger than cluster {ruprecht147}",
    "Cluster {pleiades} contains no main-sequence stars",
]
STEM = "Which of the following statements is true?"
FAST_DIAGRAM = {"dpi": 40}


def generate(tmp_path, num_clusters_shown=4, cluster_preview=False, versions=2):
    random.seed(21)
    return hr_diagram_clusters_question(1, STEM, versions, True, num_clusters_shown,
                                        TRUE_STATEMENTS, FALSE_STATEMENTS, 1, False,
                                        FAST_DIAGRAM, str(tmp_path), cluster_preview)


# --- placeholder handling ---

def test_extract_cluster_references():
    assert extract_cluster_references("Cluster {hyades} is older than cluster {pleiades}") == \
        ["hyades", "pleiades"]
    assert extract_cluster_references("No placeholders here") == []

def test_substitute_cluster_letters():
    text = substitute_cluster_letters("Cluster {hyades} is older than cluster {pleiades}",
                                      {"hyades": "B", "pleiades": "A"})
    assert text == "Cluster B is older than cluster A"


# --- full generation ---

def test_statements_come_out_in_letters_with_no_braces(tmp_path):
    versions = generate(tmp_path)
    assert len(versions) == 2
    for version in versions:
        assert "{" not in version and "}" not in version
        assert "Cluster A" in version or "cluster A" in version

def test_images_and_preview_are_created(tmp_path):
    generate(tmp_path, cluster_preview=True)
    previews = list(tmp_path.glob("*_cluster_preview.png"))
    question_images = [f for f in tmp_path.glob("*.png") if "preview" not in f.name]
    assert len(previews) == 1
    assert len(question_images) == 2

def test_no_preview_by_default(tmp_path):
    generate(tmp_path)
    assert list(tmp_path.glob("*_cluster_preview.png")) == []

def test_preview_is_not_referenced_by_the_questions(tmp_path):
    versions = generate(tmp_path, cluster_preview=True)
    for version in versions:
        assert "cluster_preview" not in version


# --- errors ---

def test_unknown_cluster_name_is_an_error(tmp_path):
    with pytest.raises(Exception, match="unknown cluster"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4,
                                     ["Cluster {andromeda} is a galaxy"], FALSE_STATEMENTS,
                                     1, False, {}, str(tmp_path))

def test_statements_needing_too_many_clusters_is_a_clear_error(tmp_path):
    # Every combination of these statements mentions at least two clusters,
    # so a one-cluster diagram can never satisfy them.
    with pytest.raises(Exception, match="mentions more than num_clusters_shown"):
        hr_diagram_clusters_question(1, STEM, 1, True, 1,
                                     TRUE_STATEMENTS[:1], FALSE_STATEMENTS,
                                     1, False, {}, str(tmp_path))

def test_too_few_statements_is_an_error(tmp_path):
    with pytest.raises(Exception, match="false statements"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4,
                                     TRUE_STATEMENTS, FALSE_STATEMENTS[:2],
                                     1, False, {}, str(tmp_path))

def test_num_clusters_shown_out_of_range_is_an_error(tmp_path):
    with pytest.raises(Exception, match="num_clusters_shown must be between"):
        hr_diagram_clusters_question(1, STEM, 1, True, 6,
                                     TRUE_STATEMENTS, FALSE_STATEMENTS,
                                     1, False, {}, str(tmp_path))

def test_multiple_correct_requires_the_flag(tmp_path):
    with pytest.raises(Exception, match="force_multiple_answer"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4,
                                     TRUE_STATEMENTS, FALSE_STATEMENTS,
                                     2, False, {}, str(tmp_path))
