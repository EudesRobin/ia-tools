#!/usr/bin/env python3
"""Tests du hook hooks/idea-save-actions/idea-save-actions.ps1, sous chaque
PowerShell present (pwsh, powershell), contre de faux serveurs MCP d'IDE : des
processus Python a l'ecoute sur un port ephemere, que le script decouvre comme
un IDE par l'enumeration des ports de ses processus (-IdeProcessNames), et un
depot git temporaire. Couvre : commande sans commit ignoree, IDE absent,
serveur sans les outils du plugin ou sans MCP ecarte, choix du seul serveur
dont le projet contient le depot, le plus specifique, depot ouvert nulle part,
echec des Actions on Save, remise dans l'index des seuls fichiers entierement
indexes, -a, -C, reponse SSE, sortie propre a chaque agent hote ; le hook ne
bloque jamais (AGENTS.md, DoD des scripts).

Usage : python tests/test_idea_save_actions.py
Code de sortie : 0 si tout passe, 1 sinon, 2 si aucun PowerShell n'est present.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Variables GIT_* heritees d'un contexte git (hook, rebase --exec) : retirees, pour
# que git agisse sur le depot temporaire du test et non sur le depot appelant.
for _var in [v for v in os.environ if v.startswith("GIT_")]:
    del os.environ[_var]

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "hooks" / "idea-save-actions" / "idea-save-actions.ps1"
INTERPRETERS = [i for i in ("pwsh", "powershell") if shutil.which(i)]
# Les faux IDE sont des processus de cet interpreteur Python.
PROCESS_NAME = Path(sys.executable).stem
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
class TestIdeaSaveActions(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        # resolve() developpe un nom court 8.3 (RUNNER~1 sur la CI), que git
        # renvoie en nom long.
        self.tmp = Path(self._tmp.name).resolve()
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

    def prepare_changes(self) -> None:
        """Remet le depot dans son etat de depart, modifications comprises."""
        git(self.repo, "reset", "-q", "--hard")
        (self.repo / "full.txt").write_text("full v2\n", encoding="utf-8")
        (self.repo / "partial.txt").write_text("partial v2\n", encoding="utf-8")
        git(self.repo, "add", "full.txt", "partial.txt")
        git(self.repo, "rm", "-q", "deleted.txt")
        (self.repo / "partial.txt").write_text("partial v3\n", encoding="utf-8")
        (self.repo / "unstaged.txt").write_text("unstaged v2\n", encoding="utf-8")

    def tearDown(self):
        for s in self.servers:
            s.kill()
            s.wait()
            s.stdout.close()
        self._tmp.cleanup()

    def server(self, name: str, **cfg) -> None:
        path = self.tmp / f"{name}.json"
        path.write_text(json.dumps({"name": name, "log": str(self.log), "tools": PLUGIN_TOOLS, **cfg}),
                        encoding="utf-8")
        p = subprocess.Popen([sys.executable, str(self.server_py), str(path)],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        p.stdout.readline()  # port : le serveur ecoute
        self.servers.append(p)

    def calls(self) -> list[dict]:
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def run_hook(self, interpreter: str, command: str, agent: str = "claude", cwd: Path | None = None,
                 process: str = PROCESS_NAME) -> tuple[int, list[dict], str]:
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd or self.repo)}
        r = subprocess.run(
            [interpreter, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(SCRIPT), "-Agent", agent, "-IdeProcessNames", process],
            input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120,
        )
        out = [json.loads(line) for line in r.stdout.splitlines() if line.strip()]
        return r.returncode, out, r.stderr

    def note(self, out: list[dict]) -> str:
        self.assertEqual(len(out), 1, out)
        ctx = out[0]["hookSpecificOutput"]
        self.assertEqual(ctx["hookEventName"], "PreToolUse")
        self.assertNotIn("permissionDecision", ctx)
        return ctx["additionalContext"]

    def staged(self, name: str) -> str:
        return git(self.repo, "show", f":{name}")

    def test_non_commit_command_ignored(self):
        self.server("ide", base=str(self.repo))
        for interpreter in INTERPRETERS:
            for command in ("git status", "git log --grep commit", "echo git commit", ""):
                with self.subTest(interpreter=interpreter, command=command):
                    code, out, err = self.run_hook(interpreter, command)
                    self.assertEqual((code, out), (0, []), err)
        self.assertEqual(self.calls(), [])

    def test_unresolved_repository_noted(self):
        self.server("ide", base=str(self.repo))
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                code, out, err = self.run_hook(interpreter, 'git -C "$REPO" commit -m "x"')
                self.assertEqual(code, 0, err)
                self.assertIn("depot git introuvable", self.note(out))
        self.assertEqual(self.calls(), [])

    def test_no_ide(self):
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                code, out, err = self.run_hook(interpreter, 'git commit -m "x"', process="ide-absent-xyz")
                self.assertEqual(code, 0, err)
                self.assertIn("aucun IDE JetBrains", self.note(out))

    def test_servers_without_plugin_skipped(self):
        self.server("sans-plugin", base=str(self.repo), tools=["read_file"])
        self.server("autre-mcp", base=str(self.repo), server="Autre serveur")
        self.server("http", mcp=False)
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                code, out, err = self.run_hook(interpreter, 'git commit -m "x"')
                self.assertEqual(code, 0, err)
                self.assertIn("aucun serveur MCP", self.note(out))
        self.assertEqual(self.calls(), [])

    def test_only_most_specific_project_runs(self):
        self.server("parent", base=str(self.tmp / "ws"))
        self.server("projet", base=str(self.repo), sse=True)
        self.server("ailleurs", base=str(self.tmp / "autre"))
        self.server("http", mcp=False)
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                self.log.unlink(missing_ok=True)
                self.prepare_changes()
                code, out, err = self.run_hook(interpreter, f'cd x && git -C "{self.repo}" -c core.quotepath=false commit -m "a b"',
                                               cwd=self.tmp)
                self.assertEqual(code, 0, err)
                runs = [c for c in self.calls() if c["tool"] == "ia_tools_run_actions_on_save"]
                self.assertEqual([c["server"] for c in runs], ["projet"])
                files = sorted(Path(f).name for f in runs[0]["args"]["files"])
                self.assertEqual(files, ["full.txt", "partial.txt"])
                finds = {c["server"] for c in self.calls() if c["tool"] == "ia_tools_find_project"}
                self.assertEqual(finds, {"parent", "projet", "ailleurs"})
                note = self.note(out)
                self.assertIn("remis dans l'index : full.txt", note)
                self.assertIn("partiellement indexes", note)
                self.assertTrue(self.staged("full.txt").endswith("# formate\n"), "full.txt non reindexe")
                self.assertEqual(self.staged("partial.txt"), "partial v2\n")
                # Deuxieme passage : rien a modifier, aucune note.
                code, out, err = self.run_hook(interpreter, 'git commit -m "x"')
                self.assertEqual((code, out), (0, []), err)

    def test_commit_all_includes_unstaged_files(self):
        self.server("projet", base=str(self.repo))
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                self.log.unlink(missing_ok=True)
                self.prepare_changes()
                code, out, err = self.run_hook(interpreter, "git commit -am wip")
                self.assertEqual(code, 0, err)
                (run,) = [c for c in self.calls() if c["tool"] == "ia_tools_run_actions_on_save"]
                files = sorted(Path(f).name for f in run["args"]["files"])
                self.assertEqual(files, ["full.txt", "partial.txt", "unstaged.txt"])

    def test_project_not_open_anywhere(self):
        self.server("ailleurs", base=str(self.tmp / "autre"))
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                code, out, err = self.run_hook(interpreter, "git commit -m x")
                self.assertEqual(code, 0, err)
                self.assertIn("n'est ouvert dans aucun IDE", self.note(out))
        self.assertEqual([c["tool"] for c in self.calls()], ["ia_tools_find_project"] * len(INTERPRETERS))

    def test_run_error_noted_and_copilot_progress(self):
        self.server("projet", base=str(self.repo), run="error")
        for interpreter in INTERPRETERS:
            with self.subTest(interpreter):
                code, out, err = self.run_hook(interpreter, "git commit -m x", agent="copilot")
                self.assertEqual(code, 0, err)
                self.assertEqual(len(out), 1, out)
                self.assertEqual(out[0]["type"], "progress")
                self.assertIn("echec des Actions on Save (boom)", out[0]["message"])
                self.assertNotIn("permissionDecision", out[0])

    def test_never_blocks(self):
        """Payload absent ou illisible, depot absent : code 0, aucune sortie."""
        for interpreter in INTERPRETERS:
            for payload in ("", "pas du json", "[]", '{"tool_input": 3}'):
                with self.subTest(interpreter=interpreter, payload=payload):
                    r = subprocess.run(
                        [interpreter, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                         "-File", str(SCRIPT), "-Agent", "copilot"],
                        input=payload, capture_output=True, text=True, encoding="utf-8", errors="replace",
                        timeout=60,
                    )
                    self.assertEqual(r.returncode, 0)
                    self.assertEqual(r.stdout.strip(), "")
            with self.subTest(interpreter=interpreter, payload="hors depot"):
                code, out, _ = self.run_hook(interpreter, "git commit -m x", cwd=self.tmp)
                self.assertEqual((code, out), (0, []))


if __name__ == "__main__":
    if not INTERPRETERS:
        print("test_idea_save_actions : aucun PowerShell (pwsh, powershell) dans le PATH", file=sys.stderr)
        sys.exit(2)
    result = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if result.wasSuccessful() else 1)
