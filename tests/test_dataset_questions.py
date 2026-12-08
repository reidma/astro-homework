"""Tests for the dataset_question type.

Each version of a dataset question is about a different planetary system from a
table of system properties (one row per planet). The answers come from the table,
either as a computed number or as statements whose truth is decided by rules.

The tests use a small made-up table, tests/fixtures/example_systems.csv, with four
systems:

    system 1: a 0.9 Earth-radius terrestrial planet and a jovian planet seen in only one transit
    system 2: a single terrestrial planet
    system 3: a neptunian, a terrestrial and a superterrestrial planet
    system 4: two terrestrial planets
"""

import json
import os
import random
import shutil

import pytest

from astro_homework.datasets import (
    fill_placeholders,
    parse_table_value,
    read_systems_table,
)
from astro_homework.main import generate_questions
from astro_homework.question_types import dataset_question

TABLE_FILE = os.path.join(os.path.dirname(__file__), 'fixtures', 'example_systems.csv')
STEM = "Consider the light curve for exoplanet system {star_number}. Which statement is true?"

# Statements chosen so that exactly one is true for every system.
MOST_MASSIVE_STATEMENTS = [
    {"text": "A gas giant", "true_if": "count(planet_type, 'jovian') > 0"},
    {"text": "A Neptune-like planet", "true_if": "count(planet_type, 'jovian') == 0 and count(planet_type, 'neptunian') > 0"},
    {"text": "A rocky planet", "true_if": "count(planet_type, 'terrestrial') == num_planets"},
    {"text": "A brown dwarf", "true_if": "False"},
    {"text": "A white dwarf", "true_if": "False"},
]


@pytest.fixture
def table():
    return read_systems_table(TABLE_FILE, 'star_number')


def generate(table, tmp_path, versions=4, **options):
    random.seed(5)
    return dataset_question(1, options.pop('stem', STEM), versions, False, table,
                            output_image_path=str(tmp_path), **options)


# --- Reading the table ---

def test_values_are_converted_from_text():
    assert parse_table_value('n/a') is None
    assert parse_table_value('True') is True
    assert parse_table_value('7') == 7
    assert parse_table_value('0.5') == 0.5
    assert parse_table_value('jovian') == 'jovian'


def test_system_and_planet_columns_are_told_apart(table):
    system_3 = table['systems'][3]
    assert system_3['mass_msun'] == 1.2
    assert system_3['planet_type'] == ['neptunian', 'terrestrial', 'superterrestrial']
    # A one-planet system still gets a list, so formulas work the same everywhere.
    assert table['systems'][2]['planet_type'] == ['terrestrial']
    assert 'mass_msun' not in table['planet_columns']


def test_unknown_system_id_column_suggests_the_right_one():
    with pytest.raises(Exception, match='Did you mean "star_number"'):
        read_systems_table(TABLE_FILE, 'star_num')


# --- Placeholders ---

def test_placeholders_fill_in_columns_and_formulas(table):
    text = 'System {star_number}, star mass {mass_msun}, largest planet {max(planet_radius_Re)} Earth radii'
    assert fill_placeholders(text, table, 1, STEM) == 'System 1, star mass 1, largest planet 11 Earth radii'


def test_max_skips_missing_values(table):
    assert fill_placeholders('{max(surface_temp_K)}', table, 1, STEM) == '250'


def test_at_smallest_picks_the_planet_by_value_not_table_order(table):
    # In system 3 the innermost planet (0.1 AU) is listed last, with 6 transits.
    assert fill_placeholders('{at_smallest(num_transits_visible, semi_major_axis_AU)}', table, 3, STEM) == '6'
    assert fill_placeholders('{num_transits_visible[0]}', table, 3, STEM) == '4'


def test_at_largest_works_with_text_columns(table):
    assert fill_placeholders('{at_largest(planet_type, planet_radius_Re)}', table, 1, STEM) == 'jovian'
    assert fill_placeholders('{at_largest(planet_type, planet_radius_Re)}', table, 3, STEM) == 'neptunian'


