"""Perfis do Hypothesis para os testes do domínio.

`ci` é carregado quando a variável de ambiente CI existe (o GitHub Actions a define); fora
dela, vale `dev`. Os dois usam `deadline=None`, para um teste não falhar só porque o runner
estava lento. Falha encontrada pelo Hypothesis vira exemplo fixo (`@example`).
"""

import os

from hypothesis import settings

settings.register_profile("dev", max_examples=100, deadline=None)
settings.register_profile("ci", max_examples=500, deadline=None, print_blob=True)
settings.load_profile("ci" if "CI" in os.environ else "dev")
