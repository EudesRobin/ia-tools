#!/usr/bin/env python3
"""Tests de scripts/install.py sur une cible temporaire (--target), pour chaque
agent hote : installation sur cible vide, idempotence, etat par outil, echec
d'ecriture signale, options retirees en 2.0.0 refusees,
validation prealable bloquant 'apply', settings.json jamais ecrit ; audit court a
identifiants sans contenu de fichier, 'apply' par --all et --confirm, conflit
remplace par la version du depot apres sauvegarde, identifiant perime refuse ;
fichier local seul et outil retire du depot supprimes apres sauvegarde, outil
retire modifie localement laisse en place ; hook optionnel signale a part,
ignore par --all tant qu'il est absent, installe par --confirm ou par --all
nommant l'outil ; cle statusLine ecrite sur
identifiant confirme seulement, jamais par --all ; prerequis absents du PATH
signales pour les seuls outils examines (AGENTS.md, DoD des scripts ;
docs/SETUP.md).

Usage : python tests/test_install.py
Code de sortie : 0 si tout passe, 1 sinon.
"""

import contextlib
import importlib.util
import shutil
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from inprocess import run_script

# Variables GIT_* heritees d'un contexte git (hook, rebase --exec) : retirees, pour
# que git agisse sur le depot temporaire du test et non sur le depot appelant.
for _var in [v for v in os.environ if v.startswith("GIT_")]:
    del os.environ[_var]

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ("claude", "copilot")
INSTALL_SCRIPT = ROOT / "scripts" / "install.py"

# Resultats de validate.py et des lectures de git, identiques d'un audit a l'autre :
# aucun test ne modifie le depot reel.
_MEMO: dict = {}


def install(*options, env: dict | None = None, process: bool = False) -> subprocess.CompletedProcess:
    """install.py du depot, execute dans le processus du test."""
    return run_script(INSTALL_SCRIPT, *options, env=env, cwd=ROOT, memo=_MEMO, process=process)

# Outil de plusieurs fichiers, distribue a chaque agent hote sous le meme chemin.
TOOL = "skills/clean-android-tv"
EDITED = f"{TOOL}/SKILL.md"
DELETED = f"{TOOL}/paquets.md"

# Fichiers d'enregistrement des hooks, ecrits par apply --all hors des dossiers
# d'outils, et dossier des sauvegardes.
REGISTRATIONS = {"settings.json", "read-anchor.json"}
BACKUP = ".ia-tools-backup"

# Hook optionnel : installe sur demande explicite seulement.
OPTIONAL = "idea-save-actions"
OPTIONAL_DIR = f"hooks/{OPTIONAL}/"
OPTIONAL_SCRIPT = f"{OPTIONAL_DIR}{OPTIONAL}.ps1"

# Fichier de parametres utilisateur des tests (IA_TOOLS_CONFIG) : jamais le fichier
# reel de l'utilisateur. Il est initialise une fois par setUpModule, pour que
# les audits des autres classes n'aient aucune cle a proposer.
_CONFIG_TMP = tempfile.TemporaryDirectory()
os.environ["IA_TOOLS_CONFIG"] = str(Path(_CONFIG_TMP.name) / "local-config.json")


def setUpModule():
    with tempfile.TemporaryDirectory() as tmp:
        install("--agent", "claude", "--target", tmp, "apply", "--all")


def tearDownModule():
    _CONFIG_TMP.cleanup()


def run_install(agent: str, target: Path, *options: str) -> tuple[int, dict]:
    r = install("--agent", agent, "--target", target, "--json", *options)
    try:
        report = json.loads(r.stdout)["agents"][agent]
    except (ValueError, KeyError):
        raise AssertionError(f"sortie --json illisible (code {r.returncode}) : {r.stdout}{r.stderr}")
    return r.returncode, report


def counts(report: dict) -> dict:
    return {status: len(sources) for status, sources in report["classes"].items()}


