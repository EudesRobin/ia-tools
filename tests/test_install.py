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

Usage : python -m pytest tests/test_install.py
"""

import contextlib
import importlib.util
import shutil
import io
import json
import os
import subprocess
import sys
import unittest.mock
from pathlib import Path

import inprocess
import pytest
from inprocess import run_script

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


@pytest.fixture(scope="module", autouse=True)
def config(tmp_path_factory):
    """Dossier personnel et fichier de parametres utilisateur des tests
    (IA_TOOLS_CONFIG) : jamais ceux de l'utilisateur, ou 'apply' sans --target
    ecrirait les outils et la version installee. Le fichier est initialise une
    fois, pour que les audits des autres classes n'aient aucune cle a
    proposer."""
    tmp = tmp_path_factory.mktemp("config")
    with pytest.MonkeyPatch.context() as patch:
        for name in ("HOME", "USERPROFILE"):
            patch.setenv(name, str(tmp / "home"))
        patch.setenv("IA_TOOLS_CONFIG", str(tmp / "local-config.json"))
        install("--agent", "claude", "--target", tmp / "claude", "apply", "--all")
        yield


def run_install(agent: str, target: Path, *options: str) -> tuple[int, dict]:
    r = install("--agent", agent, "--target", target, "--json", *options)
    try:
        report = json.loads(r.stdout)["agents"][agent]
    except (ValueError, KeyError):
        raise AssertionError(f"sortie --json illisible (code {r.returncode}) : {r.stdout}{r.stderr}")
    return r.returncode, report


def counts(report: dict) -> dict:
    return {status: len(sources) for status, sources in report["classes"].items()}


class TestInstall:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.tmp = tmp_path

    @pytest.mark.parametrize("options", (("--json",), (), ("--tool", "inconnu"), ("--absente",)))
    def test_parity_with_real_process(self, options):
        """L'execution dans le processus du test donne le resultat d'un vrai lancement."""
        args = ("--agent", "claude", "--target", self.tmp / "cible", *options)
        real, inprocess = install(*args, process=True), install(*args)
        assert (inprocess.returncode, inprocess.stdout, inprocess.stderr) == (real.returncode, real.stdout, real.stderr)

    def test_host_placeholder(self, subtests):
        """{AGENT_HOTE} vaut l'identifiant de l'agent hote vise."""
        install = load_install()
        for agent in AGENTS:
            with subtests.test(agent):
                subs = install.variables(agent, self.tmp, True)
                assert subs.get("{AGENT_HOTE}") == agent

    @pytest.mark.parametrize("agent", AGENTS)
    def test_empty_target_then_idempotent(self, agent):
        target = self.tmp / agent
        code, r = run_install(agent, target, "apply", "--all")
        assert code == 0, r
        assert r["ecrits"], f"{agent} : rien n'a ete ecrit"
        # Le hook optionnel n'est pas installe par --all.
        expected = [s for s in r["classes"]["absent"] if not s.startswith(OPTIONAL_DIR)]
        assert sorted(r["ecrits"]) == sorted(expected)
        assert r["echecs"] == []
        assert set(r["outils"].values()) == {"installe", "optionnel"}, r["outils"]
        # Le chemin cible depend de l'agent hote (agent .md ou .agent.md) :
        # seul le nombre de fichiers presents est compare.
        # L'enregistrement des hooks s'ajoute aux fichiers des outils.
        present = [p for p in target.rglob("*") if p.is_file()
                   and BACKUP not in p.parts and p.name not in REGISTRATIONS]
        assert len(present) == len(r["ecrits"]), f"{agent} : {present}"
        assert r["hooks_enregistres"] == ["read-anchor"]
        code, r = run_install(agent, target)
        assert code == 0, r
        n = counts(r)
        assert n["identique"] > 0
        assert sum(v for k, v in n.items() if k not in ("identique", "absent")) == 0, n
        assert all(s.startswith(OPTIONAL_DIR) for s in r["classes"]["absent"]), n
        assert set(r["outils"].values()) == {"a_jour", "optionnel"}, r["outils"]

    @pytest.mark.parametrize("agent", AGENTS)
    def test_write_failure_reported(self, agent):
        """Une ecriture impossible est signalee et sort en 1, sans arreter les autres outils."""
        target = self.tmp / agent
        (target / EDITED).mkdir(parents=True)  # un dossier a la place du fichier
        code, r = run_install(agent, target, "apply", "--all")
        assert code == 1, f"{agent} : un echec d'ecriture doit sortir en 1"
        assert EDITED in r["echecs"]
        assert EDITED not in r["ecrits"]
        assert r["outils"]["clean-android-tv"] == "echec"
        others = [s for s in r["ecrits"] if not s.startswith(TOOL + "/")]
        assert others, f"{agent} : les autres outils n'ont pas ete ecrits"

    @pytest.mark.parametrize("agent", AGENTS)
    def test_settings_json_only_hooks_key(self, agent):
        """--all n'ajoute a settings.json que la cle hooks pour Claude Code, et
        n'y touche pas pour Copilot CLI."""
        target = self.tmp / agent
        target.mkdir()
        settings = target / "settings.json"
        content = b'{\n  "model": "local"\n}\n'
        settings.write_bytes(content)
        code, r = run_install(agent, target, "apply", "--all")
        assert code == 0, r
        if agent == "copilot":
            assert settings.read_bytes() == content, "settings.json modifie"
            return
        data = json.loads(settings.read_text(encoding="utf-8"))
        assert list(data) == ["model", "hooks"]
        assert data["model"] == "local"

    def test_tool_option(self):
        """--tool restreint l'installation aux outils nommes."""
        code, r = run_install("claude", self.tmp / "tool", "--tool", "clean-android-tv", "apply", "--all")
        assert code == 0, r
        assert r["ecrits"]
        assert all(s.startswith(TOOL + "/") for s in r["ecrits"]), r["ecrits"]

    @pytest.mark.parametrize("options", (
        ["--apply"], ["--outil", "clean-android-tv", "apply", "--all"], ["--diff", EDITED],
    ))
    def test_removed_options_refused(self, options):
        """--apply, --outil et --diff, retires en 2.0.0, sont refuses sans rien ecrire."""
        target = self.tmp / options[0].strip("-")
        r = run_text("claude", target, *options)
        assert r.returncode == 2, r.stdout + r.stderr
        assert options[0] in r.stderr
        assert not target.exists(), f"{options[0]} : ecriture faite"

    def test_validation_gates_apply(self, subtests):
        """Validateur en echec : 'apply' n'ecrit rien ; anomalie d'environnement : avertit."""
        spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
        install = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(install)
        for exit_code, expected, writes in ((1, 1, False), (2, 0, True)):
            with subtests.test(exit_code):
                validator = self.tmp / f"validator_{exit_code}.py"
                validator.write_text(f"import sys\nsys.exit({exit_code})\n", encoding="utf-8")
                target = self.tmp / f"target_{exit_code}"
                install.VALIDATOR = validator
                argv = ["install.py", "--agent", "claude", "--target", str(target), "apply", "--all"]
                out = io.StringIO()
                with unittest.mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
                    code = install.main()
                assert code == expected, out.getvalue()
                assert (target.exists() and any(target.rglob("*"))) == writes, out.getvalue()
                assert "validation" in out.getvalue()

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
        assert code == 0, out.getvalue()
        report = json.loads(out.getvalue())
        assert report["dependances_ajoutees"] == ["setup-harness"]
        written = report["agents"]["claude"]["ecrits"]
        assert any(s.startswith("skills/setup-harness/") for s in written), written
        assert any(s.startswith(TOOL + "/") for s in written), written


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


