import random
import math
import inflect
import hashlib
import re
import warnings
from datetime import datetime
from simpleeval import simple_eval

def evaluate_formula(formula,par):
    # Evaluate the formula for a numeric question. We use simple_eval rather than
    # Python's built-in eval so that a quiz file can only do arithmetic; a formula
    # that tries to do anything else (like touching files on your computer) is
    # rejected with an error. Common math functions and constants are made
    # available without the 'math.' prefix, so a formula can say e.g. 'sqrt(par[0])'.
    allowed_functions = {'sqrt': math.sqrt, 'log': math.log, 'log10': math.log10,
        'exp': math.exp, 'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
        'asin': math.asin, 'acos': math.acos, 'atan': math.atan,
        'abs': abs, 'round': round, 'min': min, 'max': max}
    allowed_names = {'par': par, 'pi': math.pi, 'e': math.e}
    return simple_eval(formula, functions=allowed_functions, names=allowed_names)

def add_external_link_to_stem(stem,external_link):
    if external_link:
        stem_with_link = stem + "<br><br> <a href=\"" + external_link + "\"  target=\"_blank\" rel=\"noopener noreferrer\">" + external_link + "</a>"
        return stem_with_link
    else:
        return stem
    
def add_blank_characters(input_string,num_chars):
    new_string =input_string + '&#8202'*num_chars
    return new_string

def correct_articles(text,search_string,substitution_string):
    # This function takes a string of text as input, searches for search_string, and replaces it
    # with substitution_string. It uses the inflect library to ensure that the correct article ("a" vs "an") is used in front of the substitution string, if necessary.

    words = text.split()
    corrected_words = []
    for i, word in enumerate(words):
        match = re.match(r'^(\W*)(' + re.escape(search_string) + r')(\W*)$', word)
        if match:
            leading_punctuation, _, trailing_punctuation = match.groups()
            corrected_words.append(f'{leading_punctuation}{substitution_string}{trailing_punctuation}')
            if words[i-1] == 'a' or words[i-1] == 'an':
                p = inflect.engine()
                corrected_words[-2] = p.a(f'{leading_punctuation}{substitution_string}') + trailing_punctuation
                # remove the corrected word duplicated by the inflect library
                corrected_words.pop() 
        else:
            corrected_words.append(word)
    finalized_string = ' '.join(corrected_words)
    return finalized_string




def select_random_items_from_list(items,num_items):
    if num_items > len(items):
        raise ValueError('You are trying to choose a number of items greater than the number available in the list')
    selected_items = random.sample(items,num_items)
    return selected_items

def round_sigfigs(number, sig_figs):
    """
    Rounds a floating point number to a specified number of significant figures,
    rounding half-integers up to the nearest whole number.
    """
    if number == 0:
        return 0
    
    magnitude = int(math.floor(math.log10(abs(number))))
    digits = sig_figs - 1 - magnitude
    
    factor = 10 ** digits
    rounded_number = round(number * factor)
    return rounded_number / factor

def write_questions_to_file(markdown_output_file,formatted_questions):
    for question in formatted_questions:
        markdown_output_file.write(str(question))

def get_image_filename(stem):
    # Generate the image file name based on hashing the stem for the question.
    # This should ensure that each question gets its own string and that no two questions get the same string.
    # Add a string including the current date and time. So, on subsequent runs, the filename will encode the stem and the time of creation.
    date_string = datetime.now().strftime("%Y%m%d%H%M%S")
    image_string = hashlib.md5(stem.encode()).hexdigest()+'_'+date_string
    return image_string

def warn_if_stem_says_all_that_apply(stem):
    # A stem inviting students to select "all that apply" on a question that is
    # formatted as ordinary multiple choice (exactly one selectable answer) would be
    # very confusing. Warn the author so they can reword the stem, or make the
    # question a genuine multiple-answer question.
    if 'all that apply' in stem.lower():
        warnings.warn('The stem "' + ' '.join(stem.split()[:10]) + '..." says "all that apply", '
            + 'but the question is formatted as multiple choice, so students can only select one answer. '
            + 'Reword the stem, or use force_multiple_answer to format the question as multiple answer.')