class TestInstall(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_parity_with_real_process(self):
        """L'execution dans le processus du test donne le resultat d'un vrai lancement."""
        for options in (("--json",), (), ("--tool", "inconnu"), ("--absente",)):
            with self.subTest(options=options):
                args = ("--agent", "claude", "--target", self.tmp / "cible", *options)
                real, inprocess = install(*args, process=True), install(*args)
                self.assertEqual((inprocess.returncode, inprocess.stdout, inprocess.stderr),
                                 (real.returncode, real.stdout, real.stderr))

    def test_host_placeholder(self):
        """{AGENT_HOTE} vaut l'identifiant de l'agent hote vise."""
        install = load_install()
        for agent in AGENTS:
            with self.subTest(agent):
                subs = install.variables(agent, self.tmp, True)
                self.assertEqual(subs.get("{AGENT_HOTE}"), agent)

    def test_empty_target_then_idempotent(self):
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                code, r = run_install(agent, target, "apply", "--all")
                self.assertEqual(code, 0, r)
                self.assertTrue(r["ecrits"], f"{agent} : rien n'a ete ecrit")
                # Le hook optionnel n'est pas installe par --all.
                expected = [s for s in r["classes"]["absent"] if not s.startswith(OPTIONAL_DIR)]
                self.assertEqual(sorted(r["ecrits"]), sorted(expected))
                self.assertEqual(r["echecs"], [])
                self.assertEqual(set(r["outils"].values()), {"installe", "optionnel"}, r["outils"])
                # Le chemin cible depend de l'agent hote (agent .md ou .agent.md) :
                # seul le nombre de fichiers presents est compare.
                # L'enregistrement des hooks s'ajoute aux fichiers des outils.
                present = [p for p in target.rglob("*") if p.is_file()
                           and BACKUP not in p.parts and p.name not in REGISTRATIONS]
                self.assertEqual(len(present), len(r["ecrits"]), f"{agent} : {present}")
                self.assertEqual(r["hooks_enregistres"], ["read-anchor"])
                code, r = run_install(agent, target)
                self.assertEqual(code, 0, r)
                n = counts(r)
                self.assertGreater(n["identique"], 0)
                self.assertEqual(sum(v for k, v in n.items() if k not in ("identique", "absent")), 0, n)
                self.assertTrue(all(s.startswith(OPTIONAL_DIR) for s in r["classes"]["absent"]), n)
                self.assertEqual(set(r["outils"].values()), {"a_jour", "optionnel"}, r["outils"])

    def test_write_failure_reported(self):
        """Une ecriture impossible est signalee et sort en 1, sans arreter les autres outils."""
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                (target / EDITED).mkdir(parents=True)  # un dossier a la place du fichier
                code, r = run_install(agent, target, "apply", "--all")
                self.assertEqual(code, 1, f"{agent} : un echec d'ecriture doit sortir en 1")
                self.assertIn(EDITED, r["echecs"])
                self.assertNotIn(EDITED, r["ecrits"])
                self.assertEqual(r["outils"]["clean-android-tv"], "echec")
                others = [s for s in r["ecrits"] if not s.startswith(TOOL + "/")]
                self.assertTrue(others, f"{agent} : les autres outils n'ont pas ete ecrits")

    def test_settings_json_only_hooks_key(self):
        """--all n'ajoute a settings.json que la cle hooks pour Claude Code, et
        n'y touche pas pour Copilot CLI."""
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                target.mkdir()
                settings = target / "settings.json"
                content = b'{\n  "model": "local"\n}\n'
                settings.write_bytes(content)
                code, r = run_install(agent, target, "apply", "--all")
                self.assertEqual(code, 0, r)
                if agent == "copilot":
                    self.assertEqual(settings.read_bytes(), content, "settings.json modifie")
                    continue
                data = json.loads(settings.read_text(encoding="utf-8"))
                self.assertEqual(list(data), ["model", "hooks"])
                self.assertEqual(data["model"], "local")


    def test_tool_option(self):
        """--tool restreint l'installation aux outils nommes."""
        code, r = run_install("claude", self.tmp / "tool", "--tool", "clean-android-tv", "apply", "--all")
        self.assertEqual(code, 0, r)
        self.assertTrue(r["ecrits"])
        self.assertTrue(all(s.startswith(TOOL + "/") for s in r["ecrits"]), r["ecrits"])

    def test_removed_options_refused(self):
        """--apply, --outil et --diff, retires en 2.0.0, sont refuses sans rien ecrire."""
        for options in (["--apply"], ["--outil", "clean-android-tv", "apply", "--all"],
                        ["--diff", EDITED]):
            with self.subTest(options[0]):
                target = self.tmp / options[0].strip("-")
                r = run_text("claude", target, *options)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(options[0], r.stderr)
                self.assertFalse(target.exists(), f"{options[0]} : ecriture faite")

    def test_validation_gates_apply(self):
        """Validateur en echec : 'apply' n'ecrit rien ; anomalie d'environnement : avertit."""
        spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
        install = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(install)
        for exit_code, expected, writes in ((1, 1, False), (2, 0, True)):
            with self.subTest(exit_code):
                validator = self.tmp / f"validator_{exit_code}.py"
                validator.write_text(f"import sys\nsys.exit({exit_code})\n", encoding="utf-8")
                target = self.tmp / f"target_{exit_code}"
                install.VALIDATOR = validator
                argv = ["install.py", "--agent", "claude", "--target", str(target), "apply", "--all"]
                out = io.StringIO()
                with unittest.mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
                    code = install.main()
                self.assertEqual(code, expected, out.getvalue())
                self.assertEqual(target.exists() and any(target.rglob("*")), writes, out.getvalue())
                self.assertIn("validation", out.getvalue())


    def test_tool_adds_declared_dependencies(self):
        """--tool installe aussi les dependances declarees, et les signale."""
        spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
        install = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(install)
        validator = self.tmp / "validator_ok.py"
        validator.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        readme = self.tmp / "README.md"
        readme.write_text(DEPS_README.format(tool="clean-android-tv", dep="setup-harness"), encoding="utf-8")
        install.VALIDATOR = validator
        install.README_FILE = readme
        target = self.tmp / "cible"
        argv = ["install.py", "--agent", "claude", "--target", str(target),
                "--tool", "clean-android-tv", "apply", "--all", "--json"]
        out = io.StringIO()
        with unittest.mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
            code = install.main()
        self.assertEqual(code, 0, out.getvalue())
        report = json.loads(out.getvalue())
        self.assertEqual(report["dependances_ajoutees"], ["setup-harness"])
        written = report["agents"]["claude"]["ecrits"]
        self.assertTrue(any(s.startswith("skills/setup-harness/") for s in written), written)
        self.assertTrue(any(s.startswith(TOOL + "/") for s in written), written)


def run_text(agent: str, target: Path, *options: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return install("--agent", agent, "--target", target, *options, env=env)


def provide(bin_dir: Path, command: str) -> None:
    """Commande factice, trouvee par shutil.which sous Windows comme ailleurs."""
    bin_dir.mkdir(exist_ok=True)
    for name in (command, f"{command}.bat"):
        path = bin_dir / name
        path.write_text("exit 0\n", encoding="utf-8")
        path.chmod(0o755)


def actions_of(target: Path, agent: str = "claude", kind: str = "outil",
               optional: bool = False) -> list[dict]:
    """Actions de l'audit d'un type donne : 'outil' par defaut, 'statusline'
    pour la cle de settings.json ; celles d'un outil optionnel absent avec
    optional, les autres sinon."""
    r = install("--agent", agent, "--target", target, "--json")
    return [a for a in json.loads(r.stdout)["actions"]
            if a["type"] == kind and a["optionnel"] == optional]


# Les assertions sur le contenu d'un fichier sont assorties d'un message
# court : un echec ne doit pas recopier le fichier dans la sortie.

# Fichier de plus de 400 lignes contenant un placeholder {AGENT_DIR} : un audit
# qui en recopierait le contenu se verrait.
BIG = f"{TOOL}/reference-adb.md"


class TestAuditApply(unittest.TestCase):
    """audit court a identifiants, sans contenu de fichier ; apply par --all et
    --confirm, la version du depot remplacant toute edition locale apres
    sauvegarde."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.target = self.tmp / "claude"
        run_install("claude", self.target, "apply", "--all")
        self.big = self.target / BIG
        lines = self.big.read_text(encoding="utf-8").splitlines(True)
        self.assertGreater(len(lines), 400)
        lines[10] = "ligne editee a la main, marqueur-local\n"
        self.local = "".join(lines)
        self.big.write_text(self.local, encoding="utf-8")
        (self.target / DELETED).unlink()

    def tearDown(self):
        self._tmp.cleanup()

    def conflict(self) -> dict:
        found = [a for a in actions_of(self.target) if a["etat"] == "conflit"]
        self.assertEqual([a["editions"] for a in found], [[BIG]])
        return found[0]

    def assert_overwritten(self, r: dict) -> None:
        self.assertEqual(r["resolus"], [BIG])
        install = load_install()
        subs = install.variables("claude", self.target.resolve(), True)
        expected = install.normalize(install.render((ROOT / BIG).read_bytes(), subs))
        got = install.normalize(self.big.read_bytes()) == expected
        self.assertTrue(got, "version du depot non adoptee")
        saved = (Path(r["sauvegarde"]) / BIG).read_text(encoding="utf-8")
        self.assertTrue(saved == self.local, "sauvegarde differente de la version locale")
        self.assertTrue((self.target / DELETED).is_file(), "outil non complete")
        self.assertEqual(actions_of(self.target), [])

    def test_audit_is_short_and_without_content(self):
        # Prerequis fournis : la longueur ne depend pas de la machine.
        bin_dir = self.tmp / "bin"
        for command in ("adb", "ccusage", "gh", "pwsh"):
            provide(bin_dir, command)
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
        r = run_text("claude", self.target, env=env)
        self.assertEqual(r.returncode, 1, r.stdout)
        # 15 lignes, plus 4 pour le hook optionnel idea-save-actions, non installe.
        self.assertLessEqual(len(r.stdout.splitlines()), 19, r.stdout)
        self.assertNotIn("marqueur-local", r.stdout)
        self.assertIn(self.conflict()["id"], r.stdout)
        self.assertIn(f"edition locale, sauvegardee puis remplacee : {BIG}", r.stdout)

    def test_unknown_choice_and_stale_id_refused(self):
        ident = self.conflict()["id"]
        for confirm in (f"{ident}=local", f"{ident}=depot", "0000"):
            with self.subTest(confirm):
                r = run_text("claude", self.target, "apply", "--confirm", confirm)
                self.assertEqual(r.returncode, 1)
                self.assertIn("rien n'est ecrit", r.stderr)
                self.assertEqual(self.big.read_text(encoding="utf-8"), self.local)
                self.assertFalse((self.target / DELETED).exists())
        # Cible modifiee apres l'audit : l'identifiant est perime.
        self.big.write_text(self.local + "autre edition\n", encoding="utf-8")
        r = run_text("claude", self.target, "apply", "--confirm", ident)
        self.assertIn("perime", r.stderr)
        self.assertTrue(self.big.read_text(encoding="utf-8").endswith("autre edition\n"))

    def test_all_overwrites_conflict_after_backup(self):
        code, r = run_install("claude", self.target, "apply", "--all")
        self.assertEqual(code, 0, r)
        self.assert_overwritten(r)

    def test_confirm_overwrites_conflict_after_backup(self):
        code, r = run_install("claude", self.target, "apply", "--confirm", self.conflict()["id"])
        self.assertEqual(code, 0, r)
        self.assert_overwritten(r)

    def test_confirm_one_update_only(self):
        other = self.tmp / "autre"
        run_install("claude", other, "apply", "--all")
        for rel in (DELETED, "skills/release/SKILL.md"):
            (other / rel).unlink()
        maj = {a["outil"]: a["id"] for a in actions_of(other)}
        self.assertEqual(set(maj), {"clean-android-tv", "release"}, maj)
        code, r = run_install("claude", other, "apply", "--confirm", maj["release"])
        self.assertEqual(code, 0, r)
        self.assertEqual(r["ecrits"], ["skills/release/SKILL.md"])
        self.assertFalse((other / DELETED).exists())

    def test_raw_copy_is_obsolete(self):
        """Une copie manuelle, placeholders non substitues, n'est pas un conflit."""
        other = self.tmp / "copie"
        run_install("claude", other, "apply", "--all")
        (other / BIG).write_bytes((ROOT / BIG).read_bytes())
        code, r = run_install("claude", other)
        self.assertEqual(code, 0, r)
        self.assertIn(BIG, r["classes"]["obsolete"])

    def test_apply_needs_selection(self):
        r = run_text("claude", self.tmp / "vide", "apply")
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.tmp / "vide").exists())


