"""Execution d'un script Python du depot dans le processus du test, sans demarrer
d'interpreteur a chaque appel (docs/CONVENTIONS.md, « Cout d'execution des tests »).

run_script appelle main() du script et renvoie, comme subprocess.run,
code de sortie, sortie standard et sortie d'erreur ; process=True lance un vrai processus,
pour le test de parite de chaque suite. Arguments, environnement, dossier courant
et flux sont propres a chaque appel, puis restaures. L'etat global du
processus etant remplace le temps de l'appel, run_script ne s'emploie pas dans
plusieurs threads a la fois.
"""

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import traceback
import unittest.mock
import warnings
from pathlib import Path

_modules: dict[Path, object] = {}
_real_run = subprocess.run


def _load(path: Path):
    """Module du script, importe une seule fois par suite."""
    if path not in _modules:
        spec = importlib.util.spec_from_file_location(f"inprocess_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _modules[path] = module
    return _modules[path]


def _call(function, argv: list[str], env: dict | None, cwd) -> tuple[int, bytes, bytes]:
    """(code, sortie, erreur) de function, appelee comme le serait un processus."""
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\n") for _ in range(2))
    saved_argv, saved_stdin, saved_cwd = sys.argv, sys.stdin, os.getcwd()
    saved_env = dict(os.environ)
    try:
        if env is not None:
            os.environ.clear()
            os.environ.update(env)
        if cwd is not None:
            os.chdir(cwd)
        sys.argv, sys.stdin = argv, io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = function()
            except SystemExit as exc:
                code = exc.code
            except Exception:
                traceback.print_exc()
                code = 1
            if code is not None and not isinstance(code, int):
                print(code, file=sys.stderr)
                code = 1
    finally:
        sys.argv, sys.stdin = saved_argv, saved_stdin
        os.chdir(saved_cwd)
        os.environ.clear()
        os.environ.update(saved_env)
    out.flush()
    err.flush()
    return code or 0, out.buffer.getvalue(), err.buffer.getvalue()


def _run_fake(cmd: list[str], kwargs: dict) -> subprocess.CompletedProcess:
    """Faux executable .py, execute dans le processus du test."""
    path = Path(cmd[1])
    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ResourceWarning)  # fichiers laisses ouverts, sans effet ici
        status, out, err = _call(
            lambda: exec(code, {"__name__": "__main__", "__file__": str(path)}),
            cmd[1:], kwargs.get("env"), kwargs.get("cwd"),
        )
    if kwargs.get("text") or kwargs.get("encoding"):
        out, err = out.decode("utf-8"), err.decode("utf-8")
    return subprocess.CompletedProcess(cmd, status, out, err)


def _replacement(fakes: Path | None, memo: dict | None):
    """Remplacant de subprocess.run pour les commandes que lance le script."""

    def run(cmd, **kwargs):
        cmd = [str(part) for part in cmd]
        # Un faux executable absent passe par un vrai lancement, qui echoue.
        if (fakes and cmd[0] == sys.executable and fakes in Path(cmd[1]).parents
                and Path(cmd[1]).is_file()):
            return _run_fake(cmd, kwargs)
        if memo is None:
            return _real_run(cmd, **kwargs)
        key = (*cmd, str(kwargs.get("cwd")), os.environ.get("PATH"))
        if key not in memo:
            try:
                memo[key] = _real_run(cmd, **kwargs)
            except subprocess.CalledProcessError as exc:
                memo[key] = exc
        if isinstance(memo[key], Exception):
            raise memo[key]
        return memo[key]

    return run


def run_script(path: Path, *args, env: dict | None = None, cwd=None, fakes: Path | None = None,
               memo: dict | None = None, process: bool = False) -> subprocess.CompletedProcess:
    """Execute le script et renvoie un CompletedProcess aux sorties decodees en UTF-8.

    fakes : dossier dont les faux executables .py s'executent eux aussi dans le
    processus du test. memo : dictionnaire, partage par la suite, des resultats
    des commandes lancees par le script ; a reserver a un script dont les
    commandes ne font que lire un depot que la suite ne modifie pas.
    """
    argv = [str(path), *map(str, args)]
    if process:
        return _real_run([sys.executable, *argv], capture_output=True, text=True, encoding="utf-8",
                         stdin=subprocess.DEVNULL, env=env, cwd=cwd, timeout=120)
    module = _load(path)
    with unittest.mock.patch.object(subprocess, "run", _replacement(fakes, memo)):
        code, out, err = _call(module.main, argv, env, cwd)
    return subprocess.CompletedProcess(argv, code, out.decode("utf-8"), err.decode("utf-8"))
