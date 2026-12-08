import random
import math
import re
import os
import warnings
from .formatting import format_multiple_choice, format_numeric_question, format_multiple_answer
from .datasets import evaluate_for_system, evaluate_rule_for_system, fill_placeholders, format_table_value
from .utilities import add_blank_characters, correct_articles, round_sigfigs, select_random_items_from_list, get_image_filename, warn_if_stem_says_all_that_apply, evaluate_formula
from .make_graphs import generate_transit_graph, generate_hr_question_graph, generate_hr_region_preview, \
    generate_hr_cluster_graph, generate_hr_cluster_preview

# Generous ceiling on candidate-generation attempts, per unique item needed.
# Attempts are cheap, so this is far more than any feasible question requires,
# while still stopping questions whose requested number of versions exceeds
# what their answer pools can actually produce.
MAX_ATTEMPTS_PER_ITEM = 1000

def check_attempt_limit(attempts,num_needed,num_found,stem):
    # Raise an error instead of looping forever when a generation loop cannot
    # find enough unique items (question versions, distractors, matches, etc.)
    if attempts > MAX_ATTEMPTS_PER_ITEM*max(num_needed,1):
        raise Exception('Gave up while generating the question "' + ' '.join(stem.split()[:10]) + '..." after ' \
            + str(attempts) + ' attempts: only ' + str(num_found) + ' of the ' + str(num_needed) \
            + ' unique items needed could be found. The requested number of versions may exceed the number of possible unique combinations of answers and parameters.')

def should_format_as_multiple_answer(num_correct_answers,force_multiple_answer,stem):
    '''Decide whether a question will be formatted as multiple choice (students select
    exactly one answer) or multiple answer (students may select several). Multiple
    choice is the default when there is one correct answer. More than one correct
    answer requires multiple-answer formatting, and the author must confirm that by
    setting force_multiple_answer to true, so that the format of a question is never
    a surprise. Setting force_multiple_answer to true with a single correct answer is
    also allowed: students then see a select-all-that-apply question of which only one
    answer happens to be true, which is a legitimate (harder) style of question, but
    the author is warned in case it was not intentional.'''
    if (num_correct_answers < 1) or (num_correct_answers > 5):
        raise Exception('num_correct_answers must be between 1 and 5, but the question "' \
            + ' '.join(stem.split()[:10]) + '..." has it set to ' + str(num_correct_answers))
    if (num_correct_answers > 1) and not force_multiple_answer:
        raise Exception('The question "' + ' '.join(stem.split()[:10]) + '..." has num_correct_answers = ' \
            + str(num_correct_answers) + ', which requires multiple-answer formatting. Set force_multiple_answer to true to confirm that, or set num_correct_answers to 1 for a multiple choice question.')
    if force_multiple_answer:
        if num_correct_answers == 1:
            warnings.warn('The question "' + ' '.join(stem.split()[:10]) + '..." is formatted as multiple answer but has only one correct answer. '
                + 'Students will not know how many answers to select. This is allowed, but make sure it is intentional and that the stem tells students to select all that apply.')
        return True
    # The question will be multiple choice, so warn if the stem promises otherwise.
    warn_if_stem_says_all_that_apply(stem)
    return False

def multiple_answer(points,stem,num_questions_desired,override_duplicate_stem,correct_options,incorrect_options,num_correct_answers,image=None):
    '''This is a traditional multiple-answer question. It takes a static stem and one or
    more correct answers out of five options. With five correct answers, every option is
    correct; with one, the author is warned, because students will not know how many
    answers they are expected to select.
    '''

    if (num_correct_answers < 1) or (num_correct_answers > 5):
        raise Exception('For a multiple answer question, num_correct_answers must be between 1 and 5')
    if num_correct_answers == 1:
        warnings.warn('The question "' + ' '.join(stem.split()[:10]) + '..." is a multiple answer question with only one correct answer. '
            + 'Students will not know how many answers to select. This is allowed, but make sure it is intentional and that the stem tells students to select all that apply.')

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Calculate the number of possible versions of this question
    unique_answer_sets = math.comb(len(correct_options),num_correct_answers)*math.comb(len(incorrect_options),(5-num_correct_answers))
    if unique_answer_sets < num_questions_desired:
        raise Exception('number of desired questions not possible given number of distractors and solutions')

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)
        # Select the correct answer randomly from among the correct options
        correct_answers = random.sample(correct_options,num_correct_answers)

        # Select the distractors randomly from among the incorrect answers
        distractors = random.sample(incorrect_options,(5-num_correct_answers))
        
        # Produce a list of all of the answers used for this version of the question and 
        # sort them so that they can be compared to previously generated sets
        new_set = correct_answers + distractors
        new_set.sort()

        # If this version of the question isn't a duplicate, use it
        if new_set not in previous_answer_sets:
        
            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem
            
            previous_answer_sets.append(new_set)
            unique_questions_generated.append(format_multiple_answer(\
                str(len(unique_questions_generated)+1),points,stem_with_blanks,correct_answers,distractors,image))
    return unique_questions_generated

def static_multiple_choice(points,stem,num_questions_desired,override_duplicate_stem,correct_options,incorrect_options,image=None):
    '''A traditional multiple choice question: a static stem with one correct answer and
    four distractors. Answers are randomly chosen from user-provided lists of strings.
    If there is only one possible correct answer, there need to be a large number of
    distractors to be able to generate a sufficient number of random variations of the
    question.'''

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Calculate the number of possible versions of this question
    unique_answer_sets = len(correct_options)*math.comb(len(incorrect_options),4)
    if unique_answer_sets < num_questions_desired:
        raise Exception('number of desired questions not possible given number of distractors and solutions')

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)
        # Select the distractors randomly from among the incorrect answers
        distractors = random.sample(incorrect_options,4)
        # Select the correct answer randomly from among the correct options
        correct_answer = [random.choice(correct_options)]

        # Produce a list of all of the answers used for this version of the question and 
        # sort them so that they can be compared to previously generated sets
        new_set = correct_answer + distractors
        new_set.sort()

        # If this version of the question isn't a duplicate, use it
        if new_set not in previous_answer_sets:

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem

            previous_answer_sets.append(new_set)
            unique_questions_generated.append(format_multiple_choice(\
                str(len(unique_questions_generated)+1),points,stem_with_blanks,correct_answer[0],distractors,image))
    return unique_questions_generated

def multiple_choice_with_variables(points,stem,num_questions_desired,override_duplicate_stem,variables,correct_options,incorrect_options,image=None):
    '''A multiple choice question in which the word "variable" acts as a placeholder in
    the stem and the answers. For each version, one variable is drawn from the supplied
    list and substituted wherever the placeholder appears. The correct_options and
    incorrect_options lists must be ordered in the same way as the variables list, so
    that the first set of options corresponds to the first variable, and so on.
    Technically, this is a superset of static multiple choice questions, and could be
    used as such, but I am keeping them separate to ensure that authoring static
    questions is as straightforward as possible.'''

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)
        # Pick a random variable for inclusion in the stem:
        chosen_variable_index = random.choice(range(len(variables)))
        chosen_variable = variables[chosen_variable_index]

        # Substitute the chosen variable into the stem using correct_articles to ensure that the article in front of it is correct:
        subbed_stem = correct_articles(stem,"variable",chosen_variable)

        # Pick the set of correct_options and incorrect_options that correspond to the chosen variable. This assumes that the correct_options and incorrect_options lists are ordered in the same way as the variables list, so that the first set of options corresponds to the first variable, etc.
        locally_correct_options = correct_options[chosen_variable_index]
        locally_incorrect_options = incorrect_options[chosen_variable_index]

        # Replace instances of 'variable' in the correct and incorrect options with the chosen variable, again using correct_articles to ensure that any articles in front of it are correct.

        subbed_correct_options = [correct_articles(answer,"variable",chosen_variable) for answer in locally_correct_options]
        subbed_incorrect_options = [correct_articles(answer,"variable",chosen_variable) for answer in locally_incorrect_options]

        # Select the distractors randomly from among the incorrect answers
        distractors = random.sample(subbed_incorrect_options,4)
        # Select the correct answer randomly from among the correct options
        correct_answer = [random.choice(subbed_correct_options)]

        # Produce a list of all of the answers used for this version of the question and
        # sort them so that they can be compared to previously generated sets.
        # Include the substituted stem, so that versions which differ only by the
        # variable chosen for the stem still count as unique.
        new_set = correct_answer + distractors
        new_set.sort()
        new_set = [subbed_stem] + new_set

        # If this version of the question isn't a duplicate, use it
        if new_set not in previous_answer_sets:

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(subbed_stem,len(unique_questions_generated))
            else:
                stem_with_blanks = subbed_stem

            previous_answer_sets.append(new_set)
            unique_questions_generated.append(format_multiple_choice(\
                str(len(unique_questions_generated)+1),points,stem_with_blanks,correct_answer[0],distractors,image))
    return unique_questions_generated


