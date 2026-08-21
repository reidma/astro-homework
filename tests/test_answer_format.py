"""Tests for the multiple-choice / multiple-answer format logic.

Multiple choice (one correct answer) is the default. Multiple-answer formatting
requires the author to opt in with force_multiple_answer. These tests check
every branch of that decision, including the "all that apply" stem guardrail
firing (and staying quiet) as intended, and the up-front quiz file validation.
"""

import random
import warnings

import numpy as np
import pytest

from astro_homework.main import validate_quiz_file
from astro_homework.question_types import (
    multiple_answer,
    multiple_choice_matching,
    ranked_list_multiple_choice,
    transit_graph,
)

RANKED_LIST = ["a", "b", "c", "d", "e", "f", "g", "h"]
PAIRS = {"Cat": ["feline", "furry"], "Dog": ["canine", "barks"], "Bird": ["feathered", "lays eggs"]}
PLAIN_STEM = "Which of the following lists is correctly ordered?"
ALL_THAT_APPLY_STEM = "Which of the following lists are correctly ordered? Select all that apply."


def make_ranked(num_correct_answers, force_multiple_answer=False, stem=PLAIN_STEM):
    random.seed(1)
    return ranked_list_multiple_choice(1, stem, 2, True, RANKED_LIST, 3,
                                       num_correct_answers, force_multiple_answer)


def assert_no_warnings(caught):
    assert caught == [], [str(w.message) for w in caught]


# --- ranked_list_multiple_choice and the shared format decision ---

def test_single_correct_answer_defaults_to_multiple_choice():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        versions = make_ranked(1)
    assert "*a)" in versions[0]        # multiple choice formatting
    assert "[*]" not in versions[0]    # not multiple answer formatting
    assert_no_warnings(caught)

def test_multiple_correct_without_flag_is_an_error():
    with pytest.raises(Exception, match="force_multiple_answer"):
        make_ranked(2)

def test_multiple_correct_with_flag_formats_as_multiple_answer():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        versions = make_ranked(2, force_multiple_answer=True, stem=ALL_THAT_APPLY_STEM)
    assert "[*]" in versions[0]
    assert "*a)" not in versions[0]
    assert_no_warnings(caught)

def test_forced_multiple_answer_with_one_correct_warns_but_works():
    with pytest.warns(UserWarning, match="only one correct answer"):
        versions = make_ranked(1, force_multiple_answer=True, stem=ALL_THAT_APPLY_STEM)
    assert "[*]" in versions[0]

def test_out_of_range_num_correct_answers_is_an_error():
    with pytest.raises(Exception, match="between 1 and 5"):
        make_ranked(0)
    with pytest.raises(Exception, match="between 1 and 5"):
        make_ranked(6, force_multiple_answer=True)


# --- the "all that apply" stem guardrail ---

def test_guardrail_fires_for_all_that_apply_stem_on_multiple_choice():
    with pytest.warns(UserWarning, match="all that apply"):
        versions = make_ranked(1, stem=ALL_THAT_APPLY_STEM)
    assert "*a)" in versions[0]        # still formatted as multiple choice

def test_guardrail_is_case_insensitive():
    with pytest.warns(UserWarning, match="all that apply"):
        make_ranked(1, stem="Pick the ordered list. SELECT ALL THAT APPLY.")

def test_guardrail_stays_quiet_for_plain_stem():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        make_ranked(1, stem=PLAIN_STEM)
    assert_no_warnings(caught)

def test_guardrail_stays_quiet_for_genuine_multiple_answer():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        make_ranked(2, force_multiple_answer=True, stem=ALL_THAT_APPLY_STEM)
    assert_no_warnings(caught)


# --- multiple_choice_matching uses the same decision ---

def test_matching_single_correct_defaults_to_multiple_choice():
    random.seed(1)
    versions = multiple_choice_matching(1, PLAIN_STEM, 2, True, PAIRS, 1, "mismatch")
    assert "*a)" in versions[0]

def test_matching_multiple_correct_without_flag_is_an_error():
    with pytest.raises(Exception, match="force_multiple_answer"):
        multiple_choice_matching(1, PLAIN_STEM, 1, True, PAIRS, 2, "mismatch")

