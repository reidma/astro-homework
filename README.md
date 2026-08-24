# astro-homework

This package allows rapid algorithmic generation of large numbers of homework questions for QTI-compliant learning management systems (LMS) such as Canvas. It contains several specialized question types suited to astronomy courses, but most of the question types are generalizable to any subject.

It takes a JSON file (and optionally some images) defining the content of the questions, and produces a markdown file (and optionally more images). The markdown file must then be run through [text2qti](https://github.com/gpoore/text2qti) to convert it into a QTI-compliant file for import into an LMS.

Text2qti already supports markdown input, including certain types of algorithmically generated questions. This package greatly extends the variety of question types that can be generated algorithmically, and adds astronomy-specific graphs (transit light curves in particular).

The generated questions are grouped into banks, of which each student sees only one per assignment attempt. This makes it harder for answers to circulate, because each student sees a different version of each question.

## Installation

The project is managed with [uv](https://docs.astral.sh/uv/). Clone this repository and run:

```
uv sync
```

That creates a virtual environment with the correct Python version and all dependencies. If you prefer plain pip, `pip install .` in a virtual environment also works.

You will also need [text2qti](https://github.com/gpoore/text2qti) for the final conversion step; install it however you prefer (for example `uv tool install text2qti`).

## Usage

```
uv run astro-homework <input json file> <output path>
```

For example, to generate the included comprehensive example:

```
uv run astro-homework comprehensive_question_set.json .
```

This writes two things to the output path (here, the current directory):

* A markdown file named after the quiz (here, `Comprehensive_Question_Set.md`).
* Any generated images, in an `images/generated/` subdirectory.

The `images/generated/` subdirectory belongs to the program: it is cleared at the start of every run, so it only ever contains the images from the most recent run. Nothing outside that subdirectory is ever deleted, so images of your own are always safe. One consequence: if several quizzes share one output path, generating one quiz removes the generated images belonging to the others — so convert each quiz with text2qti before generating the next, or give each quiz its own output path.

The markdown file refers to the images by paths relative to itself, so run text2qti from the output path:

```
text2qti Comprehensive_Question_Set.md
```

If your questions include images of your own (via the `image` field), give their paths relative to the output path as well (for example `images/my_diagram.png`), and make sure the files are there before running text2qti.

This generates a `.zip` file in QTI format, suitable for upload to your LMS.

## Writing a quiz file

A quiz file is a JSON file with three top-level fields:

```json
{
    "quiz_name": "My Quiz",
    "shuffle_answers": true,
    "questions": [ ... ]
}
```

You can also supply `"quiz_description_file"` naming a markdown file whose contents will appear at the top of the quiz.

The included [comprehensive_question_set.json](comprehensive_question_set.json) demonstrates every question type, and each of its questions carries an `explanatory note` describing what it shows. Keys the program doesn't recognize (like `explanatory note`) are ignored, so you can use them as comments.

### Fields common to every question

* `question_type` — one of the ten types described below.
* `stem` — the text of the question. Some question types substitute placeholder words in the stem (see below).
* `versions_requested` — how many distinct versions of the question to generate. When this is more than 1, the versions are wrapped in a question group so that each student sees only one of them.
* `override_duplicate_stem` — when true, invisible spacing characters are appended to repeated stems so that versions whose visible text is identical are still treated as distinct questions.
* `points` — point value of the question (optional, default 1).
* `image` — path to an image to display with the question (optional).
* `external_link` — a URL to append to the stem as a clickable link (optional).

Each question also carries a sub-object named after its question type, holding the type-specific fields.

If you request more versions than the supplied answers can support, the program stops with an error explaining the problem rather than generating duplicates.

### Question types

**static_multiple_choice** — A traditional multiple choice question with a fixed stem. Supply `correct_answers` (one is chosen per version) and `distractors` (four are chosen per version). If there is only one possible correct answer, supply a large number of distractors so that enough distinct versions can be generated.

**multiple_answer** — A "select all that apply" question. Supply `correct_answers`, `distractors`, and `num_correct_answers` (between 1 and 5). Each version presents five options, of which `num_correct_answers` are correct — with 5, every option is correct. Setting it to 1 is allowed (students see a select-all question with only one true answer, which is a legitimately harder style), but the program warns you in case it wasn't intentional. Remember to tell students in the stem to select all answers that apply.

**multiple_choice_with_variables** — The word `variable` in the stem acts as a placeholder. For each version, one entry from `variables` is chosen and substituted into the stem, and the answers are drawn from the corresponding entries of `correct_answers` and `distractors`, which are lists of lists ordered the same way as `variables`. Articles are corrected automatically ("a" versus "an").

**ordered_multiple_choice** — For questions about the ordering of things. Supply `parameters` as a list in some logical order. Each version draws two of them and substitutes them for the placeholders `early_parameter` and `late_parameter` in the stem and answers, always in the correct order. Articles are corrected automatically.

**ranked_list_multiple_choice** — Supply `ranked_list`, a list ordered according to some logic (for example, objects by size). Each version presents five candidate lists of length `answer_list_length`, of which `num_correct_answers` (default 1) are ordered correctly; the student must pick the correctly ordered one(s). Ideally `ranked_list` should be significantly longer than `answer_list_length`. With one correct answer, the question is presented as ordinary multiple choice. With more than one, it must be presented as multiple answer, and you confirm that by setting `force_multiple_answer` to true — the program stops with an error otherwise, so that a question's format is never a surprise. Setting `force_multiple_answer` to true with a single correct answer is also allowed (a select-all question with one true answer), with a warning.

**multiple_choice_matching** — Supply `pairs`, a dictionary mapping each item to a list of properties that match it. Versions present pairings of items and properties; depending on `answer_match_or_mismatch` ("match" or "mismatch"), the student must identify the correct or the incorrect pairings. `num_correct_answers` (default 1) controls how many of the five options are correct answers, and `force_multiple_answer` works exactly as for ranked_list_multiple_choice. One caution: every property must apply *only* to the item it is listed under. A property that genuinely applies to two items (like "mammal" for both a cat and a dolphin) will produce pairings that are marked wrong despite being defensible.

**numeric_question** — A question graded numerically. The placeholders `par0`, `par1`, ... in the stem are replaced with random values drawn from `parameters`, which is a pair of lists giving the lower and upper bounds of each parameter (integer bounds produce integers; otherwise values are rounded to three significant figures). The correct answer is computed from `formula`, an arithmetic expression referring to the values as `par[0]`, `par[1]`, and so on. Common math functions (`sqrt`, `log`, `log10`, `exp`, `sin`, `cos`, `tan` and their inverses, `abs`, `round`, `min`, `max`) and the constants `pi` and `e` are also available. Formulas are evaluated with [simpleeval](https://github.com/danthedeckie/simpleeval) rather than Python's `eval`, so a quiz file can only do arithmetic — it cannot run arbitrary code on your computer. One caution: Canvas treats numeric answers smaller than 1e-4 as zero, so choose units that keep answers above that.

**transit_graph** — Generates an exoplanet transit light curve as an image and asks a question about it. Supply:

* `planet_parameters` — a list of planets, each with `orbital_period` (years), `planet_radius` (in units of the stellar radius), `orbital_eccentricity`, and optionally `inferior_conjunction` and `orbital_semimajor_axis` (stellar radii, default 10). Any numeric value may instead be a `[min, max]` range, in which case each version draws a random value from the range.
* `graph_parameters` — `noise_level` and `num_points`, either fixed or as ranges.
* `zoom_level` — `"single_transit"` for a close-up of one transit, or `"multi_transit"` for a zoomed-out curve spanning several orbits.
* `focus_parameter` — what the question is about: `"tagged_correct"` (the student identifies the planet marked with `"correct": true`), `"num_planets"` (the student counts the planets), or the name of a planet parameter such as `"planet_radius"` (the student reads the value off the graph; supply `distractor_multipliers` to generate the wrong answers by scaling the correct one). In `tagged_correct` mode the answer options always run from A to E, so supply five planets; with fewer, the program warns you that the leftover letters correspond to no planet on the graph, which students find confusing.

Because the graphs are generated randomly, review them for clarity before releasing an assignment; occasionally a graph comes out crowded and hard to interpret.

**hr_diagram** — Generates a Hertzsprung-Russell diagram with five points marked on it in red, labelled A through E, using the [pretty-hr-diagram](https://github.com/reidma/pretty-hr-diagram) library (installed automatically as a dependency). Supply:

* `diagram_points` — a list of exactly five points. Each point has `teff` (surface temperature in K) and `lum` (luminosity in solar luminosities), given either as fixed numbers or as `[min, max]` ranges defining a rectangular region of the diagram; each version of the question draws a random position within each region (luminosities are drawn uniformly in the logarithm, matching the diagram's log axis). Instead of `teff` and `lum`, a point may carry `region`: a list of three or more `[teff, lum]` vertices, in order around the shape, defining an arbitrary polygon whose edges are straight in the diagram's log-log coordinates. Polygons suit regions that follow diagonal features — a strip hugging the main sequence or the white dwarf sequence — where rectangles would have to overlap their neighbours; positions are drawn uniformly over the polygon's area. Exactly one point must carry `"correct": true`. The points are shuffled for each version, so the correct letter varies.
* `question_mode` — `"tagged_correct"` asks the student to identify the tagged point (for example, "Which of the labelled points could be a red supergiant?"); the answer options are the letters A–E. `"descriptor_mismatch"` requires every point to also carry a `descriptor`; the answer options pair each letter with its descriptor, and the student identifies the incorrect pairing. You guarantee the mismatch by giving the tagged point a region that contradicts its descriptor — all the other descriptors must genuinely match their regions.
* `region_preview` (optional) — when true, one extra diagram is produced per question showing your regions, labelled in quiz-file order (with descriptors and the correct tag), plus a dot at every position drawn for any version — a quick way to check that the regions are where you intended and the dots land inside them. It is saved alongside the generated images with a `_region_preview` suffix, and is for your eyes only: the quiz never references it, since it gives away the answer.
* `diagram_parameters` (optional) — passed through to the library's `plot_hr_diagram` function, so every diagram feature can be toggled per question: `show_temp_labels`, `show_spectral_labels`, `show_color_strip`, `show_main_sequence`, `show_ms_annotations`, `show_radius_lines`, `show_sun`, `show_nearest`, `show_brightest`, `show_gaia_sample`, `show_famous_stars`, `show_luminosity_classes`, `show_star_groups`, plus `dark`, `dpi`, `figsize`, `temp_lim`, and `lum_lim`. The defaults here differ from the library's own in a few ways suited to quiz questions: a lower resolution (`dpi: 77`) to keep quiz files a reasonable size, and the main-sequence mass/lifetime annotations (`show_ms_annotations`) and constant-radius lines (`show_radius_lines`) turned off, since they can give away the answer or clutter a question-sized image. The background is dark (`dark: true`), as in the library.

Two cautions. The regions must not overlap or share a boundary — a distractor point drawn in the same part of the diagram as the correct answer makes the question ambiguous, and the program warns you if that is possible. And as with transit graphs, review the generated diagrams before releasing an assignment.

**hr_diagram_clusters** — A question about real star clusters plotted on an HR diagram (the five clusters bundled with pretty-hr-diagram: `ngc3293` ~10 Myr, `pleiades` ~100 Myr, `hyades` ~700 Myr, `ruprecht147` ~3 Gyr, `47tuc` ~12 Gyr). You write `true_statements` and `false_statements` about the clusters *by name*, using placeholders in curly braces:

```json
"true_statements": ["Cluster {hyades} is older than cluster {pleiades}"],
"false_statements": ["Cluster {ngc3293} is the same age as cluster {47tuc}"]
```

Each version shows `num_clusters_shown` clusters, each assigned a random letter (shown in the diagram's legend) and a random marker symbol. The statements chosen for a version only mention clusters that appear on its diagram, and the same random assignment that labels the diagram substitutes the letters into the statement text, so the statements always match the graph. Clusters no statement mentions may appear as distractors. `num_correct_answers` and `force_multiple_answer` work as for the other types (`"Which statements are true? Select all that apply"` is the multiple-answer form). Setting `cluster_preview` to true produces one author-only diagram with the clusters' real names and ages in the legend, as a reference while writing statements.

For comparative statements ("X is older than Y"), writing out every pairing by hand would be tedious, so the statement pools also accept *comparison templates*. Define named orderings once in `cluster_rankings` — each list ascends in the property it is named for — and reference them from template entries, whose `{earlier}` and `{later}` slots are filled with a randomly drawn pair from the ranking, in list order:

```json
"cluster_rankings": {
    "age": ["ngc3293", "pleiades", "hyades", "ruprecht147", "47tuc"]
},
"true_statements": [
    "Cluster {ngc3293} still contains very luminous blue main-sequence stars",
    {"ranking": "age", "text": "Cluster {later} is older than cluster {earlier}"}
],
"false_statements": [
    {"ranking": "age", "text": "Cluster {earlier} is older than cluster {later}"}
]
```

Because the list ascends in the named property, `{later}` always has more of it — here, `{later}` is the older cluster — so a template's truth is guaranteed for every pair that can be drawn. One template line stands in for every possible pairing, and it carries the same selection weight as one plain statement. Each version draws **one pair per ranking**, shared by all of that version's templates on the same ranking; this keeps the number of clusters a version needs predictable, and makes two-cluster comparison questions easy: with every pool entry a template on one ranking, `num_clusters_shown: 2` shows each student a different pair of clusters compared several ways. Rankings may list only the clusters for which the property is meaningful (at least two). Templates may use only the `{earlier}` and `{later}` slots — a template that pins a specific cluster is rejected, because the pinned cluster could coincide with a drawn slot or make the statement false for some pairs; write pinned statements as plain statements instead.

One authoring rule the program cannot check: a statement's truth must depend only on the clusters it names, never on what else happens to be drawn. "Cluster {hyades} is older than cluster {pleiades}" is safe; "Cluster {hyades} is the oldest cluster shown" is not, because its truth changes with the rest of the diagram.

## Development

The project carries a regression test that generates the comprehensive example with fixed random seeds and compares the output word-for-word against a saved snapshot:

```
uv run pytest
```

If you intentionally change the output format, regenerate the snapshot by following the instructions at the top of [tests/test_golden.py](tests/test_golden.py).

## License

See the [LICENSE](LICENSE) file.
