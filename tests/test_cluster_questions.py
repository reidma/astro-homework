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
                                        TRUE_STATEMENTS, FALSE_STATEMENTS, {}, 1, False,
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
                                     {}, 1, False, {}, str(tmp_path))

def test_statements_needing_too_many_clusters_is_a_clear_error(tmp_path):
    # Every combination of these statements mentions at least two clusters,
    # so a one-cluster diagram can never satisfy them.
    with pytest.raises(Exception, match="mentions more than num_clusters_shown"):
        hr_diagram_clusters_question(1, STEM, 1, True, 1,
                                     TRUE_STATEMENTS[:1], FALSE_STATEMENTS,
                                     {}, 1, False, {}, str(tmp_path))

def test_too_few_statements_is_an_error(tmp_path):
    with pytest.raises(Exception, match="false statements"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4,
                                     TRUE_STATEMENTS, FALSE_STATEMENTS[:2],
                                     {}, 1, False, {}, str(tmp_path))

def test_num_clusters_shown_out_of_range_is_an_error(tmp_path):
    with pytest.raises(Exception, match="num_clusters_shown must be between"):
        hr_diagram_clusters_question(1, STEM, 1, True, 6,
                                     TRUE_STATEMENTS, FALSE_STATEMENTS,
                                     {}, 1, False, {}, str(tmp_path))

def test_multiple_correct_requires_the_flag(tmp_path):
    with pytest.raises(Exception, match="force_multiple_answer"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4,
                                     TRUE_STATEMENTS, FALSE_STATEMENTS,
                                     {}, 2, False, {}, str(tmp_path))


# --- comparison templates and rankings ---

AGE_RANKING = {"age": ["ngc3293", "pleiades", "hyades", "ruprecht147", "47tuc"]}
PAIR_TRUE = [{"ranking": "age", "text": "Cluster {later} is older than cluster {earlier}"}]
PAIR_FALSE = [
    {"ranking": "age", "text": "Cluster {earlier} is older than cluster {later}"},
    {"ranking": "age", "text": "Cluster {earlier} is the same age as cluster {later}"},
    {"ranking": "age", "text": "Cluster {earlier} formed after cluster {later}"},
    {"ranking": "age", "text": "The main-sequence turnoff of cluster {earlier} lies at a lower luminosity than that of cluster {later}"},
]

def test_template_instantiation_respects_ranking_order():
    from astro_homework.question_types import instantiate_cluster_statement
    ranking_pairs = {"age": ("pleiades", "ruprecht147")}
    text = instantiate_cluster_statement(
        {"ranking": "age", "text": "Cluster {later} is older than cluster {earlier}"}, ranking_pairs)
    assert text == "Cluster {ruprecht147} is older than cluster {pleiades}"

def test_pure_template_pair_question_generates(tmp_path):
    # With every statement a template on one ranking, a version needs only the two
    # clusters of that ranking's drawn pair, so a two-cluster diagram always works.
    random.seed(31)
    versions = hr_diagram_clusters_question(1, STEM, 3, True, 2,
                                            PAIR_TRUE, PAIR_FALSE, AGE_RANKING, 1, False,
                                            FAST_DIAGRAM, str(tmp_path))
    assert len(versions) == 3
    for version in versions:
        assert "{" not in version and "}" not in version
        # Only the two shown clusters' letters may appear in the statements.
        assert "cluster C" not in version and "Cluster C" not in version

def test_templates_mix_with_literal_statements(tmp_path):
    random.seed(33)
    versions = hr_diagram_clusters_question(1, STEM, 2, True, 4,
                                            TRUE_STATEMENTS + PAIR_TRUE, FALSE_STATEMENTS + PAIR_FALSE,
                                            AGE_RANKING, 1, False, FAST_DIAGRAM, str(tmp_path))
    assert len(versions) == 2
    for version in versions:
        assert "{" not in version and "}" not in version

def test_unknown_ranking_is_an_error(tmp_path):
    bad = [{"ranking": "age_order", "text": "Cluster {later} is older than cluster {earlier}"}]
    with pytest.raises(Exception, match='unknown ranking "age_order"'):
        hr_diagram_clusters_question(1, STEM, 1, True, 4, bad, FALSE_STATEMENTS,
                                     AGE_RANKING, 1, False, {}, str(tmp_path))

def test_ranking_with_unknown_cluster_is_an_error(tmp_path):
    bad_ranking = {"age": ["ngc3293", "pliades"]}
    with pytest.raises(Exception, match='unknown cluster "pliades"'):
        hr_diagram_clusters_question(1, STEM, 1, True, 4, PAIR_TRUE, PAIR_FALSE,
                                     bad_ranking, 1, False, {}, str(tmp_path))

def test_ranking_with_one_cluster_is_an_error(tmp_path):
    with pytest.raises(Exception, match="at least two clusters"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4, PAIR_TRUE, PAIR_FALSE,
                                     {"age": ["hyades"]}, 1, False, {}, str(tmp_path))

def test_template_missing_a_slot_is_an_error(tmp_path):
    bad = [{"ranking": "age", "text": "Cluster {later} is the oldest"}]
    with pytest.raises(Exception, match="both of the slots"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4, bad, PAIR_FALSE,
                                     AGE_RANKING, 1, False, {}, str(tmp_path))

def test_template_with_pinned_cluster_is_an_error(tmp_path):
    bad = [{"ranking": "age", "text": "Cluster {hyades} is older than cluster {earlier}, unlike {later}"}]
    with pytest.raises(Exception, match="mixes the placeholder"):
        hr_diagram_clusters_question(1, STEM, 1, True, 4, bad, PAIR_FALSE,
                                     AGE_RANKING, 1, False, {}, str(tmp_path))

def test_template_missing_fields_is_an_error(tmp_path):
    bad = [{"text": "Cluster {later} is older than cluster {earlier}"}]
    with pytest.raises(Exception, match='needs both a "ranking" and a "text"'):
        hr_diagram_clusters_question(1, STEM, 1, True, 4, bad, PAIR_FALSE,
                                     AGE_RANKING, 1, False, {}, str(tmp_path))
