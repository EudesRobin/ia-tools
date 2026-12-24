"""Tests de scripts/validate.py : chaque controle est observe en echec sur un
cas construit pour echouer, et le depot reel passe le validateur (AGENTS.md,
DoD des scripts). Chaque cas opere sur une copie du depot dans un dossier
temporaire.

Usage : python -m pytest tests/test_validate.py
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def copy_repo(dest: Path) -> None:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    for rel in out.stdout.splitlines():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)


def append_to(rel: str, text: str):
    def f(d: Path) -> None:
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(text)
    return f


def replace_once(rel: str, before: str, after: str):
    def f(d: Path) -> None:
        p = d / rel
        t = p.read_text(encoding="utf-8")
        assert before in t, f"motif absent de {rel} : {before!r}"
        p.write_text(t.replace(before, after, 1), encoding="utf-8")
    return f


# En-tete et separateur du tableau de la carte des dependances dans README.md,
# cellules alignees ou non.
DEPS_HEADER_RE = re.compile(r"^\|\s*Outil\s*\|\s*Dépend de\s*\|\s*Usage\s*\|\n\|[-:| ]+\|\n", re.M)


def add_dependency_row(row: str):
    """Ajoute une ligne en tete de la carte des dependances de README.md."""
    def f(d: Path) -> None:
        p = d / "README.md"
        t = p.read_text(encoding="utf-8")
        m = DEPS_HEADER_RE.search(t)
        assert m, "en-tete de la carte des dependances absent de README.md"
        p.write_text(t[:m.end()] + row + t[m.end():], encoding="utf-8")
    return f


def unregister_doc(name: str):
    """Retire un document de la table de docs/DOC_MAP.md et ne le cite plus que
    dans la prose de ce fichier."""
    def f(d: Path) -> None:
        p = d / "docs" / "DOC_MAP.md"
        lines = p.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if not (line.startswith("|") and f"]({name}" in line)]
        assert len(kept) < len(lines), f"{name} absent de la table de DOC_MAP.md"
        p.write_text("\n".join([*kept, "", f"Voir [{name}]({name}).", ""]), encoding="utf-8")
    return f


# (nom, alteration, fragment attendu dans la sortie)

CASES = [
    ("ancre interne morte", append_to("docs/SETUP.md", "\n[x](#nulle-part)\n"), "ancre interne introuvable"),
    ("ancre externe morte", append_to("README.md", "\n[x](docs/SETUP.md#nulle-part)\n"), "ancre introuvable"),
    ("ancre d'un titre en bloc de code",
     append_to("docs/SETUP.md", "\n```\n## Dans un bloc\n```\n\n[x](#dans-un-bloc)\n"), "ancre interne introuvable"),
    ("ancre d'un separateur pris pour un titre",
     append_to("docs/SETUP.md", "\nPas un titre\n\n---\n\n[x](#pas-un-titre)\n"), "ancre interne introuvable"),
    ("ancre d'un element de liste pris pour un titre",
     append_to("docs/SETUP.md", "\n- Pas un titre\n---\n\n[x](#--pas-un-titre)\n"), "ancre interne introuvable"),
    ("document cite dans DOC_MAP.md hors de la table", unregister_doc("PREREQUIS.md"),
     "docs/PREREQUIS.md : non enregistre dans la table de docs/DOC_MAP.md"),
    ("lien relatif mort", append_to("README.md", "\n[x](./absent.md)\n"), "lien relatif mort"),
    ("lien de reference mort", append_to("README.md", "\n[r]: ./absent.md\n"), "lien relatif mort"),
    ("lien de skill hors de son dossier", append_to("skills/setup-harness/SKILL.md", "\n[x](../../docs/SETUP.md)\n"), "hors du dossier de l'outil"),
    ("lien d'agent hors de son perimetre", append_to("agents/audit-docs.md", "\n[x](../docs/SETUP.md)\n"), "hors du dossier de l'outil"),
    ("chemin Windows", append_to("README.md", "\nC:\\Users\\quelquun\\x\n"), "chemin local en dur"),
    ("chemin avec des slashs", append_to("README.md", "\nC:/Users/quelquun/x\n"), "chemin local en dur"),
    ("chemin macOS", append_to("README.md", "\n/Users/quelquun/x\n"), "chemin local en dur"),
    ("placeholder non declare", append_to("skills/setup-harness/SKILL.md", "\n{INCONNU}\n"), "placeholder non declare"),
    ("name different du dossier", replace_once("skills/setup-harness/SKILL.md", "name: setup-harness", "name: autre"), "name='autre'"),
    ("cle de front-matter inconnue", replace_once("agents/audit-docs.md", "tools:", "modele: x\ntools:"), "cle de front-matter non prevue"),
    ("cle de front-matter inconnue dans une skill",
     replace_once("skills/setup-harness/SKILL.md", "description: >-", "modele: x\ndescription: >-"),
     "cle de front-matter non prevue 'modele'"),
    ("cle de parametre utilisateur sans le prefixe de l'outil",
     replace_once("skills/rapport-conso/SKILL.md", "| `rapport-conso.jour_reset`  |", "| `autre.jour_reset`  |"),
     "skills/rapport-conso/SKILL.md : cle de parametre utilisateur sans le prefixe 'rapport-conso.' : autre.jour_reset"),
    ("tools d'agent absent", replace_once("agents/audit-docs.md", "tools: Read, Grep, Glob, TodoWrite\n", ""), "champ 'tools'"),
    ("outil hors inventaire", append_to("skills/neuve/SKILL.md", "---\nname: neuve\ndescription: Test.\n---\n"), "absent de l'inventaire"),
    ("syntaxe Python", append_to("scripts/install.py", "\ndef (:\n"), "erreur de syntaxe"),
    ("syntaxe Python d'une skill", append_to("skills/clean-android-tv/adb_tv.py", "\ndef (:\n"),
     "skills/clean-android-tv/adb_tv.py:"),
    ("syntaxe Python d'une suite de tests", append_to("tests/test_install.py", "\ndef (:\n"), "tests/test_install.py:"),
    ("suite de tests hors de tests/", append_to("scripts/test_neuf.py", "import unittest\n"), "scripts/test_neuf.py : suite de tests hors de tests/"),
    ("suite de tests non lancee par la CI", append_to("tests/test_neuf.py", "import unittest\n"),
     "tests/test_neuf.py : non lance par .github/workflows/validate.yml"),
    ("suite de tests lancee par la CI introuvable",
     replace_once(".github/workflows/validate.yml", "pytest tests/test_adb_tv.py", "pytest tests/test_absent.py"),
     "lance tests/test_absent.py, introuvable"),
    ("JSON d'enregistrement", replace_once(".claude/settings.json", "{", "{ ,"), "JSON invalide"),
    ("script de hook introuvable", replace_once(".github/hooks/validate-tool.json", "validate-tool.ps1", "absent.ps1"), "script de hook introuvable"),
    ("status line hors inventaire", append_to("statuslines/claude/neuve/STATUSLINE.md", "# Status line\n"), "statuslines/claude/neuve : absent de l'inventaire"),
    ("script de status line manquant", lambda d: (d / "statuslines/claude/usage-session/statusline.ps1").unlink(), "statusline.ps1 manquant"),
    ("status line hors dossier d'agent hote", append_to("statuslines/neuve/STATUSLINE.md", "# Status line\n"), "statuslines/neuve : pas un dossier d'agent hote"),
    ("hook ni distribue ni local", append_to("hooks/neuf/HOOK.md", "# Hook — neuf\n"),
     "hooks/neuf : hook ni declare dans DISTRIBUTED_HOOKS ni local"),
    ("HOOK.md manquant", lambda d: (d / "hooks/read-anchor/HOOK.md").unlink(), "hooks/read-anchor/HOOK.md manquant"),
    ("script de hook distribue manquant", lambda d: (d / "hooks/read-anchor/read-anchor.ps1").unlink(),
     "hooks/read-anchor/read-anchor.ps1 manquant (DISTRIBUTED_HOOKS)"),
    ("hook declare sans dossier",
     replace_once("scripts/install.py", 'DISTRIBUTED_HOOKS = {\n', 'DISTRIBUTED_HOOKS = {\n    "absent": {"script": "x.ps1"},\n'),
     "hook declare sans dossier hooks/absent/"),
    ("cle optional non booleenne", replace_once("scripts/install.py", '"optional": True', '"optional": "oui"'),
     "['optional'] doit etre un booleen"),
    ("lien de hook distribue hors de son dossier", append_to("hooks/read-anchor/HOOK.md", "\n[x](../../docs/SETUP.md)\n"),
     "hors du dossier de l'outil"),
    ("titre en proposition", append_to("docs/SETUP.md", "\n## Ce qu'il fait\n"), "titre en proposition"),
    ("titre numerote en proposition", append_to("docs/SETUP.md", "\n## 9. Quand y recourir\n"), "titre en proposition"),
    ("en-tete de colonne en proposition", append_to("docs/SETUP.md", "\n| Outil | Ce qu'il fait |\n|---|---|\n| a | b |\n"),
     "en-tete de colonne en proposition"),
    ("en-tete de colonne d'un seul mot en proposition",
     append_to("docs/SETUP.md", "\n| Outil | Quand |\n|---|---|\n| a | b |\n"), "en-tete de colonne en proposition 'Quand'"),
    ("sous-titre en proposition apres deux-points", append_to("docs/SETUP.md", "\n### Outil : comment l'installer\n"),
     "titre en proposition 'Outil : comment"),
    ("sous-titre en proposition apres un tiret", append_to("docs/SETUP.md", "\n### 9. Outil — ce qu'il fait\n"),
     "titre en proposition '9. Outil"),
    ("script PowerShell non ASCII", append_to("hooks/read-anchor/read-anchor.ps1", "\n# Hook — essai\n"),
     "caractere non ASCII dans un script PowerShell"),
    ("document hors table", append_to("docs/NOUVEAU.md", "# Nouveau\n"), "non enregistre"),
    ("test lance sans pytest par la CI",
     replace_once(".github/workflows/validate.yml", "-m pytest tests/test_adb_tv.py", "tests/test_adb_tv.py"),
     "tests/test_adb_tv.py : non lance par .github/workflows/validate.yml"),
    ("journal mal forme", replace_once("CHANGELOG.md", "### 🚀 Nouveautés", "### Divers"), "rubrique non prevue 'Divers'"),
    ("journal manquant", lambda d: (d / "CHANGELOG.md").unlink(), "CHANGELOG.md manquant"),
    ("fichier non UTF-8", lambda d: (d / "README.md").write_text("# Titre\n", encoding="utf-16"), "illisible en UTF-8"),
    ("dependance non declaree", append_to("skills/setup-harness/SKILL.md", "\nVoir la skill `pull-request`.\n"),
     "'setup-harness' s'appuie sur 'pull-request' sans le declarer"),
    ("dependance perimee", add_dependency_row("| [`setup-harness`](./skills/setup-harness/SKILL.md) | `pull-request` | x |\n"),
     "'setup-harness' -> 'pull-request' declare mais aucune reference"),
    ("renvoi a une section sans lien", append_to("docs/SETUP.md", "\nVoir le §2.\n"),
     "renvoi a une section sans lien vers son ancre"),
    ("renvoi a une section apres un lien sans ancre",
     append_to("docs/SETUP.md", "\nVoir [CONVENTIONS.md](CONVENTIONS.md) §1.9.\n"),
     "renvoi a une section sans lien vers son ancre"),
    ("fichier long sans sommaire", append_to("hooks/validate-tool/HOOK.md", "\nLigne.\n" * 20), "sommaire absent"),
    ("fichier embarque long sans sommaire",
     append_to("skills/pull-request/conventions-defaut.md", "\nLigne.\n" * 100), "sommaire absent"),
    ("section absente du sommaire", append_to("docs/SETUP.md", "\n## Section neuve\n"),
     "section '#section-neuve' absente du sommaire"),
    ("renvoi de script sans ancre", append_to("scripts/install.py", "\n# Voir docs/SETUP.md section 5.\n"),
     "scripts/install.py:"),
    ("renvoi de script vers une ancre introuvable",
     append_to("hooks/read-anchor/read-anchor.ps1", "\n# docs/SETUP.md#nulle-part\n"),
     "ancre introuvable 'docs/SETUP.md#nulle-part'"),
    ("dependance vers un outil inconnu", add_dependency_row("| [`setup-harness`](./skills/setup-harness/SKILL.md) | `inexistant` | x |\n"),
     "outil inconnu 'inexistant'"),
    ("syntaxe PowerShell", append_to("hooks/validate-tool/validate-tool.ps1", "\nif ($x {\n"),
     "erreur de syntaxe PowerShell"),
    ("syntaxe PowerShell d'une status line",
     append_to("statuslines/claude/usage-session/statusline.ps1", "\nif ($x {\n"),
     "statuslines/claude/usage-session/statusline.ps1:"),
]


class TestValidate:
    def run_validate(self, alteration=None, ci: bool = False, encoding: str | None = None) -> subprocess.CompletedProcess:
        # GITHUB_ACTIONS est fixe par le test, pas herite : meme resultat en local et en CI.
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
        if ci:
            env["GITHUB_ACTIONS"] = "true"
        if encoding:
            env["PYTHONIOENCODING"] = encoding
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            copy_repo(d)
            if alteration:
                alteration(d)
            return subprocess.run(
                [sys.executable, str(d / "scripts" / "validate.py")],
                cwd=d, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                encoding=encoding, errors="replace" if encoding else None,
            )

    def test_real_repo_passes(self):
        r = self.run_validate()
        assert r.returncode == 0, r.stdout + r.stderr

    # validate.py saute le controle de syntaxe PowerShell quand pwsh est absent.
    @pytest.mark.usefixtures("pwsh")
    @pytest.mark.parametrize("name, alteration, expected", CASES, ids=[name for name, _, _ in CASES])
    def test_broken_case_fails(self, name, alteration, expected):
        r = self.run_validate(alteration)
        assert r.returncode == 1, f"{name} : passe encore"
        assert expected in r.stdout, f"{name} : message attendu absent"

    def test_declared_dependency_passes(self):
        """Une reference a un autre outil, declaree dans la carte, est admise."""
        def declared(d: Path) -> None:
            append_to("skills/setup-harness/SKILL.md", "\nVoir la skill `pull-request`.\n")(d)
            add_dependency_row("| [`setup-harness`](./skills/setup-harness/SKILL.md) | `pull-request` | x |\n")(d)
        r = self.run_validate(declared)
        assert r.returncode == 0, r.stdout + r.stderr

    def test_skill_model_passes(self):
        """Le champ model est admis dans le front-matter d'une skill."""
        r = self.run_validate(replace_once("skills/setup-harness/SKILL.md",
                                           "description: >-", "model: haiku\ndescription: >-"))
        assert r.returncode == 0, r.stdout + r.stderr

    def test_infinitive_titles_pass(self):
        """Titre, sous-titre et en-tete de colonne a l'infinitif : forme admise,
        qui n'est pas une proposition."""
        r = self.run_validate(append_to("docs/SETUP.md",
                                        "\n### 9. Publier une version\n\n### Outil : installer le paquet\n\n"
                                        "### Outil — comparer les versions\n\n"
                                        "| Outil | Vérifier |\n|---|---|\n| a | b |\n"))
        assert r.returncode == 0, r.stdout + r.stderr

    def test_anchor_targets_pass(self):
        """Titre setext, ancre explicite, titre avec code et lien, ancre
        encodee dans l'URL : cibles admises, comme par le hook read-anchor."""
        def targets(d: Path) -> None:
            append_to("docs/SETUP.md",
                      "\nTitre souligné de test\n======================\n\n"
                      "<a id=\"ancre-de-test\"></a>\n\n"
                      "### Titre `a/<nom>/` [lien](../README.md)\n\n"
                      "[a](#titre-souligné-de-test) [b](#ancre-de-test) [c](#titre-anom-lien)\n")(d)
            append_to("README.md", "\n[d](docs/SETUP.md#titre-soulign%C3%A9-de-test)\n")(d)
        r = self.run_validate(targets)
        assert r.returncode == 0, r.stdout + r.stderr

    def test_section_refs_pass(self):
        """Renvois admis : lien vers une ancre, § dans du code, plage dont
        chaque borne est un lien, renvoi de script vers une ancre existante,
        encodee ou non."""
        def refs(d: Path) -> None:
            append_to("docs/SETUP.md",
                      "\n[§2](#2-procédure-dinstallation) et "
                      "[CONVENTIONS.md §1.9](CONVENTIONS.md#19-registre-de-rédaction), "
                      "`§3` ; [§1](#1-agents-hôtes-cibles-et-placeholders) à [§2](#2-procédure-dinstallation).\n\n"
                      "```\nvoir §4\n```\n")(d)
            append_to("scripts/install.py", "\n# docs/SETUP.md#5-hooks, docs/SETUP.md#2-proc%C3%A9dure-dinstallation\n")(d)
        r = self.run_validate(refs)
        assert r.returncode == 0, r.stdout + r.stderr

    def test_unanchored_link_and_procedure_pass(self):
        """Un lien sans ancre vise le fichier entier ; une procedure qui contient
        son suivi de progression se lit d'un bloc et se passe de sommaire."""
        def plain(d: Path) -> None:
            append_to("README.md", "\n[x](docs/SETUP.md)\n")(d)
            append_to("skills/pull-request/conventions-defaut.md",
                      "\n## Suivi de progression — impératif\n\n**Tâches**\n- [ ] Phase 1\n" + "\nLigne.\n" * 100)(d)
        r = self.run_validate(plain)
        assert r.returncode == 0, r.stdout + r.stderr

    def test_output_encoding(self):
        """Sur une sortie qui ne sait pas coder un caractere de l'ecart (console
        cp1252), l'ecart est affiche, et non masque par une trace Python."""
        r = self.run_validate(replace_once("CHANGELOG.md", "### 🚀 Nouveautés", "### 🧪 Divers"), encoding="cp1252")
        assert r.returncode == 1, r.stdout + r.stderr
        assert "Traceback" not in r.stderr
        assert "rubrique non prevue" in r.stdout

    def test_annotations(self):
        """En CI, chaque ecart est emis en annotation rattachee a son fichier et a sa ligne."""
        dead_link = append_to("README.md", "\n[x](./absent.md)\n")
        r = self.run_validate(dead_link)
        assert "::error" not in r.stdout, "annotation emise hors CI"
        r = self.run_validate(dead_link, ci=True)
        expected_line = len((ROOT / "README.md").read_text(encoding="utf-8").splitlines()) + 2
        assert (
            f"::error file=README.md,line={expected_line},title=validate.py::README.md:{expected_line} : lien relatif mort"
            in r.stdout
        )
        r = self.run_validate(append_to("scripts/install.py", "\ndef (:\n"), ci=True)
        assert re.search(r"::error file=scripts/install\.py,line=\d+,title=validate\.py::", r.stdout)