# Le contenu d'un gros fichier est compare hors de l'assertion : en cas d'echec,
# pytest recopierait les deux valeurs dans la sortie.

# Fichier de plus de 400 lignes contenant un placeholder {AGENT_DIR} : un audit
# qui en recopierait le contenu se verrait.
BIG = f"{TOOL}/reference-adb.md"


class TestAuditApply:
    """audit court a identifiants, sans contenu de fichier ; apply par --all et
    --confirm, la version du depot remplacant toute edition locale apres
    sauvegarde."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.tmp = tmp_path
        self.target = self.tmp / "claude"
        run_install("claude", self.target, "apply", "--all")
        self.big = self.target / BIG
        lines = self.big.read_text(encoding="utf-8").splitlines(True)
        assert len(lines) > 400
        lines[10] = "ligne editee a la main, marqueur-local\n"
        self.local = "".join(lines)
        self.big.write_text(self.local, encoding="utf-8")
        (self.target / DELETED).unlink()

    def conflict(self) -> dict:
        found = [a for a in actions_of(self.target) if a["etat"] == "conflit"]
        assert [a["editions"] for a in found] == [[BIG]]
        return found[0]

    def assert_overwritten(self, r: dict) -> None:
        assert r["resolus"] == [BIG]
        install = load_install()
        subs = install.variables("claude", self.target.resolve(), True)
        expected = install.normalize(install.render((ROOT / BIG).read_bytes(), subs))
        got = install.normalize(self.big.read_bytes()) == expected
        assert got, "version du depot non adoptee"
        saved = (Path(r["sauvegarde"]) / BIG).read_text(encoding="utf-8")
        kept = saved == self.local
        assert kept, "sauvegarde differente de la version locale"
        assert (self.target / DELETED).is_file(), "outil non complete"
        assert actions_of(self.target) == []

    def test_audit_is_short_and_without_content(self):
        # Prerequis fournis : la longueur ne depend pas de la machine.
        bin_dir = self.tmp / "bin"
        for command in ("adb", "ccusage", "gh", "pwsh"):
            provide(bin_dir, command)
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
        r = run_text("claude", self.target, env=env)
        assert r.returncode == 1, r.stdout
        # 15 lignes, plus 4 pour le hook optionnel idea-save-actions, non installe.
        assert len(r.stdout.splitlines()) <= 19, r.stdout
        assert "marqueur-local" not in r.stdout
        assert self.conflict()["id"] in r.stdout
        assert f"edition locale, sauvegardee puis remplacee : {BIG}" in r.stdout

    def test_unknown_choice_and_stale_id_refused(self, subtests):
        ident = self.conflict()["id"]
        for confirm in (f"{ident}=local", f"{ident}=depot", "0000"):
            with subtests.test(confirm):
                r = run_text("claude", self.target, "apply", "--confirm", confirm)
                assert r.returncode == 1
                assert "rien n'est ecrit" in r.stderr
                kept = self.big.read_text(encoding="utf-8") == self.local
                assert kept, "edition locale perdue"
                assert not (self.target / DELETED).exists()
        # Cible modifiee apres l'audit : l'identifiant est perime.
        self.big.write_text(self.local + "autre edition\n", encoding="utf-8")
        r = run_text("claude", self.target, "apply", "--confirm", ident)
        assert "perime" in r.stderr
        assert self.big.read_text(encoding="utf-8").endswith("autre edition\n")

    def test_all_overwrites_conflict_after_backup(self):
        code, r = run_install("claude", self.target, "apply", "--all")
        assert code == 0, r
        self.assert_overwritten(r)

    def test_confirm_overwrites_conflict_after_backup(self):
        code, r = run_install("claude", self.target, "apply", "--confirm", self.conflict()["id"])
        assert code == 0, r
        self.assert_overwritten(r)

    def test_confirm_one_update_only(self):
        other = self.tmp / "autre"
        run_install("claude", other, "apply", "--all")
        for rel in (DELETED, "skills/release/SKILL.md"):
            (other / rel).unlink()
        maj = {a["outil"]: a["id"] for a in actions_of(other)}
        assert set(maj) == {"clean-android-tv", "release"}, maj
        code, r = run_install("claude", other, "apply", "--confirm", maj["release"])
        assert code == 0, r
        assert r["ecrits"] == ["skills/release/SKILL.md"]
        assert not (other / DELETED).exists()

    def test_raw_copy_is_obsolete(self):
        """Une copie manuelle, placeholders non substitues, n'est pas un conflit."""
        other = self.tmp / "copie"
        run_install("claude", other, "apply", "--all")
        (other / BIG).write_bytes((ROOT / BIG).read_bytes())
        code, r = run_install("claude", other)
        assert code == 0, r
        assert BIG in r["classes"]["obsolete"]

    def test_apply_needs_selection(self):
        r = run_text("claude", self.tmp / "vide", "apply")
        assert r.returncode == 1
        assert not (self.tmp / "vide").exists()