def ordered_multiple_choice(points,stem,num_questions_desired,override_duplicate_stem,parameters,correct_options,incorrect_options,image=None):
    '''A multiple choice question in which there are variables in either or both of the stem and 
    the answers. Technically, this is a superset of static multiple choice questions, and could be 
    used as such, but I am keeping them separate to ensure that authoring static questions is as 
    straightforward as possible. In this case, the parameter list provided is assumed to be
    sequential. The variable names early_parameter and late_parameter will be automatically substituted
    in both the stem and the answers with a correctly sequenced pair of the parameters'''
    
    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Calculate the number of possible versions of this question
    '''This is a bit tricky to do, because it depends on how many instances of the parameters appear 
    throughout the possible answers, and therefore how many versions of them could be produced. 
    For now, set it to the number that could be produced with a stem containing two variables 
    and answers containing none. '''
    unique_answer_sets = len(correct_options)*math.comb(len(incorrect_options),4)*math.comb(len(parameters),2)


    if unique_answer_sets < num_questions_desired:
        raise Exception('number of desired questions not possible given number of distractors and solutions')

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        # Select the parameters we will use
        parameter_indices = [i for i in range(0,len(parameters))]
        chosen_parameters = sorted(random.sample(parameter_indices,2))
        early_parameter = parameters[chosen_parameters[0]]
        late_parameter = parameters[chosen_parameters[1]]
        
        # Select the distractors randomly from among the incorrect answers
        distractors = random.sample(incorrect_options,4)
        # Select the correct answer randomly from among the correct options
        correct_answer = [random.choice(correct_options)]

        # Go through and replace any instances of early_parameter and late_parameter 
        # in the stem and all of the answers. Correct article mismatches as you go.
        
        subbed_stem = correct_articles(stem,"early_parameter",early_parameter)
        subbed_stem = correct_articles(subbed_stem,"late_parameter",late_parameter)
        
        subbed_correct_answer = [correct_articles(answer,"early_parameter",early_parameter) for answer in correct_answer]
        subbed_correct_answer = [correct_articles(answer,"late_parameter",late_parameter) for answer in subbed_correct_answer]

        subbed_distractors = [correct_articles(distractor,"early_parameter",early_parameter) for distractor in distractors]
        subbed_distractors = [correct_articles(distractor,"late_parameter",late_parameter) for distractor in subbed_distractors]


        # Produce a list of all of the answers used for this version of the question and
        # sort them so that they can be compared to previously generated sets.
        # Include the substituted stem, so that versions which differ only by the
        # parameters chosen for the stem still count as unique.
        new_set = subbed_correct_answer + subbed_distractors
        new_set.sort()
        new_set = [subbed_stem] + new_set

        # If this version of the question isn't a duplicate, use it
        if new_set not in previous_answer_sets:

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(subbed_stem,len(unique_questions_generated))
            else:
                stem_with_blanks = subbed_stem

            previous_answer_sets.append(new_set)
            unique_questions_generated.append(format_multiple_choice(\
                str(len(unique_questions_generated)+1),points,stem_with_blanks,subbed_correct_answer[0],subbed_distractors,image))
    return unique_questions_generated

def ranked_list_multiple_choice(points,stem,num_questions_desired,override_duplicate_stem,ranked_list,list_length,num_correct_answers=1,force_multiple_answer=False,image=None):
    '''A question in which the goal is to determine which answer(s) correctly rank(s)
    a set of options. The author supplies a list of correctly ranked items
    and from those we generate lists of incorrectly ranked items. With one correct
    answer the question is presented as ordinary multiple choice; with more than one
    (confirmed by force_multiple_answer) it is presented as multiple answer.'''

    # Decide up front whether this question will be multiple choice or multiple answer.
    use_multiple_answer = should_format_as_multiple_answer(num_correct_answers,force_multiple_answer,stem)

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Calculate the number of possible versions of this question
    unique_correct_answers = math.comb(len(ranked_list),list_length)
    unique_incorrect_answers = math.perm(len(ranked_list),list_length) - unique_correct_answers
    unique_answer_sets = unique_correct_answers*math.comb(unique_incorrect_answers,4)


    if unique_answer_sets < num_questions_desired:
        raise Exception('number of desired questions not possible given list length for this ranked list question')

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        # Initialize the list we will use to ensure that there are no duplicate options
        # in this instance of a multiple choice question.
        used_answers = []
        distractors = []
        correct_answers = []

        correct_answer_attempts = 0
        while len(correct_answers) < num_correct_answers:
            correct_answer_attempts += 1
            check_attempt_limit(correct_answer_attempts,num_correct_answers,len(correct_answers),stem)
            # Construct the list that will be the correct answer
            correct_list_indices = random.sample(range(len(ranked_list)),list_length)
            correct_list_indices.sort()
            correct_answer = [ranked_list[correct_list_index] for correct_list_index in correct_list_indices]
            correct_answer_string = ', '.join(str(answer) for answer in correct_answer)
            # Add this answer to the list of options being used for this question. 
            # This allows us to make sure that none of the distractors accidentally duplicates 
            # a correct answer.
            if correct_answer_string not in used_answers:
                correct_answers.append(correct_answer_string)
                used_answers.append(correct_answer_string)
        
        # Generate the distractors, ensuring that each is unique
        distractor_attempts = 0
        while len(distractors) < (5 - num_correct_answers):
            distractor_attempts += 1
            check_attempt_limit(distractor_attempts,(5 - num_correct_answers),len(distractors),stem)
            distractor_indices = random.sample(range(len(ranked_list)),list_length)
            # Ensure that the distractor_indices are not in the correct order by putting them in the
            # correct order, then shuffling them and comparing to the original order:
            distractor_indices.sort()
            shuffled_indices = distractor_indices[:]
            shuffle_attempts = 0
            while (shuffled_indices == distractor_indices):
                shuffle_attempts += 1
                if shuffle_attempts > 100:
                    raise Exception('Could not shuffle a ranked list selection of length ' + str(list_length) \
                        + ' into an incorrect order. answer_list_length must be at least 2 so that an incorrect ordering exists.')
                random.shuffle(shuffled_indices)
            distractor_indices = shuffled_indices[:]

            distractor_candidate = [ranked_list[distractor_list_index] for distractor_list_index in distractor_indices]
            distractor_candidate_string = ', '.join(str(answer) for answer in distractor_candidate)
            if distractor_candidate_string not in used_answers:
                distractors.append(distractor_candidate_string)
                used_answers.append(distractor_candidate_string)
       
        used_answers.sort()
        
        # If this version of the question isn't a duplicate, use it
        if used_answers not in previous_answer_sets:

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem

            previous_answer_sets.append(used_answers)

            if use_multiple_answer:
                unique_questions_generated.append(format_multiple_answer(str(len(unique_questions_generated)+1),points,stem_with_blanks,correct_answers,distractors,image))
            else:
                unique_questions_generated.append(format_multiple_choice(str(len(unique_questions_generated)+1),\
                    points,stem_with_blanks,correct_answers[0],distractors,image))

    return unique_questions_generated

