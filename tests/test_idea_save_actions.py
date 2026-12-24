"""Tests du hook hooks/idea-save-actions/idea-save-actions.ps1, sous
PowerShell 7 (pwsh), contre de faux serveurs MCP d'IDE : des
processus Python a l'ecoute sur un port ephemere, que le script decouvre comme
un IDE par l'enumeration des ports de ses processus (-IdeProcessNames), et un
depot git temporaire. Couvre : commande sans commit ignoree, IDE absent,
serveur sans les outils du plugin ou sans MCP ecarte, choix du seul serveur
dont le projet contient le depot, le plus specifique, depot ouvert nulle part,
echec des Actions on Save, remise dans l'index des seuls fichiers entierement
indexes, -a, -C, --git-dir, --work-tree, sous-shells, GIT_DIR, changements de dossier de la commande, chemins Git Bash
(/c/...), git add de la meme commande, reponse SSE, sortie propre a chaque agent hote ; le hook ne
bloque jamais (AGENTS.md, DoD des scripts).

Usage : python -m pytest tests/test_idea_save_actions.py
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "hooks" / "idea-save-actions" / "idea-save-actions.ps1"

# Le hook trouve les IDE par nom de processus : deux cas simultanes verraient les
# faux serveurs l'un de l'autre. Le groupe les reunit dans un seul worker de pytest-xdist.
pytestmark = [pytest.mark.usefixtures("pwsh"), pytest.mark.xdist_group("faux-ide")]

# Les faux IDE sont des processus Python. Sous Windows, le python.exe d'un environnement
# virtuel n'est qu'un lanceur : l'arreter n'attend pas la fin du serveur, que le test
# suivant verrait encore. L'interpreteur de base est donc lance directement.
PYTHON = getattr(sys, "_base_executable", sys.executable)
PROCESS_NAME = Path(PYTHON).stem
PLUGIN_TOOLS = ["ia_tools_find_project", "ia_tools_run_actions_on_save"]

# Faux serveur, lance par chemin : config JSON en argument, port ecrit sur la
# sortie standard, appels d'outils consignes en JSON Lines.
FAKE_SERVER = r'''
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
log = Path(cfg["log"])

def norm(p):
    return str(Path(p)).replace("\\", "/").rstrip("/").lower()

def inside(child, parent):
    c, p = norm(child), norm(parent)
    return c == p or c.startswith(p + "/")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body=b"", ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Mcp-Session-Id", "s-" + cfg["name"])
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_DELETE(self):
        self.send(200)

    def do_POST(self):
        if cfg.get("mcp") is False or self.path != "/stream":
            return self.send(404, b"not found", "text/html")
        msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "id" not in msg:
            return self.send(202)
        method, result = msg["method"], None
        if method == "initialize":
            result = {"protocolVersion": "2025-03-26", "capabilities": {},
                      "serverInfo": {"name": cfg.get("server", "Fake IDE MCP Server"), "version": "1"}}
        elif method == "tools/list":
            result = {"tools": [{"name": n, "inputSchema": {}} for n in cfg["tools"]]}
        elif method == "tools/call":
            name, args = msg["params"]["name"], msg["params"]["arguments"]
            with log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"server": cfg["name"], "tool": name, "args": args}) + "\n")
            base = cfg.get("base")
            matched = base is not None and inside(args["repositoryPath"], base)
            # Comme le serveur MCP de l'IDE : projectPath doit designer un
            # chemin d'un projet ouvert, sinon l'appel est refuse.
            if base is None or not inside(args.get("projectPath", "/absent"), base):
                result = {"content": [{"type": "text", "text": "projectPath hors des projets ouverts"}],
                          "isError": True}
                body = json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result})
                return self.send(200, body.encode())
            if name == "ia_tools_find_project":
                out = {"status": "match", "projectBasePath": base, "projectName": "p"} if matched \
                    else {"status": "project-not-open"}
            elif not matched:
                out = {"status": "project-not-open"}
            elif cfg.get("run") == "error":
                out = {"status": "error", "message": "boom"}
            else:
                modified = []
                for p in args["files"]:
                    path = Path(p)
                    text = path.read_text(encoding="utf-8")
                    if not text.endswith("# formate\n"):
                        path.write_text(text + "# formate\n", encoding="utf-8")
                        modified.append(path.as_posix())
                out = {"status": "ok", "actions": ["Reformat"], "modified": modified, "skipped": []}
            result = {"content": [{"type": "text", "text": json.dumps(out)}]}
        body = json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result})
        if cfg.get("sse"):
            return self.send(200, ("event: message\ndata: " + body + "\n\n").encode(), "text/event-stream")
        self.send(200, body.encode())

srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
print(srv.server_address[1], flush=True)
srv.serve_forever()
'''


def git(cwd: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "core.autocrlf=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    )
    return r.stdout


# Tests executes l'un apres l'autre : le script trouve les IDE par le nom de leur
# processus, si bien qu'un test verrait les faux serveurs d'un autre.

class TestIdeaSaveActions:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        # resolve() developpe un nom court 8.3 (RUNNER~1 sur la CI), que git
        # renvoie en nom long.
        self.tmp = tmp_path.resolve()
        self.servers: list[subprocess.Popen] = []
        self.log = self.tmp / "calls.jsonl"
        self.server_py = self.tmp / "fake_ide.py"
        self.server_py.write_text(FAKE_SERVER, encoding="utf-8")
        # Depot : un fichier entierement indexe, un partiellement, un hors index.
        self.repo = self.tmp / "ws" / "repo"
        self.repo.mkdir(parents=True)
        git(self.repo, "init", "-q")
        for name in ("full.txt", "partial.txt", "unstaged.txt", "deleted.txt"):
            (self.repo / name).write_text(f"{name}\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "init")
        self.prepare_changes()
        yield
        for s in self.servers:
            s.kill()
            s.wait()
            s.stdout.close()

    def prepare_changes(self) -> None:
        """Remet le depot dans son etat de depart, modifications comprises."""
        git(self.repo, "reset", "-q", "--hard")
        (self.repo / "full.txt").write_text("full v2\n", encoding="utf-8")
        (self.repo / "partial.txt").write_text("partial v2\n", encoding="utf-8")
        git(self.repo, "add", "full.txt", "partial.txt")
        git(self.repo, "rm", "-q", "deleted.txt")
        (self.repo / "partial.txt").write_text("partial v3\n", encoding="utf-8")
        (self.repo / "unstaged.txt").write_text("unstaged v2\n", encoding="utf-8")

    def server(self, name: str, **cfg) -> None:
        path = self.tmp / f"{name}.json"
        path.write_text(json.dumps({"name": name, "log": str(self.log), "tools": PLUGIN_TOOLS, **cfg}),
                        encoding="utf-8")
        p = subprocess.Popen([PYTHON, str(self.server_py), str(path)],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        p.stdout.readline()  # port : le serveur ecoute
        self.servers.append(p)

    def calls(self) -> list[dict]:
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def run_hook(self, command: str, agent: str = "claude", cwd: Path | None = None,
                 process: str = PROCESS_NAME, tool: str = "Bash") -> tuple[int, list[dict], str]:
        payload = {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd or self.repo)}
        r = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(SCRIPT), "-Agent", agent, "-IdeProcessNames", process],
            input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120,
        )
        out = [json.loads(line) for line in r.stdout.splitlines() if line.strip()]
        return r.returncode, out, r.stderr

    def note(self, out: list[dict]) -> str:
        assert len(out) == 1, out
        ctx = out[0]["hookSpecificOutput"]
        assert ctx["hookEventName"] == "PreToolUse"
        assert "permissionDecision" not in ctx
        return ctx["additionalContext"]

    def staged(self, name: str) -> str:
        return git(self.repo, "show", f":{name}")

    def test_non_commit_command_ignored(self, subtests):
        self.server("ide", base=str(self.repo))
        for command in ("git status", "git log --grep commit", "git add commit.md", "echo git commit", ""):
            with subtests.test(command=command):
                code, out, err = self.run_hook(command)
                assert (code, out) == (0, []), err
        assert self.calls() == []

    def test_unresolved_repository_noted(self):
        self.server("ide", base=str(self.repo))
        code, out, err = self.run_hook('git -C "$REPO" commit -m "x"')
        assert code == 0, err
        assert "depot git introuvable" in self.note(out)
        assert self.calls() == []

    def outside(self) -> Path:
        """Dossier hors de tout depot."""
        path = self.tmp / "hors-depot"
        path.mkdir(exist_ok=True)
        return path

    def bash_path(self, path: Path) -> str:
        """Chemin tel que l'ecrit Git Bash : /c/... pour C:/..."""
        drive, rest = os.path.splitdrive(path.as_posix())
        return f"/{drive[0].lower()}{rest}" if drive else rest

    def runs(self) -> list[dict]:
        return [c["args"] for c in self.calls() if c["tool"] == "ia_tools_run_actions_on_save"]

    def test_directory_change_followed(self, subtests):
        self.server("projet", base=str(self.repo))
        repo, ws = self.repo.as_posix(), self.repo.parent.as_posix()
        commands = [
            f'cd "{repo}" && git commit -m x',
            f"cd {repo}; git commit -m x",
            f"cd {repo}\ngit commit -m x",
            f"cd {ws} && cd repo && git commit -m x",
            f"cd {ws} && git -C repo commit -m x",
            f"git -c core.quotepath=false -C {repo} commit -m x",
            f"cd {repo} && git -c core.quotepath=false commit -m x",
            f"cd {repo} && git --no-pager commit -m x",
            f"cd {repo} && git.exe commit -m x",
            f"pushd {repo} && git commit -m x",
            f"cd $INCONNU; cd {repo}; git commit -m x",
            f'cd {repo} && echo "a; cd /absent" && git commit -m x',
            f"cd {repo}\n# avant l'envoi\ngit commit -m x",
            f"cd {repo}\ncat > m <<'EOF'\nl'objet\ncd /absent\nEOF\ngit commit -F m",
            f"cd {repo} && git commit -m \"$(cat <<'EOF'\nfix: l'objet\n\ntexte; suite\nEOF\n)\"",
            f"Set-Location -LiteralPath '{self.repo}'; git commit -m x",
            f'cd "{self.repo}{os.sep}"; git commit -m "x"',
            f'cd {repo} && cd "$(git rev-parse --show-toplevel)" && git commit -m x',
        ]
        for command in commands:
            with subtests.test(command=command):
                self.prepare_changes()
                self.log.unlink(missing_ok=True)
                code, out, err = self.run_hook(command, cwd=self.outside())
                assert code == 0, err
                assert "remis dans l'index : full.txt" in self.note(out)
                assert self.staged("full.txt").endswith("# formate\n")

    @pytest.mark.skipif(sys.platform != "win32", reason="chemins de Git Bash, propres a Windows")
    def test_git_bash_path_resolved(self, subtests):
        self.server("projet", base=str(self.repo))
        repo = self.bash_path(self.repo)
        for command in (f"cd {repo} && git commit -m x", f'cd "{repo}"; git commit -m x',
                        f"git -C {repo} commit -m x", f"cd {repo.upper()[:2]}{repo[2:]} && git commit -m x"):
            with subtests.test(command=command):
                self.prepare_changes()
                code, out, err = self.run_hook(command, cwd=self.outside())
                assert code == 0, err
                assert "remis dans l'index : full.txt" in self.note(out)
                assert self.staged("full.txt").endswith("# formate\n")

    @pytest.mark.skipif(sys.platform != "win32", reason="chemins de Git Bash, propres a Windows")
    def test_git_bash_path_of_add_resolved(self):
        self.server("projet", base=str(self.repo))
        (self.repo / "new.txt").write_text("v1\n", encoding="utf-8")
        code, out, err = self.run_hook(f"git add {self.bash_path(self.repo / 'new.txt')} && git commit -m x")
        assert code == 0, err
        (run,) = self.runs()
        assert "new.txt" in [Path(f).name for f in run["files"]]

    def test_other_repository_of_cwd_untouched(self, subtests):
        """Le depot du dossier courant n'est jamais traite a la place de celui du commit."""
        other = self.tmp / "ws" / "autre"
        other.mkdir()
        git(other, "init", "-q")
        self.server("projet", base=str(self.tmp / "ws"))
        for command in (f"cd {other.as_posix()} && git commit -m x", 'cd "$REPO" && git commit -m x',
                        'cd "$REPO" && cd .. && git commit -m x', "cd - && git commit -m x",
                        "cd absent && git commit -m x"):
            with subtests.test(command=command):
                code, out, err = self.run_hook(command)
                assert code == 0, err
                if "autre" in command:
                    assert out == []
                else:
                    assert "depot git introuvable" in self.note(out)
                assert self.calls() == []
                assert self.staged("full.txt") == "full v2\n"

    def test_repository_options_followed(self, subtests):
        """--git-dir et --work-tree designent le depot, chemins relatifs au dossier atteint par les -C."""
        spaced = self.tmp / "ws" / "avec espace"
        self.repo.rename(spaced)
        self.repo = spaced
        self.server("projet", base=str(spaced))
        repo, ws = spaced.as_posix(), spaced.parent.as_posix()
        both = f'--git-dir="{repo}/.git" --work-tree="{repo}"'
        cases = {
            f"git {both} commit -m x": self.outside(),
            f'git --git-dir "{repo}/.git" --work-tree "{repo}" commit -m x': self.outside(),
            f"git \"--git-dir={repo}/.git\" '--work-tree={repo}' commit -m x": self.outside(),
            f"cd {ws} && git --git-dir='avec espace/.git' --work-tree='avec espace' commit -m x": self.outside(),
            f'git --git-dir=.git --work-tree=. -C "{repo}" commit -m x': self.outside(),
            f'cd "{repo}" && git --git-dir=.git commit -m x': self.outside(),
            f'git --work-tree "{repo}" commit -m x': spaced,
            f'git -C "{repo}" --namespace n --attr-source HEAD --config-env a.b=PATH commit -m x': self.outside(),
            f'git {both} add unstaged.txt && git {both} commit -m x': self.outside(),
            f'git {both} commit -m x unstaged.txt': self.outside(),
        }
        for command, cwd in cases.items():
            with subtests.test(command=command):
                self.prepare_changes()
                self.log.unlink(missing_ok=True)
                code, out, err = self.run_hook(command, cwd=cwd)
                assert code == 0, err
                assert "remis dans l'index : full.txt" in self.note(out)
                assert self.staged("full.txt").endswith("# formate\n")
                (run,) = self.runs()
                files = {Path(f).name for f in run["files"]}
                assert ("unstaged.txt" in files) == ("unstaged.txt" in command)

    def test_repository_options_never_use_another_repository(self, subtests):
        """Depot des options inconnu, ou --git-dir seul hors de son worktree : note, rien n'est traite."""
        other = self.tmp / "ws" / "autre"
        other.mkdir()
        git(other, "init", "-q")
        (other / "full.txt").write_text("full v2\n", encoding="utf-8")
        (self.repo / "sub").mkdir()
        self.server("projet", base=str(self.tmp / "ws"))
        repo = self.repo.as_posix()
        cases = [
            ("git --git-dir /absent/.git commit -m x", self.repo, "depot git introuvable"),
            ("git --git-dir=/absent/.git commit -m x", self.repo, "depot git introuvable"),
            ("git --work-tree /absent commit -m x", self.repo, "depot git introuvable"),
            ('git --git-dir="$D/.git" commit -m x', self.repo, "depot git introuvable"),
            ('git --work-tree "$D" commit -m x', self.repo, "depot git introuvable"),
            (f"git --git-dir={repo}/.git commit -m x", other, "--work-tree"),
            (f"git --git-dir={repo}/.git commit -m x", self.outside(), "--work-tree"),
            ("git --git-dir=../.git commit -m x", self.repo / "sub", "--work-tree"),
        ]
        for command, cwd, expected in cases:
            with subtests.test(command=command, cwd=cwd.name):
                code, out, err = self.run_hook(command, cwd=cwd)
                assert code == 0, err
                assert expected in self.note(out)
                assert self.calls() == []
                assert (other / "full.txt").read_text(encoding="utf-8") == "full v2\n"

    def test_subshell_and_environment_followed(self, subtests):
        """Sous-shell, bloc, GIT_DIR et GIT_WORK_TREE designent le depot du commit."""
        self.server("projet", base=str(self.repo))
        repo, out_dir = self.repo.as_posix(), self.outside()
        env = f'GIT_DIR="{repo}/.git" GIT_WORK_TREE={repo}'
        for command, cwd, tool in (
            (f"(cd {repo} && git commit -m x)", out_dir, "Bash"),
            (f"(cd {repo}; (git commit -m 'a)') > log)", out_dir, "Bash"),
            (f"(cd {out_dir.as_posix()} && ls); git commit -m x", self.repo, "Bash"),
            (f"(cd {out_dir.as_posix()} && echo $(date)) && git commit -m x", self.repo, "Bash"),
            (f"{{ cd {repo}; git commit -m x; }}", out_dir, "Bash"),
            (f"(cd {repo}); git commit -m x", out_dir, "PowerShell"),
            (f"{env} git commit -m x", out_dir, "Bash"),
            (f"export {env}; git commit -m x", out_dir, "Bash"),
            (f"export GIT_DIR=/absent; unset GIT_DIR; git -C {repo} commit -m x", out_dir, "Bash"),
            (f"GIT_DIR=/absent git --git-dir={repo}/.git --work-tree={repo} commit -m x", out_dir, "Bash"),
            (f"$env:GIT_DIR = '{repo}/.git'; $env:GIT_WORK_TREE='{repo}'; git commit -m x", out_dir, "PowerShell"),
        ):
            with subtests.test(command=command):
                self.prepare_changes()
                code, out, err = self.run_hook(command, cwd=cwd, tool=tool)
                assert code == 0, err
                assert "remis dans l'index : full.txt" in self.note(out)
                assert self.staged("full.txt").endswith("# formate\n")

    def test_unfollowed_directory_change_noted(self, subtests):
        """Un dossier ou un depot non deduit de la commande n'est jamais remplace par le dossier courant."""
        self.server("projet", base=str(self.repo))
        for command, expected in (
            ("(cd /absent && git commit -m x)", "depot git introuvable"),
            ("if true; then cd /absent; fi; git commit -m x", "depot git introuvable"),
            ("if (Test-Path /absent) { cd /absent }; git commit -m x", "depot git introuvable"),
            ("x=$(cd /absent; git commit -m x)", "depot git introuvable"),
            ("GIT_DIR=/absent/.git git commit -m x", "depot git introuvable"),
            ('GIT_DIR="$D" git commit -m x', "depot git introuvable"),
            ("export GIT_WORK_TREE=/absent && git commit -m x", "depot git introuvable"),
            ("cd sub && GIT_DIR=../.git git commit -m x", "--work-tree"),
        ):
            with subtests.test(command=command):
                (self.repo / "sub").mkdir(exist_ok=True)
                code, out, err = self.run_hook(command)
                assert code == 0, err
                assert expected in self.note(out)
                assert self.calls() == []

    def test_files_of_preceding_add_included(self, subtests):
        self.server("projet", base=str(self.repo))
        every = ["full.txt", "new.txt", "partial.txt", "sub/deep.txt", "unstaged.txt"]
        cases = {
            "git add . && git commit -m x": every,
            "git add -A; git commit -m x": every,
            "git add -u && git commit -m x": ["full.txt", "partial.txt", "unstaged.txt"],
            "git add new.txt && git commit -m x": ["full.txt", "new.txt", "partial.txt"],
            "git add *.txt && git commit -m x": ["full.txt", "new.txt", "partial.txt", "unstaged.txt"],
            "cd sub && git add . && git commit -m x": ["full.txt", "partial.txt", "sub/deep.txt"],
            "git add -n . && git commit -m x": ["full.txt", "partial.txt"],
        }
        for command, expected in cases.items():
            with subtests.test(command=command):
                self.prepare_changes()
                (self.repo / ".gitignore").write_text("ignored.txt\n.gitignore\n", encoding="utf-8")
                (self.repo / "sub").mkdir(exist_ok=True)
                for name in ("new.txt", "sub/deep.txt", "ignored.txt"):
                    (self.repo / name).write_text("v1\n", encoding="utf-8")
                self.log.unlink(missing_ok=True)
                code, out, err = self.run_hook(command)
                assert code == 0, err
                (run,) = self.runs()
                files = sorted(Path(f).relative_to(self.repo).as_posix() for f in run["files"])
                assert files == expected
                note = self.note(out)
                # Un fichier que la commande indexe elle-meme n'est pas annonce comme laisse en l'etat.
                assert ("partiellement indexes" in note) == ("partial.txt" not in expected or
                                                             command.split()[2] in ("new.txt", "-n") or
                                                             command.startswith("cd sub"))

    def test_unresolved_add_noted(self, subtests):
        self.server("projet", base=str(self.repo))
        for command in ('git add "$F" && git commit -m x', "git add -p && git commit -m x"):
            with subtests.test(command=command):
                self.prepare_changes()
                code, out, err = self.run_hook(command)
                assert code == 0, err
                assert "git add" in self.note(out)
        with subtests.test("rien d'autre dans l'index"):
            git(self.repo, "reset", "-q", "--hard")
            code, out, err = self.run_hook('git add "$F" && git commit -m x')
            assert code == 0, err
            assert "git add" in self.note(out)

    def test_no_ide(self):
        code, out, err = self.run_hook('git commit -m "x"', process="ide-absent-xyz")
        assert code == 0, err
        assert "aucun IDE JetBrains" in self.note(out)

    def test_servers_without_plugin_skipped(self):
        self.server("sans-plugin", base=str(self.repo), tools=["read_file"])
        self.server("autre-mcp", base=str(self.repo), server="Autre serveur")
        self.server("http", mcp=False)
        code, out, err = self.run_hook('git commit -m "x"')
        assert code == 0, err
        assert "aucun serveur MCP" in self.note(out)
        assert self.calls() == []

    def test_only_most_specific_project_runs(self):
        self.server("parent", base=str(self.tmp / "ws"))
        self.server("projet", base=str(self.repo), sse=True)
        self.server("ailleurs", base=str(self.tmp / "autre"))
        self.server("http", mcp=False)
        self.log.unlink(missing_ok=True)
        self.prepare_changes()
        code, out, err = self.run_hook(f'cd x && git -C "{self.repo}" -c core.quotepath=false commit -m "a b"',
                                       cwd=self.tmp)
        assert code == 0, err
        runs = [c for c in self.calls() if c["tool"] == "ia_tools_run_actions_on_save"]
        assert [c["server"] for c in runs] == ["projet"]
        files = sorted(Path(f).name for f in runs[0]["args"]["files"])
        assert files == ["full.txt", "partial.txt"]
        finds = {c["server"] for c in self.calls() if c["tool"] == "ia_tools_find_project"}
        assert finds == {"parent", "projet", "ailleurs"}
        note = self.note(out)
        assert "remis dans l'index : full.txt" in note
        assert "partiellement indexes" in note
        assert self.staged("full.txt").endswith("# formate\n"), "full.txt non reindexe"
        assert self.staged("partial.txt") == "partial v2\n"
        # Deuxieme passage : rien a modifier, aucune note.
        code, out, err = self.run_hook('git commit -m "x"')
        assert (code, out) == (0, []), err

    def test_commit_all_includes_unstaged_files(self):
        self.server("projet", base=str(self.repo))
        self.log.unlink(missing_ok=True)
        self.prepare_changes()
        code, out, err = self.run_hook("git commit -am wip")
        assert code == 0, err
        (run,) = [c for c in self.calls() if c["tool"] == "ia_tools_run_actions_on_save"]
        files = sorted(Path(f).name for f in run["args"]["files"])
        assert files == ["full.txt", "partial.txt", "unstaged.txt"]

    def test_project_not_open_anywhere(self):
        self.server("ailleurs", base=str(self.tmp / "autre"))
        code, out, err = self.run_hook("git commit -m x")
        assert code == 0, err
        assert "n'est ouvert dans aucun IDE" in self.note(out)
        assert [c["tool"] for c in self.calls()] == ["ia_tools_find_project"]

    def test_run_error_noted_and_copilot_progress(self):
        self.server("projet", base=str(self.repo), run="error")
        code, out, err = self.run_hook("git commit -m x", agent="copilot")
        assert code == 0, err
        assert len(out) == 1, out
        assert out[0]["type"] == "progress"
        assert "echec des Actions on Save (boom)" in out[0]["message"]
        assert "permissionDecision" not in out[0]

    def test_never_blocks(self, subtests):
        """Payload absent ou illisible : code 0, aucune sortie. Depot absent : code 0 et note."""
        for payload in ("", "pas du json", "[]", '{"tool_input": 3}'):
            with subtests.test(payload=payload):
                r = subprocess.run(
                    ["pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                     "-File", str(SCRIPT), "-Agent", "copilot"],
                    input=payload, capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=60,
                )
                assert r.returncode == 0
                assert r.stdout.strip() == ""
        with subtests.test(payload="hors depot"):
            code, out, _ = self.run_hook("git commit -m x", cwd=self.tmp)
            assert code == 0
            assert "depot git introuvable" in self.note(out)