def load_install():
    spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestLocalOnly:
    """Fichier present seulement en local dans le dossier d'un outil du depot :
    supprime apres sauvegarde par apply."""

    EXTRA = f"{TOOL}/notes-perso.md"

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.target = tmp_path / "claude"
        run_install("claude", self.target, "apply", "--all")
        (self.target / self.EXTRA).write_text("ajout local\n", encoding="utf-8")

    def test_audit_lists_deletion_then_apply_deletes(self):
        found = [a for a in actions_of(self.target) if a["suppressions"]]
        assert [(a["outil"], a["suppressions"]) for a in found] == [("clean-android-tv", [self.EXTRA])]
        r = run_text("claude", self.target)
        assert f"supprime apres sauvegarde : {self.EXTRA}" in r.stdout
        code, r = run_install("claude", self.target, "apply", "--all")
        assert code == 0, r
        assert r["supprimes"] == [self.EXTRA]
        assert not (self.target / self.EXTRA).exists()
        saved = (Path(r["sauvegarde"]) / self.EXTRA).read_text(encoding="utf-8")
        assert saved == "ajout local\n"
        assert actions_of(self.target) == []


RETIRED = "setup-harness"


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
        cwd=cwd, check=True, capture_output=True,
    )


class TestRetired:
    """Outil supprime du depot mais present en local : supprime apres
    sauvegarde s'il est intact, laisse en place s'il a ete modifie. Le depot
    est un clone temporaire, ou l'outil est supprime par un commit."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        tmp = tmp_path
        self.clone, self.target = tmp / "depot", tmp / "claude"
        subprocess.run(["git", "clone", "-q", str(ROOT), str(self.clone)], check=True, capture_output=True)
        # Script en cours d'essai et validateur neutre : la carte des outils du
        # README cite encore l'outil supprime.
        shutil.copy(ROOT / "scripts" / "install.py", self.clone / "scripts" / "install.py")
        (self.clone / "scripts" / "validate.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        git(self.clone, "commit", "-q", "-am", "test: outillage")
        self.install("apply", "--all")
        self.local = self.target / "skills" / RETIRED
        assert self.local.is_dir()
        git(self.clone, "rm", "-q", "-r", f"skills/{RETIRED}")
        git(self.clone, "commit", "-q", "-m", "test: retrait")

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
        assert [a["etat"] for a in retired] == ["retire"], out["actions"]
        files = sorted(p.relative_to(self.target).as_posix() for p in self.local.rglob("*") if p.is_file())
        assert sorted(retired[0]["suppressions"]) == files
        code, out = self.install("apply", "--all")
        r = out["agents"]["claude"]
        assert code == 0, r
        assert sorted(r["supprimes"]) == files
        assert not self.local.exists(), "dossier de l'outil retire non supprime"
        assert (self.target / "skills").is_dir()
        saved = Path(r["sauvegarde"]) / "skills" / RETIRED / "SKILL.md"
        assert saved.is_file(), "outil retire non sauvegarde"

    def test_modified_retired_tool_kept(self):
        skill = self.local / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "edition locale\n", encoding="utf-8")
        code, out = self.install("apply", "--all")
        r = out["agents"]["claude"]
        assert r["retires_modifies"] == [RETIRED]
        assert r["supprimes"] == []
        assert skill.is_file(), "outil retire modifie supprime"


SCRIPT = "statuslines/usage-session/statusline.ps1"

HOOK_SCRIPT = "hooks/read-anchor/read-anchor.ps1"


def hook_state(report: dict, name: str) -> str:
    """Etat de l'enregistrement d'un hook dans le rapport d'un agent hote."""
    return next(h["etat"] for h in report["hooks"] if h["outil"] == name)


