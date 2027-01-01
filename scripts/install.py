#!/usr/bin/env python3
"""Installation des outils du depot pour chaque agent hote (docs/SETUP.md).

Agents hotes pris en charge, dont la racine est notee {AGENT_DIR} :

  claude    ~/.claude     agent installe sous <nom>.md
  copilot   ~/.copilot    agent installe sous <nom>.agent.md

Pour chaque agent hote, classe chaque fichier distribue par ce depot face au
fichier installe, puis ecrit ce que l'utilisateur a confirme :

  absent      fichier installe inexistant              -> ecrire la version du depot
  identique   version du depot == fichier installe     -> rien
  obsolete    fichier installe == version du depot d'une revision anterieure,
              ou source brute non substituee           -> ecrire la version du depot
  conflit     ni l'un ni l'autre : edition locale      -> sauvegarder, ecrire la version du depot
  local-seul  present seulement en local, dans le dossier
              d'un outil du depot                     -> sauvegarder, supprimer
  retire      outil supprime du depot, present en local
              et egal a une revision anterieure        -> sauvegarder, supprimer

Un outil retire modifie localement, peut-etre fourni desormais par un autre
depot, est laisse en place et signale.

Deux commandes. 'audit' (defaut) n'ecrit rien et affiche un resume court : une
ligne par agent hote, une ligne par outil a ecrire, sous un identifiant court.
'apply' ecrit les outils confirmes : --all pour tous, --confirm <id>,... pour
ceux-la. Le depot l'emporte : un outil n'admet aucune personnalisation hors des
placeholders, et la version locale d'un conflit est sauvegardee sous
{AGENT_DIR}/.ia-tools-backup/<horodatage>/ puis remplacee par la version du depot. Un
outil homonyme cree par l'utilisateur est remplace de meme. L'identifiant
derive de l'etat examine : il change des que le fichier installe change, et 'apply'
refuse tout identifiant perime, sans qu'aucun etat soit stocke. 'apply' refait
l'audit avant et apres ses ecritures. Aucune sortie ne cite le contenu d'un
fichier.

Un outil (une skill, un agent et ses documents) s'ecrit d'un bloc pour un agent
hote. Chaque agent hote est traite separement.

Le rapport donne l'etat de chaque outil, celui du plus en retard de ses
fichiers : a_jour, a_installer, a_mettre_a_jour, retire, conflit ou illisible ;
apres 'apply', installe, mis_a_jour, supprime ou echec a la place des etats
ecrits. Chaque
ecriture est relue et comparee a la version du depot : une ecriture impossible ou divergente
est classee en echec, sans interrompre les autres outils.

scripts/validate.py est lance avant tout examen : en echec, 'apply' n'ecrit
rien ; une anomalie d'environnement (code 2, pyyaml absent) est signalee sans
bloquer, l'installation n'exigeant que Python.

La version du depot est la source apres substitution des placeholders {NOM_VARIABLE}
(docs/SETUP.md#1-agents-h%C3%B4tes-cibles-et-placeholders). La comparaison normalise les fins de ligne ; l'ecriture
recopie les octets de la version du depot, ce qui preserve celles du worktree.

Un hook distribue (DISTRIBUTED_HOOKS) s'installe en deux temps : copie de son
dossier, puis enregistrement, action distincte que --all inclut. Pour Claude
Code, l'entree du hook est mergee dans la cle hooks de settings.json ; pour
Copilot CLI, dans le fichier dedie {AGENT_DIR}/hooks/<nom>.json. Le fichier est
sauvegarde, les entrees qui designent deja le hook sont remplacees, toute autre
cle ou entree est conservee dans son ordre, puis le fichier est relu. Un
fichier illisible n'est jamais ecrit. Les sources de LOCAL_SOURCES, dont le
hook validate-tool, ne sont jamais distribuees.

Un hook distribue optionnel (cle optional de DISTRIBUTED_HOOKS) ne s'installe
que sur demande explicite : tant que ni ses fichiers ni son enregistrement ne
sont presents sous un agent hote, l'audit le signale dans une section a part,
a l'etat optionnel, qui n'est pas une anomalie ; --all l'ignore, sauf s'il est
nomme par --tool, et 'apply --confirm <id>' l'installe et l'enregistre. Une
fois installe, il est examine et mis a jour comme tout autre outil.

Garde-fou non negociable : hors de la cle hooks, settings.json n'est ecrit que
pour sa seule cle statusLine, sur identifiant confirme par l'utilisateur ;
--all ne l'ecrit jamais. L'audit lit
settings.json et propose, quand la cle est absente ou designe un autre script,
une action distincte par status line du depot. 'apply --confirm <id>' installe
alors la status line, sauvegarde settings.json, pose la cle en conservant les
autres et leur ordre, puis relit le fichier. Un settings.json illisible n'est
jamais ecrit.

Un outil peut s'appuyer sur un autre outil du depot (docs/CONVENTIONS.md#17-auto-suffisance-des-outils) :
la carte des dependances est le tableau de la section « Dependances entre
outils » de README.md. --tool installe aussi les dependances declarees des
outils nommes, de proche en proche.

L'audit signale, pour information, les commandes systeme absentes du PATH dont
dependent les outils examines (git, gh, adb, ccusage, pwsh), d'apres le
tableau de la section « Prerequis » de README.md, ainsi qu'un historique git
indisponible. Il n'installe rien, et ces signalements n'influent pas sur le
code de sortie.

Une status line est propre a un agent hote, que nomme son dossier source :
statuslines/<agent hote>/<nom>/ s'installe sous {AGENT_DIR}/statuslines/<nom>/.
Seul Claude Code en a aujourd'hui (SCOPE_AGENTS) : le perimetre statusline
n'est examine pour aucun autre agent hote.

Apres une installation complete pour un agent hote - 'apply' sans --tool,
--scope ni --target, sans echec, sans fichier ni enregistrement de hook
illisible, et sans outil ni hook non optionnel restant a traiter -, la version
des outils est enregistree dans VERSION_FILE, a cote du fichier de parametres
utilisateur, sous une cle par agent hote : version, derniere version publiee dans
CHANGELOG.md, et additional_unpublished_changes, vrai quand la section
[Non publie] contient des changements, installes en plus de cette version. Sinon
la valeur precedente reste. 'audit' n'ecrit rien.

Les messages sont volontairement sans accents : ce script s'affiche dans une
console PowerShell, dont l'encodage par defaut corrompt les caracteres accentues
(voir docs/PREREQUIS.md#encodage-de-la-console).

Usage : python scripts/install.py [audit] [--agent ...] [--scope ...]
                                  [--tool ...] [--target <dossier>] [--json]
        python scripts/install.py apply [--all] [--confirm <id>,...]
                                  [options de l'audit]
Code de sortie : 0 si la validation n'est pas en echec (une validation
impossible en raison d'une anomalie d'environnement ne compte pas comme un
echec) et qu'aucun conflit ni echec d'ecriture ne reste pour aucun agent hote,
1 sinon ; une version introuvable ou impossible a enregistrer est un echec.
"""

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Agents hotes (docs/SETUP.md#1-agents-h%C3%B4tes-cibles-et-placeholders) : racine {AGENT_DIR} et suffixe du
# fichier d'un agent installe. Copilot CLI n'accepte que <nom>.agent.md.
AGENTS = {
    "claude": {"root": "~/.claude", "agent_suffix": ".md"},
    "copilot": {"root": "~/.copilot", "agent_suffix": ".agent.md"},
}
DEFAULT_AGENTS = ["claude", "copilot"]

# Perimetres et paires source -> cible (docs/SETUP.md#1-agents-h%C3%B4tes-cibles-et-placeholders).
# Un dossier source est recopie recursivement sous le dossier cible ; {agent}
# y designe l'agent hote examine.
SCOPES = {
    "skills": [("skills", "skills")],
    "agents": [("agents", "agents")],
    "hooks": [("hooks", "hooks")],
    "statusline": [("statuslines/{agent}", "statuslines")],
}
DEFAULT_SCOPES = ["skills", "agents", "hooks", "statusline"]

# Sources jamais distribuees, ni examinees : document du dossier hooks/ et hook
# local au depot (hooks/validate-tool/HOOK.md).
LOCAL_SOURCES = ("hooks/README.md", "hooks/validate-tool")

# Hooks distribues et leur enregistrement (docs/SETUP.md#5-hooks). Tout
# dossier hooks/<nom>/ hors LOCAL_SOURCES y est declare (scripts/validate.py).
#   script   script PowerShell du dossier, appele avec -Agent <agent hote> ;
#   event    evenement, au format de Claude Code (PascalCase), que Copilot CLI
#            accepte aussi ;
#   matcher  nom d'outil au format de Claude Code, alias compris de Copilot CLI ;
#   if       filtres sur les arguments, regles de permission : Claude Code seul,
#            un hook du groupe par filtre ;
#   timeout  delai maximal en secondes ;
#   optional facultatif, vrai pour un hook installe sur demande explicite
#            seulement, jamais par --all tant qu'il est absent.
DISTRIBUTED_HOOKS = {
    "read-anchor": {
        "script": "read-anchor.ps1",
        "event": "PreToolUse",
        "matcher": "Read",
        "if": ["Read(//**/*.md#*)", "Read(//**/*.markdown#*)"],
        "timeout": 10,
    },
    "idea-save-actions": {
        "script": "idea-save-actions.ps1",
        "event": "PreToolUse",
        "matcher": "Bash|PowerShell",
        "if": [
            # Un seul filtre par outil : une commande avec $(), des backticks ou
            # $VAR peut satisfaire tous les filtres a la fois, et le hook se
            # declencherait une fois par filtre. Sous Bash, git* sans espace
            # couvre git.exe ; sous PowerShell, git le couvre deja.
            "Bash(git*commit*)",
            "PowerShell(git *commit*)",
        ],
        "timeout": 60,
        "optional": True,
    },
}

# Carte des dependances entre outils (docs/CONVENTIONS.md#17-auto-suffisance-des-outils) : tableau place
# sous ce titre dans README.md, colonnes Outil | Depend de | Pour.
README_FILE = ROOT / "README.md"
DEPENDENCIES_HEADING = "## Dépendances entre outils"
TOOL_NAME_RE = re.compile(r"`([a-z0-9][a-z0-9-]*)`")

# Carte des prerequis systeme (docs/PREREQUIS.md) : tableau place sous ce titre
# dans README.md, colonnes Prerequis | Necessaire pour. Une commande reconnue,
# entre backticks dans la premiere colonne, est requise par les outils nommes
# entre backticks dans la seconde.
PREREQUISITES_HEADING = "## Prérequis"
PREREQUISITE_COMMANDS = ("git", "gh", "adb", "ccusage", "pwsh")

# Parametres utilisateur (docs/CONVENTIONS.md#111-param%C3%A8tres-utilisateur) : fichier
# commun aux agents hotes, hors du depot et des dossiers installes. Un outil
# declare ses cles dans la section LOCAL_KEYS_HEADING de ses documents, dans un
# tableau cle | format attendu ; la cle est prefixee du nom de l'outil.
# install.py y sonde la seule presence des cles : aucune valeur n'est affichee.
LOCAL_CONFIG_ENV = "IA_TOOLS_CONFIG"
LOCAL_CONFIG_DEFAULT = "~/ia-tools-config/local-config.json"
LOCAL_KEYS_HEADING = "## Paramètres utilisateur"
LOCAL_KEY_RE = re.compile(r"`([a-z0-9][a-z0-9-]*)\.([a-z0-9_]+)`")
LOCAL_TEMPLATE = "<a renseigner : {}>"

# Version installee (docs/SETUP.md#2-proc%C3%A9dure-dinstallation) : fichier place a cote
# du fichier de parametres utilisateur, que d'autres programmes peuvent lire.
VERSION_FILE = "version-ia-tools.json"
CHANGELOG_FILE = ROOT / "CHANGELOG.md"
UNRELEASED_HEADING = "## [Non publié]"
RELEASE_RE = re.compile(r"## \[(\d+\.\d+\.\d+)\]")
NO_VERSION = "version introuvable dans CHANGELOG.md, version installee non enregistree"

# Perimetres reserves a certains agents hotes ; les autres les ignorent.
# scripts/validate.py n'admet sous statuslines/ que les dossiers declares ici.
SCOPE_AGENTS = {"statusline": {"claude"}}

# Script d'une status line : statuslines/<agent hote>/<nom>/statusline.ps1,
# enregistre par la cle statusLine de settings.json (docs/SETUP.md#6-status-lines).
STATUSLINE_SCRIPT = "statusline.ps1"

# Fichier d'enregistrement d'un hook distribue, relatif a {AGENT_DIR} : cle
# hooks de settings.json pour Claude Code, fichier dedie pour Copilot CLI.
HOOK_REGISTRATION = {
    "claude": "settings.json",
    "copilot": "hooks/{name}.json",
}

COMMANDS = ("audit", "apply")

# Options retirees en 2.0.0 et ce qui en tient lieu, rappele a qui les emploie.
REMOVED_OPTIONS = {
    "--apply": "employer 'apply --all'",
    "--outil": "employer --tool",
    "--diff": "l'audit nomme chaque fichier a traiter",
}

# Dossier de {AGENT_DIR} ou chaque version locale est sauvegardee avant d'etre
# remplacee.
BACKUP_DIR = ".ia-tools-backup"

# Jamais classe ni ecrit, dans le depot comme en local.
EXCLUDED_DIRS = {".idea", "__pycache__", "plugins", ".git", BACKUP_DIR}
EXCLUDED_NAMES = {"settings.json", "settings.local.json", ".gitignore"}

# Validateur des sources, lance avant tout examen (docs/SETUP.md#2-proc%C3%A9dure-dinstallation).
VALIDATOR = ROOT / "scripts" / "validate.py"

# Etat d'un outil : celui du plus en retard de ses fichiers. Libelles affiches,
# dans l'ordre d'affichage, de ce qui appelle une suite a ce qui est a jour.
STATE_LABELS = {
    "conflit": "conflit",
    "echec": "echec ecriture",
    "illisible": "illisible",
    "a_installer": "a installer",
    "a_mettre_a_jour": "a mettre a jour",
    "retire": "retire du depot",
    "installe": "installe",
    "mis_a_jour": "mis a jour",
    "supprime": "supprime",
    "a_jour": "a jour",
    "optionnel": "optionnel, non installe",
}

# Profondeur d'historique exploree pour reconnaitre une installation obsolete.
HISTORY_MAX_REVS = 60


def variables(agent: str, target_root: Path, target_given: bool) -> dict[str, str]:
    """Variables substituees a l'installation (docs/SETUP.md#1-agents-h%C3%B4tes-cibles-et-placeholders).

    Seule difference legitime entre un fichier du depot et le fichier installe. Une
    variable ajoutee se declare ici, avec une valeur derivee de l'environnement
    et jamais un chemin local en dur (docs/CONVENTIONS.md#12-aucun-chemin-local-en-dur).
    """
    agent_dir = target_root.as_posix() if target_given else AGENTS[agent]["root"]
    return {"{AGENT_DIR}": agent_dir, "{AGENT_HOTE}": agent}


def is_agent_file(rel: Path) -> bool:
    """Fichier d'agent de premier niveau : agents/<nom>.md, hors agents/docs/."""
    return len(rel.parts) == 1 and rel.suffix == ".md"


def dest_rel(agent: str, src_rel: str, rel: Path) -> Path:
    """Chemin cible, relatif au dossier cible, d'un fichier source."""
    if src_rel == "agents" and is_agent_file(rel):
        return rel.with_name(rel.name.removesuffix(".md") + AGENTS[agent]["agent_suffix"])
    return rel


def source_rel(agent: str, src_rel: str, rel: Path) -> Path | None:
    """Correspondance inverse de dest_rel. None si le fichier installe ne peut pas venir
    d'une source (un <nom>.md local pour Copilot CLI, par exemple)."""
    if src_rel == "agents" and len(rel.parts) == 1:
        suffix = AGENTS[agent]["agent_suffix"]
        if not rel.name.endswith(suffix):
            return None
        return rel.with_name(rel.name.removesuffix(suffix) + ".md")
    return rel


def table_rows(text: str, heading: str) -> list[list[str]]:
    """Cellules des lignes du tableau place sous ce titre, dans le texte de
    README.md ; les lignes de moins de deux cellules sont ignorees."""
    rows = []
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == heading
            continue
        if inside and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2:
                rows.append(cells)
    return rows


def declared_dependencies(text: str) -> dict[str, list[str]]:
    """Carte des dependances lue dans le texte de README.md : outil -> outils
    dont il depend. Sans section ni ligne de tableau, la carte est vide."""
    deps: dict[str, list[str]] = {}
    for cells in table_rows(text, DEPENDENCIES_HEADING):
        tools = TOOL_NAME_RE.findall(cells[0])
        needed = TOOL_NAME_RE.findall(cells[1])
        # Ligne d'en-tete et separateur : aucun nom entre backticks.
        if len(tools) == 1 and needed:
            deps.setdefault(tools[0], [])
            deps[tools[0]] += [n for n in needed if n not in deps[tools[0]]]
    return deps


def declared_prerequisites(text: str) -> dict[str, list[str]]:
    """Carte des prerequis lue dans le texte de README.md : commande reconnue
    -> outils qui l'exigent. Sans section ni ligne de tableau, la carte est
    vide."""
    found: dict[str, set[str]] = {}
    for cells in table_rows(text, PREREQUISITES_HEADING):
        tools = TOOL_NAME_RE.findall(cells[1])
        for command in TOOL_NAME_RE.findall(cells[0]):
            if command in PREREQUISITE_COMMANDS and tools:
                found.setdefault(command, set()).update(tools)
    return {command: sorted(tools) for command, tools in found.items()}


def missing_prerequisites(reports: dict[str, dict]) -> dict[str, list[str]]:
    """Commandes reconnues absentes du PATH, chacune avec les outils examines
    qui l'exigent ; un outil retire du depot ou optionnel non installe n'est
    pas compte."""
    examined = {
        tool for r in reports.values() for tool, state in r["outils"].items()
        if state not in ("retire", "optionnel")
    }
    text = README_FILE.read_text(encoding="utf-8") if README_FILE.is_file() else ""
    missing = {}
    for command, tools in declared_prerequisites(text).items():
        needing = [t for t in tools if t in examined]
        if needing and not shutil.which(command):
            missing[command] = needing
    return missing


def declared_local_keys(text: str, tool: str) -> dict[str, str]:
    """Cles de parametres utilisateur declarees dans ce texte pour cet outil : cle
    -> format attendu, sans backticks. Une cle sans le prefixe de l'outil est
    ignoree ; scripts/validate.py la signale."""
    keys = {}
    for cells in table_rows(text, LOCAL_KEYS_HEADING):
        m = LOCAL_KEY_RE.fullmatch(cells[0])
        if m and m.group(1) == tool:
            keys[f"{m.group(1)}.{m.group(2)}"] = cells[1].replace("`", "")
    return keys


def local_keys(reports: dict[str, dict]) -> dict[str, tuple[str, str]]:
    """Cles declarees par les outils examines -> (outil, format attendu) ; un
    outil retire du depot ou optionnel non installe n'est pas compte."""
    keys: dict[str, tuple[str, str]] = {}
    for r in reports.values():
        for f in r["per_file"]:
            tool = tool_of(f["source"])
            if r["outils"].get(tool) in (None, "retire", "optionnel"):
                continue
            src = ROOT / f["source"]
            if src.suffix != ".md" or not src.is_file():
                continue
            text = src.read_text(encoding="utf-8")
            for key, fmt in declared_local_keys(text, tool).items():
                keys[key] = (tool, fmt)
    return dict(sorted(keys.items()))


def local_config_path() -> Path:
    env = os.environ.get(LOCAL_CONFIG_ENV)
    return Path(env) if env else Path.home() / "ia-tools-config" / "local-config.json"


def local_config_display() -> str:
    """Chemin affiche : la forme portable par defaut, le chemin reel quand
    IA_TOOLS_CONFIG designe un autre fichier."""
    return str(local_config_path()) if os.environ.get(LOCAL_CONFIG_ENV) else LOCAL_CONFIG_DEFAULT


def read_local_config(path: Path) -> tuple[dict | None, bytes | None]:
    """Objet du fichier, ou None s'il est illisible ; brut du fichier, ou None
    s'il est absent. Les valeurs restent dans ce processus."""
    raw = read_bytes(path)
    if raw is None:
        return ({} if not path.exists() else None), None
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        return None, raw
    return (data if isinstance(data, dict) else None), raw


def local_config_state(keys: dict[str, tuple[str, str]]) -> dict:
    """Etat du fichier de parametres utilisateur, sans aucune valeur : 'sans_objet'
    (aucune cle declaree), 'complet', 'a_initialiser' (cles absentes nommees)
    ou 'illisible'."""
    path = local_config_path()
    state = {"fichier": str(path), "manquantes": [], "digest": ""}
    if not keys:
        return state | {"etat": "sans_objet"}
    data, raw = read_local_config(path)
    if data is None:
        return state | {"etat": "illisible"}
    missing = [k for k in keys if k not in data]
    return state | {
        "etat": "a_initialiser" if missing else "complet",
        "manquantes": missing,
        "digest": digest(raw),
    }


def init_local_config(keys: dict[str, tuple[str, str]], missing: list[str]) -> list[str] | None:
    """Ajoute les cles absentes avec leur valeur provisoire, sans toucher aux autres, puis
    relit le fichier : cles ajoutees, ou None si l'ecriture a echoue ou si une
    valeur existante a change. Aucune sauvegarde : elle recopierait les valeurs
    de l'utilisateur."""
    path = local_config_path()
    data, _ = read_local_config(path)
    if data is None:
        return None
    before = dict(data)
    added = [k for k in missing if k not in data]
    for key in added:
        data[key] = LOCAL_TEMPLATE.format(keys[key][1])
    tmp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError:
        return None
    after, _ = read_local_config(path)
    if after is None or any(after.get(k) != v for k, v in before.items()):
        return None
    return added if all(k in after for k in added) else None


def version_path() -> Path:
    return local_config_path().parent / VERSION_FILE


def depot_version() -> dict | None:
    """Version des outils du depot, d'apres CHANGELOG.md : derniere version
    publiee, et additional_unpublished_changes vrai si la section [Non publie]
    n'est pas vide. None si le journal est illisible ou sans version."""
    try:
        text = CHANGELOG_FILE.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None
    unpublished, unreleased = False, False
    for line in text.splitlines():
        release = RELEASE_RE.match(line)
        if release:
            return {"version": release.group(1), "additional_unpublished_changes": unpublished}
        if line.startswith("## "):
            unreleased = line.strip() == UNRELEASED_HEADING
        elif unreleased and line.strip():
            unpublished = True
    return None


def write_version(agents: list[str]) -> dict | None:
    """Remplace la cle de ces agents hotes dans le fichier de version, sans
    toucher aux autres, puis relit le fichier : valeur ecrite, ou None si la
    version est introuvable ou l'ecriture impossible ou divergente. Un fichier
    illisible est reecrit."""
    entry = depot_version()
    if entry is None:
        return None
    path = version_path()
    data = read_local_config(path)[0] or {}
    data.update({agent: entry for agent in agents})
    tmp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        return None
    return entry if read_local_config(path)[0] == data else None


def complete_install(agent: str, r: dict, remaining: list[dict]) -> bool:
    """Vrai si l'etat examine apres 'apply' est celui d'une installation
    complete pour cet agent hote, les echecs d'ecriture mis a part. Un
    enregistrement de hook illisible ne produit aucune action : il est teste a
    part."""
    if r["classes"]["illisible"]:
        return False
    if any(h["etat"] == "illisible" and h["outil"] not in r["optionnels"] for h in r["hooks"]):
        return False
    return not any(
        a["agent"] == agent and a["type"] in ("outil", "hook") and not a["optionnel"]
        for a in remaining
    )


def record_version(reports: dict[str, dict], after: dict[str, dict], remaining: list[dict]) -> None:
    """Enregistre la version pour les agents hotes dont l'installation est
    complete et sans echec ; un echec s'ajoute a ceux de ces agents."""
    done = [
        agent for agent, r in reports.items()
        if not r["echecs"] and complete_install(agent, after[agent], remaining)
    ]
    if not done:
        return
    entry = write_version(done)
    for agent in done:
        if entry:
            reports[agent]["version_enregistree"] = entry
        else:
            reports[agent]["echecs"].append(
                NO_VERSION if depot_version() is None
                else f"{version_path()} (version installee)"
            )


def git_history() -> bool:
    """Vrai si le depot est un clone git lisible. Sans lui, une installation
    obsolete est traitee en conflit et un outil retire n'est pas reconnu. Le
    dossier de premier niveau doit etre ROOT : une archive extraite dans un
    autre depot git n'a pas d'historique propre."""
    top = git_bytes(["rev-parse", "--show-toplevel"])
    return top is not None and Path(top.decode("utf-8", errors="replace").strip()).resolve() == ROOT


def with_dependencies(wanted: set[str], deps: dict[str, list[str]]) -> set[str]:
    """Outils demandes et leurs dependances, de proche en proche ; un cycle
    n'entraine pas de boucle."""
    found = set(wanted)
    pending = list(wanted)
    while pending:
        for needed in deps.get(pending.pop(), []):
            if needed not in found:
                found.add(needed)
                pending.append(needed)
    return found


def tool_of(rel: str) -> str:
    """Nom de l'outil auquel appartient un chemin : skills/<nom>/...,
    agents/<nom>.md, agents/<nom>.agent.md, agents/docs/<nom>/...,
    statuslines/<agent hote>/<nom>/... (source) ou statuslines/<nom>/... (cible)."""
    parts = rel.split("/")
    if parts[0] == "statuslines" and len(parts) > 3 and parts[1] in AGENTS:
        return parts[2]
    if parts[0] == "agents":
        if parts[1] == "docs" and len(parts) > 2:
            return parts[2]
        return parts[1].removesuffix(".md").removesuffix(".agent")
    return parts[1] if len(parts) > 1 else parts[0]


def is_local_source(source: str) -> bool:
    """Vrai pour une source du depot jamais distribuee (LOCAL_SOURCES)."""
    return any(source == s or source.startswith(s + "/") for s in LOCAL_SOURCES)


def excluded(rel: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in rel.parts):
        return True
    return rel.name in EXCLUDED_NAMES


def read_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except (IsADirectoryError, FileNotFoundError, PermissionError, OSError):
        return None


def render(raw: bytes, subs: dict[str, str]) -> bytes:
    for token, value in subs.items():
        raw = raw.replace(token.encode("utf-8"), value.encode("utf-8"))
    return raw


def normalize(raw: bytes) -> bytes:
    """Forme de comparaison : fins de ligne unifiees, BOM et blancs de fin otes.

    Le worktree est en CRLF sous Windows (core.autocrlf) alors que
    'git show' produit du LF : sans cette normalisation, tout fichier serait
    signale en ecart.
    """
    raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    raw = raw.removeprefix(b"\xef\xbb\xbf")
    return raw.rstrip(b"\n") + b"\n"


def git_bytes(args: list[str]) -> bytes | None:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return out.stdout


def previous_renders(source: str, subs: dict[str, str]) -> list[bytes]:
    """Formes normalisees prises par la version du depot de ce fichier dans l'historique,
    de la plus recente a la plus ancienne.

    L'historique suit les renommages (--follow) : chaque revision est lue sous
    le chemin qu'avait le fichier a cette revision. Une installation faite avant
    le deplacement d'un outil reste ainsi reconnue comme obsolete.
    """
    log = git_bytes(
        ["log", "--follow", f"-{HISTORY_MAX_REVS}", "--format=@%H", "--name-only", "--", source]
    )
    if not log:
        return []
    revisions: list[tuple[str, str]] = []
    path_at_rev = source
    for line in log.decode("utf-8", errors="replace").splitlines():
        if line.startswith("@"):
            revisions.append((line[1:], path_at_rev))
        elif line.strip() and revisions:
            path_at_rev = line.strip()
            revisions[-1] = (revisions[-1][0], path_at_rev)
    renders = []
    for rev, path_at_rev in revisions:
        blob = git_bytes(["show", f"{rev}:{path_at_rev}"])
        if blob is None:
            continue
        renders.append(normalize(render(blob, subs)))
    return renders


def scope_pairs(agent: str, scope: str) -> list[tuple[str, str]]:
    """Paires (source, cible) d'un perimetre pour cet agent hote."""
    return [(src.format(agent=agent), dst) for src, dst in SCOPES[scope]]


def pairs(agent: str, scopes: list[str], target_root: Path) -> list[tuple[str, Path, Path]]:
    """(chemin source affiche, source, cible) pour tout le perimetre demande."""
    out = []
    for scope in scopes:
        for src_rel, dst_rel in scope_pairs(agent, scope):
            src = ROOT / src_rel
            dst = target_root / dst_rel
            if src.is_file():
                out.append((src_rel, src, dst))
                continue
            if not src.is_dir():
                continue
            for path in sorted(src.rglob("*")):
                if not path.is_file():
                    continue
                rel = path.relative_to(src)
                if excluded(rel) or is_local_source(f"{src_rel}/{rel.as_posix()}"):
                    continue
                out.append(
                    (f"{src_rel}/{rel.as_posix()}", path, dst / dest_rel(agent, src_rel, rel))
                )
    return out


def local_only(agent: str, scopes: list[str], target_root: Path) -> list[str]:
    """Fichiers presents seulement en local, dans le dossier d'un outil du depot.

    Les outils etrangers au depot (outils de l'utilisateur, skills synchronisees
    par l'agent hote) ne sont pas examines : ils ne relevent pas de cette installation.
    """
    tools = {tool_of(rel) for rel, _, _ in pairs(agent, scopes, target_root)}
    out = []
    for scope in scopes:
        for src_rel, dst_rel in scope_pairs(agent, scope):
            src, dst = ROOT / src_rel, target_root / dst_rel
            if not src.is_dir() or not dst.is_dir():
                continue
            for path in sorted(dst.rglob("*")):
                if not path.is_file():
                    continue
                rel = path.relative_to(dst)
                if excluded(rel) or tool_of(f"{dst_rel}/{rel.as_posix()}") not in tools:
                    continue
                origin = source_rel(agent, src_rel, rel)
                if origin is not None and (src / origin).is_file():
                    continue
                out.append(f"{dst_rel}/{rel.as_posix()}")
    return out


def retired_tools(agent: str, scopes: list[str], target_root: Path,
                  subs: dict[str, str]) -> tuple[list[str], list[str]]:
    """(fichiers installes des outils retires restes intacts, noms des outils
    retires modifies localement).

    Un outil retire a eu des fichiers dans l'historique du depot et n'en a plus
    aucun. Il n'est intact que si chacun de ses fichiers installes egale la version
    du depot d'une revision d'un fichier supprime du depot. Sans git, aucun outil n'est
    reconnu comme retire.
    """
    intact, modified = [], []
    for scope in scopes:
        current = {tool_of(rel) for rel, _, _ in pairs(agent, [scope], target_root)}
        for src_rel, dst_rel in scope_pairs(agent, scope):
            log = git_bytes(
                ["log", "--no-renames", "--diff-filter=D", "--name-only", "--format=", "--", src_rel]
            )
            deleted = {
                line.strip() for line in (log or b"").decode("utf-8", errors="replace").splitlines()
                if line.strip()
            }
            names = {tool_of(path) for path in deleted} - current
            dst = target_root / dst_rel
            if not names or not dst.is_dir():
                continue
            by_tool: dict[str, list[Path]] = {}
            for path in sorted(dst.rglob("*")):
                rel = path.relative_to(dst)
                if not path.is_file() or excluded(rel):
                    continue
                name = tool_of(f"{dst_rel}/{rel.as_posix()}")
                if name in names:
                    by_tool.setdefault(name, []).append(rel)

            def was_rendered(rel: Path) -> bool:
                origin = source_rel(agent, src_rel, rel)
                if origin is None or f"{src_rel}/{origin.as_posix()}" not in deleted:
                    return False
                local = read_bytes(dst / rel)
                renders = previous_renders(f"{src_rel}/{origin.as_posix()}", subs)
                return local is not None and normalize(local) in renders

            for name, files in sorted(by_tool.items()):
                if all(was_rendered(rel) for rel in files):
                    intact += [f"{dst_rel}/{rel.as_posix()}" for rel in files]
                else:
                    modified.append(name)
    return intact, modified


def classify(source: str, src: Path, dst: Path, subs: dict[str, str]) -> tuple[str, bytes, bytes | None]:
    """(classe, version du depot, contenu local) d'un fichier source face au fichier installe."""
    raw = read_bytes(src)
    if raw is None:
        return "illisible", b"", read_bytes(dst)
    rendered = render(raw, subs)
    local = read_bytes(dst)
    if local is None:
        return "absent", rendered, None
    if normalize(local) == normalize(rendered):
        return "identique", rendered, local
    # Copie manuelle sans substitution des placeholders : rien d'edite a la main.
    if normalize(local) == normalize(raw) or normalize(local) in previous_renders(source, subs):
        return "obsolete", rendered, local
    return "conflit", rendered, local


def write_checked(dst: Path, rendered: bytes) -> bool:
    """Ecrit la version du depot puis la relit : vrai seulement si le fichier installe lui est identique."""
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(rendered)
    except OSError:
        return False
    local = read_bytes(dst)
    return local is not None and normalize(local) == normalize(rendered)


def remove_checked(dst: Path) -> bool:
    """Supprime le fichier installe : vrai seulement s'il n'existe plus."""
    try:
        dst.unlink()
    except OSError:
        return False
    return not dst.exists()


def prune_empty(target_root: Path, removed: list[Path]) -> None:
    """Retire les dossiers devenus vides, sans remonter jusqu'au dossier d'un
    perimetre (skills/, agents/, agents/docs/, statuslines/)."""
    for path in removed:
        folder = path.parent
        while len(folder.relative_to(target_root).parts) > 1 and folder.relative_to(
            target_root
        ).as_posix() != "agents/docs":
            try:
                folder.rmdir()
            except OSError:
                break
            folder = folder.parent


def backup(target_root: Path, stamp: str, dst: Path, local: bytes) -> Path | None:
    """Copie la version locale sous {AGENT_DIR}/.ia-tools-backup/<horodatage>/ ;
    None si la copie est impossible, auquel cas le fichier installe n'est pas ecrit."""
    copy = target_root / BACKUP_DIR / stamp / dst.relative_to(target_root)
    try:
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(local)
    except (OSError, ValueError):
        return None
    return copy


def tool_states(per_file: list[dict], failed: list[str], written_tools: set[str],
                resolved: set[str]) -> dict[str, str]:
    """Etat de chaque outil, tire des classes de ses fichiers (STATE_LABELS).
    Un conflit resolu en faveur du depot compte comme un fichier obsolete."""
    by_tool: dict[str, list[str]] = {}
    for f in per_file:
        status = "obsolete" if f["source"] in resolved else f["status"]
        by_tool.setdefault(tool_of(f["source"]), []).append(status)
    failed_tools = {tool_of(source) for source in failed}
    states = {}
    for tool, statuses in by_tool.items():
        written = tool in written_tools
        if "conflit" in statuses:
            state = "conflit"
        elif tool in failed_tools:
            state = "echec"
        elif "illisible" in statuses:
            state = "illisible"
        elif all(s == "identique" for s in statuses):
            state = "a_jour"
        elif all(s == "retire" for s in statuses):
            state = "supprime" if written else "retire"
        elif all(s == "absent" for s in statuses):
            state = "installe" if written else "a_installer"
        else:
            state = "mis_a_jour" if written else "a_mettre_a_jour"
        states[tool] = state
    return states


def optional_hooks() -> set[str]:
    """Hooks distribues installes sur demande explicite seulement."""
    return {name for name, spec in DISTRIBUTED_HOOKS.items() if spec.get("optional")}


def mark_optional(r: dict) -> None:
    """Passe a l'etat optionnel chaque hook optionnel absent pour cet agent
    hote : aucun de ses fichiers installe, aucun enregistrement present."""
    registered = {h["outil"] for h in r["hooks"] if h["etat"] != "absent"}
    r["optionnels"] = sorted(
        name for name in optional_hooks()
        if r["outils"].get(name) == "a_installer" and name not in registered
    )
    for name in r["optionnels"]:
        r["outils"][name] = "optionnel"


def run_validation() -> tuple[str, str]:
    """(etat, sortie) de scripts/validate.py : ok, echec, ou indisponible (code 2)."""
    try:
        r = subprocess.run(
            [sys.executable, str(VALIDATOR)],
            cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL,
        )
    except OSError as e:
        return "indisponible", str(e)
    output = (r.stdout + r.stderr).strip()
    if r.returncode == 0:
        return "ok", output
    return ("indisponible" if r.returncode == 2 else "echec"), output


def scopes_of(agent: str, scopes: list[str]) -> list[str]:
    """Perimetres demandes que cet agent hote prend en charge."""
    return [s for s in scopes if agent in SCOPE_AGENTS.get(s, AGENTS)]


def powershell_command(script: Path, extra: str = "") -> str:
    """Commande qui lance un script PowerShell installe : cle statusLine,
    enregistrement d'un hook. Slashs : Claude Code passe la commande a Git Bash
    quand Git Bash est installe, et Git Bash traite l'antislash comme un
    caractere d'echappement. -ExecutionPolicy Bypass : le script est admis
    quelle que soit la strategie d'execution du poste."""
    return (
        'pwsh -NoProfile -NonInteractive -ExecutionPolicy Bypass '
        f'-File "{script.as_posix()}"' + (f" {extra}" if extra else "")
    )


# Commande, en minuscules et avec des slashs, lancee par Windows PowerShell.
WINDOWS_POWERSHELL_RE = re.compile(r'(?:"(?:[^"]*/)?|(?:[^\s"]*/)?)powershell(?:\.exe)?"?\s')


def statusline_state(agent: str, scopes: list[str], target_root: Path, tools: set[str] | None) -> dict | None:
    """Etat de la cle statusLine, en lecture seule : 'enregistree' si elle
    designe une status line du depot, 'perimee' si sa commande emploie
    Windows PowerShell (powershell) au lieu de pwsh, 'absente', 'autre' si elle designe
    un autre script, 'illisible' si settings.json n'est pas du JSON valide."""
    if "statusline" not in scopes_of(agent, scopes):
        return None
    names = sorted(
        p.name for p in (ROOT / "statuslines" / agent).glob("*/")
        if (p / STATUSLINE_SCRIPT).is_file() and (tools is None or p.name in tools)
    )
    if not names:
        return None
    settings = target_root / "settings.json"
    key = None
    if settings.is_file():
        try:
            key = json.loads(settings.read_text(encoding="utf-8-sig")).get("statusLine")
        except (ValueError, AttributeError, OSError):
            return {"etat": "illisible", "fichier": str(settings), "fragments": {}}
    command = key.get("command", "") if isinstance(key, dict) else ""
    command = command.replace("\\", "/").lower()
    fragments = {
        name: {
            "type": "command",
            "command": powershell_command(target_root / "statuslines" / name / STATUSLINE_SCRIPT),
        }
        for name in names
    }
    for name in names:
        if f"statuslines/{name}/{STATUSLINE_SCRIPT}".lower() in command:
            if WINDOWS_POWERSHELL_RE.match(command):
                return {"etat": "perimee", "outil": name, "fichier": str(settings), "actuelle": key,
                        "fragments": {name: fragments[name]}}
            return {"etat": "enregistree", "outil": name, "fichier": str(settings), "fragments": {}}
    return {
        "etat": "absente" if key is None else "autre",
        "fichier": str(settings),
        "actuelle": key,
        "fragments": fragments,
    }


def hook_fragment(agent: str, name: str, target_root: Path) -> dict:
    """Entree d'enregistrement attendue pour ce hook et cet agent hote : groupe
    a matcher pour Claude Code, entree a plat pour Copilot CLI, dont la seule
    cle powershell lance le script, par son chemin natif, dans la session
    PowerShell de l'agent hote."""
    spec = DISTRIBUTED_HOOKS[name]
    script = target_root / "hooks" / name / spec["script"]
    extra = f"-Agent {agent}"
    if agent == "claude":
        return {
            "matcher": spec["matcher"],
            "hooks": [{
                "type": "command",
                "if": rule,
                "command": powershell_command(script, extra),
                "timeout": spec["timeout"],
            } for rule in spec["if"]],
        }
    return {
        "type": "command",
        "matcher": spec["matcher"],
        # Antislashs natifs de Windows ; json.dumps les double a l'ecriture.
        "powershell": f'& "{script}" {extra}',
        "timeoutSec": spec["timeout"],
    }


def designates_hook(entry, name: str) -> bool:
    """Vrai si une entree d'enregistrement designe le script de ce hook."""
    text = json.dumps(entry, ensure_ascii=False).replace("\\\\", "/").replace("\\", "/").lower()
    return f"hooks/{name}/{DISTRIBUTED_HOOKS[name]['script']}".lower() in text


def read_registration(path: Path) -> tuple[dict | None, bool]:
    """(contenu, lisible) d'un fichier d'enregistrement ; un fichier absent est
    lisible et vide. Illisible : JSON invalide, ou cle hooks mal formee."""
    raw = read_bytes(path)
    if raw is None:
        return ({} if not path.exists() else None), not path.exists()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        return None, False
    if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
        return None, False
    if not all(isinstance(v, list) for v in data.get("hooks", {}).values()):
        return None, False
    return data, True


def without_hook(entries: list, agent: str, name: str) -> list:
    """Entrees d'un evenement, privees de celles qui designent ce hook ; pour
    Claude Code, un groupe vide de ses hooks est retire."""
    if agent != "claude":
        return [e for e in entries if not designates_hook(e, name)]
    kept = []
    for group in entries:
        if isinstance(group, dict) and isinstance(group.get("hooks"), list) and designates_hook(group, name):
            group = {**group, "hooks": [h for h in group["hooks"] if not designates_hook(h, name)]}
            if not group["hooks"]:
                continue
        kept.append(group)
    return kept


def hooks_state(agent: str, scopes: list[str], target_root: Path, tools: set[str] | None) -> list[dict]:
    """Etat de l'enregistrement de chaque hook distribue, en lecture seule :
    'enregistre' (entree attendue presente, seule a designer le hook), 'absent',
    'perime' (une entree designe le hook mais differe) ou 'illisible'."""
    if "hooks" not in scopes:
        return []
    states = []
    for name in sorted(DISTRIBUTED_HOOKS):
        if tools is not None and name not in tools:
            continue
        path = target_root / HOOK_REGISTRATION[agent].format(name=name)
        data, readable = read_registration(path)
        fragment = hook_fragment(agent, name, target_root)
        state = {"outil": name, "fichier": str(path), "evenement": DISTRIBUTED_HOOKS[name]["event"],
                 "entree": fragment}
        if not readable:
            states.append({**state, "etat": "illisible"})
            continue
        entries = data.get("hooks", {}).get(DISTRIBUTED_HOOKS[name]["event"], [])
        ours = [e for e in entries if designates_hook(e, name)]
        if ours == [fragment] and (agent == "claude" or data.get("version") == 1):
            etat = "enregistre"
        else:
            etat = "perime" if ours else "absent"
        states.append({**state, "etat": etat})
    return states


def parse_list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="install.py",
        description="Installation des outils du depot pour chaque agent hote (docs/SETUP.md).",
    )
    p.add_argument(
        "command",
        nargs="?",
        choices=COMMANDS,
        default="audit",
        help="audit (defaut, n'ecrit rien), apply",
    )
    p.add_argument(
        "--all",
        action="store_true",
        help="apply : ecrire tous les outils ; la version locale d'un conflit est "
             "sauvegardee puis remplacee par la version du depot",
    )
    p.add_argument(
        "--confirm",
        action="append",
        default=[],
        metavar="ID,...",
        help="apply : n'ecrire que ces outils",
    )
    p.add_argument(
        "--agent",
        default=",".join(DEFAULT_AGENTS),
        help=f"agents hotes separes par des virgules parmi {','.join(AGENTS)}",
    )
    p.add_argument(
        "--scope",
        default=None,
        help=f"perimetres separes par des virgules parmi {','.join(SCOPES)}",
    )
    p.add_argument(
        "--tool",
        dest="tool",
        metavar="NOMS",
        help="n'examiner que ces outils, separes par des virgules (defaut : tous)",
    )
    p.add_argument(
        "--target",
        metavar="DOSSIER",
        help="racine cible a la place de {AGENT_DIR} ; un seul agent hote requis",
    )
    p.add_argument("--json", action="store_true", help="sortie machine")
    for arg in sys.argv[1:]:
        option = arg.split("=", 1)[0]
        if option in REMOVED_OPTIONS:
            p.error(f"{option} est retire depuis la version 2.0.0 : {REMOVED_OPTIONS[option]}")
    return p.parse_args()