def load_install():
    spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestLocalOnly(unittest.TestCase):
    """Fichier present seulement en local dans le dossier d'un outil du depot :
    supprime apres sauvegarde par apply."""

    EXTRA = f"{TOOL}/notes-perso.md"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.target = Path(self._tmp.name) / "claude"
        run_install("claude", self.target, "apply", "--all")
        (self.target / self.EXTRA).write_text("ajout local\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_audit_lists_deletion_then_apply_deletes(self):
        found = [a for a in actions_of(self.target) if a["suppressions"]]
        self.assertEqual([(a["outil"], a["suppressions"]) for a in found],
                         [("clean-android-tv", [self.EXTRA])])
        r = run_text("claude", self.target)
        self.assertIn(f"supprime apres sauvegarde : {self.EXTRA}", r.stdout)
        code, r = run_install("claude", self.target, "apply", "--all")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["supprimes"], [self.EXTRA])
        self.assertFalse((self.target / self.EXTRA).exists())
        saved = (Path(r["sauvegarde"]) / self.EXTRA).read_text(encoding="utf-8")
        self.assertEqual(saved, "ajout local\n")
        self.assertEqual(actions_of(self.target), [])


RETIRED = "setup-harness"


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
        cwd=cwd, check=True, capture_output=True,
    )


