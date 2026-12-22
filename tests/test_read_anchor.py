"""Tests du hook hooks/read-anchor/read-anchor.ps1 : chaque payload PreToolUse
est passe au script sur son entree standard, sous PowerShell 7
(pwsh), et la sortie JSON est comparee aux arguments attendus, pour
Claude Code (updatedInput) et pour Copilot CLI (modifiedArgs) (AGENTS.md, DoD
des scripts).

Usage : python -m pytest tests/test_read_anchor.py
"""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "hooks" / "read-anchor" / "read-anchor.ps1"

pytestmark = pytest.mark.usefixtures("pwsh")

DOC = """---
titre: exemple
# commentaire YAML
---
# Titre

Introduction.

## Section A

a1

### Sous-section A.1

```markdown
## Faux titre dans un bloc
```

a11

## Section B — fin

b1

## Section A

doublon

## Dépendances et `code` [lien](x.md)

dernier

Titre souligné
==============

<a id="Ancre-Seule"></a>

### Sous-titre ancré

texte

Sous-titre
souligné
----------

contenu <a name="ancre-en-ligne"></a> ici

### Fin

suite

---

après la ligne

#### Chemin `a/<nom>/` et <em>balise</em>

texte

- élément
---
"""
LINES = DOC.splitlines()


def line_of(text: str, occurrence: int = 1) -> int:
    """Numero (a partir de 1) de la n-ieme ligne egale a text."""
    found = [i + 1 for i, line in enumerate(LINES) if line == text]
    return found[occurrence - 1]


def span(start: str, end_before: str | None, occurrence: int = 1, end_occurrence: int = 1):
    """(premiere, derniere) ligne d'une section, de son titre jusqu'a la ligne
    qui precede end_before, ou jusqu'a la fin du fichier."""
    first = line_of(start, occurrence)
    last = line_of(end_before, end_occurrence) - 1 if end_before else len(LINES)
    return first, last

# Ancre et (premiere, derniere) ligne attendues.
SECTIONS = [
    ("section-a", span("## Section A", "## Section B — fin")),
    ("sous-section-a1", span("### Sous-section A.1", "## Section B — fin")),
    ("section-b--fin", span("## Section B — fin", "## Section A", end_occurrence=2)),
    ("section-a-1", span("## Section A", "## Dépendances et `code` [lien](x.md)", occurrence=2)),
    ("d%C3%A9pendances-et-code-lien", span("## Dépendances et `code` [lien](x.md)", "Titre souligné")),
    ("Titre", span("# Titre", "Titre souligné")),
    # Titres setext : niveau 1 (===), niveau 2 (---) sur plusieurs lignes.
    ("titre-souligné", span("Titre souligné", None)),
    ("sous-titre-souligné", span("Sous-titre", None)),
    # Ancre explicite seule avant un titre : section du titre, depuis l'ancre.
    ("ancre-seule", span('<a id="Ancre-Seule"></a>', "Sous-titre")),
    ("sous-titre-ancré", span("### Sous-titre ancré", "Sous-titre")),
    # Ancre explicite dans un paragraphe : jusqu'a la fin de sa section.
    ("ancre-en-ligne", span("contenu <a name=\"ancre-en-ligne\"></a> ici", None)),
    # --- apres une ligne vide : separateur, pas titre ; ### Fin court jusqu'a la fin.
    ("fin", span("### Fin", None)),
    # Balise HTML retiree du slug, sauf dans le code entre accents graves.
    ("chemin-anom-et-balise", span("#### Chemin `a/<nom>/` et <em>balise</em>", None)),
]
FIRST, LAST = span("## Section A", "## Section B — fin")
# Entree d'un payload de Copilot CLI et modifiedArgs attendu, pour le chemin du document.
COPILOT = {
    "view, entree objet": (
        lambda doc: {"tool_input": {"path": f"{doc}#section-a"}},
        lambda doc: {"path": doc, "view_range": [FIRST, LAST]},
    ),
    "view, entree en chaine JSON": (
        lambda doc: {"tool_input": json.dumps({"path": f"{doc}#section-a"})},
        lambda doc: {"path": doc, "view_range": [FIRST, LAST]},
    ),
    "format natif toolArgs": (
        lambda doc: {"toolArgs": json.dumps({"path": f"{doc}#section-a"})},
        lambda doc: {"path": doc, "view_range": [FIRST, LAST]},
    ),
    "cles de Read": (
        lambda doc: {"tool_input": {"file_path": f"{doc}#section-a"}},
        lambda doc: {"file_path": doc, "offset": FIRST, "limit": LAST - FIRST + 1},
    ),
    "ancre introuvable": (
        lambda doc: {"tool_input": {"path": f"{doc}#absente"}},
        lambda doc: {"path": doc},
    ),
    "lecture deja restreinte": (
        lambda doc: {"tool_input": {"path": f"{doc}#section-a", "view_range": [1, 2]}},
        None,
    ),
}