def examine(agent: str, args: argparse.Namespace, scopes: list[str]) -> dict:
    """Classe le perimetre d'un agent hote, sans rien ecrire."""
    target_given = args.target is not None
    root_dir = args.target if target_given else AGENTS[agent]["root"]
    target_root = Path(root_dir).expanduser().resolve()
    subs = variables(agent, target_root, target_given)
    ignores = [s for s in scopes if s not in scopes_of(agent, scopes)]
    scopes = scopes_of(agent, scopes)
    file_pairs = pairs(agent, scopes, target_root)
    orphans = local_only(agent, scopes, target_root)
    wanted = set(parse_list(args.tool)) if args.tool else None

    if wanted is not None:
        file_pairs = [c for c in file_pairs if tool_of(c[0]) in wanted]
        orphans = [o for o in orphans if tool_of(o) in wanted]

    classes: dict[str, list[str]] = {
        "absent": [],
        "identique": [],
        "obsolete": [],
        "conflit": [],
        "illisible": [],
    }
    per_file = []
    for source, src, dst in file_pairs:
        status, rendered, local = classify(source, src, dst, subs)
        classes[status].append(source)
        per_file.append(
            {"source": source, "dst": dst, "status": status, "rendered": rendered, "local": local}
        )
    # --tool ne vise que des outils du depot : aucun outil retire n'est examine.
    retired, retired_modified = (
        ([], []) if wanted is not None else retired_tools(agent, scopes, target_root, subs)
    )
    for rel, status in [(o, "local_seul") for o in orphans] + [(r, "retire") for r in retired]:
        dst = target_root / rel
        per_file.append(
            {"source": rel, "dst": dst, "status": status, "rendered": b"", "local": read_bytes(dst)}
        )

    report = {
        "cible": str(target_root),
        "target_root": target_root,
        "classes": classes,
        "local_seul": orphans,
        "retires": sorted({tool_of(rel) for rel in retired}),
        "retires_modifies": retired_modified,
        "outils_bloques": sorted({tool_of(rel) for rel in classes["conflit"]}),
        "ecrits": [],
        "supprimes": [],
        "cle_enregistree": None,
        "echecs": [],
        "resolus": [],
        "sauvegarde": None,
        "outils": tool_states(per_file, [], set(), set()),
        "examines": len(file_pairs),
        "hooks": hooks_state(agent, scopes, target_root, wanted),
        "hooks_enregistres": [],
        "ignores": ignores,
        "statusline": statusline_state(agent, scopes, target_root, wanted),
        "per_file": per_file,
        "optionnels": [],
        "version_enregistree": None,
    }
    mark_optional(report)
    return report