def multiple_choice_matching(points,stem,num_questions_desired,override_duplicate_stem,pairs,num_correct_answers,answer_match_or_mismatch,force_multiple_answer=False,image=None):
    '''Given a list of pairs of items, choose the ones that either do or do not match.
    For example, each pair could consist of a geologic eon and an event supposed to have
    occurred during that eon. Students pick the one that is an incorrect pairing.
    Whether the correct answer is a match or a mismatch must be specified. With one
    correct answer the question is presented as ordinary multiple choice; with more
    than one (confirmed by force_multiple_answer) it is presented as multiple answer.'''

    # Decide up front whether this question will be multiple choice or multiple answer.
    use_multiple_answer = should_format_as_multiple_answer(num_correct_answers,force_multiple_answer,stem)

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Calculate the number of possible versions of this question
    unique_matches = 0
    unique_mismatches = 0
    for key in pairs:
        '''In the case that we allow for multiple correct answers, the number of unique questions
        that can be generated is the number of possible correct pairings choose the number of desired correct pairings,
        times the number of possible incorrect pairings choose the number of desired incorrect pairings.'''

        # The number of possible matches is simply equal to the total number of entries in the pairs dict, 
        # because that dict contains only correct pairings
        unique_matches += len(pairs[key])
        
        # For each key, calculate all of the possible incorrect pairings by summing up all the ways this key
        # can be paired with entries from other keys, which are not correct matches.
        pairs_without_this_key = pairs.copy()
        pairs_without_this_key.pop(key)
        for non_matching_key in pairs_without_this_key:
            unique_mismatches += len(pairs_without_this_key[non_matching_key])
        
    # The total possible number of unique sets of answers is equal to the number of matches
    # times the total number of possible mismatches.
    total_possible_answer_combinations = 0
    if answer_match_or_mismatch == "match":
        total_possible_answer_combinations = math.comb(unique_matches,num_correct_answers)*math.comb(unique_mismatches,(5 - num_correct_answers))
    elif answer_match_or_mismatch == "mismatch":
        total_possible_answer_combinations = math.comb(unique_mismatches,num_correct_answers)*math.comb(unique_matches,(5 - num_correct_answers))
        
    if total_possible_answer_combinations < num_questions_desired:
        raise Exception('number of desired questions not possible given number of possible combinations of distractors and solutions')

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        correct_answers = [] # Compile the correct answers
        distractors = [] # Compile the distractors for this instance of the question
        used_answers = [] # Compile all sets of answers used, including both distractors and the correct answer
        matches = [] # Compile the matches for this instance of the question
        mismatches = [] # Compile the mismatches for this instance of the question

        # Determine the number of matches and mismatches needed
        if answer_match_or_mismatch == "match":
            matches_needed = num_correct_answers
            mismatches_needed = 5 - num_correct_answers
        elif answer_match_or_mismatch == "mismatch":
            matches_needed = 5 - num_correct_answers
            mismatches_needed = num_correct_answers
        else:
            raise Exception('Could not calculate necessary number of matches and mismatches for multiple choice matching question. Check JSON file.')
        
        # Choose the pairs of keys and values that will form the basis for the mismatched pairs
        mismatch_attempts = 0
        while len(mismatches) < mismatches_needed:
            mismatch_attempts += 1
            check_attempt_limit(mismatch_attempts,mismatches_needed,len(mismatches),stem)
            # Choose the key that will form the basis for the mismatched pair
            random_mismatch_key_part1 = random.choice(list(pairs.keys()))
            # Now choose a new key that doesn't match the previous one, thereby guaranteeing that we get a mismatched pair
            pairs_only_mismatches = pairs.copy()
            pairs_only_mismatches.pop(random_mismatch_key_part1)
            random_mismatch_key_part2 = random.choice(list(pairs_only_mismatches.keys()))

            candidate_mismatch = [random_mismatch_key_part1,random.choice(pairs_only_mismatches[random_mismatch_key_part2])]
            if candidate_mismatch not in used_answers:
                mismatches.append(candidate_mismatch)
                used_answers.append(candidate_mismatch)

        # Now generate the necessary number of matches. The pairings are chosen randomly, so for each pairing, check that 
        # it hasn't been used before in this question.
        match_attempts = 0
        while len(matches) < (matches_needed):
            match_attempts += 1
            check_attempt_limit(match_attempts,matches_needed,len(matches),stem)
            random_key = random.choice(list(pairs.keys()))
            match_candidate = [random_key,random.choice(pairs[random_key])]
            if match_candidate not in used_answers:
                matches.append(match_candidate)
                used_answers.append(match_candidate)

        used_answers.sort()
    
        # If set of answers aren't a duplicate of a previous version of the question, then use them.
        if used_answers not in previous_answer_sets:

            if answer_match_or_mismatch == "match":
                correct_answers = matches
                distractors = mismatches
            elif answer_match_or_mismatch == "mismatch":
                correct_answers = mismatches
                distractors = matches

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem
            
            correct_answer_strings = []
            for k in range(0,num_correct_answers):
                correct_answer_strings.append(str(correct_answers[k][0])+', '+str(correct_answers[k][1]))

            distractor_strings = []
            for j in range(0,(5-num_correct_answers)):
                distractor_strings.append(str(distractors[j][0])+', '+str(distractors[j][1]))
            
            if use_multiple_answer:
                unique_questions_generated.append(format_multiple_answer(str(len(unique_questions_generated)+1),\
                    points,stem_with_blanks,correct_answer_strings,distractor_strings,image))
            else:
                unique_questions_generated.append(format_multiple_choice(str(len(unique_questions_generated)+1),\
                    points,stem_with_blanks,correct_answer_strings[0],distractor_strings,image))

            # Having chosen all the options for this instance of the question,
            # keep a copy of the ones that were used so we can compare the answers 
            # chosen for subsequent instances and ensure no duplication.
            previous_answer_sets.append(sorted(used_answers))

    return unique_questions_generated

def numeric_question(points,stem,num_questions_desired,override_duplicate_stem,formula,input_parameters,percent_precision,image=None):
    """Note that there is a limitation of Canvas in that the answer to a numerical question 
    must be larger than 1E-4. All values lower than that will be interpreted as zero. So, 
    ensure that appropriate units are chosen such that the answer is larger than 1E-4 and 
    that students are given necessary instructions about how to express their answers."""
    unique_questions_generated = []

    # A list of the stems (with the numbers filled in) used so far. If a newly drawn
    # set of parameters gives a stem we've already used, students would see exactly
    # the same question twice, so we throw it away and draw again.
    previous_stems = []

    # When every parameter is drawn from a range of whole numbers, we can count
    # exactly how many different versions are possible. If that's fewer than the
    # number requested, stop now with a clear explanation. (Ranges of decimal
    # numbers are harder to count because of the rounding, so for those we rely
    # on the attempt limit below to stop us if we can't find enough versions.)
    all_parameters_are_integers = all(
        isinstance(input_parameters[0][i], int) and isinstance(input_parameters[1][i], int)
        for i in range(len(input_parameters[0])))
    if all_parameters_are_integers:
        possible_versions = 1
        for i in range(len(input_parameters[0])):
            possible_versions *= input_parameters[1][i] - input_parameters[0][i] + 1
        if possible_versions < num_questions_desired:
            raise Exception('The question "' + ' '.join(stem.split()[:10]) + '..." asks for ' \
                + str(num_questions_desired) + ' versions, but its whole-number parameter ranges only allow ' \
                + str(possible_versions) + ' different versions. Widen the ranges or request fewer versions.')

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        # Generate the random parameters for this instance of the question
        par = [round(random.randint(input_parameters[0][i], input_parameters[1][i])) 
       if isinstance(input_parameters[0][i], int) and isinstance(input_parameters[1][i], int)
       else round_sigfigs(random.uniform(input_parameters[0][i], input_parameters[1][i]), 3)
       for i in range(len(input_parameters[0]))]
         
        # Now generate the stem that matches these parameters:
        revised_stem = stem
        for j in range(0,len(par)):
            # The (?!\d) means "only if no other digit comes right after". Without it,
            # replacing par1 would also change the start of par10, par11, etc., so a
            # question with eleven or more parameters would show the wrong numbers.
            parameter_name = "par"+str(j)+r"(?!\d)"
            revised_stem  = re.sub(parameter_name,str(par[j]),revised_stem)
        # If this exact question has already been generated, skip it and draw new numbers
        if revised_stem in previous_stems:
            continue
        previous_stems.append(revised_stem)
        # Calculate the correct answer based on the formula supplied in the JSON file
        correct_answer = round_sigfigs(evaluate_formula(formula,par),3)
        answer_precision = correct_answer*percent_precision/100.0
        unique_questions_generated.append(format_numeric_question((len(unique_questions_generated)+1),\
            points,revised_stem,correct_answer,answer_precision,image))

    return unique_questions_generated