class TestRetired(unittest.TestCase):
    """Outil supprime du depot mais present en local : supprime apres
    sauvegarde s'il est intact, laisse en place s'il a ete modifie. Le depot
    est un clone temporaire, ou l'outil est supprime par un commit."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.clone, self.target = tmp / "depot", tmp / "claude"
        subprocess.run(["git", "clone", "-q", str(ROOT), str(self.clone)], check=True, capture_output=True)
        # Script en cours d'essai et validateur neutre : la carte des outils du
        # README cite encore l'outil supprime.
        shutil.copy(ROOT / "scripts" / "install.py", self.clone / "scripts" / "install.py")
        (self.clone / "scripts" / "validate.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        git(self.clone, "commit", "-q", "-am", "test: outillage")
        self.install("apply", "--all")
        self.local = self.target / "skills" / RETIRED
        self.assertTrue(self.local.is_dir())
        git(self.clone, "rm", "-q", "-r", f"skills/{RETIRED}")
        git(self.clone, "commit", "-q", "-m", "test: retrait")

    def tearDown(self):
        self._tmp.cleanup()

    def install(self, *options: str) -> tuple[int, dict]:
        r = subprocess.run(
            [sys.executable, str(self.clone / "scripts" / "install.py"),
             "--agent", "claude", "--target", str(self.target), "--json", *options],
            cwd=self.clone, capture_output=True, text=True, stdin=subprocess.DEVNULL,
        )
        try:
            out = json.loads(r.stdout)
        except ValueError:
            raise AssertionError(f"sortie --json illisible (code {r.returncode}) : {r.stderr}")
        return r.returncode, out

    def test_intact_retired_tool_deleted_after_backup(self):
        code, out = self.install()
        retired = [a for a in out["actions"] if a["outil"] == RETIRED]
        self.assertEqual([a["etat"] for a in retired], ["retire"], out["actions"])
        files = sorted(p.relative_to(self.target).as_posix() for p in self.local.rglob("*") if p.is_file())
        self.assertEqual(sorted(retired[0]["suppressions"]), files)
        code, out = self.install("apply", "--all")
        r = out["agents"]["claude"]
        self.assertEqual(code, 0, r)
        self.assertEqual(sorted(r["supprimes"]), files)
        self.assertFalse(self.local.exists(), "dossier de l'outil retire non supprime")
        self.assertTrue((self.target / "skills").is_dir())
        saved = Path(r["sauvegarde"]) / "skills" / RETIRED / "SKILL.md"
        self.assertTrue(saved.is_file(), "outil retire non sauvegarde")

    def test_modified_retired_tool_kept(self):
        skill = self.local / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "edition locale\n", encoding="utf-8")
        code, out = self.install("apply", "--all")
        r = out["agents"]["claude"]
        self.assertEqual(r["retires_modifies"], [RETIRED])
        self.assertEqual(r["supprimes"], [])
        self.assertTrue(skill.is_file(), "outil retire modifie supprime")


SCRIPT = "statuslines/usage-session/statusline.ps1"

HOOK_SCRIPT = "hooks/read-anchor/read-anchor.ps1"


def hook_state(report: dict, name: str) -> str:
    """Etat de l'enregistrement d'un hook dans le rapport d'un agent hote."""
    return next(h["etat"] for h in report["hooks"] if h["outil"] == name)


