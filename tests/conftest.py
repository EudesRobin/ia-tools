"""Reglages communs aux suites de tests (docs/CONVENTIONS.md, « Tests »)."""

import os
import shutil

import pytest

# Variables GIT_* heritees d'un contexte git (hook, rebase --exec) : retirees, pour
# que git agisse sur le depot temporaire du test et non sur le depot appelant.
for _var in [v for v in os.environ if v.startswith("GIT_")]:
    del os.environ[_var]


@pytest.fixture(scope="session")
def pwsh():
    """Echec explicite, jamais un test saute, quand PowerShell 7 est absent."""
    if not shutil.which("pwsh"):
        pytest.fail("PowerShell 7 (pwsh) absent du PATH (docs/PREREQUIS.md)", pytrace=False)