def transit_graph(points,stem,num_questions_desired,override_duplicate_stem,planet_parameters,graph_parameters,zoom_level,output_image_path,focus_parameter=None,distractor_multipliers=None):

    # Define standard answers:
    standard_answers = ["A","B","C","D","E"]

    # In tagged_correct mode the answer options always run from A to E, but only the
    # plotted planets are labelled on the graph. Warn if there are fewer planets than
    # answer options, because students will hunt for the missing planets.
    if (focus_parameter == "tagged_correct") and (len(planet_parameters) < len(standard_answers)):
        missing_answers = ', '.join(standard_answers[len(planet_parameters):])
        warnings.warn('The question "' + ' '.join(stem.split()[:10]) + '..." plots only ' + str(len(planet_parameters))
            + ' planets, but its answer options always run from A to E, so answer(s) ' + missing_answers
            + ' will not correspond to any actual planet. This is likely to confuse students, who will look for the missing planet(s). Consider using 5 planets.')

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # Similarly, to support cases where both the stem and the answers are identical from question to question,
    # check that no two sets of planet parameters are the same. This is exceptionally unlikely, but we can check.
    previous_planet_parameters = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Unlike the other question types, we don't try to calculate the number of possible
    # versions up front here. The planet parameters are drawn from continuous ranges, so
    # in practice there is no meaningful limit. If a question really cannot be generated,
    # the attempt limit below will stop it with an error.

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        # Shuffle the order of the planets provided so that the correct one is no longer first.
        # Record the new position of the correct planet.

        original_planet_parameters = planet_parameters
        original_planet_indices = list(range(len(planet_parameters)))
        random.shuffle(original_planet_indices)
        planet_parameters = [planet_parameters[i] for i in original_planet_indices]
        

        '''The user supplies a set of planet parameter ranges which define the bounds within which 
        individual questions will be generated. As we generate each question, we have to choose consistent 
        fixed parameters defining a specific planet. So we go through the list of planet parameters provided
        and, if a range is provided, than we choose a specific value for this instance of the question.'''
        fixed_planet_parameters = [dict() for x in range(len(planet_parameters))]
        for i in range(len(planet_parameters)):
            for planet_parameter_key in planet_parameters[i]:
                if type(planet_parameters[i][planet_parameter_key]) is list:
                    fixed_planet_parameters[i][planet_parameter_key] = random.uniform(planet_parameters[i][planet_parameter_key][0],planet_parameters[i][planet_parameter_key][1])
                else:
                    fixed_planet_parameters[i][planet_parameter_key] = planet_parameters[i][planet_parameter_key]
        fixed_graph_parameters = {}
        for graph_parameter_key in graph_parameters:
            if type(graph_parameters[graph_parameter_key]) is list:
                fixed_graph_parameters[graph_parameter_key] = random.uniform(graph_parameters[graph_parameter_key][0],graph_parameters[graph_parameter_key][1])
            else:
                fixed_graph_parameters[graph_parameter_key] = graph_parameters[graph_parameter_key]

        # Get the name of the image file for the current graph:
        image_string = get_image_filename(stem)
        
        correct_answer = []
        distractors = []
        # Choose the correct option depending on the focus parameter
        if focus_parameter == "num_planets":
            number_of_planets = random.randint(1,len(planet_parameters))
            correct_answer = [number_of_planets]
            distractors = [k for k in range(0,6) if k != correct_answer[0]]
            fixed_planet_parameters = select_random_items_from_list(fixed_planet_parameters,number_of_planets)
        elif focus_parameter == "tagged_correct":
            # Identify the planet which contains the correctness tag
            tagged_correct_index = [k for k, dict in enumerate(fixed_planet_parameters) if "correct" in dict]
            correct_answer = [standard_answers[tagged_correct_index[0]]]
            distractors = [answer for answer in standard_answers if answer != correct_answer[0]]
            random.shuffle(distractors)
        elif distractor_multipliers:
            correct_answer = [round_sigfigs(fixed_planet_parameters[0][focus_parameter],3)]
            # Generate the distractors from the provided parameter and multipliers
            distractors = [round_sigfigs(correct_answer[0]*multiplier,3) for multiplier in distractor_multipliers]

        if correct_answer == []:
            raise Exception('Failed to determine the correct answer for a single planet transit graph. Check specified parameters')
        if distractors == []:
            raise Exception('Failed to set distractors for a single planet transit graph. Check specified parameters')
        

        # Produce a list of all of the answers used for this version of the question and 
        # sort them so that they can be compared to previously generated sets
        new_set = correct_answer + distractors
        new_set.sort()

        # If this version of the question isn't a duplicate, use it. We check for this in two ways:
        # Check whether the set of answers are identical to a set previously used. This is effectively impossible 
        # the way the subroutine is currently written, because the answers are always the same set of letters.
        # But it is theoretically possible, so check for it. Even if all of the answers are identical, 
        # we might still pass the question as long as the planets used are different from those used in previous questions.
        # This would be the case if the question were like "Which of these planets has the largest radius? Choose A, B, C, D, or E."
        if (new_set not in previous_answer_sets) or (fixed_planet_parameters not in previous_planet_parameters):

            # Only add labels if there is more than one planet and the goal of the question isn't 
            # for the student to figure out how many there are.
            if (focus_parameter == "num_planets") or len(planet_parameters) == 1:
                labels = False
            else:
                labels = True

            # Plot the graph for this question
            if not os.path.exists(output_image_path):
                os.makedirs(output_image_path)
            # The graph is saved under the output path, but the markdown file lives in the
            # output path too, so it refers to the image by a path relative to itself.
            image_basename = image_string+'_'+str(len(unique_questions_generated))+'.png'
            image_file = os.path.join(output_image_path,image_basename)
            image_reference = os.path.join('images','generated',image_basename)
            print("Creating image file: ",image_file)
            generate_transit_graph(fixed_planet_parameters,fixed_graph_parameters,zoom_level,labels,image_file)
            
            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem

            previous_answer_sets.append(new_set)
            previous_planet_parameters.append(fixed_planet_parameters)
            unique_questions_generated.append(format_multiple_choice(\
                str(len(unique_questions_generated)+1),points,stem_with_blanks,correct_answer[0],distractors,image_reference))
    return unique_questions_generated

def draw_within_range(value):
    # A diagram point property can be a fixed number or a [low, high] range.
    if isinstance(value,list):
        return random.uniform(min(value),max(value))
    return value

def draw_within_log_range(value):
    # As above, but drawn uniformly in the logarithm, which is appropriate for
    # quantities like luminosity that span many powers of ten. Drawing linearly
    # would bunch the points towards the top of their regions on a log axis.
    if isinstance(value,list):
        low = min(value)
        high = max(value)
        if low <= 0:
            raise Exception('Ranges drawn logarithmically (like luminosity) must be positive')
        return 10**random.uniform(math.log10(low),math.log10(high))
    return value

def as_range(value):
    # A diagram point property can be a fixed number or a [low, high] range;
    # treat fixed values as ranges of zero width.
    if isinstance(value,list):
        return (min(value),max(value))
    return (value,value)

def polygon_log_vertices(region_vertices,stem):
    # The library draws polygon edges as straight lines in log-log space, so all of
    # the geometry here (placing points inside a region, checking for overlaps) is
    # done in the logarithms of temperature and luminosity to match what is drawn.
    for vertex in region_vertices:
        if (vertex[0] <= 0) or (vertex[1] <= 0):
            raise Exception('Region vertices must have positive temperature and luminosity, but the question "' \
                + ' '.join(stem.split()[:10]) + '..." has a vertex at ' + str(tuple(vertex)))
    return [(math.log10(vertex[0]),math.log10(vertex[1])) for vertex in region_vertices]

def diagram_point_log_shape(point,stem):
    # Express a diagram point's region as a polygon in log-log coordinates,
    # whether it was supplied as teff/lum ranges (a rectangle) or as a list of
    # vertices (an arbitrary polygon).
    if 'region' in point:
        return polygon_log_vertices(point['region'],stem)
    teff_range = as_range(point['teff'])
    lum_range = as_range(point['lum'])
    corners = [(teff_range[0],lum_range[0]),(teff_range[1],lum_range[0]),
        (teff_range[1],lum_range[1]),(teff_range[0],lum_range[1])]
    return polygon_log_vertices(corners,stem)

def point_in_polygon(x,y,vertices):
    # The standard ray-casting test: count how many polygon edges a ray from the
    # point crosses. An odd count means the point is inside.
    inside = False
    for k in range(len(vertices)):
        x1, y1 = vertices[k-1]
        x2, y2 = vertices[k]
        if (y1 > y) != (y2 > y):
            x_crossing = x1 + (y - y1)*(x2 - x1)/(y2 - y1)
            if x < x_crossing:
                inside = not inside
    return inside