# Classes d'un fichier qu'apply ecrit ou supprime ; parmi elles, celles qu'il
# supprime.
CHANGING = ("absent", "obsolete", "conflit", "local_seul", "retire")
DELETED = ("local_seul", "retire")


def digest(raw: bytes | None) -> str:
    return "-" if raw is None else hashlib.sha1(normalize(raw)).hexdigest()


def build_actions(reports: dict[str, dict]) -> list[dict]:
    """Une action par outil a ecrire, une par hook distribue dont
    l'enregistrement est absent ou perime et, quand la cle statusLine est
    absente ou designe un autre script, une par status line a enregistrer.
    Chacune comporte
    un identifiant court tire de l'etat examine : il change des que le fichier
    installe change, si bien qu'un identifiant perime est refuse sans qu'aucun etat soit
    stocke."""
    actions = []
    for agent, r in reports.items():
        by_tool: dict[str, list[dict]] = {}
        for f in r["per_file"]:
            by_tool.setdefault(tool_of(f["source"]), []).append(f)
        for tool, files in sorted(by_tool.items()):
            state = r["outils"][tool]
            if state not in ("a_installer", "a_mettre_a_jour", "retire", "conflit", "optionnel"):
                continue
            changing = [f for f in files if f["status"] in CHANGING]
            key = "|".join(
                [agent, tool]
                + [f"{f['source']}:{f['status']}:{digest(f['local'])}" for f in changing]
            )
            actions.append({
                "type": "outil", "agent": agent, "outil": tool, "etat": state,
                "fichiers": len(changing),
                "editions": [f["source"] for f in changing if f["status"] == "conflit"],
                "suppressions": [f["source"] for f in changing if f["status"] in DELETED],
                "optionnel": state == "optionnel",
                "key": key,
            })
        for hook in r["hooks"]:
            if hook["etat"] in ("absent", "perime"):
                current = digest(read_bytes(Path(hook["fichier"])))
                actions.append({
                    "type": "hook", "agent": agent, "outil": hook["outil"], "etat": hook["etat"],
                    "fichier": hook["fichier"], "evenement": hook["evenement"],
                    "optionnel": hook["outil"] in r["optionnels"],
                    "key": f"{agent}|hook|{hook['outil']}|{current}",
                })
        sl = r["statusline"]
        if sl and sl["etat"] in ("absente", "autre", "perimee"):
            current = digest(read_bytes(Path(sl["fichier"])))
            for name, fragment in sl["fragments"].items():
                actions.append({
                    "type": "statusline", "agent": agent, "outil": name, "etat": sl["etat"],
                    "fichier": sl["fichier"], "cle": fragment, "optionnel": False,
                    "key": f"{agent}|statusLine|{name}|{current}",
                })
    params = local_config_state(local_keys(reports))
    if params["etat"] == "a_initialiser":
        actions.append({
            "type": "parametres", "agent": "tous", "outil": "", "etat": "a_initialiser",
            "fichier": local_config_display(), "cles": params["manquantes"], "optionnel": False,
            "editions": [],
            "key": "parametres|" + ",".join(params["manquantes"]) + "|" + params["digest"],
        })
    for length in (4, 6, 8, 40):
        ids = [hashlib.sha1(a["key"].encode("utf-8")).hexdigest()[:length] for a in actions]
        if len(set(ids)) == len(ids):
            break
    for action, ident in zip(actions, ids):
        action["id"] = ident
    return actions


