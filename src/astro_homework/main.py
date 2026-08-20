from io import TextIOWrapper
import json
import sys
import os
from .question_types import static_multiple_choice, multiple_choice_with_variables, ordered_multiple_choice, ranked_list_multiple_choice, multiple_choice_matching, numeric_question, multiple_answer, transit_graph
from .utilities import write_questions_to_file, add_external_link_to_stem

def generate_questions():

    if len(sys.argv) != 3:
        print("Usage: astro-homework <input json file> <output path>")
        sys.exit(1)

    # Read in the JSON file that contains the content of the quiz.
    quiz_JSON_file = open(sys.argv[1])
    quiz_data_from_file = json.load(quiz_JSON_file)
    quiz_JSON_file.close()

    # Read in the .md file containing the quiz description. The name of the file is in the JSON file. 
    # The quiz description will go at the top of each quiz generated.
    quiz_description = ''
    if 'quiz_description_file' in quiz_data_from_file:
        quiz_description_file = open(quiz_data_from_file['quiz_description_file'])
        quiz_description = quiz_description_file.read()
        quiz_description_file.close()

    # Check that the output path exists and if not, create it
    output_path= sys.argv[2]
    if not os.path.exists(output_path):
        os.makedirs(output_path)

    # Check that the image directory exists and if not, create it
    output_image_path = os.path.join(output_path if output_path != '.' else '', 'images/')
    if not os.path.exists(output_image_path):
        os.makedirs(output_image_path)

    # Open the output markdown file for writing
    markdown_output_file: TextIOWrapper = open(str(quiz_data_from_file['quiz_name']).replace(' ', '_') + ".md", "w")
    quiz_title = 'Quiz title: '+ str(quiz_data_from_file['quiz_name']+ '\n')
    markdown_output_file.write(quiz_title)
    if quiz_description:
        quiz_description = 'Quiz description: '+ quiz_description + '\n'
        markdown_output_file.write(quiz_description)

    if quiz_data_from_file['shuffle_answers']:
        markdown_output_file.write('shuffle answers: true')

    # Parse the JSON tree, generating questions as it specifies:
    question_list = quiz_data_from_file['questions']
    for question in question_list:
        # Make an abbreviated version of the stem, preserving only the first ten words:
        abbreviated_stem = ' '.join(question['stem'].split()[:10]) + '...'
        print("-Processing question: " + abbreviated_stem)

        # Add the external link to the stem if it exists. This will ensure that the link appears in the question as it is formatted for text2qti.
        question['stem'] = add_external_link_to_stem(question['stem'], question.get('external_link'))

        if question['question_type'] == 'static_multiple_choice':
            new_questions = static_multiple_choice( question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['static_multiple_choice']['correct_answers'],question['static_multiple_choice']['distractors'],question.get('image'))
        elif question['question_type'] == 'multiple_choice_with_variables':
            new_questions = multiple_choice_with_variables(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['multiple_choice_with_variables']['variables'],question['multiple_choice_with_variables']['correct_answers'],question['multiple_choice_with_variables']['distractors'],question.get('image'))    
        elif question['question_type'] == 'ordered_multiple_choice':
            new_questions = ordered_multiple_choice(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['ordered_multiple_choice']['parameters'],question['ordered_multiple_choice']['correct_answers'],question['ordered_multiple_choice']['distractors'],question.get('image'))
        elif question['question_type'] == 'ranked_list_multiple_choice':
            new_questions = ranked_list_multiple_choice(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],question['ranked_list_multiple_choice']['ranked_list'],question['ranked_list_multiple_choice']['answer_list_length'],question['ranked_list_multiple_choice']['num_correct'],question['ranked_list_multiple_choice']['force_multiple_choice'],question.get('image'))
        elif question['question_type'] == 'multiple_choice_matching':
            new_questions = multiple_choice_matching(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['multiple_choice_matching']['pairs'],question['multiple_choice_matching']['num_correct'],question['multiple_choice_matching']['answer_match_or_mismatch'],question['multiple_choice_matching']['force_multiple_choice'],question.get('image'))
        elif question['question_type'] == 'numeric_question':
            new_questions = numeric_question(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['numeric_question']['formula'],question['numeric_question']['parameters'],question['numeric_question']['percent_precision'],question.get('image'))
        elif question['question_type'] == 'multiple_answer':
            new_questions = multiple_answer(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['multiple_answer']['correct_answers'],question['multiple_answer']['distractors'],question['multiple_answer']['number_correct_options_desired'],\
                question.get('image'))
        elif question['question_type'] == 'transit_graph':        
            new_questions = transit_graph(question.get('points', 1),question['stem'],question['versions_requested'],question['override_duplicate_stem'],\
                question['transit_graph']['planet_parameters'],question['transit_graph']['graph_parameters'],question['transit_graph']['zoom_level'],output_image_path,\
                question['transit_graph'].get('focus_parameter'),question['transit_graph'].get('distractor_multipliers'))
        else:
            raise Exception('Unrecognized question type')
        
    
        
        # Determine whether more than one version of a given question has been
        # requested and therefore whether we need to make a question group
        
        if question['versions_requested'] > 1:
            markdown_output_file.write("\nGROUP\npick: 1\npoints per question: 1\n")
            
        # Write out the last generated questions
        write_questions_to_file(markdown_output_file,new_questions)

        if question['versions_requested'] > 1:
            markdown_output_file.write("\nEND_GROUP\n")
    print("*******************************************************")
    print("Finished processing questions.")    
    markdown_output_file.close()
    print("\nFinished writing questions to file: " + str(markdown_output_file.name))
    print("\n->Run \'text2qti " + str(markdown_output_file.name) + "\' to convert the markdown file to a QTI file that can be imported into your LMS.")


def main():
    generate_questions()


if __name__ == "__main__":
    main()
