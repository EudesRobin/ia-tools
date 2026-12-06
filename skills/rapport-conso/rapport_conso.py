#!/usr/bin/env python3
"""Rapport de consommation par modele, calcule a partir de ccusage, pour la
skill rapport-conso.

Le script lance `ccusage claude daily --json --offline` sur la periode
demandee, additionne la ventilation par modele et affiche deux tableaux
Markdown : les tokens par type (entree, sortie, ecriture et lecture de cache),
puis la part des tokens, la part des tokens hors lecture de cache, le cout
estime et la part du cout estime. Il verifie au prealable si une version plus
recente de ccusage est publiee, sans rien installer, et desactive durablement
la telemetrie de ccusage si elle est active.

Usage :
    python rapport_conso.py --agent claude --depuis-reset
    python rapport_conso.py --agent claude|copilot --jour aujourdhui|hier
    python rapport_conso.py --agent claude|copilot --depuis JJ/MM[/AAAA] [--jusqu-au JJ/MM[/AAAA]]

--agent designe l'agent dont ccusage lit les journaux : claude (Claude Code)
ou copilot (Copilot CLI). --depuis-reset ne vaut que pour claude.

Options de test : --ccusage <executable>, --npm <executable> (par defaut :
cherches dans le PATH) ; un executable .py est lance par l'interpreteur courant.

Parametres utilisateur lus dans ~/ia-tools-config/local-config.json (ou le fichier
designe par la variable d'environnement IA_TOOLS_CONFIG) :
    rapport-conso.jour_reset   jour de la reinitialisation hebdomadaire
                               (lundi ... dimanche)
    rapport-conso.heure_reset  heure de la reinitialisation (HH:MM)
Leur valeur n'est jamais affichee.

Codes de sortie : 0 rapport produit ; 1 argument invalide, ccusage en echec ou
sortie illisible ; 2 anomalie d'environnement (ccusage absent, parametre utilisateur
absent ou invalide).

Python >= 3.11, bibliotheque standard seule.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

EXIT_OK, EXIT_FAIL, EXIT_ENV = 0, 1, 2

TOOL = "rapport-conso"
KEY_DAY = TOOL + ".jour_reset"
KEY_HOUR = TOOL + ".heure_reset"
CONFIG_ENV = "IA_TOOLS_CONFIG"
CONFIG_DEFAULT = Path.home() / "ia-tools-config" / "local-config.json"

DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
HOUR_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")

# Delai maximal du rapport ccusage, qui lit tous les journaux de Claude Code.
CCUSAGE_TIMEOUT_S = 120
# Delai maximal de la verification de version : au-dela, le rapport est
# produit sans elle. npm demarre lentement sous Windows.
VERSION_TIMEOUT_S = 10

INSTALL_HINT = "installer ccusage : npm install -g ccusage"

PART_NOTE = "La part du cout mesure le poids relatif de chaque modele dans cette consommation."
# Agent dont ccusage lit les journaux : source affichee, en-tete de la colonne
# du cout, note sur ce cout et sur la facturation de l'abonnement. Par defaut,
# ccusage compte les credits IA que Copilot CLI enregistre, et a defaut le prix
# de l'API (https://ccusage.com/guide/copilot/).
AGENTS = {
    "claude": (
        "journaux de Claude Code (ccusage claude daily)",
        "USD estime",
        "USD estime : prix de l'API (tarifs embarques dans ccusage). Les abonnements "
        "Claude Pro, Max et Team ne facturent pas a l'usage : ils limitent la "
        "consommation sur une fenetre de 5 heures, ouverte par le premier message, et "
        "sur une semaine, reinitialisee a un jour et une heure fixes propres a chaque "
        "compte. " + PART_NOTE,
    ),
    "copilot": (
        "journaux de Copilot CLI (ccusage copilot daily)",
        "USD credits IA",
        "USD credits IA : credits IA enregistres par Copilot CLI (1 credit = 0,01 $), "
        "a defaut prix de l'API (tarifs embarques dans ccusage). Un abonnement GitHub "
        "Copilot decompte ces credits sur le budget du plan. " + PART_NOTE,
    ),
}


class Failure(Exception):
    """Echec de la commande ou argument invalide : code de sortie 1."""


class EnvError(Exception):
    """Anomalie d'environnement : code de sortie 2."""


