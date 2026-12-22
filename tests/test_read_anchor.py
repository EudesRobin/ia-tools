#!/usr/bin/env python3
"""Tests du hook hooks/read-anchor/read-anchor.ps1 : chaque payload PreToolUse
est passe au script sur son entree standard, sous PowerShell 7
(pwsh), et la sortie JSON est comparee aux arguments attendus, pour
Claude Code (updatedInput) et pour Copilot CLI (modifiedArgs) (AGENTS.md, DoD
des scripts).

Usage : python tests/test_read_anchor.py
Code de sortie : 0 si tout passe, 1 sinon, 2 si PowerShell 7 (pwsh) est absent.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "hooks" / "read-anchor" / "read-anchor.ps1"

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


class TestReadAnchor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        # Dossier accentue : le chemin traverse stdin et stdout du script.
        cls.dir = Path(cls._tmp.name) / "réf"
        cls.dir.mkdir()
        (cls.dir / "doc.md").write_text(DOC, encoding="utf-8")
        (cls.dir / "script.py").write_text("print(1)\n", encoding="utf-8")
        (cls.dir / "litteral.md#ancre").write_text("# Titre\n", encoding="utf-8")
        cls.doc = str(cls.dir / "doc.md")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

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

    def run_all(self, payloads: list, agent: str = "claude") -> list:
        """Resultats de run_hook pour ces payloads, executes en parallele, dans l'ordre."""
        with ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
            return list(pool.map(lambda payload: self.run_hook(payload, agent), payloads))

    def read_payload(self, file_path: str, **extra) -> dict:
        return {"cwd": str(self.dir), "tool_name": "Read", "tool_input": {"file_path": file_path, **extra}}

    def claude(self, file_path: str, **extra):
        code, out, err = self.run_hook(self.read_payload(file_path, **extra))
        self.assertEqual(code, 0, err)
        return out

    def assert_range(self, out, path: str, first: int, last: int, **kept):
        self.assertIsNotNone(out, "aucune sortie")
        hso = out["hookSpecificOutput"]
        self.assertEqual(hso["hookEventName"], "PreToolUse")
        self.assertNotIn("permissionDecision", hso)
        self.assertEqual(
            hso["updatedInput"], {"file_path": path, **kept, "offset": first, "limit": last - first + 1}
        )
        self.assertNotIn("additionalContext", hso)

    def test_sections(self):
        cases = [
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
        results = self.run_all([self.read_payload(f"{self.doc}#{anchor}") for anchor, _ in cases])
        for (anchor, (first, last)), (code, out, err) in zip(cases, results):
            with self.subTest(anchor=anchor):
                self.assertEqual(code, 0, err)
                self.assert_range(out, self.doc, first, last)

    def test_relative_path_and_other_fields_kept(self):
        out = self.claude("doc.md#section-a", pages="")
        first, last = span("## Section A", "## Section B — fin")
        self.assert_range(out, "doc.md", first, last, pages="")

    def test_unknown_anchor_reads_whole_file(self):
        """Ancre introuvable, titre du front-matter ou d'un bloc de code, ligne
        ou element de liste suivi d'un separateur --- : ancre retiree, fichier lu en entier."""
        anchors = ("absente", "commentaire-yaml", "faux-titre-dans-un-bloc", "suite", "--élément", "")
        results = self.run_all([self.read_payload(f"{self.doc}#{anchor}") for anchor in anchors])
        for anchor, (code, out, err) in zip(anchors, results):
            with self.subTest(anchor=anchor):
                self.assertEqual(code, 0, err)
                hso = out["hookSpecificOutput"]
                self.assertEqual(hso, {"hookEventName": "PreToolUse", "updatedInput": {"file_path": self.doc}})

    def test_left_untouched(self):
        """Aucune sortie : sans ancre, lecture deja restreinte, fichier dont le
        nom contient '#', fichier non Markdown, fichier absent."""
        cases = [
            (self.doc, {}),
            (f"{self.doc}#section-a", {"offset": 3}),
            (f"{self.doc}#section-a", {"limit": 5}),
            (str(self.dir / "litteral.md#ancre"), {}),
            (str(self.dir / "script.py#x"), {}),
            (str(self.dir / "absent.md#x"), {}),
        ]
        results = self.run_all([self.read_payload(path, **extra) for path, extra in cases])
        for (path, extra), (code, out, err) in zip(cases, results):
            with self.subTest(path=path, extra=extra):
                self.assertEqual(code, 0, err)
                self.assertIsNone(out)

    def test_copilot(self):
        """modifiedArgs pour Copilot CLI : view (path, view_range), entree objet ou
        chaine JSON, format natif toolArgs, ou cles de Read."""
        first, last = span("## Section A", "## Section B — fin")
        target = f"{self.doc}#section-a"
        cases = [
            ({"tool_input": {"path": target}}, {"path": self.doc, "view_range": [first, last]}),
            ({"tool_input": json.dumps({"path": target})}, {"path": self.doc, "view_range": [first, last]}),
            ({"toolArgs": json.dumps({"path": target})}, {"path": self.doc, "view_range": [first, last]}),
            ({"tool_input": {"file_path": target}},
             {"file_path": self.doc, "offset": first, "limit": last - first + 1}),
            ({"tool_input": {"path": f"{self.doc}#absente"}}, {"path": self.doc}),
            ({"tool_input": {"path": target, "view_range": [1, 2]}}, None),
        ]
        results = self.run_all(
            [{"cwd": str(self.dir), "tool_name": "Read", **payload} for payload, _ in cases], "copilot"
        )
        for (payload, expected), (code, out, err) in zip(cases, results):
            with self.subTest(payload=payload):
                self.assertEqual(code, 0, err)
                self.assertEqual(out, None if expected is None else {"modifiedArgs": expected})

    def test_never_blocks(self):
        """Payload absent ou illisible : code 0, aucune sortie."""
        payloads = ["", "pas du json", "[]", '{"tool_input": 3}']
        for payload, (code, out, _) in zip(payloads, self.run_all(payloads)):
            with self.subTest(payload=payload):
                self.assertEqual(code, 0)
                self.assertIsNone(out)


if __name__ == "__main__":
    if not shutil.which("pwsh"):
        print("test_read_anchor : PowerShell 7 (pwsh) absent du PATH", file=sys.stderr)
        sys.exit(2)
    result = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if result.wasSuccessful() else 1)
