import argparse
import json
import os
import shutil
import warnings

from .question_types import (
    static_multiple_choice,
    multiple_choice_with_variables,
    ordered_multiple_choice,
    ranked_list_multiple_choice,
    multiple_choice_matching,
    numeric_question,
    multiple_answer,
    transit_graph,
    hr_diagram_question,
    hr_diagram_clusters_question,
    dataset_question,
)
from .datasets import read_systems_table
from .utilities import write_questions_to_file, add_external_link_to_stem


def parse_arguments():
    parser = argparse.ArgumentParser(
        prog="astro-homework",
        description="Generate homework questions from a JSON quiz definition. "
        "The result is a markdown file which text2qti can convert into a "
        "QTI file for import into a learning management system.")
    parser.add_argument("input_json_file",
        help="JSON file defining the quiz and its questions")
    parser.add_argument("output_path",
        help="directory where generated images will be placed (inside an images/ subdirectory)")
    return parser.parse_args()


# Question types that always have exactly one correct answer, so the fields that
# control multiple-answer formatting do not apply to them.
SINGLE_ANSWER_QUESTION_TYPES = ('static_multiple_choice', 'multiple_choice_with_variables',
    'ordered_multiple_choice', 'numeric_question', 'transit_graph', 'hr_diagram')


def validate_quiz_file(quiz_data_from_file):
    # Catch outdated or contradictory fields up front, before any generation starts,
    # so that quiz files fail with clear explanations rather than confusing errors
    # partway through a run.
    for question_number, question in enumerate(quiz_data_from_file['questions'], start=1):
        location = 'Question ' + str(question_number) + ' of this quiz file'
        for value in question.values():
            if isinstance(value, dict):
                # The fields num_correct and number_correct_options_desired were renamed
                # to num_correct_answers in August 2026.
                for outdated_name in ('num_correct', 'number_correct_options_desired'):
                    if outdated_name in value:
                        raise Exception(location + ' uses the outdated field name "'
                            + outdated_name + '", which has been renamed to "num_correct_answers". '
                            + 'Please update the quiz file before continuing.')
                # force_multiple_choice was removed in August 2026, when multiple choice
                # became the default format for questions with one correct answer.
                if 'force_multiple_choice' in value:
                    raise Exception(location + ' uses "force_multiple_choice", which has been removed. '
                        + 'Multiple choice is now the default format whenever num_correct_answers is 1 (or is omitted), so delete this field. '
                        + 'For a question with more than one correct answer, set "force_multiple_answer": true instead, which formats the question as multiple answer. '
                        + 'Please update the quiz file before continuing.')
        question_type = question.get('question_type')
        if question_type in SINGLE_ANSWER_QUESTION_TYPES and question_type in question:
            for inapplicable_name in ('num_correct_answers', 'force_multiple_answer'):
                if inapplicable_name in question[question_type]:
                    raise Exception(location + ' is a ' + question_type + ' question, which always has exactly one correct answer, '
                        + 'so "' + inapplicable_name + '" does not apply to it and should be removed. '
                        + 'For a question with multiple correct answers, use the multiple_answer, ranked_list_multiple_choice, or multiple_choice_matching types.')
        if question_type == 'multiple_answer' and question_type in question and 'num_correct_answers' not in question[question_type]:
            raise Exception(location + ' is a multiple_answer question but does not specify num_correct_answers. Please add it (between 1 and 5).')


def generate_questions(input_json_file, output_path):

    # Read in the JSON file that contains the content of the quiz.
    with open(input_json_file) as quiz_JSON_file:
        quiz_data_from_file = json.load(quiz_JSON_file)

    validate_quiz_file(quiz_data_from_file)

    # Read in the .md file containing the quiz description, if the JSON file names one.
    # The quiz description will go at the top of each quiz generated.
    quiz_description = ''
    if 'quiz_description_file' in quiz_data_from_file:
        with open(quiz_data_from_file['quiz_description_file']) as quiz_description_file:
            quiz_description = quiz_description_file.read()

    # Read in the table of system properties, if the JSON file names one. Dataset
    # questions draw their systems and answers from it. Its path may be given
    # relative to the quiz file, so that a quiz file and its table can sit together.
    systems_table = None
    if 'systems_table' in quiz_data_from_file:
        table_settings = quiz_data_from_file['systems_table']
        for required_name in ('file', 'system_id_column'):
            if required_name not in table_settings:
                raise Exception('The "systems_table" in the quiz file header needs a "' + required_name + '".')
        table_path = os.path.join(os.path.dirname(os.path.abspath(input_json_file)),
                                  os.path.expanduser(table_settings['file']))
        systems_table = read_systems_table(table_path, table_settings['system_id_column'])

    # Check that the output path exists and if not, create it
    if not os.path.exists(output_path):
        os.makedirs(output_path)

    # Automatically generated images go in their own subdirectory, images/generated/,
    # which is cleared at the start of each run so that it only ever contains the
    # images belonging to the most recent run. Nothing outside this subdirectory is
    # ever deleted, so hand-selected images placed in images/ are always safe.
    output_image_path = os.path.join(output_path, 'images', 'generated')
    if os.path.exists(output_image_path):
        shutil.rmtree(output_image_path)
    os.makedirs(output_image_path)

    # The output markdown file is named after the quiz and written to the output path,
    # alongside the images directory. The image references inside it are paths relative
    # to the markdown file itself, so text2qti should be run from the output path.
    markdown_filename = str(quiz_data_from_file['quiz_name']).replace(' ', '_') + '.md'
    markdown_output_location = os.path.join(output_path, markdown_filename)

    # Collect any warnings raised while the questions are generated, so that they can
    # all be shown together at the end of the run instead of getting lost among the
    # progress messages.
    with warnings.catch_warnings(record=True) as caught_warnings:
        warnings.simplefilter("always")
        write_quiz(markdown_output_location, quiz_data_from_file, quiz_description, output_image_path, systems_table)

    print("*******************************************************")
    print("Finished processing questions.")
    print("\nFinished writing questions to file: " + markdown_output_location)
    print("\n->Run 'text2qti " + markdown_filename + "' from the output directory to convert the markdown file to a QTI file that can be imported into your LMS.")

    if caught_warnings:
        print("\n*******************************************************")
        print("WARNINGS - please review these before using the quiz:")
        for caught_warning in caught_warnings:
            print("\n- " + str(caught_warning.message))