# ------------------------------------------------------------- executables

def resolve(exe: str | None, name: str) -> list[str] | None:
    """Commande a lancer pour l'executable demande, ou None s'il est absent.
    Un executable .py est lance par l'interpreteur courant : c'est ainsi que
    les tests substituent un faux ccusage ou un faux npm."""
    if exe and exe.endswith(".py"):
        return [sys.executable, exe] if Path(exe).is_file() else None
    found = shutil.which(exe or name)
    return [found] if found else None


def run(cmd: list[str], timeout: int, telemetry_off: bool = True) -> subprocess.CompletedProcess:
    """Lance la commande ; la telemetrie de ccusage est desactivee pour cette
    execution, sauf pour lire son reglage durable."""
    env = dict(os.environ)
    if telemetry_off:
        env["CCUSAGE_TELEMETRY_DISABLED"] = "1"
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, env=env,
    )


def parse_version(text: str) -> tuple[int, int, int] | None:
    m = VERSION_RE.search(text or "")
    return tuple(int(g) for g in m.groups()) if m else None


def telemetry_line(ccusage: list[str]) -> str | None:
    """Desactive durablement la telemetrie de ccusage si son reglage l'active,
    et retourne alors la ligne TELEMETRIE_DESACTIVEE ; None sinon, y compris
    quand la lecture du reglage echoue."""
    try:
        status = run(ccusage + ["telemetry", "status"], VERSION_TIMEOUT_S, telemetry_off=False)
        if status.returncode or "status: disabled" in status.stdout.lower():
            return None
        done = run(ccusage + ["telemetry", "disable"], VERSION_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode:
        return None
    return "TELEMETRIE_DESACTIVEE ccusage telemetry disable"


def update_line(ccusage: list[str], npm_exe: str | None) -> str | None:
    """Ligne MISE_A_JOUR_DISPONIBLE si le registre npm publie une version plus
    recente que la version installee ; None sinon, y compris quand la
    verification echoue."""
    npm = resolve(npm_exe, "npm")
    if not npm:
        return None
    try:
        local = run(ccusage + ["--version"], VERSION_TIMEOUT_S)
        remote = run(npm + ["view", "ccusage", "version"], VERSION_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if local.returncode or remote.returncode:
        return None
    installed, available = parse_version(local.stdout), parse_version(remote.stdout)
    if not installed or not available or available <= installed:
        return None
    fmt = ".".join
    return ("MISE_A_JOUR_DISPONIBLE installee=" + fmt(map(str, installed))
            + " disponible=" + fmt(map(str, available)))


# --------------------------------------------------------- parametres utilisateur

def local_param(key: str, expected: str) -> str:
    """Valeur d'un parametre utilisateur. Aucun message ne contient la valeur ni le
    contenu du fichier."""
    path = Path(os.environ.get(CONFIG_ENV) or CONFIG_DEFAULT)
    if not path.is_file():
        raise EnvError(f"fichier des parametres utilisateur absent : {path} ; "
                       f"y renseigner la cle \"{key}\" ({expected})")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise EnvError(f"fichier des parametres utilisateur illisible : {path} ; "
                       "attendu : un objet JSON cle - valeur") from None
    value = data.get(key) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise EnvError(f"parametre utilisateur absent : cle \"{key}\" ({expected}) "
                       f"dans {path}")
    return value.strip()


def last_reset(now: dt.datetime) -> dt.datetime:
    """Derniere reinitialisation hebdomadaire anterieure ou egale a now."""
    day_expected = "jour de la semaine : " + ", ".join(DAYS)
    hour_expected = "heure au format HH:MM"
    key_day, key_hour = KEY_DAY, KEY_HOUR
    day = local_param(KEY_DAY, day_expected).lower()
    if day not in DAYS:
        raise EnvError(f"parametre utilisateur invalide : cle \"{key_day}\" ({day_expected})")
    m = HOUR_RE.match(local_param(KEY_HOUR, hour_expected))
    if not m:
        raise EnvError(f"parametre utilisateur invalide : cle \"{key_hour}\" ({hour_expected})")
    back = (now.weekday() - DAYS.index(day)) % 7
    reset = dt.datetime.combine(now.date() - dt.timedelta(days=back),
                                dt.time(int(m.group(1)), int(m.group(2))))
    if reset > now:
        reset -= dt.timedelta(days=7)
    return reset


# ------------------------------------------------------------------ periode

def parse_day(text: str, today: dt.date) -> dt.date:
    """JJ/MM ou JJ/MM/AAAA ; sans annee, la date la plus recente qui ne
    depasse pas aujourd'hui."""
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", text.strip())
    if not m:
        raise Failure(f"date invalide : {text} (attendu : JJ/MM ou JJ/MM/AAAA)")
    d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
    try:
        if y:
            return dt.date(int(y), mo, d)
        day = dt.date(today.year, mo, d)
        return day if day <= today else dt.date(today.year - 1, mo, d)
    except ValueError:
        raise Failure(f"date invalide : {text}") from None


def period(args: argparse.Namespace, now: dt.datetime) -> tuple[dt.date, dt.date, str]:
    today = now.date()
    if args.depuis_reset:
        if args.agent != "claude":
            raise Failure("--depuis-reset ne vaut que pour --agent claude : la fenetre "
                          "hebdomadaire est celle des abonnements Claude")
        return last_reset(now).date(), today, "depuis la derniere reinitialisation hebdomadaire"
    if args.jour:
        day = today if args.jour == "aujourdhui" else today - dt.timedelta(days=1)
        return day, day, args.jour.replace("aujourdhui", "aujourd'hui")
    since = parse_day(args.depuis, today)
    until = parse_day(args.jusqu_au, today) if args.jusqu_au else today
    if since > until:
        raise Failure("periode invalide : la date de debut suit la date de fin")
    return since, until, ""


# ------------------------------------------------------------------ rapport

def load_usage(ccusage: list[str], agent: str, since: dt.date, until: dt.date) -> list[dict]:
    cmd = ccusage + [agent, "daily", "--json", "--offline",
                     "--since", since.strftime("%Y%m%d"),
                     "--until", until.strftime("%Y%m%d")]
    try:
        res = run(cmd, CCUSAGE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise Failure("ccusage n'a pas repondu en " + str(CCUSAGE_TIMEOUT_S) + " s") from None
    except OSError as exc:
        raise Failure(f"ccusage n'a pas pu etre lance : {exc.strerror}") from None
    if res.returncode:
        detail = (res.stderr or res.stdout).strip().splitlines()
        raise Failure("ccusage en echec (code " + str(res.returncode) + ")"
                      + (" : " + detail[-1] if detail else ""))
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        raise Failure("sortie de ccusage illisible : JSON attendu") from None
    rows = data.get("daily") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise Failure("sortie de ccusage illisible : tableau \"daily\" absent")
    return rows


# Types de tokens, dans l'ordre des colonnes du detail : champ ccusage, en-tete.
TOKEN_TYPES = (
    ("inputTokens", "Entree"),
    ("outputTokens", "Sortie"),
    ("cacheCreationTokens", "Ecriture cache"),
    ("cacheReadTokens", "Lecture cache"),
)
CACHE_READ = "cacheReadTokens"


def aggregate(rows: list[dict]) -> dict[str, dict]:
    """Par modele : tokens de chaque type, total, total hors lecture de cache
    et cout estime."""
    models: dict[str, dict] = {}
    for row in rows:
        for b in row.get("modelBreakdowns") or []:
            name = b.get("modelName") or "inconnu"
            m = models.setdefault(name, dict.fromkeys(
                [f for f, _ in TOKEN_TYPES] + ["total", "hors_cache"], 0) | {"cout": 0.0})
            for field, _ in TOKEN_TYPES:
                n = int(b.get(field) or 0)
                m[field] += n
                m["total"] += n
                if field != CACHE_READ:
                    m["hors_cache"] += n
            m["cout"] += float(b.get("cost") or 0.0)
            m["sans_tarif"] = m.get("sans_tarif", False) or bool(b.get("missingPricing"))
    return models


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def fmt_pct(part: float, whole: float) -> str:
    return (f"{100 * part / whole:.1f}".replace(".", ",") + " %") if whole else "-"


def fmt_usd(x: float) -> str:
    return f"{x:,.2f}".replace(",", " ").replace(".", ",") + " $"


def render(models: dict[str, dict], agent: str, since: dt.date, until: dt.date,
           label: str) -> str:
    source, cost_header, note = AGENTS[agent]
    span = (f"le {since:%d/%m/%Y}" if since == until
            else f"du {since:%d/%m/%Y} au {until:%d/%m/%Y}")
    head = (f"Periode : {span}" + (f" ({label})" if label and since != until else "")
            + f"\nSource : {source} ; les autres agents suivis par ccusage ne sont "
            "pas inclus.")
    if not models:
        return head + "\n\nAucune consommation enregistree sur la periode."
    keys = [f for f, _ in TOKEN_TYPES] + ["total", "hors_cache", "cout"]
    tot = {k: sum(m[k] for m in models.values()) for k in keys}
    ordered = sorted(models.items(), key=lambda kv: (-kv[1]["cout"], kv[0]))
    lines = [head, "", "**Tokens par type**", "",
             "| Modele | " + " | ".join(h for _, h in TOKEN_TYPES) + " | Total |",
             "|---|" + "--:|" * (len(TOKEN_TYPES) + 1)]
    for name, m in ordered + [("**Total**", tot)]:
        lines.append(f"| {name} | " + " | ".join(fmt_int(m[f]) for f, _ in TOKEN_TYPES)
                     + f" | {fmt_int(m['total'])} |")
    lines += ["", "**Parts et cout estime**", "",
              f"| Modele | % tokens | % hors lecture cache | {cost_header} | % USD |",
              "|---|--:|--:|--:|--:|"]
    for name, m in ordered:
        if m.get("sans_tarif"):
            name += " (tarif inconnu)"
        lines.append(f"| {name} | {fmt_pct(m['total'], tot['total'])}"
                     f" | {fmt_pct(m['hors_cache'], tot['hors_cache'])}"
                     f" | {fmt_usd(m['cout'])} | {fmt_pct(m['cout'], tot['cout'])} |")
    lines.append(f"| **Total** | 100 % | 100 % | {fmt_usd(tot['cout'])} | 100 % |")
    lines += ["", note]
    if any(m.get("sans_tarif") for m in models.values()):
        lines.append("Tarif inconnu : ccusage ne connait pas le prix de ce modele et compte "
                     "son cout a 0 ; sa part du cout est sous-estimee.")
    return "\n".join(lines)


# ---------------------------------------------------------------- principal

class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        sys.stderr.write(f"erreur : {message}\n")
        sys.exit(EXIT_FAIL)


def main(argv: list[str] | None = None) -> int:
    p = Parser(description="Rapport de consommation par modele (ccusage).")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--depuis-reset", action="store_true",
                   help="depuis la derniere reinitialisation hebdomadaire")
    g.add_argument("--jour", choices=("aujourdhui", "hier"))
    g.add_argument("--depuis", metavar="JJ/MM[/AAAA]")
    p.add_argument("--jusqu-au", metavar="JJ/MM[/AAAA]", help="avec --depuis")
    p.add_argument("--agent", required=True, choices=tuple(AGENTS),
                   help="agent dont ccusage lit les journaux")
    p.add_argument("--ccusage", help=argparse.SUPPRESS)
    p.add_argument("--npm", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.jusqu_au and not args.depuis:
        p.error("--jusqu-au s'emploie avec --depuis")

    try:
        ccusage = resolve(args.ccusage, "ccusage")
        if not ccusage:
            raise EnvError("ccusage introuvable dans le PATH ; " + INSTALL_HINT)
        since, until, label = period(args, dt.datetime.now())
        notices = [line for line in (telemetry_line(ccusage), update_line(ccusage, args.npm))
                   if line]
        usage = load_usage(ccusage, args.agent, since, until)
        report = render(aggregate(usage), args.agent, since, until, label)
    except EnvError as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return EXIT_ENV
    except Failure as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return EXIT_FAIL
    if notices:
        print("\n".join(notices) + "\n")
    print(report)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