def test_matching_multiple_correct_with_flag_formats_as_multiple_answer():
    random.seed(1)
    versions = multiple_choice_matching(1, ALL_THAT_APPLY_STEM, 1, True, PAIRS, 2, "mismatch",
                                        force_multiple_answer=True)
    assert "[*]" in versions[0]


# --- the multiple_answer question type ---

def test_multiple_answer_with_one_correct_warns_but_works():
    random.seed(1)
    with pytest.warns(UserWarning, match="only one correct answer"):
        versions = multiple_answer(1, PLAIN_STEM, 2, True,
                                   ["r1", "r2", "r3"], ["w1", "w2", "w3", "w4", "w5"], 1)
    assert versions[0].count("[*]") == 1

def test_multiple_answer_with_all_five_correct_is_allowed():
    random.seed(1)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        versions = multiple_answer(1, ALL_THAT_APPLY_STEM, 2, True,
                                   ["r1", "r2", "r3", "r4", "r5", "r6"], ["w1"], 5)
    assert versions[0].count("[*]") == 5
    assert "[] " not in versions[0]    # no distractors at all
    assert_no_warnings(caught)

def test_multiple_answer_out_of_range_is_an_error():
    with pytest.raises(Exception, match="between 1 and 5"):
        multiple_answer(1, PLAIN_STEM, 1, True, ["r1"], ["w1", "w2", "w3", "w4", "w5"], 0)
    with pytest.raises(Exception, match="between 1 and 5"):
        multiple_answer(1, PLAIN_STEM, 1, True, ["r1"] * 6, [], 6)


# --- up-front quiz file validation ---

def quiz_with(question):
    return {"quiz_name": "t", "shuffle_answers": True, "questions": [question]}

def test_removed_force_multiple_choice_is_caught():
    question = {"question_type": "ranked_list_multiple_choice",
                "ranked_list_multiple_choice": {"force_multiple_choice": False}}
    with pytest.raises(Exception, match="force_multiple_choice.*has been removed"):
        validate_quiz_file(quiz_with(question))

def test_outdated_num_correct_is_caught():
    question = {"question_type": "ranked_list_multiple_choice",
                "ranked_list_multiple_choice": {"num_correct": 1}}
    with pytest.raises(Exception, match="outdated field name"):
        validate_quiz_file(quiz_with(question))

def test_single_answer_types_reject_num_correct_answers():
    question = {"question_type": "static_multiple_choice",
                "static_multiple_choice": {"num_correct_answers": 2}}
    with pytest.raises(Exception, match="exactly one correct answer"):
        validate_quiz_file(quiz_with(question))

def test_single_answer_types_reject_force_multiple_answer():
    question = {"question_type": "transit_graph",
                "transit_graph": {"force_multiple_answer": True}}
    with pytest.raises(Exception, match="exactly one correct answer"):
        validate_quiz_file(quiz_with(question))

def test_multiple_answer_requires_num_correct_answers():
    question = {"question_type": "multiple_answer",
                "multiple_answer": {"correct_answers": [], "distractors": []}}
    with pytest.raises(Exception, match="does not specify num_correct_answers"):
        validate_quiz_file(quiz_with(question))

def test_valid_modern_file_passes_validation():
    question = {"question_type": "ranked_list_multiple_choice",
                "ranked_list_multiple_choice": {"num_correct_answers": 2, "force_multiple_answer": True}}
    validate_quiz_file(quiz_with(question))


# --- transit_graph tagged_correct answer options vs planet count ---

def make_transit(num_planets, tmp_path):
    random.seed(3)
    np.random.seed(3)
    planet_parameters = [{"orbital_period": 1.0 + 0.3 * k,
                          "planet_radius": [0.1 + 0.05 * k, 0.11 + 0.05 * k],
                          "orbital_eccentricity": 0} for k in range(num_planets)]
    planet_parameters[0]["correct"] = True
    return transit_graph(1, "Which of these planets has the largest radius?", 1, True,
                         planet_parameters, {"noise_level": 0.001, "num_points": 200},
                         "multi_transit", str(tmp_path / "images"), "tagged_correct", None)

def test_tagged_correct_with_fewer_than_five_planets_warns(tmp_path):
    with pytest.warns(UserWarning, match="answer\\(s\\) E will not correspond"):
        make_transit(4, tmp_path)

def test_tagged_correct_with_five_planets_stays_quiet(tmp_path):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        make_transit(5, tmp_path)
    assert_no_warnings(caught)