class TestHookRegistration:
    """Enregistrement d'un hook distribue : inclus dans --all, merge dans la cle
    hooks de settings.json (Claude Code) ou dans hooks/<nom>.json (Copilot
    CLI) apres sauvegarde, autres cles et entrees conservees, entree perimee
    remplacee, fichier illisible jamais ecrit, hook local jamais installe."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.tmp = tmp_path

    def registration(self, agent: str, target: Path) -> Path:
        return target / ("settings.json" if agent == "claude" else "hooks/read-anchor.json")

    def ours(self, entries: list) -> list:
        # Chemin avec des slashs (Claude Code) ou des antislashs (Copilot CLI).
        return [e for e in entries if HOOK_SCRIPT in json.dumps(e).replace("\\\\", "/")]

    def test_all_merges_registration(self, subtests):
        others = {
            "claude": {"model": "x", "hooks": {
                "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "a"}]}],
                "Stop": [{"hooks": [{"type": "command", "command": "b"}]}]}},
            "copilot": {"version": 1, "hooks": {
                "PreToolUse": [{"type": "command", "bash": "a"}], "sessionStart": [{"type": "command", "bash": "b"}]}},
        }
        for agent in AGENTS:
            with subtests.test(agent):
                target = self.tmp / agent
                reg = self.registration(agent, target)
                reg.parent.mkdir(parents=True)
                before = json.dumps(others[agent], indent=2)
                reg.write_text(before, encoding="utf-8")
                hooks = actions_of(target, agent, kind="hook")
                assert [(a["outil"], a["etat"]) for a in hooks] == [("read-anchor", "absent")]
                code, r = run_install(agent, target, "apply", "--all")
                assert code == 0, r
                assert (target / HOOK_SCRIPT).is_file(), "script du hook non installe"
                assert not (target / "hooks/validate-tool").exists(), "hook local installe"
                assert not (target / "hooks/README.md").exists(), "README de hooks/ installe"
                data = json.loads(reg.read_text(encoding="utf-8"))
                assert list(data) == list(others[agent])
                events = data["hooks"]
                assert list(events) == list(others[agent]["hooks"])
                assert events["PreToolUse"][0] == others[agent]["hooks"]["PreToolUse"][0]
                assert len(self.ours(events["PreToolUse"])) == 1
                expected_cmd = "-Agent claude" if agent == "claude" else "-Agent copilot"
                assert expected_cmd in json.dumps(events["PreToolUse"][-1])
                saved = (Path(r["sauvegarde"]) / reg.relative_to(target)).read_text(encoding="utf-8")
                assert saved == before
                assert hook_state(r, "read-anchor") == "enregistre"
                assert actions_of(target, agent, kind="hook") == []

    @pytest.mark.parametrize("agent", AGENTS)
    def test_absent_file_created(self, agent):
        target = self.tmp / agent
        code, r = run_install(agent, target, "apply", "--all", "--tool", "read-anchor")
        assert code == 0, r
        data = json.loads(self.registration(agent, target).read_text(encoding="utf-8"))
        assert len(self.ours(data["hooks"]["PreToolUse"])) == 1
        if agent == "copilot":
            assert data["version"] == 1
            assert data["hooks"]["PreToolUse"][0]["matcher"] == "Read"
            entry = data["hooks"]["PreToolUse"][0]
            assert entry["powershell"] == f'& "{(target / HOOK_SCRIPT).resolve()}" -Agent copilot'
            assert "bash" not in entry
        else:
            assert (
                [h["if"] for h in data["hooks"]["PreToolUse"][0]["hooks"]]
                == ["Read(//**/*.md#*)", "Read(//**/*.markdown#*)"]
            )

    def test_stale_entry_replaced(self):
        target = self.tmp / "claude"
        target.mkdir()
        stale = {"matcher": "Read", "hooks": [
            {"type": "command", "command": f"powershell -File {target.as_posix()}/{HOOK_SCRIPT}"},
            {"type": "command", "command": "autre"}]}
        (target / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [stale]}}), encoding="utf-8")
        assert [a["etat"] for a in actions_of(target, kind="hook")] == ["perime"]
        code, r = run_install("claude", target, "apply", "--all")
        assert code == 0, r
        entries = json.loads((target / "settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        assert entries[0] == {"matcher": "Read", "hooks": [{"type": "command", "command": "autre"}]}
        assert len(self.ours(entries)) == 1
        assert actions_of(target, kind="hook") == []

    def test_stale_copilot_entry_replaced(self):
        target = self.tmp / "copilot"
        reg = self.registration("copilot", target)
        reg.parent.mkdir(parents=True)
        stale = {"type": "command", "bash": f"pwsh -File {target.as_posix()}/{HOOK_SCRIPT}"}
        reg.write_text(json.dumps({"version": 1, "hooks": {"PreToolUse": [stale]}}), encoding="utf-8")
        assert [a["etat"] for a in actions_of(target, "copilot", kind="hook")] == ["perime"]
        code, r = run_install("copilot", target, "apply", "--all")
        assert code == 0, r
        entries = json.loads(reg.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        assert len(entries) == 1
        assert entries[0]["matcher"] == "Read"

    def test_confirm_hook_id_installs_script(self):
        target = self.tmp / "claude"
        (hook,) = actions_of(target, kind="hook")
        code, r = run_install("claude", target, "apply", "--confirm", hook["id"])
        assert code == 0, r
        assert (target / HOOK_SCRIPT).is_file(), "script du hook non installe"
        assert r["hooks_enregistres"] == ["read-anchor"]
        assert not (target / "skills").exists(), "autre outil ecrit"

    @pytest.mark.parametrize("agent", AGENTS)
    def test_unreadable_registration_never_written(self, agent):
        target = self.tmp / agent
        reg = self.registration(agent, target)
        reg.parent.mkdir(parents=True)
        reg.write_text("{ pas du json", encoding="utf-8")
        assert actions_of(target, agent, kind="hook") == []
        code, r = run_install(agent, target, "apply", "--all")
        assert reg.read_text(encoding="utf-8") == "{ pas du json"
        assert hook_state(r, "read-anchor") == "illisible"
        assert "read-anchor illisible" in run_text(agent, target).stdout


class TestOptionalHook:
    """Hook optionnel : signale a part par l'audit, sans anomalie ; ignore par
    --all tant qu'il est absent, sauf s'il est nomme par --tool ; installe et
    enregistre par --confirm ; une fois installe, mis a jour comme tout outil."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.tmp = tmp_path

    def registration(self, agent: str, target: Path) -> Path:
        return target / ("settings.json" if agent == "claude" else f"hooks/{OPTIONAL}.json")

    def entries(self, agent: str, target: Path) -> list:
        reg = self.registration(agent, target)
        if not reg.is_file():
            return []
        events = json.loads(reg.read_text(encoding="utf-8")).get("hooks", {})
        return [e for e in events.get("PreToolUse", [])
                if OPTIONAL_SCRIPT in json.dumps(e).replace("\\\\", "/")]

    @pytest.mark.parametrize("agent", AGENTS)
    def test_audit_lists_optional_apart_without_anomaly(self, agent):
        target = self.tmp / agent
        code, r = run_install(agent, target)
        assert code == 0, r
        assert r["outils"][OPTIONAL] == "optionnel"
        assert r["optionnels"] == [OPTIONAL]
        (action,) = actions_of(target, agent, optional=True)
        assert (action["outil"], action["etat"]) == (OPTIONAL, "optionnel")
        assert actions_of(target, agent, kind="hook", optional=True)[0]["outil"] == OPTIONAL
        assert OPTIONAL not in [a["outil"] for a in actions_of(target, agent)]
        out = run_text(agent, target).stdout
        assert "outils optionnels, sur demande explicite" in out
        assert f"{action['id']}  {agent:<8} {OPTIONAL}  non installe" in out

    @pytest.mark.parametrize("agent", AGENTS)
    def test_all_ignores_absent_optional_hook(self, agent):
        target = self.tmp / agent
        code, r = run_install(agent, target, "apply", "--all")
        assert code == 0, r
        assert not (target / OPTIONAL_DIR).exists(), "hook optionnel installe par --all"
        assert self.entries(agent, target) == []
        assert r["outils"][OPTIONAL] == "optionnel"
        assert OPTIONAL not in r["hooks_enregistres"]
        assert len(actions_of(target, agent, optional=True)) == 1

    @pytest.mark.parametrize("agent", AGENTS)
    def test_confirm_installs_and_registers(self, agent):
        target = self.tmp / agent
        (action,) = actions_of(target, agent, optional=True)
        code, r = run_install(agent, target, "apply", "--confirm", action["id"])
        assert code == 0, r
        assert (target / OPTIONAL_SCRIPT).is_file(), "script non installe"
        assert r["hooks_enregistres"] == [OPTIONAL]
        assert not (target / "skills").exists(), "autre outil ecrit"
        (entry,) = self.entries(agent, target)
        assert entry["matcher"] == "Bash|PowerShell"
        if agent == "claude":
            assert [h["if"] for h in entry["hooks"]] == [
                        "Bash(git*commit*)", "PowerShell(git *commit*)"]
            assert all("-Agent claude" in h["command"] for h in entry["hooks"])
        else:
            script = (target / OPTIONAL_SCRIPT).resolve()
            assert entry["powershell"] == f'& "{script}" -Agent copilot'
            assert entry["timeoutSec"] == 60
        code, r = run_install(agent, target)
        assert r["outils"][OPTIONAL] == "a_jour"
        assert r["optionnels"] == []

    def test_installed_optional_hook_updated_by_all(self):
        target = self.tmp / "claude"
        (action,) = actions_of(target, optional=True)
        run_install("claude", target, "apply", "--confirm", action["id"])
        (target / OPTIONAL_SCRIPT).unlink()
        found = [a for a in actions_of(target) if a["outil"] == OPTIONAL]
        assert [(a["etat"], a["optionnel"]) for a in found] == [("a_mettre_a_jour", False)]
        code, r = run_install("claude", target, "apply", "--all")
        assert code == 0, r
        assert (target / OPTIONAL_SCRIPT).is_file(), "hook installe non mis a jour"
        assert r["outils"][OPTIONAL] == "mis_a_jour"

    def test_all_with_tool_installs_optional_hook(self):
        target = self.tmp / "copilot"
        code, r = run_install("copilot", target, "apply", "--all", "--tool", OPTIONAL)
        assert code == 0, r
        assert (target / OPTIONAL_SCRIPT).is_file(), "hook nomme par --tool non installe"
        assert len(self.entries("copilot", target)) == 1