class TestReadAnchor:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        # Dossier accentue : le chemin traverse stdin et stdout du script.
        self.dir = tmp_path / "réf"
        self.dir.mkdir()
        (self.dir / "doc.md").write_text(DOC, encoding="utf-8")
        (self.dir / "script.py").write_text("print(1)\n", encoding="utf-8")
        (self.dir / "litteral.md#ancre").write_text("# Titre\n", encoding="utf-8")
        self.doc = str(self.dir / "doc.md")

    def run_hook(self, payload, agent: str = "claude"):
        """(code, sortie decodee ou None, erreur) du script pour ce payload."""
        data = payload if isinstance(payload, str) else json.dumps(payload)
        r = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(SCRIPT), "-Agent", agent],
            input=data.encode("utf-8"), capture_output=True, timeout=60,
        )
        out = r.stdout.decode("ascii").strip()
        return r.returncode, (json.loads(out) if out else None), r.stderr.decode("utf-8", "replace")

    def read_payload(self, file_path: str, **extra) -> dict:
        return {"cwd": str(self.dir), "tool_name": "Read", "tool_input": {"file_path": file_path, **extra}}

    def claude(self, file_path: str, **extra):
        code, out, err = self.run_hook(self.read_payload(file_path, **extra))
        assert code == 0, err
        return out

    def assert_range(self, out, path: str, first: int, last: int, **kept):
        assert out is not None, "aucune sortie"
        hso = out["hookSpecificOutput"]
        assert hso["hookEventName"] == "PreToolUse"
        assert "permissionDecision" not in hso
        assert hso["updatedInput"] == {"file_path": path, **kept, "offset": first, "limit": last - first + 1}
        assert "additionalContext" not in hso

    @pytest.mark.parametrize("anchor, expected", SECTIONS, ids=[anchor for anchor, _ in SECTIONS])
    def test_sections(self, anchor, expected):
        self.assert_range(self.claude(f"{self.doc}#{anchor}"), self.doc, *expected)

    def test_relative_path_and_other_fields_kept(self):
        out = self.claude("doc.md#section-a", pages="")
        first, last = span("## Section A", "## Section B — fin")
        self.assert_range(out, "doc.md", first, last, pages="")

    @pytest.mark.parametrize("anchor", [
        "absente", "commentaire-yaml", "faux-titre-dans-un-bloc", "suite", "--élément", "",
    ])
    def test_unknown_anchor_reads_whole_file(self, anchor):
        """Ancre introuvable, titre du front-matter ou d'un bloc de code, ligne
        ou element de liste suivi d'un separateur --- : ancre retiree, fichier lu en entier."""
        out = self.claude(f"{self.doc}#{anchor}")
        assert out["hookSpecificOutput"] == {"hookEventName": "PreToolUse", "updatedInput": {"file_path": self.doc}}

    @pytest.mark.parametrize("name, extra", [
        ("doc.md", {}),
        ("doc.md#section-a", {"offset": 3}),
        ("doc.md#section-a", {"limit": 5}),
        ("litteral.md#ancre", {}),
        ("script.py#x", {}),
        ("absent.md#x", {}),
    ])
    def test_left_untouched(self, name, extra):
        """Aucune sortie : sans ancre, lecture deja restreinte, fichier dont le
        nom contient '#', fichier non Markdown, fichier absent."""
        assert self.claude(str(self.dir / name), **extra) is None

    @pytest.mark.parametrize("payload, expected", COPILOT.values(), ids=COPILOT)
    def test_copilot(self, payload, expected):
        """modifiedArgs pour Copilot CLI."""
        code, out, err = self.run_hook({"cwd": str(self.dir), "tool_name": "Read", **payload(self.doc)}, "copilot")
        assert code == 0, err
        assert out == (expected and {"modifiedArgs": expected(self.doc)})

    @pytest.mark.parametrize("payload", ["", "pas du json", "[]", '{"tool_input": 3}'])
    def test_never_blocks(self, payload):
        """Payload absent ou illisible : code 0, aucune sortie."""
        code, out, _ = self.run_hook(payload)
        assert code == 0
        assert out is None
