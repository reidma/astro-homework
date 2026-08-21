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
)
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


def check_for_outdated_field_names(quiz_data_from_file):
    # The fields num_correct and number_correct_options_desired were renamed to
    # num_correct_answers in August 2026. A quiz file still using the old names
    # would fail later with a confusing KeyError, so stop early with a clear
    # explanation instead.
    outdated_names = ('num_correct', 'number_correct_options_desired')
    for question_number, question in enumerate(quiz_data_from_file['questions'], start=1):
        for value in question.values():
            if isinstance(value, dict):
                for outdated_name in outdated_names:
                    if outdated_name in value:
                        raise Exception('Question ' + str(question_number) + ' of this quiz file uses the outdated field name "'
                            + outdated_name + '", which has been renamed to "num_correct_answers". '
                            + 'Please update the quiz file before continuing.')


def generate_questions(input_json_file, output_path):

    # Read in the JSON file that contains the content of the quiz.
    with open(input_json_file) as quiz_JSON_file:
        quiz_data_from_file = json.load(quiz_JSON_file)

    check_for_outdated_field_names(quiz_data_from_file)

    # Read in the .md file containing the quiz description, if the JSON file names one.
    # The quiz description will go at the top of each quiz generated.
    quiz_description = ''
    if 'quiz_description_file' in quiz_data_from_file:
        with open(quiz_data_from_file['quiz_description_file']) as quiz_description_file:
            quiz_description = quiz_description_file.read()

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
        write_quiz(markdown_output_location, quiz_data_from_file, quiz_description, output_image_path)

    print("*******************************************************")
    print("Finished processing questions.")
    print("\nFinished writing questions to file: " + markdown_output_location)
    print("\n->Run 'text2qti " + markdown_filename + "' from the output directory to convert the markdown file to a QTI file that can be imported into your LMS.")

    if caught_warnings:
        print("\n*******************************************************")
        print("WARNINGS - please review these before using the quiz:")
        for caught_warning in caught_warnings:
            print("\n- " + str(caught_warning.message))


def write_quiz(markdown_output_location, quiz_data_from_file, quiz_description, output_image_path):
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
                    details['ranked_list'], details['answer_list_length'], details['num_correct_answers'],
                    details['force_multiple_choice'], question.get('image'))
            elif question_type == 'multiple_choice_matching':
                details = question['multiple_choice_matching']
                new_questions = multiple_choice_matching(question.get('points', 1), question['stem'],
                    question['versions_requested'], question['override_duplicate_stem'],
                    details['pairs'], details['num_correct_answers'], details['answer_match_or_mismatch'],
                    details['force_multiple_choice'], question.get('image'))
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
                    details.get('diagram_parameters', {}), output_image_path)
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