class TestStatusLine:
    """Cle statusLine de settings.json : action distincte, jamais incluse dans
    --all, ecrite sur identifiant confirme apres sauvegarde du fichier, les
    autres cles conservees dans leur ordre."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.target = tmp_path / "claude"
        self.target.mkdir()
        self.settings = self.target / "settings.json"

    def key_actions(self) -> list[dict]:
        return actions_of(self.target, kind="statusline")

    def key_action(self) -> dict:
        found = self.key_actions()
        assert len(found) == 1, found
        return found[0]

    def test_all_never_writes_key_then_confirm_registers(self):
        self.settings.write_text('{\n  "model": "local",\n  "theme": "dark"\n}\n', encoding="utf-8")
        run_install("claude", self.target, "apply", "--all")
        assert "statusLine" not in json.loads(self.settings.read_text(encoding="utf-8"))
        content = self.settings.read_text(encoding="utf-8")
        action = self.key_action()
        assert action["etat"] == "absente"
        r = run_text("claude", self.target)
        assert f"--confirm {action['id']}" in r.stdout
        code, r = run_install("claude", self.target, "apply", "--confirm", action["id"])
        assert code == 0, r
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        assert list(data) == ["model", "theme", "hooks", "statusLine"]
        assert SCRIPT in data["statusLine"]["command"]
        saved = (Path(r["sauvegarde"]) / "settings.json").read_text(encoding="utf-8")
        assert saved == content
        assert self.key_actions() == []

    def test_confirm_installs_script_and_creates_settings(self):
        code, r = run_install("claude", self.target, "apply", "--confirm", self.key_action()["id"])
        assert code == 0, r
        assert (self.target / SCRIPT).is_file(), "script de la status line non installe"
        assert SCRIPT in json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"]["command"]
        assert self.key_actions() == []

    def test_other_script_replaced_and_stale_id_refused(self):
        other = {"statusLine": {"type": "command", "command": "autre.ps1"}, "model": "x"}
        self.settings.write_text(json.dumps(other), encoding="utf-8")
        action = self.key_action()
        assert action["etat"] == "autre"
        # settings.json modifie apres l'audit : l'identifiant est perime.
        changed = json.dumps({**other, "theme": "y"})
        self.settings.write_text(changed, encoding="utf-8")
        r = run_text("claude", self.target, "apply", "--confirm", action["id"])
        assert "perime" in r.stderr
        assert self.settings.read_text(encoding="utf-8") == changed
        code, r = run_install("claude", self.target, "apply", "--confirm", self.key_action()["id"])
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        assert list(data) == ["statusLine", "model", "theme"]
        assert SCRIPT in data["statusLine"]["command"]
        saved = (Path(r["sauvegarde"]) / "settings.json").read_text(encoding="utf-8")
        assert saved == changed

    def test_windows_powershell_key_replaced(self, subtests):
        """Cle qui emploie powershell : signalee, remplacee sur identifiant confirme seulement."""
        script = f"{self.target.as_posix()}/{SCRIPT}"
        for interpreter in ("powershell", "powershell.exe", "C:\\Windows\\System32\\powershell.exe",
                            '"C:/Program Files/x/powershell.exe"'):
            with subtests.test(interpreter):
                old = {"statusLine": {"type": "command", "command": f'{interpreter} -NoProfile -File "{script}"'}}
                self.settings.write_text(json.dumps(old), encoding="utf-8")
                assert self.key_action()["etat"] == "perimee"
        assert "cle qui emploie powershell" in run_text("claude", self.target).stdout
        run_install("claude", self.target, "apply", "--all")
        assert json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"] == old["statusLine"]
        run_install("claude", self.target, "apply", "--confirm", self.key_action()["id"])
        command = json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"]["command"]
        assert command.startswith("pwsh "), command
        assert self.key_actions() == []

    def test_unreadable_settings_offers_no_action(self):
        self.settings.write_text("{ pas du json", encoding="utf-8")
        assert self.key_actions() == []
        r = run_text("claude", self.target)
        assert "statusLine illisible" in r.stdout


class TestDependencies:
    @pytest.fixture(autouse=True)
    def setup(self):
        spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
        self.install = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.install)

    def test_declared_dependencies(self):
        text = DEPS_README.format(tool="a", dep="b") + "| [`a`](x) | `c`, `b` | y |\n\n## Suite\n| [`z`](x) | `w` | hors section |\n"
        assert self.install.declared_dependencies(text) == {"a": ["b", "c"]}
        assert self.install.declared_dependencies("# Sans carte\n") == {}
        empty = "## Dépendances entre outils\n\n| Outil | Dépend de | Usage |\n|---|---|---|\n"
        assert self.install.declared_dependencies(empty) == {}

    def test_with_dependencies_transitive_and_cycle(self):
        deps = {"a": ["b"], "b": ["c", "a"], "c": []}
        assert self.install.with_dependencies({"a"}, deps) == {"a", "b", "c"}
        assert self.install.with_dependencies({"c"}, deps) == {"c"}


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


class TestPrerequisites:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.tmp = tmp_path
        self.target = self.tmp / "cible"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()

    def missing(self, agent: str, *options: str) -> dict:
        r = run_with_path(self.bin, "--agent", agent, "--target", str(self.target), "--json", *options)
        try:
            return json.loads(r.stdout)
        except ValueError:
            raise AssertionError(f"sortie --json illisible (code {r.returncode}) : {r.stdout}{r.stderr}")

    def test_declared_prerequisites(self):
        install = load_install()
        assert install.declared_prerequisites(PREREQ_README) == {"git": ["a", "b"], "pwsh": ["c"]}
        assert install.declared_prerequisites("# Sans tableau\n") == {}

    def test_missing_prerequisites_of_examined_tools_only(self):
        report = self.missing("claude")
        assert not report["historique_git"]
        absent = report["prerequis_absents"]
        assert absent["adb"] == ["clean-android-tv"]
        assert absent["gh"] == ["pull-request", "release"]
        assert absent["git"] == ["pull-request", "release"]
        assert absent["pwsh"] == ["read-anchor", "usage-session"]
        # Pas de status line pour Copilot CLI : PowerShell n'y est requis que
        # par le hook.
        assert self.missing("copilot")["prerequis_absents"]["pwsh"] == ["read-anchor"]
        report = self.missing("claude", "--tool", "clean-android-tv")
        assert report["prerequis_absents"] == {"adb": ["clean-android-tv"]}

    def test_present_command_not_reported(self):
        provide(self.bin, "adb")
        provide(self.bin, "powershell")
        absent = self.missing("claude")["prerequis_absents"]
        assert "adb" not in absent
        assert "pwsh" in absent, "Windows PowerShell tient lieu de PowerShell 7"
        provide(self.bin, "pwsh")
        assert "pwsh" not in self.missing("claude")["prerequis_absents"]

    def test_summary_names_missing_prerequisites(self):
        r = run_with_path(self.bin, "--agent", "claude", "--target", str(self.target),
                          "--tool", "clean-android-tv")
        assert ("prerequis absents du PATH, rien n'est installe (docs/PREREQUIS.md) : "
                      "adb pour clean-android-tv\n") in r.stdout
        assert "historique git indisponible" in r.stdout


DEPS_README = (
    "# Depot\n\n## Dépendances entre outils\n\n| Outil | Dépend de | Usage |\n|---|---|---|\n"
    "| [`{tool}`](x) | `{dep}` | essai |\n"
)


# Cles declarees par rapport-conso dans sa section « Paramètres utilisateur ».
KEY_DAY = "rapport-conso.jour_reset"
KEY_HOUR = "rapport-conso.heure_reset"
SECRET = "VALEUR-PRIVEE-7319"


class TestLocalConfig:
    """Cles de parametres utilisateur declarees par les outils examines et absentes
    du fichier : sondees par le script, proposees par l'audit sans aucune
    valeur, ajoutees par --all avec une valeur provisoire, valeurs existantes intactes."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.tmp = tmp_path
        self.target = self.tmp / "claude"
        self.config = self.tmp / "cfg" / "local-config.json"
        self.env = dict(os.environ, IA_TOOLS_CONFIG=str(self.config))

    def call(self, *options: str, as_json: bool = True) -> subprocess.CompletedProcess:
        return install("--agent", "claude", "--target", self.target,
                       *(["--json"] if as_json else []), *options, env=self.env)

    def params_actions(self, *options: str) -> list[dict]:
        r = self.call(*options)
        return [a for a in json.loads(r.stdout)["actions"] if a["type"] == "parametres"]

    def test_absent_file_initialized_with_templates(self):
        found = self.params_actions()
        assert len(found) == 1, found
        assert found[0]["cles"] == sorted([KEY_DAY, KEY_HOUR])
        text = self.call(as_json=False)
        assert KEY_DAY in text.stdout
        assert found[0]["id"] in text.stdout
        # IA_TOOLS_CONFIG defini : le fichier reellement vise est nomme.
        assert str(self.config) in text.stdout
        assert not self.config.exists(), "l'audit a ecrit"
        self.call("apply", "--all")
        data = json.loads(self.config.read_text(encoding="utf-8"))
        assert sorted(data) == sorted([KEY_DAY, KEY_HOUR])
        for value in data.values():
            assert value.startswith("<a renseigner : "), value
        assert self.params_actions() == []

    def test_existing_values_kept_and_never_shown(self):
        self.config.parent.mkdir()
        original = {"autre-outil.cle": SECRET, KEY_DAY: SECRET}
        self.config.write_text(json.dumps(original), encoding="utf-8")
        found = self.params_actions()
        assert [a["cles"] for a in found] == [[KEY_HOUR]]
        for r in (self.call(as_json=False), self.call(), self.call("apply", "--all", as_json=False)):
            assert SECRET not in r.stdout + r.stderr
        data = json.loads(self.config.read_text(encoding="utf-8"))
        assert list(data)[:2] == list(original)
        assert {k: data[k] for k in original} == original
        assert KEY_HOUR in data

    def test_unreadable_file_untouched(self):
        self.config.parent.mkdir()
        raw = b"{ pas du json " + SECRET.encode()
        self.config.write_bytes(raw)
        assert self.params_actions() == []
        r = self.call(as_json=False)
        assert "illisible" in r.stdout
        assert SECRET not in r.stdout + r.stderr
        self.call("apply", "--all")
        assert self.config.read_bytes() == raw

    def test_stale_id_refused(self):
        ident = self.params_actions()[0]["id"]
        self.config.parent.mkdir()
        self.config.write_text(json.dumps({KEY_DAY: "lundi"}), encoding="utf-8")
        r = self.call("apply", "--confirm", ident, as_json=False)
        assert r.returncode == 1, r.stdout
        assert json.loads(self.config.read_text(encoding="utf-8")) == {KEY_DAY: "lundi"}

    def test_confirm_id_alone(self):
        ident = self.params_actions()[0]["id"]
        r = self.call("apply", "--confirm", ident, as_json=False)
        assert r.returncode == 0, r.stdout + r.stderr
        assert self.config.is_file()
        assert not (self.target / "skills").exists(), "outils installes sans accord"

    def test_keys_of_unexamined_tool_ignored(self):
        assert self.params_actions("--tool", "clean-android-tv") == []