def write_quiz(markdown_output_location, quiz_data_from_file, quiz_description, output_image_path, systems_table=None):
    with open(markdown_output_location, 'w') as markdown_output_file:
        markdown_output_file.write('Quiz title: ' + str(quiz_data_from_file['quiz_name']) + '\n')
        if quiz_description:
            markdown_output_file.write('Quiz description: ' + quiz_description + '\n')

        if quiz_data_from_file['shuffle_answers']:
            markdown_output_file.write('shuffle answers: true')

        # Parse the JSON tree, generating questions as it specifies:
        for question in quiz_data_from_file['questions']:
            # Make an abbreviated version of the stem, preserving only the first ten words:
            abbreviated_stem = ' '.join(question['stem'].split()[:10]) + '...'
            print("-Processing question: " + abbreviated_stem)

            # Add the external link to the stem if it exists. This will ensure that the
            # link appears in the question as it is formatted for text2qti.
            question['stem'] = add_external_link_to_stem(question['stem'], question.get('external_link'))

            question_type = question['question_type']
            if question_type == 'static_multiple_choice':
                details = question['static_multiple_choice']
                new_questions = static_multiple_choice(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['correct_answers'], details['distractors'], question.get('image'))
            elif question_type == 'multiple_choice_with_variables':
                details = question['multiple_choice_with_variables']
                new_questions = multiple_choice_with_variables(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['variables'], details['correct_answers'], details['distractors'],
                    question.get('image'))
            elif question_type == 'ordered_multiple_choice':
                details = question['ordered_multiple_choice']
                new_questions = ordered_multiple_choice(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['parameters'], details['correct_answers'], details['distractors'],
                    question.get('image'))
            elif question_type == 'ranked_list_multiple_choice':
                details = question['ranked_list_multiple_choice']
                new_questions = ranked_list_multiple_choice(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['ranked_list'], details['answer_list_length'],
                    details.get('num_correct_answers', 1), details.get('force_multiple_answer', False),
                    question.get('image'))
            elif question_type == 'multiple_choice_matching':
                details = question['multiple_choice_matching']
                new_questions = multiple_choice_matching(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['pairs'], details.get('num_correct_answers', 1), details['answer_match_or_mismatch'],
                    details.get('force_multiple_answer', False), question.get('image'))
            elif question_type == 'numeric_question':
                details = question['numeric_question']
                new_questions = numeric_question(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['formula'], details['parameters'], details['percent_precision'],
                    question.get('image'))
            elif question_type == 'multiple_answer':
                details = question['multiple_answer']
                new_questions = multiple_answer(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['correct_answers'], details['distractors'],
                    details['num_correct_answers'], question.get('image'))
            elif question_type == 'transit_graph':
                details = question['transit_graph']
                new_questions = transit_graph(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['planet_parameters'], details['graph_parameters'], details['zoom_level'],
                    output_image_path, details.get('focus_parameter'), details.get('distractor_multipliers'))
            elif question_type == 'hr_diagram':
                details = question['hr_diagram']
                new_questions = hr_diagram_question(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['diagram_points'], details['question_mode'],
                    details.get('diagram_parameters', {}), output_image_path,
                    details.get('region_preview', False))
            elif question_type == 'hr_diagram_clusters':
                details = question['hr_diagram_clusters']
                new_questions = hr_diagram_clusters_question(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['num_clusters_shown'], details['true_statements'], details['false_statements'],
                    details.get('cluster_rankings', {}),
                    details.get('num_correct_answers', 1), details.get('force_multiple_answer', False),
                    details.get('diagram_parameters', {}), output_image_path,
                    details.get('cluster_preview', False))
            elif question_type == 'dataset_question':
                details = question['dataset_question']
                # When the author lists specific systems, versions_requested may be left
                # out, giving one version per listed system.
                if 'versions_requested' not in question:
                    if 'systems' in details:
                        question['versions_requested'] = len(details['systems'])
                    else:
                        raise Exception('The dataset question "' + abbreviated_stem + '" has no versions_requested. '
                            + 'Add it, or list the systems to use in "systems" to get one version per listed system.')
                new_questions = dataset_question(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    systems_table, details.get('use_systems_where'),
                    details.get('numeric_answer'), details.get('statements'),
                    details.get('num_correct_answers'), details.get('force_multiple_answer', False),
                    output_image_path, details.get('answer_preview', False), details.get('systems'),
                    details.get('one_true_per_system', False))
            else:
                raise Exception('Unrecognized question type')

            # If more than one version of this question was requested, wrap the versions
            # in a question group so that each student sees only one of them.
            if question['versions_requested'] > 1:
                markdown_output_file.write("\nGROUP\npick: 1\npoints per question: 1\n")

            write_questions_to_file(markdown_output_file, new_questions)

            if question['versions_requested'] > 1:
                markdown_output_file.write("\nEND_GROUP\n")


def main():
    arguments = parse_arguments()
    generate_questions(arguments.input_json_file, arguments.output_path)


if __name__ == "__main__":
    main()