class TestHookRegistration(unittest.TestCase):
    """Enregistrement d'un hook distribue : inclus dans --all, merge dans la cle
    hooks de settings.json (Claude Code) ou dans hooks/<nom>.json (Copilot
    CLI) apres sauvegarde, autres cles et entrees conservees, entree perimee
    remplacee, fichier illisible jamais ecrit, hook local jamais installe."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def registration(self, agent: str, target: Path) -> Path:
        return target / ("settings.json" if agent == "claude" else "hooks/read-anchor.json")

    def ours(self, entries: list) -> list:
        # Chemin avec des slashs (Claude Code) ou des antislashs (Copilot CLI).
        return [e for e in entries if HOOK_SCRIPT in json.dumps(e).replace("\\\\", "/")]

    def test_all_merges_registration(self):
        others = {
            "claude": {"model": "x", "hooks": {
                "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "a"}]}],
                "Stop": [{"hooks": [{"type": "command", "command": "b"}]}]}},
            "copilot": {"version": 1, "hooks": {
                "PreToolUse": [{"type": "command", "bash": "a"}], "sessionStart": [{"type": "command", "bash": "b"}]}},
        }
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                reg = self.registration(agent, target)
                reg.parent.mkdir(parents=True)
                before = json.dumps(others[agent], indent=2)
                reg.write_text(before, encoding="utf-8")
                hooks = actions_of(target, agent, kind="hook")
                self.assertEqual([(a["outil"], a["etat"]) for a in hooks], [("read-anchor", "absent")])
                code, r = run_install(agent, target, "apply", "--all")
                self.assertEqual(code, 0, r)
                self.assertTrue((target / HOOK_SCRIPT).is_file(), "script du hook non installe")
                self.assertFalse((target / "hooks/validate-tool").exists(), "hook local installe")
                self.assertFalse((target / "hooks/README.md").exists(), "README de hooks/ installe")
                data = json.loads(reg.read_text(encoding="utf-8"))
                self.assertEqual(list(data), list(others[agent]))
                events = data["hooks"]
                self.assertEqual(list(events), list(others[agent]["hooks"]))
                self.assertEqual(events["PreToolUse"][0], others[agent]["hooks"]["PreToolUse"][0])
                self.assertEqual(len(self.ours(events["PreToolUse"])), 1)
                expected_cmd = "-Agent claude" if agent == "claude" else "-Agent copilot"
                self.assertIn(expected_cmd, json.dumps(events["PreToolUse"][-1]))
                saved = (Path(r["sauvegarde"]) / reg.relative_to(target)).read_text(encoding="utf-8")
                self.assertEqual(saved, before)
                self.assertEqual(hook_state(r, "read-anchor"), "enregistre")
                self.assertEqual(actions_of(target, agent, kind="hook"), [])

    def test_absent_file_created(self):
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                code, r = run_install(agent, target, "apply", "--all", "--tool", "read-anchor")
                self.assertEqual(code, 0, r)
                data = json.loads(self.registration(agent, target).read_text(encoding="utf-8"))
                self.assertEqual(len(self.ours(data["hooks"]["PreToolUse"])), 1)
                if agent == "copilot":
                    self.assertEqual(data["version"], 1)
                    self.assertEqual(data["hooks"]["PreToolUse"][0]["matcher"], "Read")
                    entry = data["hooks"]["PreToolUse"][0]
                    self.assertEqual(entry["powershell"], f'& "{(target / HOOK_SCRIPT).resolve()}" -Agent copilot')
                    self.assertNotIn("bash", entry)
                else:
                    self.assertEqual([h["if"] for h in data["hooks"]["PreToolUse"][0]["hooks"]],
                                     ["Read(//**/*.md#*)", "Read(//**/*.markdown#*)"])

    def test_stale_entry_replaced(self):
        target = self.tmp / "claude"
        target.mkdir()
        stale = {"matcher": "Read", "hooks": [
            {"type": "command", "command": f"powershell -File {target.as_posix()}/{HOOK_SCRIPT}"},
            {"type": "command", "command": "autre"}]}
        (target / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [stale]}}), encoding="utf-8")
        self.assertEqual([a["etat"] for a in actions_of(target, kind="hook")], ["perime"])
        code, r = run_install("claude", target, "apply", "--all")
        self.assertEqual(code, 0, r)
        entries = json.loads((target / "settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        self.assertEqual(entries[0], {"matcher": "Read", "hooks": [{"type": "command", "command": "autre"}]})
        self.assertEqual(len(self.ours(entries)), 1)
        self.assertEqual(actions_of(target, kind="hook"), [])

    def test_stale_copilot_entry_replaced(self):
        target = self.tmp / "copilot"
        reg = self.registration("copilot", target)
        reg.parent.mkdir(parents=True)
        stale = {"type": "command", "bash": f"pwsh -File {target.as_posix()}/{HOOK_SCRIPT}"}
        reg.write_text(json.dumps({"version": 1, "hooks": {"PreToolUse": [stale]}}), encoding="utf-8")
        self.assertEqual([a["etat"] for a in actions_of(target, "copilot", kind="hook")], ["perime"])
        code, r = run_install("copilot", target, "apply", "--all")
        self.assertEqual(code, 0, r)
        entries = json.loads(reg.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["matcher"], "Read")

    def test_confirm_hook_id_installs_script(self):
        target = self.tmp / "claude"
        (hook,) = actions_of(target, kind="hook")
        code, r = run_install("claude", target, "apply", "--confirm", hook["id"])
        self.assertEqual(code, 0, r)
        self.assertTrue((target / HOOK_SCRIPT).is_file(), "script du hook non installe")
        self.assertEqual(r["hooks_enregistres"], ["read-anchor"])
        self.assertFalse((target / "skills").exists(), "autre outil ecrit")

    def test_unreadable_registration_never_written(self):
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                reg = self.registration(agent, target)
                reg.parent.mkdir(parents=True)
                reg.write_text("{ pas du json", encoding="utf-8")
                self.assertEqual(actions_of(target, agent, kind="hook"), [])
                code, r = run_install(agent, target, "apply", "--all")
                self.assertEqual(reg.read_text(encoding="utf-8"), "{ pas du json")
                self.assertEqual(hook_state(r, "read-anchor"), "illisible")
                self.assertIn("read-anchor illisible", run_text(agent, target).stdout)


class TestOptionalHook(unittest.TestCase):
    """Hook optionnel : signale a part par l'audit, sans anomalie ; ignore par
    --all tant qu'il est absent, sauf s'il est nomme par --tool ; installe et
    enregistre par --confirm ; une fois installe, mis a jour comme tout outil."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def registration(self, agent: str, target: Path) -> Path:
        return target / ("settings.json" if agent == "claude" else f"hooks/{OPTIONAL}.json")

    def entries(self, agent: str, target: Path) -> list:
        reg = self.registration(agent, target)
        if not reg.is_file():
            return []
        events = json.loads(reg.read_text(encoding="utf-8")).get("hooks", {})
        return [e for e in events.get("PreToolUse", [])
                if OPTIONAL_SCRIPT in json.dumps(e).replace("\\\\", "/")]

    def test_audit_lists_optional_apart_without_anomaly(self):
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                code, r = run_install(agent, target)
                self.assertEqual(code, 0, r)
                self.assertEqual(r["outils"][OPTIONAL], "optionnel")
                self.assertEqual(r["optionnels"], [OPTIONAL])
                (action,) = actions_of(target, agent, optional=True)
                self.assertEqual((action["outil"], action["etat"]), (OPTIONAL, "optionnel"))
                self.assertEqual(actions_of(target, agent, kind="hook", optional=True)[0]["outil"], OPTIONAL)
                self.assertNotIn(OPTIONAL, [a["outil"] for a in actions_of(target, agent)])
                out = run_text(agent, target).stdout
                self.assertIn("outils optionnels, sur demande explicite", out)
                self.assertIn(f"{action['id']}  {agent:<8} {OPTIONAL}  non installe", out)

    def test_all_ignores_absent_optional_hook(self):
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                code, r = run_install(agent, target, "apply", "--all")
                self.assertEqual(code, 0, r)
                self.assertFalse((target / OPTIONAL_DIR).exists(), "hook optionnel installe par --all")
                self.assertEqual(self.entries(agent, target), [])
                self.assertEqual(r["outils"][OPTIONAL], "optionnel")
                self.assertNotIn(OPTIONAL, r["hooks_enregistres"])
                self.assertEqual(len(actions_of(target, agent, optional=True)), 1)

    def test_confirm_installs_and_registers(self):
        for agent in AGENTS:
            with self.subTest(agent):
                target = self.tmp / agent
                (action,) = actions_of(target, agent, optional=True)
                code, r = run_install(agent, target, "apply", "--confirm", action["id"])
                self.assertEqual(code, 0, r)
                self.assertTrue((target / OPTIONAL_SCRIPT).is_file(), "script non installe")
                self.assertEqual(r["hooks_enregistres"], [OPTIONAL])
                self.assertFalse((target / "skills").exists(), "autre outil ecrit")
                (entry,) = self.entries(agent, target)
                self.assertEqual(entry["matcher"], "Bash|PowerShell")
                if agent == "claude":
                    self.assertEqual([h["if"] for h in entry["hooks"]], [
                        "Bash(git commit*)", "Bash(git -C * commit*)",
                        "PowerShell(git commit*)", "PowerShell(git -C * commit*)"])
                    self.assertTrue(all("-Agent claude" in h["command"] for h in entry["hooks"]))
                else:
                    script = (target / OPTIONAL_SCRIPT).resolve()
                    self.assertEqual(entry["powershell"], f'& "{script}" -Agent copilot')
                    self.assertEqual(entry["timeoutSec"], 60)
                code, r = run_install(agent, target)
                self.assertEqual(r["outils"][OPTIONAL], "a_jour")
                self.assertEqual(r["optionnels"], [])

    def test_installed_optional_hook_updated_by_all(self):
        target = self.tmp / "claude"
        (action,) = actions_of(target, optional=True)
        run_install("claude", target, "apply", "--confirm", action["id"])
        (target / OPTIONAL_SCRIPT).unlink()
        found = [a for a in actions_of(target) if a["outil"] == OPTIONAL]
        self.assertEqual([(a["etat"], a["optionnel"]) for a in found], [("a_mettre_a_jour", False)])
        code, r = run_install("claude", target, "apply", "--all")
        self.assertEqual(code, 0, r)
        self.assertTrue((target / OPTIONAL_SCRIPT).is_file(), "hook installe non mis a jour")
        self.assertEqual(r["outils"][OPTIONAL], "mis_a_jour")

    def test_all_with_tool_installs_optional_hook(self):
        target = self.tmp / "copilot"
        code, r = run_install("copilot", target, "apply", "--all", "--tool", OPTIONAL)
        self.assertEqual(code, 0, r)
        self.assertTrue((target / OPTIONAL_SCRIPT).is_file(), "hook nomme par --tool non installe")
        self.assertEqual(len(self.entries("copilot", target)), 1)