CHANGELOG_TEXT = """# Journal

## [Non publié]
{unreleased}
## [9.8.7] - 2026-01-02

### 🐛 Corrections

- Correction.

## [9.8.6] - 2026-01-01
"""
PUBLISHED = {"version": "9.8.7", "additional_unpublished_changes": False}


class TestInstalledVersion:
    """Version installee, enregistree par 'apply' apres une installation
    complete seulement. Sans --target : le dossier personnel est temporaire."""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path, monkeypatch):
        self.tmp = tmp_path
        self.home = tmp_path / "home"
        for name in ("HOME", "USERPROFILE"):
            monkeypatch.setenv(name, str(self.home))
        self.config = tmp_path / "config" / "local-config.json"
        self.config.parent.mkdir()
        monkeypatch.setenv("IA_TOOLS_CONFIG", str(self.config))
        self.version = self.config.parent / "version-ia-tools.json"
        self.changelog = tmp_path / "CHANGELOG.md"
        self.write_changelog()
        self.module = inprocess._load(INSTALL_SCRIPT)
        monkeypatch.setattr(self.module, "CHANGELOG_FILE", self.changelog, raising=False)

    def write_changelog(self, unreleased: str = "") -> None:
        self.changelog.write_text(CHANGELOG_TEXT.format(unreleased=unreleased), encoding="utf-8")

    def run(self, *options: str, code: int = 0) -> dict:
        r = install("--json", *options)
        assert r.returncode == code, r.stdout + r.stderr
        return json.loads(r.stdout)

    def recorded(self) -> dict:
        return json.loads(self.version.read_text(encoding="utf-8"))

    def test_full_install_writes_both_hosts(self):
        report = self.run("apply", "--all")
        assert self.recorded() == {"claude": PUBLISHED, "copilot": PUBLISHED}
        assert [report["agents"][a]["version_enregistree"] for a in AGENTS] == [PUBLISHED, PUBLISHED]

    def test_default_folder(self, monkeypatch):
        """Sans IA_TOOLS_CONFIG, le fichier va dans ~/ia-tools-config, cree au besoin."""
        monkeypatch.delenv("IA_TOOLS_CONFIG")
        self.run("--agent", "claude", "apply", "--all")
        path = self.home / "ia-tools-config" / "version-ia-tools.json"
        assert json.loads(path.read_text(encoding="utf-8")) == {"claude": PUBLISHED}

    def test_pending_optional_and_statusline_do_not_block(self):
        report = self.run("--agent", "claude", "apply", "--all")
        assert any(a["type"] == "statusline" for a in report["actions"])
        assert any(a["type"] == "outil" and a["optionnel"] for a in report["actions"])
        assert self.recorded() == {"claude": PUBLISHED}

    @pytest.mark.parametrize("options", (
        ("--tool", "clean-android-tv"),
        ("--scope", "skills,agents,hooks,statusline"),
        ("--target", "cible"),
    ))
    def test_restricted_install_keeps_previous(self, options):
        previous = b'{"claude": {"version": "1.0.0", "additional_unpublished_changes": false}}'
        self.version.write_bytes(previous)
        if options[0] == "--target":
            options = ("--target", str(self.tmp / "cible"))
        report = self.run("--agent", "claude", *options, "apply", "--all")
        assert self.version.read_bytes() == previous
        assert report["agents"]["claude"]["version_enregistree"] is None

    def test_partial_confirm_writes_nothing(self):
        actions = self.run("--agent", "claude")["actions"]
        ident = next(a["id"] for a in actions if a["type"] == "outil" and not a["optionnel"])
        report = self.run("--agent", "claude", "apply", "--confirm", ident)
        assert report["agents"]["claude"]["ecrits"]
        assert not self.version.exists()

    def test_audit_writes_nothing(self):
        self.run("--agent", "claude", "apply", "--all")
        self.version.unlink()
        self.run("--agent", "claude")
        assert not self.version.exists()

    def test_other_host_kept_and_config_untouched(self):
        other = {"version": "1.0.0", "additional_unpublished_changes": True}
        self.version.write_text(json.dumps({"copilot": other}), encoding="utf-8")
        content = b'{\r\n"a.b":   "valeur"}'
        self.config.write_bytes(content)
        self.run("--agent", "claude", "--tool", "clean-android-tv", "apply", "--all")
        # Installation complete : --confirm de toutes les actions hors --all,
        # sans l'initialisation des parametres, qui ecrit local-config.json.
        ids = [a["id"] for a in self.run("--agent", "claude")["actions"]
               if a["type"] in ("outil", "hook") and not a["optionnel"]]
        self.run("--agent", "claude", "apply", "--confirm", ",".join(ids))
        assert self.recorded() == {"claude": PUBLISHED, "copilot": other}
        assert self.config.read_bytes() == content

    def test_rerun_with_nothing_to_do(self):
        self.run("--agent", "claude", "apply", "--all")
        self.version.unlink()
        report = self.run("--agent", "claude", "apply", "--all")
        assert report["agents"]["claude"]["ecrits"] == []
        assert self.recorded() == {"claude": PUBLISHED}

    @pytest.mark.parametrize("unreleased, unpublished", (
        ("\n\n", False),
        ("\n### 🚀 Nouveautés\n\n- Ajout.\n\n", True),
    ))
    def test_unreleased_section_and_text_output(self, unreleased, unpublished):
        self.write_changelog(unreleased)
        r = install("--agent", "claude", "apply", "--all")
        assert r.returncode == 0, r.stdout + r.stderr
        line = "version enregistree : 9.8.7" + (" (avec des changements non publies)" if unpublished else "")
        assert line in r.stdout.splitlines(), r.stdout
        assert self.recorded() == {"claude": {"version": "9.8.7", "additional_unpublished_changes": unpublished}}

    @pytest.mark.parametrize("content", (b"{pas du json", b"[]", b"\xff\xfe\x00"))
    def test_unreadable_file_rewritten(self, content):
        self.version.write_bytes(content)
        self.run("--agent", "claude", "apply", "--all")
        assert self.recorded() == {"claude": PUBLISHED}

    def test_write_impossible(self):
        self.version.mkdir()
        report = self.run("--agent", "claude", "apply", "--all", code=1)
        assert report["agents"]["claude"]["version_enregistree"] is None
        assert any("version-ia-tools.json" in e for e in report["agents"]["claude"]["echecs"])
        assert list(self.config.parent.glob("*.tmp")) == []

    def test_version_not_found(self):
        self.changelog.write_text("## [Non publié]\n", encoding="utf-8")
        r = install("--agent", "claude", "apply", "--all")
        assert r.returncode == 1, r.stdout
        assert "version introuvable dans CHANGELOG.md" in r.stdout
        assert "divergente : version introuvable" not in r.stdout
        assert not self.version.exists()

    def test_failing_host_keeps_previous(self):
        """Un echec chez un agent hote n'empeche pas d'enregistrer l'autre."""
        (self.home / ".claude" / EDITED).mkdir(parents=True)
        self.run("apply", "--all", code=1)
        assert self.recorded() == {"copilot": PUBLISHED}

    def test_unreadable_hook_registration(self):
        """settings.json illisible : aucune action restante, mais hook non enregistre."""
        settings = self.home / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_bytes(b"{pas du json")
        self.run("--agent", "claude", "apply", "--all")
        assert not self.version.exists()

    def test_config_initialisation_failure(self, monkeypatch):
        self.config.write_bytes(b"{}")
        monkeypatch.setattr(self.module, "init_local_config", lambda keys, missing: None)
        self.run("--agent", "claude", "apply", "--all", code=1)
        assert not self.version.exists()
