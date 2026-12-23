"""Tests de scripts/check_commit_msg.py : messages conformes admis, chaque
ecart observe en echec, y compris par les modes --range (depot git temporaire) et
--pr (variables d'environnement).

Usage : python -m pytest tests/test_check_commit_msg.py
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_commit_msg.py"
sys.path.insert(0, str(SCRIPT.parent))
from check_commit_msg import issues  # noqa: E402

VALID = [
    "fix: corrige le hook",
    "docs: met à jour SETUP\n\nLe pourquoi du changement.",
    "build: PDF généré par pandoc",
    "Merge branch 'x' into main",
    "feat: ajout\n\n# ligne de commentaire ignoree par git",
]

BROKEN = [
    ("sans prefixe", "Corrige le hook", "prefixe"),
    ("prefixe hors liste", "style: espaces", "prefixe"),
    ("point final", "fix: corrige le hook.", "point"),
    ("trop long", "docs: " + "mot " * 60, "mots"),
    ("co-auteur Claude", "feat: x\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>", "attribution"),
    ("co-auteur Copilot", "feat: x\n\nCo-authored-by: Copilot <copilot@github.com>", "attribution"),
    ("mention generee", "feat: x\n\nGenerated with Claude Code", "attribution"),
    ("mention generee fr", "feat: x\n\nGénéré avec l'IA", "attribution"),
]


class TestCheckCommitMsg:
    @pytest.mark.parametrize("message", VALID)
    def test_valid_messages(self, message):
        text = "\n".join(l for l in message.splitlines() if not l.startswith("#"))
        assert issues(text.strip()) == []

    @pytest.mark.parametrize("name, message, expected", BROKEN)
    def test_broken_messages(self, name, message, expected):
        found = issues(message)
        assert any(expected in e for e in found), f"{name} : {found}"


def run(*args: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    # GITHUB_ACTIONS est fixe par le test, pas herite : meme resultat en local et en CI.
    base_env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd, env={**base_env, **(env or {})},
        capture_output=True, text=True, stdin=subprocess.DEVNULL,
    )


class TestRange:
    """--range : un commit conforme passe, un commit non conforme est signale."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.d = tmp_path
        self.git("init", "-q")
        self.shas = [self.commit(m) for m in ("chore: base", "fix: conforme", "Corrige sans prefixe")]

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=", *args],
            cwd=self.d, capture_output=True, text=True, check=True,
        ).stdout.strip()

    def commit(self, message: str) -> str:
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_range_valid(self):
        r = run("--range", f"{self.shas[0]}..{self.shas[1]}", cwd=self.d)
        assert r.returncode == 0, r.stderr

    def test_range_with_issue(self):
        r = run("--range", f"{self.shas[0]}..{self.shas[2]}", cwd=self.d)
        assert r.returncode == 1
        assert f"{self.shas[2][:7]} : sujet sans prefixe" in r.stderr
        assert self.shas[1][:7] not in r.stderr

    def test_range_unreadable(self):
        r = run("--range", "nulle..part", cwd=self.d)
        assert r.returncode == 1
        assert "plage illisible" in r.stderr


class TestPr:
    """--pr : seule l'attribution d'IA est controlee, dans le titre et la description."""

    def test_pr_valid(self):
        r = run("--pr", env={"PR_TITLE": "docs: x", "PR_BODY": "## Contexte\n\nPDF genere par pandoc."})
        assert r.returncode == 0, r.stderr

    def test_pr_body_attributed(self):
        r = run("--pr", env={"PR_TITLE": "docs: x", "PR_BODY": "Generated with [Claude Code](https://claude.com)"})
        assert r.returncode == 1
        assert "description de la pull request" in r.stderr

    def test_pr_title_attributed(self):
        r = run("--pr", env={"PR_TITLE": "feat: x, genere par l'IA", "PR_BODY": ""})
        assert r.returncode == 1
        assert "titre de la pull request" in r.stderr

    def test_annotations(self):
        attributed = {"PR_TITLE": "docs: x", "PR_BODY": "Generated with Claude Code"}
        r = run("--pr", env=attributed)
        assert "::error" not in r.stdout, "annotation emise hors CI"
        r = run("--pr", env={**attributed, "GITHUB_ACTIONS": "true"})
        assert "::error title=check_commit_msg.py::description de la pull request" in r.stdout
