"""Hypothesis profiles for the domain tests.

`ci` is loaded when the CI environment variable exists (GitHub Actions sets it); otherwise, `dev`
applies. Both use `deadline=None`, so a test does not fail just because the runner was slow. A
failure found by Hypothesis becomes a fixed example (`@example`).
"""

import os

from hypothesis import settings

settings.register_profile("dev", max_examples=100, deadline=None)
settings.register_profile("ci", max_examples=500, deadline=None, print_blob=True)
settings.load_profile("ci" if "CI" in os.environ else "dev")