def orientation(p,q,r):
    # Whether the three points turn counterclockwise (1), clockwise (-1), or are collinear (0).
    cross_product = (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
    if cross_product > 0:
        return 1
    if cross_product < 0:
        return -1
    return 0

def on_segment(p,q,r):
    # Whether r lies on the segment from p to q, given that the three points are collinear.
    return (min(p[0],q[0]) <= r[0] <= max(p[0],q[0])) and (min(p[1],q[1]) <= r[1] <= max(p[1],q[1]))

def segments_intersect(p1,p2,p3,p4):
    # Whether the segment p1-p2 intersects or touches the segment p3-p4.
    o1 = orientation(p1,p2,p3)
    o2 = orientation(p1,p2,p4)
    o3 = orientation(p3,p4,p1)
    o4 = orientation(p3,p4,p2)
    if (o1 != o2) and (o3 != o4):
        return True
    if (o1 == 0) and on_segment(p1,p2,p3):
        return True
    if (o2 == 0) and on_segment(p1,p2,p4):
        return True
    if (o3 == 0) and on_segment(p3,p4,p1):
        return True
    if (o4 == 0) and on_segment(p3,p4,p2):
        return True
    return False

def polygons_overlap(polygon_a,polygon_b):
    # Two polygons overlap (or touch) if any of their edges intersect, or if one
    # lies entirely inside the other.
    for i in range(len(polygon_a)):
        for j in range(len(polygon_b)):
            if segments_intersect(polygon_a[i-1],polygon_a[i],polygon_b[j-1],polygon_b[j]):
                return True
    if point_in_polygon(polygon_a[0][0],polygon_a[0][1],polygon_b):
        return True
    if point_in_polygon(polygon_b[0][0],polygon_b[0][1],polygon_a):
        return True
    return False

def warn_about_overlapping_regions(diagram_points,stem):
    # Two points whose regions overlap, or even just share a boundary, can be drawn
    # in positions that make the question ambiguous: a distractor could land in the
    # same part of the diagram as the correct answer. Warn the author when that is
    # possible.
    shapes = [diagram_point_log_shape(point,stem) for point in diagram_points]
    for i in range(len(shapes)):
        for j in range(i+1,len(shapes)):
            if polygons_overlap(shapes[i],shapes[j]):
                warnings.warn('In the question "' + ' '.join(stem.split()[:10]) + '...", diagram points ' \
                    + str(i+1) + ' and ' + str(j+1) + ' have regions that overlap or touch. ' \
                    + 'This could produce an ambiguous question. Consider separating the regions.')

def draw_position_in_region(point,stem):
    # Choose a random position for a diagram point within its region. Rectangles
    # keep the original behaviour: temperature uniform in its range, luminosity
    # uniform in the logarithm. Polygons are sampled uniformly over their area in
    # log-log space, by drawing from the bounding box until a point lands inside.
    if 'region' in point:
        vertices = polygon_log_vertices(point['region'],stem)
        x_values = [vertex[0] for vertex in vertices]
        y_values = [vertex[1] for vertex in vertices]
        attempts = 0
        while True:
            attempts += 1
            if attempts > 10000:
                raise Exception('Could not place a point inside a polygon region of the question "' \
                    + ' '.join(stem.split()[:10]) + '...". Check that its vertices describe a sensible polygon.')
            x = random.uniform(min(x_values),max(x_values))
            y = random.uniform(min(y_values),max(y_values))
            if point_in_polygon(x,y,vertices):
                return (10**x,10**y)
    return (draw_within_range(point['teff']),draw_within_log_range(point['lum']))

def hr_diagram_question(points,stem,num_questions_desired,override_duplicate_stem,diagram_points,question_mode,diagram_parameters,output_image_path,region_preview=False):
    '''A question about labelled points on a Hertzsprung-Russell diagram, drawn with
    the pretty-hr-diagram library. Each point is placed randomly within an
    author-supplied rectangular region of the diagram, so every version of the
    question looks a little different. In 'tagged_correct' mode, the points are
    labelled A through E on the diagram and the student identifies the one tagged
    "correct" in the quiz file (for example, "Which of the labelled points could be
    a red supergiant?"). In 'descriptor_mismatch' mode, each point also carries a
    descriptor; the answer options pair each label with its descriptor, and the
    student identifies the pairing that is wrong. The author guarantees the
    mismatch by giving the tagged point a region that contradicts its
    descriptor.'''

    standard_answers = ["A","B","C","D","E"]

    # The multiple choice format needs exactly one correct answer and four
    # distractors, so there must be exactly five points on the diagram.
    if len(diagram_points) != len(standard_answers):
        raise Exception('An hr_diagram question needs exactly ' + str(len(standard_answers)) \
            + ' diagram_points, but ' + str(len(diagram_points)) + ' were supplied')

    tagged_points = [point for point in diagram_points if point.get('correct')]
    if len(tagged_points) != 1:
        raise Exception('Exactly one of the diagram_points must be tagged with "correct": true')

    if question_mode == 'descriptor_mismatch':
        for point in diagram_points:
            if 'descriptor' not in point:
                raise Exception('In descriptor_mismatch mode, every diagram point needs a "descriptor"')
    elif question_mode != 'tagged_correct':
        raise Exception('question_mode for an hr_diagram question must be "tagged_correct" or "descriptor_mismatch"')

    # Each point's region is either a rectangle (teff and lum, fixed or [min, max])
    # or an arbitrary polygon (region, a list of [teff, lum] vertices).
    for point in diagram_points:
        if 'region' in point:
            if len(point['region']) < 3:
                raise Exception('A polygon region needs at least three [teff, lum] vertices, but a point of the question "' \
                    + ' '.join(stem.split()[:10]) + '..." has only ' + str(len(point['region'])))
        elif ('teff' not in point) or ('lum' not in point):
            raise Exception('Each diagram point needs either "teff" and "lum" (a rectangular region) or "region" (a list of [teff, lum] vertices)')

    warn_about_overlapping_regions(diagram_points,stem)

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # The answers are often the same letters from version to version, with the real
    # variation living in the diagram, so also keep track of where the points were drawn.
    previous_point_positions = []

    # Collect every position drawn for an accepted version, so that the region
    # preview (if requested) can show the author where all of the dots landed.
    all_drawn_positions = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Generate the requested number of versions of this question
    attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        # Shuffle the order of the points so that the correct answer isn't always the same letter.
        shuffled_points = diagram_points[:]
        random.shuffle(shuffled_points)
        correct_index = [k for k, point in enumerate(shuffled_points) if point.get('correct')][0]

        # Choose a position for each point within its region.
        drawn_positions = [draw_position_in_region(point,stem) for point in shuffled_points]

        # Build the answers for the chosen question mode.
        if question_mode == 'tagged_correct':
            correct_answer = [standard_answers[correct_index]]
            distractors = [answer for answer in standard_answers if answer != correct_answer[0]]
        else:
            pairings = [standard_answers[k] + ': ' + str(shuffled_points[k]['descriptor']) \
                for k in range(len(shuffled_points))]
            correct_answer = [pairings[correct_index]]
            distractors = [pairing for pairing in pairings if pairing != correct_answer[0]]

        # Produce a list of all of the answers used for this version of the question and
        # sort them so that they can be compared to previously generated sets
        new_set = correct_answer + distractors
        new_set.sort()

        # Accept this version if either its answers or its point positions differ from
        # every previous version.
        if (new_set not in previous_answer_sets) or (drawn_positions not in previous_point_positions):

            # Plot the diagram for this question
            if not os.path.exists(output_image_path):
                os.makedirs(output_image_path)
            image_basename = get_image_filename(stem)+'_'+str(len(unique_questions_generated))+'.png'
            image_file = os.path.join(output_image_path,image_basename)
            image_reference = os.path.join('images','generated',image_basename)
            print("Creating image file: ",image_file)
            generate_hr_question_graph(drawn_positions,diagram_parameters,image_file)

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem

            previous_answer_sets.append(new_set)
            previous_point_positions.append(drawn_positions)
            all_drawn_positions.extend(drawn_positions)
            unique_questions_generated.append(format_multiple_choice(\
                str(len(unique_questions_generated)+1),points,stem_with_blanks,correct_answer[0],distractors,image_reference))

    # If requested, draw the authoring-aid preview: the regions the points are drawn
    # from, labelled in the order they appear in the quiz file, with a dot at every
    # position used by any version. This file is for the author's eyes only and is
    # deliberately not referenced by the generated quiz, since it reveals the answer.
    if region_preview:
        labelled_regions = []
        for k, point in enumerate(diagram_points):
            label = str(k+1)
            if 'descriptor' in point:
                label += ': ' + str(point['descriptor'])
            if point.get('correct'):
                label += ' (correct)'
            if 'region' in point:
                labelled_regions.append([tuple(vertex) for vertex in point['region']] + [label])
            else:
                teff_range = as_range(point['teff'])
                lum_range = as_range(point['lum'])
                labelled_regions.append((teff_range[0],teff_range[1],lum_range[0],lum_range[1],label))
        preview_file = os.path.join(output_image_path,get_image_filename(stem)+'_region_preview.png')
        print("Creating region preview (for the author only): ",preview_file)
        generate_hr_region_preview(labelled_regions,all_drawn_positions,diagram_parameters,preview_file)

    return unique_questions_generated

def extract_cluster_references(statement_text):
    # The cluster names inside curly braces, e.g.
    # "Cluster {hyades} is older than cluster {pleiades}" -> ['hyades', 'pleiades']
    return re.findall(r'\{([^{}]+)\}',statement_text)

def substitute_cluster_letters(statement_text,cluster_letters):
    # Replace each {cluster name} placeholder with the letter assigned to that
    # cluster for this version of the question.
    for cluster_name, letter in cluster_letters.items():
        statement_text = statement_text.replace('{' + cluster_name + '}',letter)
    return statement_text

def instantiate_cluster_statement(entry,ranking_pairs):
    # A statement pool entry is either a plain string, used as it is, or a comparison
    # template: a dict with "ranking" and "text". For a template, the {earlier} and
    # {later} slots are filled in with the pair of clusters drawn for that ranking in
    # this version, turning them into ordinary {cluster name} placeholders.
    if not isinstance(entry,dict):
        return entry
    earlier_cluster, later_cluster = ranking_pairs[entry['ranking']]
    statement_text = entry['text'].replace('{earlier}','{' + earlier_cluster + '}')
    return statement_text.replace('{later}','{' + later_cluster + '}')

def hr_diagram_clusters_question(points,stem,num_questions_desired,override_duplicate_stem,num_clusters_shown,true_statements,false_statements,cluster_rankings,num_correct_answers,force_multiple_answer,diagram_parameters,output_image_path,cluster_preview=False):
    '''A question about real star clusters plotted on an HR diagram. The author
    writes true and false statements about the clusters by name, using placeholders
    like {hyades}. Each version of the question shows num_clusters_shown clusters,
    each assigned a random letter (shown in the legend) and a random marker symbol.
    The statements chosen for a version only ever mention clusters that appear on
    its diagram, and the same random assignment that labels the diagram is used to
    substitute the letters into the statements, so the two always agree. Clusters
    that no statement mentions may be added to the diagram as distractors.

    Statement pool entries can also be comparison templates: dicts with "ranking"
    (the name of an entry in cluster_rankings, a list of clusters ascending in some
    property) and "text" using the slots {earlier} and {later}, which are filled in
    with a randomly drawn pair from that ranking, in list order. Each version draws
    one pair per ranking, so all of a version's templates on the same ranking talk
    about the same pair of clusters.

    One caution the code cannot check: a statement's truth must depend only on the
    clusters it names, never on what else is drawn. "Cluster {hyades} is older than
    cluster {pleiades}" is safe; "Cluster {hyades} is the oldest cluster shown" is
    not, because its truth changes with the rest of the diagram.'''

    from hr_diagram import CLUSTERS
    from hr_diagram.plot import SAMPLE_MARKERS

    standard_answers = ["A","B","C","D","E"]
    available_clusters = list(CLUSTERS)

    # Decide up front whether this question will be multiple choice or multiple answer.
    use_multiple_answer = should_format_as_multiple_answer(num_correct_answers,force_multiple_answer,stem)

    if not (1 <= num_clusters_shown <= len(available_clusters)):
        raise Exception('num_clusters_shown must be between 1 and ' + str(len(available_clusters)) \
            + ' (the number of clusters available), but the question "' + ' '.join(stem.split()[:10]) + '..." has it set to ' + str(num_clusters_shown))

    # Validate the rankings: every entry must be a real cluster, there must be at
    # least two to draw a pair from, and the slot names are reserved.
    if cluster_rankings is None:
        cluster_rankings = {}
    for ranking_name, ranking in cluster_rankings.items():
        if len(ranking) < 2:
            raise Exception('The ranking "' + ranking_name + '" needs at least two clusters to draw comparisons from')
        for cluster_name in ranking:
            if cluster_name in ('earlier','later'):
                raise Exception('The ranking "' + ranking_name + '" contains "' + cluster_name \
                    + '", which is reserved for the template slots {earlier} and {later}')
            if cluster_name not in CLUSTERS:
                raise Exception('The ranking "' + ranking_name + '" contains unknown cluster "' + cluster_name \
                    + '". The available clusters are: ' + ', '.join(available_clusters))

    # Validate the statement pools. Plain strings may only reference clusters by
    # name; comparison templates may only use the {earlier} and {later} slots.
    for entry in list(true_statements) + list(false_statements):
        if isinstance(entry,dict):
            if ('ranking' not in entry) or ('text' not in entry):
                raise Exception('A comparison template needs both a "ranking" and a "text" field, but this entry has: ' + str(entry))
            if entry['ranking'] not in cluster_rankings:
                raise Exception('The template "' + entry['text'] + '" refers to unknown ranking "' + entry['ranking'] + '". '
                    + ('The defined rankings are: ' + ', '.join(sorted(cluster_rankings)) if cluster_rankings else 'No cluster_rankings were defined.'))
            slot_names = extract_cluster_references(entry['text'])
            if ('earlier' not in slot_names) or ('later' not in slot_names):
                raise Exception('The template "' + entry['text'] + '" must use both of the slots {earlier} and {later}')
            for slot_name in slot_names:
                if slot_name not in ('earlier','later'):
                    raise Exception('The template "' + entry['text'] + '" mixes the placeholder {' + slot_name \
                        + '} with the {earlier}/{later} slots. Templates may only use {earlier} and {later}; '
                        + 'write statements about specific clusters as plain (non-template) statements instead, '
                        + 'because a pinned cluster could coincide with a drawn slot or make the statement false for some pairs.')
        else:
            for cluster_name in extract_cluster_references(entry):
                if cluster_name not in CLUSTERS:
                    raise Exception('The statement "' + entry + '" refers to unknown cluster "' + cluster_name \
                        + '". The available clusters are: ' + ', '.join(available_clusters))

    # There must be enough statements to fill the five answer options.
    if len(true_statements) < num_correct_answers:
        raise Exception('The question "' + ' '.join(stem.split()[:10]) + '..." needs at least ' + str(num_correct_answers) \
            + ' true statements, but only ' + str(len(true_statements)) + ' were supplied')
    if len(false_statements) < (5 - num_correct_answers):
        raise Exception('The question "' + ' '.join(stem.split()[:10]) + '..." needs at least ' + str(5 - num_correct_answers) \
            + ' false statements, but only ' + str(len(false_statements)) + ' were supplied')

    # A list to keep track of sets of answers previously used so we don't duplicate them
    previous_answer_sets = []

    # The same statements can reappear with a different cluster-to-letter assignment,
    # so also keep track of the assignments used.
    previous_assignments = []

    # A list that keeps track of all of the unique questions generated. The length of this list
    # Is used to decide when we are done generating questions.
    unique_questions_generated = []

    # Generate the requested number of versions of this question
    attempts = 0
    oversubscribed_attempts = 0
    while len(unique_questions_generated) < num_questions_desired:
        attempts += 1
        # If every combination of statements tried so far mentioned more clusters than
        # the diagram can show, say so specifically, because the generic message below
        # would not explain the real problem.
        if (oversubscribed_attempts == attempts - 1) and (attempts > 500):
            raise Exception('Every combination of statements tried for the question "' + ' '.join(stem.split()[:10]) \
                + '..." mentions more than num_clusters_shown = ' + str(num_clusters_shown) + ' distinct clusters. '
                + 'Increase num_clusters_shown, or supply statements that mention fewer distinct clusters between them.')
        check_attempt_limit(attempts,num_questions_desired,len(unique_questions_generated),stem)

        # Choose the statements for this version.
        chosen_true_entries = random.sample(true_statements,num_correct_answers)
        chosen_false_entries = random.sample(false_statements,5 - num_correct_answers)

        # Draw one pair of clusters for each ranking the chosen templates use, in
        # list order, so the {earlier} slot always precedes the {later} slot in the
        # ranking. All of this version's templates on the same ranking share the
        # pair, which keeps the number of clusters a version needs predictable and
        # lets a question compare a single pair of clusters in several ways.
        ranking_pairs = {}
        for entry in chosen_true_entries + chosen_false_entries:
            if isinstance(entry,dict) and (entry['ranking'] not in ranking_pairs):
                ranking = cluster_rankings[entry['ranking']]
                first_index, second_index = sorted(random.sample(range(len(ranking)),2))
                ranking_pairs[entry['ranking']] = (ranking[first_index],ranking[second_index])

        chosen_true = [instantiate_cluster_statement(entry,ranking_pairs) for entry in chosen_true_entries]
        chosen_false = [instantiate_cluster_statement(entry,ranking_pairs) for entry in chosen_false_entries]

        # The clusters those statements mention must all fit on the diagram. If this
        # combination mentions too many, try another one.
        referenced_clusters = sorted({cluster_name for statement_text in (chosen_true + chosen_false) \
            for cluster_name in extract_cluster_references(statement_text)})
        if len(referenced_clusters) > num_clusters_shown:
            oversubscribed_attempts += 1
            continue

        # Fill the remaining slots on the diagram with clusters no statement mentions.
        unreferenced_clusters = [cluster_name for cluster_name in available_clusters if cluster_name not in referenced_clusters]
        distractor_clusters = random.sample(unreferenced_clusters,num_clusters_shown - len(referenced_clusters))

        # Assign a letter and a marker symbol to each cluster, at random.
        shown_clusters = referenced_clusters + distractor_clusters
        random.shuffle(shown_clusters)
        symbols = random.sample(SAMPLE_MARKERS,num_clusters_shown)
        cluster_letters = {cluster_name: standard_answers[k] for k, cluster_name in enumerate(shown_clusters)}
        cluster_assignments = [(cluster_name,standard_answers[k],symbols[k]) for k, cluster_name in enumerate(shown_clusters)]

        # Substitute the assigned letters into the statements. The same assignment
        # labels the diagram, so the statements always match the graph.
        correct_answers = [substitute_cluster_letters(statement_text,cluster_letters) for statement_text in chosen_true]
        distractors = [substitute_cluster_letters(statement_text,cluster_letters) for statement_text in chosen_false]

        # Produce a list of all of the answers used for this version of the question and
        # sort them so that they can be compared to previously generated sets
        new_set = correct_answers + distractors
        new_set.sort()

        # Accept this version if either its answers or its cluster assignment differ
        # from every previous version.
        if (new_set not in previous_answer_sets) or (cluster_assignments not in previous_assignments):

            # Plot the diagram for this question
            if not os.path.exists(output_image_path):
                os.makedirs(output_image_path)
            image_basename = get_image_filename(stem)+'_'+str(len(unique_questions_generated))+'.png'
            image_file = os.path.join(output_image_path,image_basename)
            image_reference = os.path.join('images','generated',image_basename)
            print("Creating image file: ",image_file)
            generate_hr_cluster_graph(cluster_assignments,diagram_parameters,image_file)

            # Override stem deduplication if specified in JSON file
            if override_duplicate_stem:
                stem_with_blanks = add_blank_characters(stem,len(unique_questions_generated))
            else:
                stem_with_blanks = stem

            previous_answer_sets.append(new_set)
            previous_assignments.append(cluster_assignments)
            if use_multiple_answer:
                unique_questions_generated.append(format_multiple_answer(str(len(unique_questions_generated)+1),\
                    points,stem_with_blanks,correct_answers,distractors,image_reference))
            else:
                unique_questions_generated.append(format_multiple_choice(str(len(unique_questions_generated)+1),\
                    points,stem_with_blanks,correct_answers[0],distractors,image_reference))

    # If requested, draw the authoring aid: every available cluster with its real
    # name and age in the legend. This is for the author's eyes only and is never
    # referenced by the generated quiz, since it reveals the clusters' identities.
    if cluster_preview:
        preview_file = os.path.join(output_image_path,get_image_filename(stem)+'_cluster_preview.png')
        print("Creating cluster preview (for the author only): ",preview_file)
        generate_hr_cluster_preview(diagram_parameters,preview_file)

    return unique_questions_generated

def dataset_question(points,stem,num_questions_desired,override_duplicate_stem,systems_table,use_systems_where=None,
        numeric_answer=None,statements=None,num_correct_answers=None,force_multiple_answer=False,
        output_image_path=None,answer_preview=False,systems=None,one_true_per_system=False):
    '''A question about one planetary system from the systems table named in the
    quiz file's header. Each version of the question is about a different system.
    The stem names the system through placeholders like {star_number}, which are
    filled in from the table, so students know which data set to look at.

    The answers come from the table in one of two ways:

    * numeric_answer: a formula computed from the system's values, e.g.
      {"formula": "min(semi_major_axis_AU)", "percent_precision": 5}
    * statements: a pool of statements, each with a "true_if" rule saying when it
      is true. For each system, the statements whose rule is true become correct
      answers and the rest become distractors. A statement can also have a
      "false_if" rule; it is then a distractor only when that rule is true, and
      is left out entirely for systems where neither rule holds. That keeps
      borderline cases (a planet that is only just too big to be rocky, say) out
      of the question.

    systems is an optional list of system IDs: the only systems the question may
    be asked about. use_systems_where is an optional rule that limits the systems
    further (or, without a list, limits the whole table). answer_preview writes a
    table, for the author's eyes only, showing every system's answers, so the
    rules can be checked at a glance.

    Each version shows exactly num_correct_answers of the system's true
    statements, so the pool may contain any number of statements that are true
    for a given system. Some questions, though, sort each system into exactly one
    category ("What is the most massive kind of planet in this system?"), and
    there a slip in the rules could make two categories true at once.
    one_true_per_system is a safety check for such questions: it stops with an
    error unless exactly one statement is true for every system.'''

    short_stem = ' '.join(stem.split()[:10]) + '...'
    if systems_table is None:
        raise Exception('The question "' + short_stem + '" is a dataset_question, but the quiz file has no "systems_table" '
            + 'in its header. Add one naming the CSV file of system properties, for example: '
            + '"systems_table": {"file": "all_planets_summary.csv", "system_id_column": "star_number"}')
    if (numeric_answer is None) == (statements is None):
        raise Exception('The dataset question "' + short_stem + '" must have exactly one of "numeric_answer" or "statements".')
    if numeric_answer is not None:
        for inapplicable_name, value in (('num_correct_answers', num_correct_answers), ('force_multiple_answer', force_multiple_answer)):
            if value:
                raise Exception('The dataset question "' + short_stem + '" has a numeric answer, so "' + inapplicable_name
                    + '" does not apply to it and should be removed.')
        for required_name in ('formula', 'percent_precision'):
            if required_name not in numeric_answer:
                raise Exception('The numeric_answer of the dataset question "' + short_stem + '" needs a "' + required_name + '".')
    if num_correct_answers is None:
        num_correct_answers = 1
    if one_true_per_system:
        if statements is None:
            raise Exception('The dataset question "' + short_stem + '" has a numeric answer, so "one_true_per_system" does not apply to it and should be removed.')
        if num_correct_answers != 1:
            raise Exception('The dataset question "' + short_stem + '" sets one_true_per_system, which means only one statement can ever be true for a system, '
                + 'but it asks for ' + str(num_correct_answers) + ' correct answers per version. Set num_correct_answers to 1, or remove one_true_per_system.')

    # If the author listed specific systems, check that every one of them is in the
    # table, and that none is listed twice, before using the list.
    if systems is not None:
        if not systems:
            raise Exception('The dataset question "' + short_stem + '" has an empty "systems" list. List at least one system, or remove "systems" to use the whole table.')
        unknown_systems = [system_id for system_id in systems if system_id not in systems_table['systems']]
        if unknown_systems:
            raise Exception('The "systems" list of the dataset question "' + short_stem + '" includes '
                + ', '.join(repr(system_id) for system_id in unknown_systems) + ', which ' + ('is' if len(unknown_systems) == 1 else 'are')
                + ' not in the ' + systems_table['id_column'] + ' column of the systems table. The table\'s systems are: '
                + ', '.join(str(system_id) for system_id in systems_table['systems'])
                + '. (System numbers should be written without quotes, e.g. [3, 8, 12].)')
        repeated_systems = sorted({system_id for system_id in systems if systems.count(system_id) > 1}, key=str)
        if repeated_systems:
            raise Exception('The "systems" list of the dataset question "' + short_stem + '" lists '
                + ', '.join(str(system_id) for system_id in repeated_systems) + ' more than once. Each system can only be used for one version.')
        if num_questions_desired > len(systems):
            raise Exception('The dataset question "' + short_stem + '" asks for ' + str(num_questions_desired)
                + ' versions, each about a different system, but its "systems" list has only ' + str(len(systems))
                + '. Request fewer versions, list more systems, or leave out versions_requested to get one version per listed system.')
        candidate_systems = list(systems)
    else:
        candidate_systems = list(systems_table['systems'])

    # Narrow the systems down to those the question may be asked about.
    eligible_systems = []
    for system_id in candidate_systems:
        if (use_systems_where is None) or evaluate_rule_for_system(use_systems_where,systems_table,system_id,'rule use_systems_where',stem):
            eligible_systems.append(system_id)

    # Work out the answers for every eligible system up front. This catches any
    # problem with the rules or formulas straight away, whichever systems end up
    # being chosen, and provides what the answer preview shows.
    if statements is not None:
        use_multiple_answer = should_format_as_multiple_answer(num_correct_answers,force_multiple_answer,stem)
        texts_seen = set()
        for entry in statements:
            if (not isinstance(entry,dict)) or ('text' not in entry) or ('true_if' not in entry):
                raise Exception('Each statement in the dataset question "' + short_stem + '" needs a "text" and a "true_if" rule, '
                    + 'but this entry has: ' + str(entry) + '. (For a statement that is never true, use "true_if": "False".)')
            if entry['text'] in texts_seen:
                raise Exception('The statement "' + entry['text'] + '" appears twice in the dataset question "' + short_stem + '".')
            texts_seen.add(entry['text'])

        # For each system, each statement is 'true', 'false', or None (left out).
        verdicts = {}
        usable_systems = []
        unusable_systems = []
        for system_id in eligible_systems:
            system_verdicts = []
            for statement_number, entry in enumerate(statements, start=1):
                is_true = evaluate_rule_for_system(entry['true_if'],systems_table,system_id,'true_if rule of statement ' + str(statement_number),stem)
                if 'false_if' in entry:
                    is_false = evaluate_rule_for_system(entry['false_if'],systems_table,system_id,'false_if rule of statement ' + str(statement_number),stem)
                    if is_true and is_false:
                        raise Exception('In the dataset question "' + short_stem + '", statement ' + str(statement_number)
                            + ' ("' + entry['text'] + '") is both true and false for system ' + str(system_id)
                            + ', because its true_if rule and its false_if rule both hold. Adjust the rules so that they can never both hold.')
                else:
                    is_false = not is_true
                system_verdicts.append('true' if is_true else ('false' if is_false else None))
            verdicts[system_id] = system_verdicts
            # For questions that sort each system into exactly one category, check
            # that the rules really do pick out exactly one statement per system.
            if one_true_per_system and system_verdicts.count('true') != 1:
                true_statements_found = ['statement ' + str(statement_number) + ' ("' + entry['text'] + '")'
                    for statement_number, (entry, verdict) in enumerate(zip(statements,system_verdicts), start=1) if verdict == 'true']
                raise Exception('The dataset question "' + short_stem + '" sets one_true_per_system, but for system ' + str(system_id)
                    + (' no statement is true' if not true_statements_found else ' more than one statement is true: ' + ' and '.join(true_statements_found))
                    + '. Check the true_if rules, so that every system falls into exactly one of the categories.')
            if (system_verdicts.count('true') >= num_correct_answers) and (system_verdicts.count('false') >= 5 - num_correct_answers):
                usable_systems.append(system_id)
            else:
                unusable_systems.append(system_id)

        # Every system the question may be asked about must have enough true and
        # false statements to fill a question. Rather than quietly leaving a
        # system out, stop and say which systems fall short, so the author decides
        # what to do: add statements, loosen the rules, or exclude those systems.
        if unusable_systems:
            raise Exception('The dataset question "' + short_stem + '" needs ' + str(num_correct_answers) + ' true and '
                + str(5 - num_correct_answers) + ' false statements for every system it may be asked about, but these systems fall short: '
                + '; '.join('system ' + str(system_id) + ' (' + str(verdicts[system_id].count('true')) + ' true, '
                    + str(verdicts[system_id].count('false')) + ' false)' for system_id in unusable_systems)
                + '. Add statements or loosen the rules to cover them, or exclude them with "systems" or "use_systems_where".')
    else:
        numeric_answers = {}
        for system_id in eligible_systems:
            answer = evaluate_for_system(numeric_answer['formula'],systems_table,system_id,'formula',stem)
            if isinstance(answer,bool) or not isinstance(answer,(int,float)):
                raise Exception('In the dataset question "' + short_stem + '", the formula "' + numeric_answer['formula']
                    + '" should give a single number, but for system ' + str(system_id) + ' it gave ' + repr(answer) + '.')
            numeric_answers[system_id] = round_sigfigs(answer,3)
        usable_systems = list(eligible_systems)

    # Each version of the question is about a different system, so there must be
    # at least as many usable systems as versions requested.
    if len(usable_systems) < num_questions_desired:
        if systems is not None:
            explanation = str(len(candidate_systems)) + ' systems in the "systems" list'
        else:
            explanation = str(len(candidate_systems)) + ' systems in the table'
        if use_systems_where is not None:
            explanation += ', ' + str(len(eligible_systems)) + ' of which meet the rule "' + use_systems_where + '"'
        raise Exception('The dataset question "' + short_stem + '" asks for ' + str(num_questions_desired)
            + ' versions, each about a different system, but only ' + str(len(usable_systems)) + ' systems can be used ('
            + explanation + '). Request fewer versions, or widen the rules.')

    chosen_systems = random.sample(usable_systems,num_questions_desired)

    # Fill in the stem for each chosen system. If two systems gave the same stem,
    # students couldn't tell which data set to use, so the stem must name the system.
    filled_stems = {system_id: fill_placeholders(stem,systems_table,system_id,stem) for system_id in chosen_systems}
    if len(set(filled_stems.values())) < len(chosen_systems):
        raise Exception('The stem of the dataset question "' + short_stem + '" comes out the same for different systems, '
            + 'so students could not tell which data set it is about. Include the system number, e.g. {'
            + systems_table['id_column'] + '}.')

    unique_questions_generated = []
    for system_id in chosen_systems:
        question_number = str(len(unique_questions_generated)+1)
        if override_duplicate_stem:
            stem_with_blanks = add_blank_characters(filled_stems[system_id],len(unique_questions_generated))
        else:
            stem_with_blanks = filled_stems[system_id]

        if statements is not None:
            true_entries = [entry for entry, verdict in zip(statements,verdicts[system_id]) if verdict == 'true']
            false_entries = [entry for entry, verdict in zip(statements,verdicts[system_id]) if verdict == 'false']
            correct_answers = [fill_placeholders(entry['text'],systems_table,system_id,stem) for entry in random.sample(true_entries,num_correct_answers)]
            distractors = [fill_placeholders(entry['text'],systems_table,system_id,stem) for entry in random.sample(false_entries,5 - num_correct_answers)]
            if use_multiple_answer:
                unique_questions_generated.append(format_multiple_answer(question_number,points,stem_with_blanks,correct_answers,distractors))
            else:
                unique_questions_generated.append(format_multiple_choice(question_number,points,stem_with_blanks,correct_answers[0],distractors))
        else:
            correct_answer = numeric_answers[system_id]
            answer_precision = abs(correct_answer)*numeric_answer['percent_precision']/100.0
            unique_questions_generated.append(format_numeric_question(question_number,points,stem_with_blanks,correct_answer,answer_precision))

    # If requested, write the answer preview: a table of every eligible system's
    # answers, for the author's eyes only. It is never referenced by the quiz.
    if answer_preview:
        if not os.path.exists(output_image_path):
            os.makedirs(output_image_path)
        preview_file = os.path.join(output_image_path,get_image_filename(stem)+'_answer_preview.md')
        print("Creating answer preview (for the author only): ",preview_file)
        with open(preview_file,'w') as preview:
            preview.write('# Answer preview\n\n**Question:** ' + stem + '\n\n')
            if systems is not None:
                preview.write('**Systems listed:** ' + ', '.join(str(system_id) for system_id in systems) + '\n\n')
            if use_systems_where is not None:
                preview.write('**Systems used:** ' + str(len(eligible_systems)) + ' of ' + str(len(candidate_systems))
                    + ' meet the rule `' + use_systems_where + '`\n\n')
            id_heading = 'System (' + systems_table['id_column'] + ')'
            if statements is not None:
                preview.write('T = true (a correct answer), F = false (a distractor), blank = left out for this system. '
                    + 'Each version uses ' + str(num_correct_answers) + ' T and ' + str(5 - num_correct_answers) + ' F.\n\n')
                for statement_number, entry in enumerate(statements, start=1):
                    rules = 'true if `' + entry['true_if'] + '`'
                    if 'false_if' in entry:
                        rules += ', false if `' + entry['false_if'] + '`'
                    preview.write('- **S' + str(statement_number) + ':** ' + entry['text'] + ' (' + rules + ')\n')
                statement_headings = ['S' + str(n) for n in range(1,len(statements)+1)]
                preview.write('\n| ' + ' | '.join([id_heading] + statement_headings + ['# T', '# F', 'In this quiz']) + ' |\n')
                preview.write('|' + '---|'*(len(statements)+4) + '\n')
                symbols = {'true': 'T', 'false': 'F', None: ''}
                for system_id in eligible_systems:
                    status = 'yes' if system_id in chosen_systems else ''
                    preview.write('| ' + ' | '.join([str(system_id)] + [symbols[verdict] for verdict in verdicts[system_id]]
                        + [str(verdicts[system_id].count('true')), str(verdicts[system_id].count('false')), status]) + ' |\n')
            else:
                preview.write('Answers are accepted within ' + str(numeric_answer['percent_precision']) + '% of the value shown. '
                    + 'Formula: `' + numeric_answer['formula'] + '`\n\n')
                preview.write('| ' + id_heading + ' | Answer | In this quiz |\n|---|---|---|\n')
                for system_id in eligible_systems:
                    preview.write('| ' + str(system_id) + ' | ' + format_table_value(numeric_answers[system_id]) + ' | '
                        + ('yes' if system_id in chosen_systems else '') + ' |\n')

    return unique_questions_generated