def test_at_smallest_skips_missing_values_in_the_second_column(table):
    # System 1's jovian planet has no surface temperature, so the coldest planet is the terrestrial one.
    assert fill_placeholders('{at_smallest(planet_type, surface_temp_K)}', table, 1, STEM) == 'terrestrial'
    assert fill_placeholders('{at_largest(planet_type, surface_temp_K)}', table, 1, STEM) == 'terrestrial'


def test_at_smallest_needs_two_planet_columns(table):
    with pytest.raises(Exception, match='needs two columns with one value per planet'):
        fill_placeholders('{at_smallest(planet_type, mass_msun)}', table, 1, STEM)


def test_planet_column_cannot_be_a_placeholder(table):
    with pytest.raises(Exception, match='one value per planet'):
        fill_placeholders('{planet_type}', table, 1, STEM)


# --- Numeric answers ---

def test_numeric_answers_come_from_the_table(table, tmp_path):
    questions = generate(table, tmp_path, numeric_answer={"formula": "max(semi_major_axis_AU)", "percent_precision": 10})
    expected = {'1': '5.2', '2': '0.3', '3': '0.8', '4': '0.4'}
    for question in questions:
        system = question.split('exoplanet system ')[1].split('.')[0]
        assert '=   ' + expected[system] + ' +- ' in question


def test_every_version_is_about_a_different_system(table, tmp_path):
    questions = generate(table, tmp_path, numeric_answer={"formula": "num_planets", "percent_precision": 1})
    systems = [question.split('exoplanet system ')[1].split('.')[0] for question in questions]
    assert sorted(systems) == ['1', '2', '3', '4']


def test_numeric_formula_must_give_a_number(table, tmp_path):
    with pytest.raises(Exception, match='should give a single number'):
        generate(table, tmp_path, numeric_answer={"formula": "planet_radius_Re", "percent_precision": 1})


# --- Statements ---

def test_correct_statement_is_marked_correct(table, tmp_path):
    questions = generate(table, tmp_path, statements=MOST_MASSIVE_STATEMENTS)
    expected = {'1': 'A gas giant', '2': 'A rocky planet', '3': 'A Neptune-like planet', '4': 'A rocky planet'}
    for question in questions:
        system = question.split('exoplanet system ')[1].split('.')[0]
        assert '*a) ' + expected[system] in question


def test_use_systems_where_limits_the_systems(table, tmp_path):
    questions = generate(table, tmp_path, versions=2, use_systems_where='num_planets == 2',
                         numeric_answer={"formula": "num_planets", "percent_precision": 1})
    systems = sorted(question.split('exoplanet system ')[1].split('.')[0] for question in questions)
    assert systems == ['1', '4']


def test_false_if_leaves_borderline_statements_out(table, tmp_path):
    # System 2's only planet is exactly 1.0 Earth radii, between the two rules, so
    # the borderline statement must never appear in its version.
    statements = MOST_MASSIVE_STATEMENTS + [
        {"text": "Every planet is smaller than Earth", "true_if": "max(planet_radius_Re) < 0.95", "false_if": "max(planet_radius_Re) > 1.05"}]
    for seed in range(10):
        random.seed(seed)
        questions = dataset_question(1, STEM, 4, False, table, statements=statements, output_image_path=str(tmp_path))
        system_2 = [question for question in questions if 'exoplanet system 2.' in question][0]
        assert 'smaller than Earth' not in system_2


GAS_GIANT_ONLY_STATEMENTS = [{"text": "There is a gas giant", "true_if": "count(planet_type, 'jovian') > 0"}] + MOST_MASSIVE_STATEMENTS[3:] + [
    {"text": "There is a red dwarf", "true_if": "False"}, {"text": "There is a pulsar", "true_if": "False"}]


def test_system_without_enough_statements_is_an_error_even_if_not_needed(table, tmp_path):
    # Only system 1 has a jovian planet, so only it has a true statement. Even
    # though one version could be made from system 1 alone, the other systems'
    # shortfall must stop the run rather than be quietly skipped.
    with pytest.raises(Exception, match=r'these systems fall short: system 2 \(0 true, 5 false\); system 3 \(0 true, 5 false\); system 4'):
        generate(table, tmp_path, versions=1, statements=GAS_GIANT_ONLY_STATEMENTS)


