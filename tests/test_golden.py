"""Golden-file regression test.

Runs the generator on the repository's comprehensive example with fixed
random seeds and compares the markdown output byte-for-byte against a
snapshot captured from the original (pre-refactor) code. Image filenames
embed a creation timestamp, so those are normalized before comparison.

If this test fails after an intentional change to output formatting,
regenerate the golden file by running the generation below and saving the
normalized output over tests/golden/comprehensive_question_set.md.
"""

import random
import re
import sys
from pathlib import Path

import numpy as np

from astro_homework.main import main

REPO_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_FILE = Path(__file__).parent / "golden" / "comprehensive_question_set.md"
INPUT_JSON = REPO_ROOT / "comprehensive_question_set.json"
SEED = 20260819
TIMESTAMP_PATTERN = re.compile(r"_\d{14}_")


def test_comprehensive_question_set_matches_golden(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["astro-homework", str(INPUT_JSON), "."])
    random.seed(SEED)
    np.random.seed(SEED)

    main()

    output = (tmp_path / "Comprehensive_Question_Set.md").read_text()
    normalized = TIMESTAMP_PATTERN.sub("_TIMESTAMP_", output)
    expected = GOLDEN_FILE.read_text()
    assert normalized == expected, (
        "Generated markdown differs from the golden snapshot"
    )

    # The transit_graph, hr_diagram, and hr_diagram_clusters questions in the example
    # should produce image files: 27 question images plus two author previews.
    generated_images = list((tmp_path / "images" / "generated").glob("*.png"))
    assert len(generated_images) == 29

    # A second run in the same directory should clear images/generated/ first, so
    # the image count must stay the same rather than accumulating.
    random.seed(SEED)
    np.random.seed(SEED)
    main()
    generated_images = list((tmp_path / "images" / "generated").glob("*.png"))
    assert len(generated_images) == 29
