"""Hypothesis profiles for the anonymizer tests, the same as in `tests/domain/conftest.py`.

`ci` is loaded when the CI environment variable exists; otherwise, `dev` applies. Both have no
deadline: the first example loads the spaCy engine.
"""

import os

from hypothesis import settings

settings.register_profile("dev", max_examples=100, deadline=None)
settings.register_profile("ci", max_examples=500, deadline=None, print_blob=True)
settings.load_profile("ci" if "CI" in os.environ else "dev")