def test_systems_falling_short_can_be_excluded_by_a_rule(table, tmp_path):
    questions = generate(table, tmp_path, versions=1, statements=GAS_GIANT_ONLY_STATEMENTS,
                         use_systems_where="count(planet_type, 'jovian') > 0")
    assert 'exoplanet system 1.' in questions[0]


def test_answer_preview_shows_every_system(table, tmp_path):
    generate(table, tmp_path, statements=MOST_MASSIVE_STATEMENTS, answer_preview=True)
    preview_files = [name for name in os.listdir(tmp_path) if name.endswith('_answer_preview.md')]
    assert len(preview_files) == 1
    with open(os.path.join(tmp_path, preview_files[0])) as preview:
        contents = preview.read()
    assert '| 1 | T | F | F | F | F | 1 | 4 | yes |' in contents
    assert '| 2 | F | F | T | F | F | 1 | 4 | yes |' in contents


# --- Mistakes that must be caught ---

def test_too_many_versions_is_an_error(table, tmp_path):
    with pytest.raises(Exception, match='asks for 5 versions'):
        generate(table, tmp_path, versions=5, numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_misspelled_column_suggests_the_right_one(table, tmp_path):
    statements = [dict(MOST_MASSIVE_STATEMENTS[0], true_if="count(planet_typ, 'jovian') > 0")] + MOST_MASSIVE_STATEMENTS[1:]
    with pytest.raises(Exception, match='Did you mean "planet_type"'):
        generate(table, tmp_path, statements=statements)


def test_rule_that_is_not_true_or_false_is_an_error(table, tmp_path):
    statements = [dict(MOST_MASSIVE_STATEMENTS[0], true_if="max(planet_radius_Re)")] + MOST_MASSIVE_STATEMENTS[1:]
    with pytest.raises(Exception, match='Is a comparison'):
        generate(table, tmp_path, statements=statements)


def test_planet_column_used_alone_as_a_rule_is_an_error(table, tmp_path):
    statements = [dict(MOST_MASSIVE_STATEMENTS[0], true_if="tidally_locked")] + MOST_MASSIVE_STATEMENTS[1:]
    with pytest.raises(Exception, match=r'Use any\(...\)'):
        generate(table, tmp_path, statements=statements)


def test_planet_column_compared_as_a_number_is_an_error(table, tmp_path):
    statements = [dict(MOST_MASSIVE_STATEMENTS[0], true_if="planet_radius_Re > 6")] + MOST_MASSIVE_STATEMENTS[1:]
    with pytest.raises(Exception, match='has one value per planet'):
        generate(table, tmp_path, statements=statements)


def test_statement_both_true_and_false_is_an_error(table, tmp_path):
    statements = [dict(MOST_MASSIVE_STATEMENTS[0], false_if="num_planets > 0")] + MOST_MASSIVE_STATEMENTS[1:]
    with pytest.raises(Exception, match='both true and false for system 1'):
        generate(table, tmp_path, statements=statements)


def test_stem_must_name_the_system(table, tmp_path):
    with pytest.raises(Exception, match='Include the system number'):
        generate(table, tmp_path, stem='Which statement is true?', statements=MOST_MASSIVE_STATEMENTS)


def test_numeric_and_statements_together_is_an_error(table, tmp_path):
    with pytest.raises(Exception, match='exactly one of'):
        generate(table, tmp_path, statements=MOST_MASSIVE_STATEMENTS,
                 numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_num_correct_answers_does_not_apply_to_numeric_answers(table, tmp_path):
    with pytest.raises(Exception, match='"num_correct_answers" does not apply'):
        generate(table, tmp_path, num_correct_answers=1,
                 numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_missing_systems_table_is_an_error(tmp_path):
    with pytest.raises(Exception, match='no "systems_table"'):
        dataset_question(1, STEM, 1, False, None, statements=MOST_MASSIVE_STATEMENTS, output_image_path=str(tmp_path))


# --- The whole program ---

def test_table_path_is_relative_to_the_quiz_file(tmp_path, monkeypatch):
    # The quiz file names the table by a path relative to itself, so the quiz runs
    # correctly from any working directory.
    quiz_directory = tmp_path / 'quiz'
    quiz_directory.mkdir()
    shutil.copy(TABLE_FILE, quiz_directory / 'systems.csv')
    quiz = {
        "quiz_name": "Dataset Test",
        "shuffle_answers": True,
        "systems_table": {"file": "systems.csv", "system_id_column": "star_number"},
        "questions": [{
            "question_type": "dataset_question",
            "stem": STEM,
            "versions_requested": 4,
            "override_duplicate_stem": False,
            "dataset_question": {"statements": MOST_MASSIVE_STATEMENTS},
        }],
    }
    with open(quiz_directory / 'quiz.json', 'w') as quiz_file:
        json.dump(quiz, quiz_file)
    monkeypatch.chdir(tmp_path)
    random.seed(1)
    generate_questions(str(quiz_directory / 'quiz.json'), str(tmp_path / 'output'))
    with open(tmp_path / 'output' / 'Dataset_Test.md') as output_file:
        contents = output_file.read()
    assert contents.count('exoplanet system') == 4


# --- A list of specific systems ---

def systems_in(questions):
    return sorted(int(question.split('exoplanet system ')[1].split('.')[0]) for question in questions)


def test_only_listed_systems_are_used(table, tmp_path):
    questions = generate(table, tmp_path, versions=2, systems=[2, 4],
                         numeric_answer={"formula": "num_planets", "percent_precision": 1})
    assert systems_in(questions) == [2, 4]


def test_fewer_versions_than_listed_systems_picks_among_them(table, tmp_path):
    questions = generate(table, tmp_path, versions=2, systems=[1, 3, 4],
                         numeric_answer={"formula": "num_planets", "percent_precision": 1})
    assert set(systems_in(questions)) <= {1, 3, 4}
    assert len(questions) == 2


def test_more_versions_than_listed_systems_is_an_error(table, tmp_path):
    with pytest.raises(Exception, match='"systems" list has only 2'):
        generate(table, tmp_path, versions=3, systems=[2, 4],
                 numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_unknown_listed_system_is_an_error(table, tmp_path):
    with pytest.raises(Exception, match="includes 9, which is not in the star_number column"):
        generate(table, tmp_path, versions=2, systems=[2, 9],
                 numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_system_number_in_quotes_is_explained(table, tmp_path):
    with pytest.raises(Exception, match='without quotes'):
        generate(table, tmp_path, versions=1, systems=["2"],
                 numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_repeated_listed_system_is_an_error(table, tmp_path):
    with pytest.raises(Exception, match='lists 2 more than once'):
        generate(table, tmp_path, versions=2, systems=[2, 2],
                 numeric_answer={"formula": "num_planets", "percent_precision": 1})


def test_rule_narrows_the_listed_systems(table, tmp_path):
    # Systems 1 and 4 have two planets; system 2 has one, so the rule removes it.
    questions = generate(table, tmp_path, versions=2, systems=[1, 2, 4], use_systems_where='num_planets == 2',
                         numeric_answer={"formula": "num_planets", "percent_precision": 1})
    assert systems_in(questions) == [1, 4]


def write_quiz_file(tmp_path, question):
    shutil.copy(TABLE_FILE, tmp_path / 'systems.csv')
    quiz = {"quiz_name": "Dataset Test", "shuffle_answers": True,
            "systems_table": {"file": "systems.csv", "system_id_column": "star_number"},
            "questions": [question]}
    with open(tmp_path / 'quiz.json', 'w') as quiz_file:
        json.dump(quiz, quiz_file)
    return str(tmp_path / 'quiz.json')


def test_versions_requested_defaults_to_one_per_listed_system(tmp_path):
    quiz_file = write_quiz_file(tmp_path, {
        "question_type": "dataset_question", "stem": STEM, "override_duplicate_stem": False,
        "dataset_question": {"systems": [1, 3, 4], "statements": MOST_MASSIVE_STATEMENTS}})
    random.seed(1)
    generate_questions(quiz_file, str(tmp_path / 'output'))
    with open(tmp_path / 'output' / 'Dataset_Test.md') as output_file:
        contents = output_file.read()
    assert contents.count('exoplanet system') == 3
    for system in (1, 3, 4):
        assert 'exoplanet system ' + str(system) + '.' in contents


def test_versions_requested_is_needed_without_a_list(tmp_path):
    quiz_file = write_quiz_file(tmp_path, {
        "question_type": "dataset_question", "stem": STEM, "override_duplicate_stem": False,
        "dataset_question": {"statements": MOST_MASSIVE_STATEMENTS}})
    with pytest.raises(Exception, match='has no versions_requested'):
        generate_questions(quiz_file, str(tmp_path / 'output'))


# --- Several true statements, and the one_true_per_system check ---

def test_multiple_choice_shows_one_true_statement_even_when_several_are_true(table, tmp_path):
    # Both of the first two statements are true for every system, yet each version
    # must show exactly one of them, as its single correct answer.
    statements = [{"text": "The star has at least one planet", "true_if": "num_planets >= 1"},
                  {"text": "The system has a star", "true_if": "True"}] + MOST_MASSIVE_STATEMENTS[3:] + [
                  {"text": "There is a red dwarf companion", "true_if": "False"},
                  {"text": "There is a pulsar", "true_if": "False"}]
    for question in generate(table, tmp_path, statements=statements):
        shown_true = [text for text in ("The star has at least one planet", "The system has a star") if text in question]
        assert len(shown_true) == 1
        assert '*a) ' + shown_true[0] in question


def test_one_true_per_system_accepts_exclusive_categories(table, tmp_path):
    assert len(generate(table, tmp_path, statements=MOST_MASSIVE_STATEMENTS, one_true_per_system=True)) == 4


def test_one_true_per_system_catches_two_true_statements(table, tmp_path):
    # Forgetting the "no jovian planets" part makes system 1 count as both a gas giant and a rocky system.
    statements = MOST_MASSIVE_STATEMENTS[:2] + [{"text": "A rocky planet", "true_if": "count(planet_type, 'terrestrial') >= 1"}] + MOST_MASSIVE_STATEMENTS[3:]
    with pytest.raises(Exception, match=r'for system 1 more than one statement is true: statement 1 \("A gas giant"\) and statement 3'):
        generate(table, tmp_path, statements=statements, one_true_per_system=True)


def test_one_true_per_system_catches_no_true_statement(table, tmp_path):
    # Without the Neptune-like category, system 3 fits none of the categories.
    statements = [MOST_MASSIVE_STATEMENTS[0]] + MOST_MASSIVE_STATEMENTS[2:] + [{"text": "A comet", "true_if": "False"}]
    with pytest.raises(Exception, match='for system 3 no statement is true'):
        generate(table, tmp_path, statements=statements, one_true_per_system=True)


def test_one_true_per_system_needs_a_single_correct_answer(table, tmp_path):
    with pytest.raises(Exception, match='Set num_correct_answers to 1'):
        generate(table, tmp_path, statements=MOST_MASSIVE_STATEMENTS, one_true_per_system=True,
                 num_correct_answers=2, force_multiple_answer=True)


def test_listed_system_without_enough_distractors_is_an_error(table, tmp_path):
    # Only three statements are ever false, too few for four distractors.
    statements = [{"text": "The system has a star", "true_if": "True"}] + MOST_MASSIVE_STATEMENTS[3:] + [
        {"text": "There is a pulsar", "true_if": "False"}]
    with pytest.raises(Exception, match=r'system 2 \(1 true, 3 false\)'):
        generate(table, tmp_path, versions=2, systems=[2, 4], statements=statements)
