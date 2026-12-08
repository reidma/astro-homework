"""Reading the table of system properties used by dataset questions, and
evaluating the formulas and rules that quiz files write about each system.

The table is a CSV file with one row per planet, so a system with four planets
has four rows, all sharing the same system number. When the table is read, each
column is sorted into one of two kinds:

* System columns hold the same value on every row of a system (for example the
  star's mass, or the number of planets). In formulas and rules they are a single
  value: mass_msun > 1
* Planet columns can differ from one planet to the next (for example the planet
  type or radius). In formulas and rules they are a list with one entry per
  planet, in the order the planets appear in the table, so they are used through
  helpers like max(planet_radius_Re) or count(planet_type, 'jovian').
"""

import ast
import csv
import difflib
import math

from simpleeval import simple_eval, NameNotDefined, FunctionNotDefined

from .utilities import round_sigfigs


def parse_table_value(text):
    # The CSV file stores everything as text, so turn each entry back into the
    # kind of value it represents. "n/a" and empty entries become None, which the
    # helpers below skip over.
    text = text.strip()
    if text in ('', 'n/a', 'N/A', 'nan', 'NaN'):
        return None
    if text == 'True':
        return True
    if text == 'False':
        return False
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def read_systems_table(file_path, system_id_column):
    '''Read the CSV file of system properties. Returns a dictionary holding the
    systems (keyed by system ID, in the order they appear in the file), the names
    of all of the columns, and the set of planet columns.'''
    with open(file_path, newline='') as table_file:
        rows = list(csv.DictReader(table_file))
    if not rows:
        raise Exception('The systems table ' + file_path + ' contains no rows.')
    column_names = list(rows[0].keys())
    if system_id_column not in column_names:
        raise Exception('The systems table ' + file_path + ' has no column named "' + system_id_column
            + '", which the quiz file gives as its system_id_column. '
            + suggest_similar(system_id_column, column_names))

    # Gather each system's rows together.
    rows_by_system = {}
    for row in rows:
        system_id = parse_table_value(row[system_id_column])
        rows_by_system.setdefault(system_id, []).append(row)

    # A column is a system column only if it has the same value on every row of
    # every system. Otherwise it is a planet column, and becomes a list everywhere,
    # even for systems that happen to have only one planet, so that a formula
    # works the same way for every system.
    planet_columns = set()
    for column in column_names:
        for system_rows in rows_by_system.values():
            if len({row[column] for row in system_rows}) > 1:
                planet_columns.add(column)
                break

    systems = {}
    for system_id, system_rows in rows_by_system.items():
        values = {}
        for column in column_names:
            if column in planet_columns:
                values[column] = [parse_table_value(row[column]) for row in system_rows]
            else:
                values[column] = parse_table_value(system_rows[0][column])
        systems[system_id] = values

    return {'file': file_path, 'id_column': system_id_column, 'systems': systems,
            'column_names': column_names, 'planet_columns': planet_columns}


def suggest_similar(name, known_names):
    # Typos in column names are easy to make, so point the author at the closest matches.
    close_matches = difflib.get_close_matches(name, known_names, n=3, cutoff=0.6)
    if close_matches:
        return 'Did you mean ' + ' or '.join('"' + match + '"' for match in close_matches) + '?'
    return ''


# The helpers below are available in formulas and rules, alongside the math
# functions already available to numeric questions. The max, min and sum helpers
# skip "n/a" entries, so that, for example, max(surface_temp_K) is the hottest
# planet that has a surface temperature at all.

def values_present(values):
    return [value for value in values if value is not None]

def table_max(*arguments):
    if len(arguments) == 1 and isinstance(arguments[0], list):
        present = values_present(arguments[0])
        if not present:
            raise ValueError('every value in the list is n/a')
        return max(present)
    return max(*arguments)

def table_min(*arguments):
    if len(arguments) == 1 and isinstance(arguments[0], list):
        present = values_present(arguments[0])
        if not present:
            raise ValueError('every value in the list is n/a')
        return min(present)
    return min(*arguments)

def table_sum(values):
    return sum(values_present(values))

def count(values, target):
    # How many planets have exactly this value, e.g. count(planet_type, 'jovian')
    return sum(1 for value in values if value == target)

def count_above(values, threshold):
    # How many planets have a value greater than the threshold, e.g. count_above(planet_radius_Re, 2)
    return sum(1 for value in values_present(values) if value > threshold)

def count_below(values, threshold):
    # How many planets have a value less than the threshold
    return sum(1 for value in values_present(values) if value < threshold)

def value_at_extreme(values, by_values, choose, helper_name):
    # The value in one planet column for the planet picked out by another column,
    # e.g. the number of transits of the planet with the smallest semi-major axis.
    # This doesn't depend on the order of the planets in the table. Planets whose
    # value in the second column is n/a are left out; if two planets tie, the one
    # listed first wins.
    if not isinstance(values, list) or not isinstance(by_values, list):
        raise ValueError(helper_name + '(...) needs two columns with one value per planet')
    if len(values) != len(by_values):
        raise ValueError(helper_name + '(...) was given two lists of different lengths')
    candidates = [index for index, value in enumerate(by_values) if value is not None]
    if not candidates:
        raise ValueError('every value in the second column given to ' + helper_name + '(...) is n/a')
    chosen = choose(candidates, key=lambda index: by_values[index])
    return values[chosen]

def at_smallest(values, by_values):
    # e.g. at_smallest(num_transits_visible, semi_major_axis_AU) is the number of
    # transits of the innermost planet
    return value_at_extreme(values, by_values, min, 'at_smallest')