class TestStatusLine(unittest.TestCase):
    """Cle statusLine de settings.json : action distincte, jamais incluse dans
    --all, ecrite sur identifiant confirme apres sauvegarde du fichier, les
    autres cles conservees dans leur ordre."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.target = Path(self._tmp.name) / "claude"
        self.target.mkdir()
        self.settings = self.target / "settings.json"

    def tearDown(self):
        self._tmp.cleanup()

    def key_actions(self) -> list[dict]:
        return actions_of(self.target, kind="statusline")

    def key_action(self) -> dict:
        found = self.key_actions()
        self.assertEqual(len(found), 1, found)
        return found[0]

    def test_all_never_writes_key_then_confirm_registers(self):
        self.settings.write_text('{\n  "model": "local",\n  "theme": "dark"\n}\n', encoding="utf-8")
        run_install("claude", self.target, "apply", "--all")
        self.assertNotIn("statusLine", json.loads(self.settings.read_text(encoding="utf-8")))
        content = self.settings.read_text(encoding="utf-8")
        action = self.key_action()
        self.assertEqual(action["etat"], "absente")
        r = run_text("claude", self.target)
        self.assertIn(f"--confirm {action['id']}", r.stdout)
        code, r = run_install("claude", self.target, "apply", "--confirm", action["id"])
        self.assertEqual(code, 0, r)
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual(list(data), ["model", "theme", "hooks", "statusLine"])
        self.assertIn(SCRIPT, data["statusLine"]["command"])
        saved = (Path(r["sauvegarde"]) / "settings.json").read_text(encoding="utf-8")
        self.assertEqual(saved, content)
        self.assertEqual(self.key_actions(), [])

    def test_confirm_installs_script_and_creates_settings(self):
        code, r = run_install("claude", self.target, "apply", "--confirm", self.key_action()["id"])
        self.assertEqual(code, 0, r)
        self.assertTrue((self.target / SCRIPT).is_file(), "script de la status line non installe")
        self.assertIn(SCRIPT, json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"]["command"])
        self.assertEqual(self.key_actions(), [])

    def test_other_script_replaced_and_stale_id_refused(self):
        other = {"statusLine": {"type": "command", "command": "autre.ps1"}, "model": "x"}
        self.settings.write_text(json.dumps(other), encoding="utf-8")
        action = self.key_action()
        self.assertEqual(action["etat"], "autre")
        # settings.json modifie apres l'audit : l'identifiant est perime.
        changed = json.dumps({**other, "theme": "y"})
        self.settings.write_text(changed, encoding="utf-8")
        r = run_text("claude", self.target, "apply", "--confirm", action["id"])
        self.assertIn("perime", r.stderr)
        self.assertEqual(self.settings.read_text(encoding="utf-8"), changed)
        code, r = run_install("claude", self.target, "apply", "--confirm", self.key_action()["id"])
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual(list(data), ["statusLine", "model", "theme"])
        self.assertIn(SCRIPT, data["statusLine"]["command"])
        saved = (Path(r["sauvegarde"]) / "settings.json").read_text(encoding="utf-8")
        self.assertEqual(saved, changed)

    def test_windows_powershell_key_replaced(self):
        """Cle qui emploie powershell : signalee, remplacee sur identifiant confirme seulement."""
        script = f"{self.target.as_posix()}/{SCRIPT}"
        for interpreter in ("powershell", "powershell.exe", "C:\\Windows\\System32\\powershell.exe",
                            '"C:/Program Files/x/powershell.exe"'):
            with self.subTest(interpreter):
                old = {"statusLine": {"type": "command", "command": f'{interpreter} -NoProfile -File "{script}"'}}
                self.settings.write_text(json.dumps(old), encoding="utf-8")
                self.assertEqual(self.key_action()["etat"], "perimee")
        self.assertIn("cle qui emploie powershell", run_text("claude", self.target).stdout)
        run_install("claude", self.target, "apply", "--all")
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"], old["statusLine"])
        run_install("claude", self.target, "apply", "--confirm", self.key_action()["id"])
        command = json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"]["command"]
        self.assertTrue(command.startswith("pwsh "), command)
        self.assertEqual(self.key_actions(), [])

    def test_unreadable_settings_offers_no_action(self):
        self.settings.write_text("{ pas du json", encoding="utf-8")
        self.assertEqual(self.key_actions(), [])
        r = run_text("claude", self.target)
        self.assertIn("statusLine illisible", r.stdout)


class TestDependencies(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
        self.install = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.install)

    def test_declared_dependencies(self):
        text = DEPS_README.format(tool="a", dep="b") + "| [`a`](x) | `c`, `b` | y |\n\n## Suite\n| [`z`](x) | `w` | hors section |\n"
        self.assertEqual(self.install.declared_dependencies(text), {"a": ["b", "c"]})
        self.assertEqual(self.install.declared_dependencies("# Sans carte\n"), {})
        empty = "## Dépendances entre outils\n\n| Outil | Dépend de | Usage |\n|---|---|---|\n"
        self.assertEqual(self.install.declared_dependencies(empty), {})

    def test_with_dependencies_transitive_and_cycle(self):
        deps = {"a": ["b"], "b": ["c", "a"], "c": []}
        self.assertEqual(self.install.with_dependencies({"a"}, deps), {"a", "b", "c"})
        self.assertEqual(self.install.with_dependencies({"c"}, deps), {"c"})


PREREQ_README = (
    "# Depot\n\n## Prérequis\n\n| Prérequis | Usage |\n|---|---|\n"
    "| Python ≥ 3.10 | la skill `a` |\n"
    "| Git (`git`) | les skills `a` et `b` |\n"
    "| PowerShell 7 (`pwsh`) | la status line `c` |\n"
    "\n## Suite\n\n| `adb` | la skill `z` |\n"
)


def run_with_path(path: Path, *options: str) -> subprocess.CompletedProcess:
    """install.py lance avec ce seul dossier dans le PATH."""
    env = dict(os.environ, PATH=str(path))
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "install.py"), *options],
        cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env,
    )


class TestPrerequisites(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.target = self.tmp / "cible"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def missing(self, agent: str, *options: str) -> dict:
        r = run_with_path(self.bin, "--agent", agent, "--target", str(self.target), "--json", *options)
        try:
            return json.loads(r.stdout)
        except ValueError:
            raise AssertionError(f"sortie --json illisible (code {r.returncode}) : {r.stdout}{r.stderr}")

    def test_declared_prerequisites(self):
        install = load_install()
        self.assertEqual(
            install.declared_prerequisites(PREREQ_README),
            {"git": ["a", "b"], "pwsh": ["c"]},
        )
        self.assertEqual(install.declared_prerequisites("# Sans tableau\n"), {})

    def test_missing_prerequisites_of_examined_tools_only(self):
        report = self.missing("claude")
        self.assertFalse(report["historique_git"])
        absent = report["prerequis_absents"]
        self.assertEqual(absent["adb"], ["clean-android-tv"])
        self.assertEqual(absent["gh"], ["pull-request", "release"])
        self.assertEqual(absent["git"], ["pull-request", "release"])
        self.assertEqual(absent["pwsh"], ["read-anchor", "usage-session"])
        # Pas de status line pour Copilot CLI : PowerShell n'y est requis que
        # par le hook.
        self.assertEqual(self.missing("copilot")["prerequis_absents"]["pwsh"], ["read-anchor"])
        report = self.missing("claude", "--tool", "clean-android-tv")
        self.assertEqual(report["prerequis_absents"], {"adb": ["clean-android-tv"]})

    def test_present_command_not_reported(self):
        provide(self.bin, "adb")
        provide(self.bin, "powershell")
        absent = self.missing("claude")["prerequis_absents"]
        self.assertNotIn("adb", absent)
        self.assertIn("pwsh", absent, "Windows PowerShell tient lieu de PowerShell 7")
        provide(self.bin, "pwsh")
        self.assertNotIn("pwsh", self.missing("claude")["prerequis_absents"])

    def test_summary_names_missing_prerequisites(self):
        r = run_with_path(self.bin, "--agent", "claude", "--target", str(self.target),
                          "--tool", "clean-android-tv")
        self.assertIn("prerequis absents du PATH, rien n'est installe (docs/PREREQUIS.md) : "
                      "adb pour clean-android-tv\n", r.stdout)
        self.assertIn("historique git indisponible", r.stdout)


DEPS_README = (
    "# Depot\n\n## Dépendances entre outils\n\n| Outil | Dépend de | Usage |\n|---|---|---|\n"
    "| [`{tool}`](x) | `{dep}` | essai |\n"
)


# Cles declarees par rapport-conso dans sa section « Paramètres utilisateur ».
KEY_DAY = "rapport-conso.jour_reset"
KEY_HOUR = "rapport-conso.heure_reset"
SECRET = "VALEUR-PRIVEE-7319"


class TestLocalConfig(unittest.TestCase):
    """Cles de parametres utilisateur declarees par les outils examines et absentes
    du fichier : sondees par le script, proposees par l'audit sans aucune
    valeur, ajoutees par --all avec une valeur provisoire, valeurs existantes intactes."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.target = self.tmp / "claude"
        self.config = self.tmp / "cfg" / "local-config.json"
        self.env = dict(os.environ, IA_TOOLS_CONFIG=str(self.config))

    def tearDown(self):
        self._tmp.cleanup()

    def call(self, *options: str, as_json: bool = True) -> subprocess.CompletedProcess:
        return install("--agent", "claude", "--target", self.target,
                       *(["--json"] if as_json else []), *options, env=self.env)

    def params_actions(self, *options: str) -> list[dict]:
        r = self.call(*options)
        return [a for a in json.loads(r.stdout)["actions"] if a["type"] == "parametres"]

    def test_absent_file_initialized_with_templates(self):
        found = self.params_actions()
        self.assertEqual(len(found), 1, found)
        self.assertEqual(found[0]["cles"], sorted([KEY_DAY, KEY_HOUR]))
        text = self.call(as_json=False)
        self.assertIn(KEY_DAY, text.stdout)
        self.assertIn(found[0]["id"], text.stdout)
        # IA_TOOLS_CONFIG defini : le fichier reellement vise est nomme.
        self.assertIn(str(self.config), text.stdout)
        self.assertFalse(self.config.exists(), "l'audit a ecrit")
        self.call("apply", "--all")
        data = json.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(sorted(data), sorted([KEY_DAY, KEY_HOUR]))
        for value in data.values():
            self.assertTrue(value.startswith("<a renseigner : "), value)
        self.assertEqual(self.params_actions(), [])

    def test_existing_values_kept_and_never_shown(self):
        self.config.parent.mkdir()
        original = {"autre-outil.cle": SECRET, KEY_DAY: SECRET}
        self.config.write_text(json.dumps(original), encoding="utf-8")
        found = self.params_actions()
        self.assertEqual([a["cles"] for a in found], [[KEY_HOUR]])
        for r in (self.call(as_json=False), self.call(), self.call("apply", "--all", as_json=False)):
            self.assertNotIn(SECRET, r.stdout + r.stderr)
        data = json.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(list(data)[:2], list(original))
        self.assertEqual({k: data[k] for k in original}, original)
        self.assertIn(KEY_HOUR, data)

    def test_unreadable_file_untouched(self):
        self.config.parent.mkdir()
        raw = b"{ pas du json " + SECRET.encode()
        self.config.write_bytes(raw)
        self.assertEqual(self.params_actions(), [])
        r = self.call(as_json=False)
        self.assertIn("illisible", r.stdout)
        self.assertNotIn(SECRET, r.stdout + r.stderr)
        self.call("apply", "--all")
        self.assertEqual(self.config.read_bytes(), raw)

    def test_stale_id_refused(self):
        ident = self.params_actions()[0]["id"]
        self.config.parent.mkdir()
        self.config.write_text(json.dumps({KEY_DAY: "lundi"}), encoding="utf-8")
        r = self.call("apply", "--confirm", ident, as_json=False)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(json.loads(self.config.read_text(encoding="utf-8")), {KEY_DAY: "lundi"})

    def test_confirm_id_alone(self):
        ident = self.params_actions()[0]["id"]
        r = self.call("apply", "--confirm", ident, as_json=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.config.is_file())
        self.assertFalse((self.target / "skills").exists(), "outils installes sans accord")

    def test_keys_of_unexamined_tool_ignored(self):
        self.assertEqual(self.params_actions("--tool", "clean-android-tv"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