def parse_confirm(values: list[str], actions: list[dict]) -> tuple[set[str], str | None]:
    """Identifiants confirmes, ou un message d'erreur. Un identifiant inconnu ou
    perime fait tout refuser : rien n'est ecrit."""
    known = {a["id"] for a in actions}
    chosen = set()
    for ident in (i for value in values for i in parse_list(value)):
        if ident not in known:
            return set(), f"identifiant inconnu ou perime : {ident} ; relancer l'audit"
        chosen.add(ident)
    keys = [a["agent"] for a in actions if a["type"] == "statusline" and a["id"] in chosen]
    if len(keys) != len(set(keys)):
        return set(), "une seule status line par agent hote peut etre enregistree"
    return chosen, None


def register_statusline(r: dict, action: dict, stamp: str) -> bool:
    """Pose la cle statusLine dans settings.json, apres sauvegarde du fichier,
    en conservant les autres cles et leur ordre, puis relit le fichier : vrai
    seulement si la cle relue est celle attendue."""
    settings = Path(action["fichier"])
    raw = read_bytes(settings)
    try:
        data = json.loads(raw.decode("utf-8-sig")) if raw is not None else {}
    except (ValueError, UnicodeDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    if raw is not None:
        if backup(r["target_root"], stamp, settings, raw) is None:
            return False
        r["sauvegarde"] = str(r["target_root"] / BACKUP_DIR / stamp)
    data["statusLine"] = action["cle"]
    try:
        settings.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return json.loads(settings.read_text(encoding="utf-8")).get("statusLine") == action["cle"]
    except (OSError, ValueError):
        return False


def register_hook(r: dict, action: dict, stamp: str) -> bool:
    """Enregistre un hook distribue : sauvegarde du fichier d'enregistrement,
    retrait des entrees qui designent deja le hook, ajout de l'entree attendue,
    les autres cles et entrees etant conservees dans leur ordre, puis relecture
    : vrai seulement si l'enregistrement relu est celui attendu."""
    agent, name = action["agent"], action["outil"]
    path = Path(action["fichier"])
    data, readable = read_registration(path)
    if not readable:
        return False
    raw = read_bytes(path)
    if raw is not None:
        if backup(r["target_root"], stamp, path, raw) is None:
            return False
        r["sauvegarde"] = str(r["target_root"] / BACKUP_DIR / stamp)
    if agent != "claude":
        data = {"version": 1, **{k: v for k, v in data.items() if k != "version"}}
    hooks = data.setdefault("hooks", {})
    event = action["evenement"]
    hooks[event] = without_hook(hooks.get(event, []), agent, name) + [
        hook_fragment(agent, name, r["target_root"])
    ]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        return False
    after = hooks_state(agent, ["hooks"], r["target_root"], {name})
    return bool(after) and after[0]["etat"] == "enregistre"


def apply_agent(agent: str, r: dict, actions: list[dict], chosen: set[str],
                write_all: bool, stamp: str, named: set[str]) -> None:
    """Ecrit, pour un agent hote, les outils confirmes, et supprime leurs
    fichiers en local seul et les fichiers des outils retires. La version
    locale d'un conflit ou d'un fichier supprime est d'abord sauvegardee ; une
    sauvegarde impossible laisse le fichier installe intact et compte comme un
    echec.
    Un hook dont l'enregistrement est confirme, ou inclus par --all, et une
    status line dont la cle est confirmee sont installes, puis enregistres.
    Un outil optionnel absent n'est inclus par --all que s'il est nomme par
    --tool (named) ; confirme, il est installe et son hook enregistre."""
    mine = [a for a in actions if a["agent"] == agent]

    def included(a: dict) -> bool:
        return a["id"] in chosen or (write_all and (not a["optionnel"] or a["outil"] in named))

    keys = [a for a in mine if a["type"] == "statusline" and a["id"] in chosen]
    optional = {a["outil"] for a in mine if a["type"] == "outil" and a["optionnel"] and included(a)}
    regs = [a for a in mine if a["type"] == "hook" and (included(a) or a["outil"] in optional)]
    tools = {
        a["outil"] for a in mine if a["type"] == "outil" and included(a)
    } | {a["outil"] for a in keys + regs}
    written, removed, failed, resolved = [], [], [], []
    for f in r["per_file"]:
        source, dst, status = f["source"], f["dst"], f["status"]
        if tool_of(source) not in tools or status not in CHANGING:
            continue
        if status in DELETED + ("conflit",):
            if backup(r["target_root"], stamp, dst, f["local"] or b"") is None:
                failed.append(source)
                continue
            r["sauvegarde"] = str(r["target_root"] / BACKUP_DIR / stamp)
        if status in DELETED:
            (removed if remove_checked(dst) else failed).append(source)
            continue
        if status == "conflit":
            resolved.append(source)
        (written if write_checked(dst, f["rendered"]) else failed).append(source)
    prune_empty(r["target_root"], [r["target_root"] / s for s in removed])

    r["ecrits"], r["supprimes"], r["echecs"], r["resolus"] = written, removed, failed, resolved
    touched = {tool_of(s) for s in written + removed}
    r["outils"] = tool_states(r["per_file"], failed, touched, set(resolved))
    for name in r["optionnels"]:
        if name not in touched:
            r["outils"][name] = "optionnel"
    unresolved = [s for s in r["classes"]["conflit"] if s not in resolved]
    r["outils_bloques"] = sorted({tool_of(s) for s in unresolved})

    for action in regs:
        if any(tool_of(s) == action["outil"] for s in failed):
            continue
        if register_hook(r, action, stamp):
            r["hooks_enregistres"].append(action["outil"])
        else:
            r["echecs"].append(f"{action['fichier']} (enregistrement du hook {action['outil']})")
    r["hooks"] = [
        {**h, "etat": "enregistre"} if h["outil"] in r["hooks_enregistres"] else h
        for h in r["hooks"]
    ]

    for action in keys:
        if any(tool_of(s) == action["outil"] for s in failed):
            continue
        if register_statusline(r, action, stamp):
            r["cle_enregistree"] = action["outil"]
        else:
            r["echecs"].append(f"{action['fichier']} (cle statusLine)")


def command_options(args: argparse.Namespace) -> str:
    """Options de la commande en cours, a reprendre dans la commande proposee."""
    opts = []
    if args.agent != ",".join(DEFAULT_AGENTS):
        opts.append(f"--agent {args.agent}")
    if args.scope is not None:
        opts.append(f"--scope {args.scope}")
    if args.tool:
        opts.append(f"--tool {args.tool}")
    if args.target is not None:
        opts.append(f'--target "{args.target}"')
    return "".join(f" {o}" for o in opts)


def shown_deletions(action: dict) -> list[str]:
    """Suppressions affichees : chaque fichier, ou le dossier d'un outil retire."""
    if action["etat"] != "retire":
        return action["suppressions"]
    shown = []
    for source in action["suppressions"]:
        parts = source.split("/")
        depth = 3 if parts[:2] == ["agents", "docs"] else 2
        root = "/".join(parts[:depth]) + ("/" if len(parts) > depth else "")
        if root not in shown:
            shown.append(root)
    return shown


def print_summary(reports: dict[str, dict], actions: list[dict], args: argparse.Namespace,
                  missing: dict[str, list[str]], history: bool, params_state: str) -> None:
    """Resume court : une ligne par agent hote, une ligne par outil a ecrire,
    jamais le contenu d'un fichier."""
    for agent, r in reports.items():
        counts: dict[str, int] = {}
        for state in r["outils"].values():
            counts[state] = counts.get(state, 0) + 1
        detail = ", ".join(
            f"{counts[s]} {label}" for s, label in STATE_LABELS.items() if s in counts
        )
        print(f"{agent:<8} {r['cible']} : {len(r['outils'])} outil(s) ; {detail or 'rien a examiner'}")

    tool_actions = [a for a in actions if a["type"] == "outil" and not a["optionnel"]]
    optional = [a for a in actions if a["type"] == "outil" and a["optionnel"]]
    regs = [a for a in actions if a["type"] == "hook" and not a["optionnel"]]
    keys = [a for a in actions if a["type"] == "statusline"]
    params = [a for a in actions if a["type"] == "parametres"]
    if tool_actions:
        print("\na faire (--all, ou --confirm <id>,...) :")
        for a in tool_actions:
            label = STATE_LABELS[a["etat"]]
            print(f"  {a['id']}  {a['agent']:<8} {a['outil']}  {label} ({a['fichiers']} fichier(s))")
            for source in a["editions"]:
                print(f"        edition locale, sauvegardee puis remplacee : {source}")
            for source in shown_deletions(a):
                print(f"        supprime apres sauvegarde : {source}")
    if regs:
        print("\nenregistrement des hooks (--all, ou --confirm <id>,...) :")
        for a in regs:
            label = "absent" if a["etat"] == "absent" else "entree perimee, remplacee"
            print(f"  {a['id']}  {a['agent']:<8} {a['outil']}  {label}")
            if Path(a["fichier"]).exists():
                print(f"        entree {a['evenement']} ecrite dans {a['fichier']}, sauvegarde au prealable")
            else:
                print(f"        {a['fichier']} cree")
    if params:
        catalog = local_keys(reports)
        print("\nparametres utilisateur a initialiser (--all, ou --confirm <id>,...) :")
        for a in params:
            print(f"  {a['id']}  {a['fichier']} : {len(a['cles'])} cle(s) absente(s), "
                  "ajoutee(s) avec une valeur provisoire, que l'utilisateur remplace par sa valeur")
            for key in a["cles"]:
                tool, fmt = catalog.get(key, ("?", "?"))
                plain = unicodedata.normalize("NFKD", fmt).encode("ascii", "ignore").decode()
                print(f"        {key} ({tool}) : {plain}")
    if optional:
        print("\noutils optionnels, sur demande explicite de l'utilisateur, jamais inclus dans --all :")
        for a in optional:
            print(f"  {a['id']}  {a['agent']:<8} {a['outil']}  non installe ({a['fichiers']} fichier(s) "
                  "et enregistrement du hook)")
    if keys:
        print("\ncle statusLine, sur accord explicite de l'utilisateur, jamais incluse dans --all :")
        for a in keys:
            if a["etat"] == "absente":
                label, verb = "cle absente", "ecrite"
            elif a["etat"] == "perimee":
                label, verb = "cle qui emploie powershell au lieu de pwsh", "remplacee"
            else:
                label, verb = "cle designant un autre script", "remplacee"
            print(f"  {a['id']}  {a['agent']:<8} {a['outil']}  {label}")
            print(f"        {verb} dans {a['fichier']}, sauvegarde au prealable")

    notes = []
    for agent, r in reports.items():
        notes += [f"{agent} : illisible : {s}" for s in r["classes"]["illisible"]]
        notes += [
            f"{agent} : {s}" if s == NO_VERSION else f"{agent} : ecriture impossible ou divergente : {s}"
            for s in r["echecs"]
        ]
        notes += [
            f"{agent} : outil retire du depot, modifie localement, laisse en place : {name}"
            for name in r["retires_modifies"]
        ]
        if args.scope is not None:
            notes += [f"{agent} : {s} non pris en charge, rien d'examine" for s in r["ignores"]]
        notes += [
            f"{agent} : enregistrement du hook {h['outil']} illisible, {h['fichier']} n'est pas "
            "un JSON d'enregistrement valide ; rien n'y sera ecrit"
            for h in r["hooks"] if h["etat"] == "illisible"
        ]
        sl = r["statusline"]
        if sl and sl["etat"] == "illisible":
            notes.append(
                f"{agent} : statusLine illisible, {sl['fichier']} n'est pas du JSON valide ; "
                "rien n'y sera ecrit"
            )
    if params_state == "illisible":
        notes.append(
            f"parametres utilisateur : {local_config_display()} illisible (JSON objet attendu) ; "
            "aucune cle n'y sera ajoutee"
        )
    if not history:
        notes.append(
            "historique git indisponible (git absent ou depot hors clone git) : une "
            "installation obsolete est traitee en conflit, un outil retire n'est pas reconnu"
        )
    if missing:
        detail = " ; ".join(
            f"{command} pour {', '.join(tools)}"
            for command, tools in missing.items()
        )
        notes.append(f"prerequis absents du PATH, rien n'est installe (docs/PREREQUIS.md) : {detail}")
    if notes:
        print("\npour information :")
        for note in notes:
            print(f"  {note}")

    command = f"python scripts/install.py apply{command_options(args)}"
    ident = keys[0]["id"] if len(keys) == 1 else "<id>"
    optional_ident = optional[0]["id"] if len(optional) == 1 else "<id>"
    if tool_actions or regs or params:
        print(f"\ncommande : {command} --all")
        if keys:
            print(f"cle statusLine, sur accord explicite : ajouter --confirm {ident}")
        if optional:
            print(f"outil optionnel, sur demande explicite : ajouter --confirm {optional_ident}")
    elif keys or optional:
        print()
        if keys:
            print(f"commande, sur accord explicite : {command} --confirm {ident}")
        if optional:
            print(f"outil optionnel, sur demande explicite : {command} --confirm {optional_ident}")
    else:
        print("\nrien a installer ni a mettre a jour.")


def public(action: dict) -> dict:
    return {k: v for k, v in action.items() if k != "key"}


def main() -> int:
    args = parse_args()

    agents = parse_list(args.agent)
    scopes = parse_list(args.scope) if args.scope is not None else list(DEFAULT_SCOPES)
    for label, values, known in (
        ("agent hote", agents, AGENTS),
        ("perimetre", scopes, SCOPES),
    ):
        unknown = [v for v in values if v not in known]
        if unknown:
            print(f"install.py : {label} inconnu : {', '.join(unknown)}", file=sys.stderr)
            return 1
    if not agents:
        print("install.py : aucun agent hote demande", file=sys.stderr)
        return 1
    if args.target is not None and len(agents) != 1:
        print(
            "install.py : --target exige un seul agent hote (--agent claude ou --agent copilot)",
            file=sys.stderr,
        )
        return 1
    if args.command == "apply" and not (args.all or args.confirm):
        print("install.py : apply exige --all ou --confirm <id>,...", file=sys.stderr)
        return 1

    if args.tool:
        wanted = set(parse_list(args.tool))
        # Outils connus de tout agent hote : une status line demandee pour
        # Copilot CLI est signalee comme non prise en charge, non comme inconnue.
        known = {
            tool_of(rel)
            for agent in AGENTS
            for rel, _, _ in pairs(agent, scopes_of(agent, scopes), ROOT)
        }
        if wanted - known:
            print(
                f"install.py : outil inconnu : {', '.join(sorted(wanted - known))}",
                file=sys.stderr,
            )
            return 1
        text = README_FILE.read_text(encoding="utf-8") if README_FILE.is_file() else ""
        named = set(wanted)
        expanded = with_dependencies(wanted, declared_dependencies(text))
        added = sorted(expanded - wanted)
        if added:
            args.tool = ",".join(sorted(expanded))
    else:
        added = []
        named = set()

    validation, validation_output = run_validation()
    if validation != "ok":
        print(validation_output, file=sys.stderr)
    if args.command == "apply" and validation == "echec":
        print("install.py : validation (scripts/validate.py) en echec : rien n'est ecrit ;")
        print("  corriger les sources avant d'installer.")
        return 1

    reports = {agent: examine(agent, args, scopes) for agent in agents}
    actions = build_actions(reports)
    remaining = actions
    missing, history = missing_prerequisites(reports), git_history()
    params = local_config_state(local_keys(reports))
    params_added: list[str] = []
    params_failed = False

    if args.command == "apply":
        chosen, error = parse_confirm(args.confirm, actions)
        if error:
            print(f"install.py : {error} ; rien n'est ecrit", file=sys.stderr)
            return 1
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        for agent, r in reports.items():
            apply_agent(agent, r, actions, chosen, args.all, stamp, named)
        for a in actions:
            if a["type"] == "parametres" and (args.all or a["id"] in chosen):
                added_keys = init_local_config(local_keys(reports), a["cles"])
                params_failed = added_keys is None
                params_added = added_keys or []
        after = {agent: examine(agent, args, scopes) for agent in agents}
        remaining = build_actions(after)
        for agent, r in after.items():
            r["echecs"] = reports[agent]["echecs"]
        # Installation complete seulement : ni restriction, ni echec.
        if args.tool is None and args.scope is None and args.target is None and not params_failed:
            record_version(reports, after, remaining)

    failures = sum(len(r["echecs"]) for r in reports.values())
    conflicts = sum(len(a["editions"]) for a in remaining if a["type"] == "outil")
    red = bool(conflicts or failures or params_failed or validation == "echec")
    # Etat du fichier de parametres utilisateur : noms de cles seulement, jamais de valeur.
    params_report = {
        "fichier": local_config_display(), "etat": params["etat"],
        "manquantes": params["manquantes"], "ajoutees": params_added, "echec": params_failed,
    }

    if args.json:
        keys = (
            "cible", "outils", "classes", "local_seul", "retires", "retires_modifies",
            "outils_bloques", "ecrits", "supprimes", "echecs", "resolus", "sauvegarde",
            "statusline", "cle_enregistree", "hooks", "hooks_enregistres", "optionnels",
            "version_enregistree",
        )
        print(
            json.dumps(
                {
                    "validation": validation,
                    "perimetres": scopes,
                    "dependances_ajoutees": added,
                    "historique_git": history,
                    "prerequis_absents": missing,
                    "parametres_utilisateur": params_report,
                    "agents": {
                        agent: {k: r[k] for k in keys} for agent, r in reports.items()
                    },
                    "actions": [public(a) for a in remaining],
                },
                ensure_ascii=True,
                indent=2,
            )
        )
        return 1 if red else 0

    if validation == "ok":
        print("install.py : validation OK")
    elif validation == "indisponible":
        print("install.py : validation impossible (anomalie d'environnement, voir stderr), poursuivie sans elle")
    else:
        print("install.py : validation (scripts/validate.py) en echec : apply n'ecrira rien")
    if added:
        print(f"install.py : dependances ajoutees : {', '.join(added)}")
    if args.command == "apply":
        for agent, r in reports.items():
            line = f"{agent} : {len(r['ecrits'])} fichier(s) ecrit(s) et verifie(s)"
            if r["resolus"]:
                line += f", dont {len(r['resolus'])} edition(s) locale(s) remplacee(s)"
            if r["supprimes"]:
                line += f" ; {len(r['supprimes'])} fichier(s) supprime(s)"
            if r["hooks_enregistres"]:
                line += f" ; hook(s) enregistre(s) : {', '.join(r['hooks_enregistres'])}"
            if r["cle_enregistree"]:
                line += f" ; cle statusLine enregistree : {r['cle_enregistree']}"
            if r["sauvegarde"]:
                line += f" ; sauvegarde : {r['sauvegarde']}"
            print(line)
        recorded = {a: r["version_enregistree"] for a, r in reports.items() if r["version_enregistree"]}
        if recorded:
            entry = next(iter(recorded.values()))
            line = f"version enregistree : {entry['version']}"
            if entry["additional_unpublished_changes"]:
                line += " (avec des changements non publies)"
            if len(recorded) < len(reports):
                line += f" pour {', '.join(recorded)}"
            print(line)
        if params_added:
            print(f"parametres utilisateur : {len(params_added)} cle(s) ajoutee(s) avec une valeur provisoire "
                  f"a renseigner dans {local_config_display()} : {', '.join(params_added)}")
        if params_failed:
            print(f"parametres utilisateur : ecriture impossible ou divergente dans {local_config_display()}")
        print("\napres apply :")
        print_summary(after, remaining, args, missing, history,
                      local_config_state(local_keys(after))["etat"])
    else:
        print()
        print_summary(reports, remaining, args, missing, history, params["etat"])
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