def at_largest(values, by_values):
    # e.g. at_largest(planet_type, planet_mass_Me) is the type of the most massive planet
    return value_at_extreme(values, by_values, max, 'at_largest')

TABLE_FUNCTIONS = {'sqrt': math.sqrt, 'log': math.log, 'log10': math.log10,
    'exp': math.exp, 'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
    'asin': math.asin, 'acos': math.acos, 'atan': math.atan,
    'abs': abs, 'round': round, 'max': table_max, 'min': table_min, 'sum': table_sum,
    'len': len, 'any': any, 'all': all,
    'count': count, 'count_above': count_above, 'count_below': count_below,
    'at_smallest': at_smallest, 'at_largest': at_largest}


def names_used_in(expression):
    # The names (column names, mostly) that an expression refers to. Used only to
    # make error messages more helpful, so an expression that can't be parsed
    # simply gives an empty list here; the evaluation itself reports the problem.
    try:
        tree = ast.parse(expression, mode='eval')
    except SyntaxError:
        return []
    return [node.id for node in ast.walk(tree) if isinstance(node, ast.Name)]


def evaluate_for_system(expression, systems_table, system_id, description, stem):
    '''Evaluate a formula or rule for one system, using the system's values as the
    names available to the expression. Like numeric question formulas, this uses
    simpleeval, so a quiz file can only do arithmetic and comparisons. Any problem
    is reported with the question, the expression and the system it happened in.'''
    system_values = systems_table['systems'][system_id]
    where = ('In the question "' + ' '.join(stem.split()[:10]) + '...", the ' + description
        + ' "' + expression + '" could not be evaluated for system ' + str(system_id) + ': ')
    try:
        return simple_eval(expression, functions=TABLE_FUNCTIONS,
                           names=dict(system_values, pi=math.pi, e=math.e))
    except NameNotDefined as error:
        raise Exception(where + 'there is no column named "' + error.name + '" in the systems table. '
            + suggest_similar(error.name, systems_table['column_names'])) from None
    except FunctionNotDefined as error:
        raise Exception(where + 'there is no function named "' + error.func_name + '". '
            + 'The available functions are: ' + ', '.join(sorted(TABLE_FUNCTIONS)) + '.') from None
    except Exception as error:
        message = where + str(error) + '.'
        # The most likely mistake is treating a planet column as a single number.
        planet_columns_used = sorted({name for name in names_used_in(expression)
                                      if name in systems_table['planet_columns']})
        if planet_columns_used:
            message += (' Note that ' + ', '.join(planet_columns_used)
                + ' has one value per planet, so it is a list in this system '
                + str(system_values[planet_columns_used[0]])
                + ', not a single number. Use a helper such as max(...), min(...), count(..., value) or count_above(..., threshold).')
        # The other likely problem is an "n/a" entry in the table.
        missing_columns = sorted({name for name in names_used_in(expression)
                                  if name in system_values and system_values[name] is None})
        if missing_columns:
            message += ' The value of ' + ', '.join(missing_columns) + ' is n/a for this system.'
        raise Exception(message) from None


def evaluate_rule_for_system(expression, systems_table, system_id, description, stem):
    # Rules must come out as True or False. Anything else (for example a rule that
    # says max(planet_radius_Re) but forgets the "> 6") is almost certainly a
    # mistake, so stop rather than guess what was meant.
    result = evaluate_for_system(expression, systems_table, system_id, description, stem)
    if isinstance(result, list):
        raise Exception('In the question "' + ' '.join(stem.split()[:10]) + '...", the ' + description
            + ' "' + expression + '" should come out as True or False, but for system ' + str(system_id)
            + ' it came out as a list with one value per planet: ' + repr(result) + '. '
            + 'Use any(...) for "at least one planet", all(...) for "every planet", or count(...) to count planets.')
    if not isinstance(result, bool):
        raise Exception('In the question "' + ' '.join(stem.split()[:10]) + '...", the ' + description
            + ' "' + expression + '" should come out as True or False, but for system ' + str(system_id)
            + ' it came out as ' + repr(result) + '. Is a comparison (such as > or ==) missing?')
    return result


def format_table_value(value):
    # Numbers shown to students are rounded to three significant figures, and
    # whole numbers are shown without a decimal point.
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        value = round_sigfigs(value, 3)
        if value == int(value):
            return str(int(value))
    return str(value)


def fill_placeholders(text, systems_table, system_id, stem):
    '''Replace each {placeholder} in the text with its value for this system. A
    placeholder can be a column name, like {star_number}, or any formula, like
    {max(planet_radius_Re)}.'''
    pieces = []
    position = 0
    while True:
        opening = text.find('{', position)
        if opening == -1:
            pieces.append(text[position:])
            break
        closing = text.find('}', opening)
        if closing == -1:
            raise Exception('The text "' + text + '" has a "{" with no matching "}".')
        expression = text[opening+1:closing]
        value = evaluate_for_system(expression, systems_table, system_id, 'placeholder', stem)
        if isinstance(value, list):
            raise Exception('In the question "' + ' '.join(stem.split()[:10]) + '...", the placeholder {'
                + expression + '} has one value per planet, so it can\'t be written into the text directly. '
                + 'Use a single value, such as {max(' + expression + ')}.')
        pieces.append(text[position:opening])
        pieces.append(format_table_value(value))
        position = closing + 1
    return ''.join(pieces)
