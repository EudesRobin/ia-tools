#!/usr/bin/env python3
"""Validateur des sources d'ia-tools. Outillage du depot, jamais installe vers
~/.claude/.

Verifie, avant une installation (docs/SETUP.md) ou un commit :
  - chaque skills/<nom>/SKILL.md a un front-matter YAML valide avec name +
    description, et name == nom du dossier ;
  - chaque agents/<nom>.md a un front-matter YAML valide avec name +
    description, et name == nom du fichier ;
  - les contraintes de chargement du front-matter : name d'au plus 64 caracteres
    en minuscules/chiffres/traits d'union, description d'au plus 1024
    caracteres, aucune balise XML dans l'un ni l'autre ;
  - le corps de chaque SKILL.md et de chaque fichier d'agent compte moins de
    500 lignes ;
  - tout lien Markdown relatif, en ligne ou de reference, mene a un fichier
    existant, et vers une ancre de section existante quand le lien en comporte
    une ; une ancre seule (#section) doit exister dans le fichier lui-meme ;
    ancres reconnues comme par le hook read-anchor : titres ATX et setext,
    ancres explicites <a id|name>, hors blocs de code et front-matter ;
  - aucun titre de section ni en-tete de colonne d'un fichier Markdown, hors
    CHANGELOG.md, n'est redige en proposition calquee sur l'anglais
    (« Ce qu'il fait », « Quand y recourir »), ni au debut ni apres « : » ou
    « — » : groupe nominal ou infinitif attendu
    (docs/CONVENTIONS.md#19-registre-de-r%C3%A9daction) ;
  - tout renvoi a une section d'un fichier Markdown, hors CHANGELOG.md, est un
    lien vers son ancre : aucun § hors d'un tel lien, sauf dans du code ;
    tout fichier Markdown lu a la demande de plus de SOMMAIRE_MIN_LINES
    lignes, hors procedure lue d'un bloc (titre "Suivi de progression"),
    ouvre sur un titre "## Sommaire" qui renvoie a chacune de ses sections de
    niveau 2 ; dans un script ou un workflow (hors tests/), un renvoi a une
    section s'ecrit <chemin>.md#<ancre>, vers un fichier et une ancre existants
    (docs/CONVENTIONS.md#110-renvois-%C3%A0-une-section) ;
  - tout lien relatif d'un outil distribue (skill, agent, status line) reste
    dans le dossier de l'outil — pour un agent, son fichier et
    agents/docs/<nom>/ —, faute de quoi il ne mene nulle part une fois l'outil
    installe (docs/CONVENTIONS.md#17-auto-suffisance-des-outils) ;
  - tout document de docs/ (recursif) est enregistre dans docs/DOC_MAP.md
    et contient son lien de retour ; toute entree de la table pointe vers un
    fichier existant ;
  - tout fichier Markdown suivi par git est reference par au moins un lien
    relatif depuis un autre fichier Markdown du depot (hors points d'entree et
    fichiers embarques exemptes) ;
  - aucun fichier suivi par git ne contient de chemin local en dur
    (C:\\Users\\<user reel>, C:/Users/<user>, /home/<user>, /Users/<user>) —
    seuls les placeholders {...} et les valeurs a renseigner <...> sont
    admis ; un fichier texte illisible en UTF-8 est signale, non ignore ;
  - le front-matter ne contient que les cles prevues (docs/CONVENTIONS.md#21-front-matter et
    docs/CONVENTIONS.md#41-front-matter),
    et tout agent declare 'tools' par des noms simples ;
  - tout outil figure dans l'inventaire de README.md (CONVENTIONS.md
    section 5) ;
  - toute reference d'un outil a un autre outil du depot ({AGENT_DIR}/skills/
    <nom>, {AGENT_DIR}/agents/<nom>, skill `<nom>`, agent `<nom>`) est
    declaree dans la carte des dependances de README.md, et toute ligne de la
    carte correspond a une reference reelle entre outils existants
    (docs/CONVENTIONS.md#17-auto-suffisance-des-outils) ;
  - une status line vit sous statuslines/<agent hote>/<nom>/, pour un agent
    hote dote de status lines dans scripts/install.py (SCOPE_AGENTS), et
    contient STATUSLINE.md et statusline.ps1 ;
  - un hook vit sous hooks/<nom>/ et contient HOOK.md ; il est soit local au
    depot (LOCAL_SOURCES de scripts/install.py), soit declare dans
    DISTRIBUTED_HOOKS avec un script existant, et toute declaration a son
    dossier ;
  - tout placeholder {NOM} d'un outil distribue est declare dans
    scripts/install.py, faute de quoi il serait installe tel quel ;
  - toute cle de parametre utilisateur declaree dans un document d'outil est
    prefixee du nom de cet outil
    (docs/CONVENTIONS.md#111-param%C3%A8tres-utilisateur) ;
  - les suites de tests test_*.py vivent sous tests/, jamais sous scripts/ ;
  - chaque tests/test_*.py est lance par un step
    'python -m pytest tests/<nom>' de .github/workflows/validate.yml, et toute
    suite de tests qu'il lance existe
    (docs/CONTRIBUTING.md#3-v%C3%A9rifications-m%C3%A9caniques) ;
  - les scripts Python compilent, les enregistrements du hook sont du JSON
    valide et designent un script existant, les scripts PowerShell de hooks/
    et de statuslines/ sont en ASCII et syntaxiquement corrects (controle de
    syntaxe saute si pwsh est absent) ;
  - les fichiers d'entree propres a chaque agent hote (CLAUDE.md,
    .github/copilot-instructions.md) existent et renvoient vers AGENTS.md ;
  - tout outil multi-etapes contient la regle de suivi des taches : en-tete
    **Taches** et marqueurs [ ] [~] [x] [-] (docs/qualite-outils.md#5-proc%C3%A9dures-et-suivi-de-progression) ;
  - CHANGELOG.md respecte la structure controlee par scripts/changelog.py.

Les messages sont volontairement sans accents : ce script s'affiche dans une
console PowerShell, dont l'encodage par defaut corrompt les caracteres accentues
(voir docs/PREREQUIS.md#encodage-de-la-console).

Dans l'integration continue (GITHUB_ACTIONS=true), chaque ecart est aussi emis
en annotation GitHub, rattachee au fichier et a la ligne qu'il cite.

Usage : python scripts/validate.py
Code de sortie : 0 si tout passe, 1 si un controle echoue, 2 sur anomalie
d'environnement (dependance absente), que le hook validate-tool ne bloque pas.
"""

import functools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

try:
    import yaml
except ImportError:
    print(
        "validate.py : le module 'pyyaml' est requis et absent.\n"
        "  Installer les dependances Python listees dans docs/PREREQUIS.md :\n"
        "    pip install pyyaml",
        file=sys.stderr,
    )
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?\n)---\s*\n", re.DOTALL)

# Contraintes de chargement du front-matter (docs/qualite-outils.md#1-contraintes-de-chargement).
# Un outil qui les enfreint est ignore silencieusement, sans message d'erreur.
NAME_MAX_LEN = 64
DESCRIPTION_MAX_LEN = 1024
NAME_RE = re.compile(r"[a-z0-9-]+")

# Corps de moins de 500 lignes (docs/qualite-outils.md#3-d%C3%A9coupage--limiter-la-longueur-du-document-canonique) : au-dela, le
# detail se repartit dans des fichiers embarques plutot que de gonfler le document canonique.
BODY_MAX_LINES = 500

# Balise XML : volontairement etroit — le nom d'element doit commencer par une
# minuscule. Un placeholder <NOM_VARIABLE> (docs/CONVENTIONS.md#12-aucun-chemin-local-en-dur) est en
# majuscules et ne doit pas etre signale ici.
XML_TAG_RE = re.compile(r"</?[a-z][a-z0-9]*(\s[^>]*)?/?>")

# Liens Markdown [texte](cible). Les images, prefixees par '!', sont ignorees.
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

# Definition de lien de reference : "[etiquette]: cible".
REF_DEF_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*<?([^>\s]+)>?", re.MULTILINE)

# Protocoles et formes de cibles qui ne designent pas un fichier du depot.
EXTERNAL_LINK_RE = re.compile(r"^(https?:|mailto:|tel:|#|<)", re.IGNORECASE)

# Chemins locaux en dur a bannir (hors placeholders {...} et valeurs <...>).
LOCAL_PATH_PATTERNS = [
    re.compile(r"[A-Za-z]:[\\/]Users[\\/](?![<{])[^\\/\s]+"),
    re.compile(r"(?<![\w.~])/(?:home|Users)/(?![<{])[^/\s]+"),
]

# Placeholder {NOM_VARIABLE} dans un outil distribue.
PLACEHOLDER_RE = re.compile(r"\{[A-Z][A-Z0-9_]*\}")
DISTRIBUTED_DIRS = ("skills", "agents", "hooks", "statuslines")

# Fichiers obligatoires d'une status line (docs/CONVENTIONS.md#5-checklist--ajouter-un-outil).
STATUSLINE_FILES = ("STATUSLINE.md", "statusline.ps1")

# Cles de front-matter admises (CONVENTIONS.md sections 2.1 et 4.1).
SKILL_KEYS = {"name", "description", "allowed-tools", "model"}
AGENT_KEYS = {"name", "description", "tools", "model"}
TOOL_NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")

# Workflow d'integration continue qui lance chaque suite de tests (docs/CONTRIBUTING.md#3-v%C3%A9rifications-m%C3%A9caniques).
CI_WORKFLOW = ".github/workflows/validate.yml"
CI_PYTEST_RE = re.compile(r"\bpython\s+-m\s+pytest\s(.*)")
CI_TEST_FILE_RE = re.compile(r"(?<!\S)tests/(test_\w+\.py)(?!\S)")

# Enregistrements du hook local ; extensions devant etre lisibles en UTF-8.
HOOK_REGISTRATIONS = (".claude/settings.json", ".github/hooks")
UTF8_REQUIRED = {".md", ".py", ".ps1", ".json"}

# Fichiers exemptes du controle "chemin en dur" (ils documentent le motif lui-meme).
# Chemins relatifs a la racine, pas des noms de base.
PATH_SCAN_EXCLUDE = {"scripts/validate.py", "tests/test_validate.py"}

# Cibles d'ancre d'un document Markdown, comme hooks/read-anchor/read-anchor.ps1 :
# titres ATX et setext, ancres explicites <a id="..."> ou <a name="...">, hors
# front-matter YAML de tete et blocs de code delimites.
FRONT_MATTER_END_RE = re.compile(r"^(---|\.\.\.)\s*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ATX_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)\s*$")
# Debut de bloc qui n'est pas un paragraphe : son soulignement n'en fait pas un titre.
NOT_PARAGRAPH_RE = re.compile(r"^ {0,3}([-*+]|\d+[.)])(\s|$)|^ {0,3}>|^ {0,3}\||^ {4}")
TABLE_ROW_RE = re.compile(r"^ {0,3}\|")
TABLE_SEPARATOR_RE = re.compile(r"^ {0,3}\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
# Titre ou en-tete de colonne redige en proposition, apres une numerotation eventuelle.
PROPOSITION_TITLE_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:Ce qu|Ce que|Ce qui|(?:Quand|Où|Pourquoi|Comment)\b)")
# Sous-titre apres " : " ou " — " : en proposition aussi, en minuscule apres deux-points.
SUBTITLE_SPLIT_RE = re.compile(r"\s[:—]\s")
PROPOSITION_SUBTITLE_RE = re.compile(r"\s*(?:ce qu|(?:quand|où|pourquoi|comment)\b)", re.IGNORECASE)
HTML_ANCHOR_RE = re.compile(r"""<a\s[^>]*?\b(?:id|name)\s*=\s*["']([^"']+)["']""")
HTML_TAG_RE = re.compile(r"<[^>]*>")
# Code entre accents graves : ses balises apparentes sont du texte, gardees dans le slug.
CODE_SPAN_RE = re.compile(r"(`+[^`]*`+)")
LINK_TEXT_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")

# Renvois a une section (docs/CONVENTIONS.md#110-renvois-%C3%A0-une-section).
# Lien en ligne dont la cible contient une ancre : son texte peut citer un §.
ANCHORED_LINK_RE = re.compile(r"!?\[[^\]]*\]\([^)\s#]*#[^)\s]+(?:\s+\"[^\"]*\")?\)")
SECTION_SIGN_RE = re.compile(r"§+\s?\d+(?:\.\d+)*")
# Fichier Markdown lu a la demande et plus long que ce seuil : il ouvre sur un
# titre "## Sommaire" qui renvoie a chacune de ses sections de niveau 2.
SOMMAIRE_MIN_LINES = 100
SOMMAIRE_TITLE = "Sommaire"
# Procedure a appliquer integralement, lue d'un bloc : elle contient sa section
# de suivi de progression (docs/qualite-outils.md#54-emplacement-de-la-section-de-suivi).
PROCEDURE_TITLE_RE = re.compile(r"Suivi de progression\b")
# Fichiers Markdown charges en entier par l'agent hote ou lus par un humain :
# hors du controle du sommaire.
SOMMAIRE_EXEMPT = {"README.md", "AGENTS.md", "CLAUDE.md", "CHANGELOG.md"}
# Scripts et workflows : un renvoi a une section d'un fichier Markdown s'ecrit
# <chemin>.md#<ancre>, chemin depuis le dossier du script ou depuis la racine.
SCRIPT_SUFFIXES = {".py", ".ps1", ".yml", ".yaml"}
SCRIPT_SCAN_EXCLUDE_DIRS = ("tests/",)
SCRIPT_MD_ANCHOR_RE = re.compile(r"([\w./-]*\w\.md)#([\w%-]+)")
SCRIPT_MD_SECTION_RE = re.compile(r"([\w./-]*\w\.md),?\s+(?:section\b|§|\d+(?:\.\d+)*\b)")

# Fichiers Markdown exemptes du controle "aucun document orphelin" :
# points d'entree lus automatiquement (jamais navigues depuis un autre .md),
# et fichiers embarques references en prose plutot que par lien Markdown.
ORPHAN_SCAN_EXCLUDE = {
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".github/copilot-instructions.md",
}

# Instructions canoniques et fichiers d'entree propres a chaque agent hote, qui
# doivent y renvoyer (AGENTS.md#lecture-pr%C3%A9alable-obligatoire).
CANONICAL_INSTRUCTIONS = "AGENTS.md"
ENTRY_REDIRECTS = ("CLAUDE.md", ".github/copilot-instructions.md")

# Suivi des taches (docs/qualite-outils.md#5-proc%C3%A9dures-et-suivi-de-progression). Le seuil est celui du
# declencheur de la regle elle-meme : trois etapes distinctes ou plus. En deca,
# le formalisme couterait plus qu'il ne rapporte et la regle ne s'applique pas.
PROGRESS_MIN_STEPS = 3

# Etape numerotee de premier niveau : "1. texte". Jusqu'a trois espaces
# d'indentation, tolerance Markdown avant qu'une ligne ne devienne un bloc de
# code. Les lignes du bloc de taches commencent par "- [", donc jamais captees.
NUMBERED_STEP_RE = re.compile(r"^ {0,3}\d+\.\s+\S", re.MULTILINE)

# En-tete affiche du bloc de suivi. Le point remplace l'accent : la comparaison se
# fait sur une forme normalisee, comme pour BACKLINK_RE.
PROGRESS_HEADING_RE = re.compile(r"\*\*T.ches\*\*")

# Les quatre marqueurs d'etat, exhaustifs et non negociables. Un outil qui
# contient la regle les nomme tous, y compris [-] qui n'apparait pas dans une
# liste initiale mais doit etre connu de l'agent qui abandonne une etape.
PROGRESS_MARKERS = ("[ ]", "[~]", "[x]", "[-]")

# Un outil qui evoque le suivi doit le contenir en entier, meme si sa procedure
# n'est pas numerotee : c'est ce qui attrape une regle enoncee a moitie.
PROGRESS_MENTION_RE = re.compile(
    r"suivi de progression|suivi des t.ches|liste de t.ches", re.IGNORECASE
)

# Outils dont l'omission du suivi est deliberee et assumee. Vide aujourd'hui.
PROGRESS_SCAN_EXCLUDE: set[str] = set()

DOCS_DIR = "docs"
DOC_MAP = "DOC_MAP.md"
BACKLINK_MARKER = "Enregistre dans la table de routage"
# Le marqueur reel contient des accents ; on compare sur une forme normalisee.
BACKLINK_RE = re.compile(
    r"Enregistr.\s+dans\s+la\s+table\s+de\s+routage", re.IGNORECASE
)


@functools.lru_cache(maxsize=None)
def tracked_files() -> list[Path]:
    """Fichiers suivis, plus les fichiers nouveaux non ignores : un fichier cree
    dans le tour doit etre controle avant d'etre ajoute a l'index. La liste, lue
    par plusieurs controles, n'est etablie qu'une fois par execution."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return [ROOT / p for p in out.stdout.splitlines() if p.strip()]
    except (subprocess.CalledProcessError, FileNotFoundError):
        return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


def read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
        return None


def parse_frontmatter(text: str) -> tuple[dict | None, str | None]:
    """Retourne (champs, erreur). Le YAML est lu en mode strict."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None, "front-matter absent"
    try:
        data = yaml.safe_load(m.group(1))
    except yaml.YAMLError as exc:
        detail = str(exc).replace("\n", " ")
        return None, f"front-matter YAML invalide ({detail})"
    if data is None:
        return None, "front-matter vide"
    if not isinstance(data, dict):
        return None, "front-matter : un bloc cle/valeur est attendu"
    return data, None


def check_frontmatter_fields(label: str, fm: dict, expected_name: str, errors: list[str]) -> None:
    name = fm.get("name")
    if name is None:
        errors.append(f"{label} : champ 'name' manquant")
    elif not isinstance(name, str) or not name.strip():
        errors.append(f"{label} : champ 'name' vide ou non textuel")
    else:
        if name != expected_name:
            errors.append(f"{label} : name='{name}' != '{expected_name}'")
        if len(name) > NAME_MAX_LEN:
            errors.append(
                f"{label} : name de {len(name)} caracteres, maximum {NAME_MAX_LEN}"
            )
        if not NAME_RE.fullmatch(name):
            errors.append(
                f"{label} : name '{name}' hors du jeu autorise"
                " (minuscules, chiffres, traits d'union)"
            )
        if XML_TAG_RE.search(name):
            errors.append(f"{label} : name contient une balise XML")

    description = fm.get("description")
    if description is None:
        errors.append(f"{label} : champ 'description' manquant")
    elif not isinstance(description, str) or not description.strip():
        errors.append(f"{label} : champ 'description' vide ou non textuel")
    else:
        if len(description) > DESCRIPTION_MAX_LEN:
            errors.append(
                f"{label} : description de {len(description)} caracteres,"
                f" maximum {DESCRIPTION_MAX_LEN}"
            )
        if XML_TAG_RE.search(description):
            errors.append(f"{label} : description contient une balise XML")


def check_skills(errors: list[str]) -> None:
    skills_dir = ROOT / "skills"
    if not skills_dir.is_dir():
        return
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        skill_md = skill_dir / "SKILL.md"
        label = f"skills/{skill_dir.name}/SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{label} manquant")
            continue
        text = read(skill_md)
        if text is None:
            errors.append(f"{label} : illisible en UTF-8")
            continue
        fm, err = parse_frontmatter(text)
        if fm is None:
            errors.append(f"{label} : {err}")
            continue
        check_frontmatter_fields(label, fm, skill_dir.name, errors)
        check_keys(label, fm, SKILL_KEYS, errors)


def check_agents(errors: list[str]) -> None:
    agents_dir = ROOT / "agents"
    if not agents_dir.is_dir():
        return
    for agent_md in sorted(agents_dir.glob("*.md")):
        label = f"agents/{agent_md.name}"
        text = read(agent_md)
        if text is None:
            errors.append(f"{label} : illisible en UTF-8")
            continue
        fm, err = parse_frontmatter(text)
        if fm is None:
            errors.append(f"{label} : {err}")
            continue
        check_frontmatter_fields(label, fm, agent_md.stem, errors)
        check_keys(label, fm, AGENT_KEYS, errors)
        tools = fm.get("tools")
        names = tools.split(",") if isinstance(tools, str) else tools
        if not isinstance(names, list) or not names:
            errors.append(f"{label} : champ 'tools' manquant ou vide (obligatoire)")
        elif not all(isinstance(n, str) and TOOL_NAME_RE.fullmatch(n.strip()) for n in names):
            errors.append(f"{label} : 'tools' attend des noms simples (Read, Grep...)")


def check_keys(label: str, fm: dict, allowed: set[str], errors: list[str]) -> None:
    for key in sorted(set(fm) - allowed):
        errors.append(f"{label} : cle de front-matter non prevue '{key}'")


def check_inventory(errors: list[str]) -> None:
    """docs/CONVENTIONS.md#5-checklist--ajouter-un-outil : tout outil figure dans l'inventaire du README."""
    readme = read(ROOT / "README.md") or ""
    tools = [("agents", p.stem) for p in sorted((ROOT / "agents").glob("*.md"))]
    for kind in ("skills", "hooks"):
        tools += [(kind, p.name) for p in sorted((ROOT / kind).glob("*/")) if p.is_dir()]
    tools += [
        (f"statuslines/{p.parent.name}", p.name)
        for p in sorted((ROOT / "statuslines").glob("*/*/"))
        if p.is_dir()
    ]
    for kind, name in tools:
        if f"[`{name}`]" not in readme:
            errors.append(f"{kind}/{name} : absent de l'inventaire de README.md")


def load_install():
    """Module scripts/install.py ; l'exception d'import est laissee a l'appelant."""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import install
    return install


def check_changelog(errors: list[str]) -> None:
    """Structure du journal des modifications (scripts/changelog.py)."""
    file_path = ROOT / "CHANGELOG.md"
    if not file_path.is_file():
        errors.append("CHANGELOG.md manquant")
        return
    text = read(file_path)
    if text is None:
        errors.append("CHANGELOG.md : illisible en UTF-8")
        return
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import changelog
    except Exception as exc:  # noqa: BLE001 - toute erreur d'import est un ecart
        errors.append(f"scripts/changelog.py : inutilisable ({exc})")
        return
    errors.extend(changelog.structure_issues(text))


def check_statuslines(errors: list[str]) -> None:
    """Une status line vit sous statuslines/<agent hote>/<nom>/ et contient
    son document et son script. Seuls les agents hotes que install.py dote de status
    lines sont admis : un autre dossier ne serait jamais installe."""
    try:
        hosts = load_install().SCOPE_AGENTS["statusline"]
    except Exception as exc:
        errors.append(f"scripts/install.py : SCOPE_AGENTS inutilisable ({exc})")
        return
    for d in sorted(p for p in (ROOT / "statuslines").glob("*/") if p.is_dir()):
        if d.name not in hosts:
            errors.append(
                f"statuslines/{d.name} : pas un dossier d'agent hote "
                f"(admis : {', '.join(sorted(hosts))})"
            )
            continue
        for tool in sorted(p for p in d.glob("*/") if p.is_dir()):
            for name in STATUSLINE_FILES:
                if not (tool / name).is_file():
                    errors.append(f"statuslines/{d.name}/{tool.name}/{name} manquant")


def check_hooks(errors: list[str]) -> None:
    """Un hook vit sous hooks/<nom>/ et contient HOOK.md. Un hook distribue est
    declare dans DISTRIBUTED_HOOKS de scripts/install.py, qui l'enregistre, et
    son script existe, et sa cle optional, si elle figure, est un booleen ; un
    hook local au depot figure dans LOCAL_SOURCES."""
    try:
        install = load_install()
        declared, local = install.DISTRIBUTED_HOOKS, install.LOCAL_SOURCES
    except Exception as exc:
        errors.append(f"scripts/install.py : DISTRIBUTED_HOOKS inutilisable ({exc})")
        return
    for d in sorted(p for p in (ROOT / "hooks").glob("*/") if p.is_dir()):
        rel = f"hooks/{d.name}"
        if not (d / "HOOK.md").is_file():
            errors.append(f"{rel}/HOOK.md manquant")
        if rel in local:
            continue
        if d.name not in declared:
            errors.append(
                f"{rel} : hook ni declare dans DISTRIBUTED_HOOKS ni local (LOCAL_SOURCES) "
                "de scripts/install.py ; il ne serait jamais enregistre"
            )
        elif not (d / declared[d.name]["script"]).is_file():
            errors.append(f"{rel}/{declared[d.name]['script']} manquant (DISTRIBUTED_HOOKS)")
    for name, spec in sorted(declared.items()):
        if "optional" in spec and not isinstance(spec["optional"], bool):
            errors.append(f"scripts/install.py : DISTRIBUTED_HOOKS['{name}']['optional'] doit etre un booleen")
    for name in sorted(set(declared) - {p.name for p in (ROOT / "hooks").glob("*/")}):
        errors.append(f"scripts/install.py : hook declare sans dossier hooks/{name}/")


def check_placeholders(errors: list[str]) -> None:
    """Un placeholder non declare dans install.py serait installe tel quel."""
    try:
        declared = set(load_install().variables("claude", Path("."), False))
    except Exception as exc:
        errors.append(f"scripts/install.py : variables() inutilisable ({exc})")
        return
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if rel.split("/", 1)[0] not in DISTRIBUTED_DIRS:
            continue
        found = set(PLACEHOLDER_RE.findall(read(path) or ""))
        for ph in sorted(found - declared):
            errors.append(f"{rel} : placeholder non declare dans install.py '{ph}'")


def check_local_keys(errors: list[str]) -> None:
    """Une cle de parametre utilisateur se declare prefixee du nom de l'outil, entre
    backticks, dans la section 'Parametres utilisateur' de ses documents : sans ce
    prefixe, install.py ne la proposerait pas a l'initialisation
    (docs/CONVENTIONS.md#111-param%C3%A8tres-utilisateur)."""
    try:
        install = load_install()
    except Exception as exc:
        errors.append(f"scripts/install.py : inutilisable ({exc})")
        return
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix != ".md" or rel.split("/", 1)[0] not in DISTRIBUTED_DIRS:
            continue
        tool = install.tool_of(rel)
        for cells in install.table_rows(read(path) or "", install.LOCAL_KEYS_HEADING):
            first = cells[0]
            if not first.startswith("`"):
                continue  # en-tete et separateur
            m = install.LOCAL_KEY_RE.fullmatch(first)
            if not m or m.group(1) != tool:
                errors.append(f"{rel} : cle de parametre utilisateur sans le prefixe '{tool}.' : {first.strip('`')}")


def check_scripts_and_config(errors: list[str]) -> None:
    """Syntaxe des scripts, JSON des enregistrements, scripts references."""
    for path in sorted((ROOT / "scripts").glob("test_*.py")):
        errors.append(f"scripts/{path.name} : suite de tests hors de tests/ (docs/CONVENTIONS.md#7-scripts-doutillage-du-d%C3%A9p%C3%B4t-scripts-et-tests-tests)")
    scripts = [*(ROOT / "scripts").glob("*.py"), *(ROOT / "tests").glob("*.py"), *(ROOT / "skills").rglob("*.py")]
    for path in sorted(scripts):
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            rel = path.relative_to(ROOT).as_posix()
            errors.append(f"{rel}:{exc.lineno} : erreur de syntaxe ({exc.msg})")
    regs: list[Path] = []
    for rel in HOOK_REGISTRATIONS:
        p = ROOT / rel
        if p.is_dir():
            regs += sorted(p.glob("*.json"))
        elif p.is_file():
            regs.append(p)
    for p in regs:
        rel = p.relative_to(ROOT).as_posix()
        try:
            text = json.dumps(json.loads(p.read_text(encoding="utf-8")))
        except (ValueError, UnicodeDecodeError) as exc:
            errors.append(f"{rel} : JSON invalide ({exc}) ; le hook est inactif")
            continue
        for script in sorted(set(re.findall(r"hooks/[\w./-]+\.ps1", text))):
            if not (ROOT / script).is_file():
                errors.append(f"{rel} : script de hook introuvable '{script}'")
    pwsh = shutil.which("pwsh")
    ps1 = sorted(f for d in ("hooks", "statuslines") for f in (ROOT / d).rglob("*.ps1"))
    # ASCII exige : le script se lit a l'identique quel que soit l'encodage suppose
    # (docs/CONVENTIONS.md#323-compatibilit%C3%A9-powershell).
    for path in ps1:
        rel = path.relative_to(ROOT).as_posix()
        for n, line in enumerate(path.read_bytes().splitlines(), 1):
            if not line.isascii():
                errors.append(f"{rel}:{n} : caractere non ASCII dans un script PowerShell")
    if pwsh and ps1:
        files = ",".join("'" + str(f).replace("'", "''") + "'" for f in ps1)
        cmd = (
            f"foreach($f in @({files})){{$t=$null;$x=$null;"
            "[void][System.Management.Automation.Language.Parser]::ParseFile($f,[ref]$t,[ref]$x);"
            "foreach($r in $x){Write-Output ($f+':'+$r.Extent.StartLineNumber+' : '+$r.ErrorId)}}"
        )
        out = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60,
        )
        for line in out.stdout.splitlines():
            file_path, _, detail = line.rpartition(".ps1:")
            rel = Path(file_path + ".ps1").relative_to(ROOT).as_posix()
            errors.append(f"{rel}:{detail} : erreur de syntaxe PowerShell")


def check_ci_tests(errors: list[str]) -> None:
    """Une suite de tests que l'integration continue ne lance pas ne protege
    rien : chaque tests/test_*.py doit etre passe a pytest par un step 'run' du
    workflow, et le workflow ne lance que des suites existantes."""
    text = read(ROOT / CI_WORKFLOW)
    if text is None:
        errors.append(f"{CI_WORKFLOW} manquant ou illisible")
        return
    try:
        workflow = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        detail = str(exc).replace("\n", " ")
        errors.append(f"{CI_WORKFLOW} : YAML invalide ({detail})")
        return
    jobs = workflow.get("jobs") if isinstance(workflow, dict) else None
    launched: set[str] = set()
    for job in (jobs or {}).values():
        for step in (job or {}).get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("run"), str):
                for arguments in CI_PYTEST_RE.findall(step["run"]):
                    launched.update(CI_TEST_FILE_RE.findall(arguments))
    present = {p.name for p in (ROOT / "tests").glob("test_*.py")}
    for name in sorted(present - launched):
        errors.append(f"tests/{name} : non lance par {CI_WORKFLOW}")
    for name in sorted(launched - present):
        errors.append(f"{CI_WORKFLOW} : lance tests/{name}, introuvable")


def tool_docs() -> list[tuple[str, Path]]:
    """Les documents canoniques des outils : (libelle, chemin)."""
    docs: list[tuple[str, Path]] = []
    skills_dir = ROOT / "skills"
    if skills_dir.is_dir():
        for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            skill_md = skill_dir / "SKILL.md"
            if skill_md.is_file():
                docs.append((f"skills/{skill_dir.name}/SKILL.md", skill_md))
    agents_dir = ROOT / "agents"
    if agents_dir.is_dir():
        for agent_md in sorted(agents_dir.glob("*.md")):
            docs.append((f"agents/{agent_md.name}", agent_md))
    return docs


def check_body_size(errors: list[str]) -> None:
    for label, path in tool_docs():
        text = read(path)
        if text is None:
            continue
        m = FRONTMATTER_RE.match(text)
        body = text[m.end():] if m else text
        lines = len(body.splitlines())
        if lines > BODY_MAX_LINES:
            errors.append(
                f"{label} : corps de {lines} lignes, maximum {BODY_MAX_LINES}"
            )


def check_progress_tracking(errors: list[str]) -> None:
    """Un outil multi-etapes doit contenir la regle de suivi des taches.

    Ne controle que la presence de la regle dans l'outil, pas la facon dont une
    session s'y tient : rien ici ne peut l'observer.
    """
    for label, path in tool_docs():
        if label in PROGRESS_SCAN_EXCLUDE:
            continue
        text = read(path)
        if text is None:
            continue
        m = FRONTMATTER_RE.match(text)
        body = text[m.end():] if m else text

        steps = len(NUMBERED_STEP_RE.findall(body))
        mentions = PROGRESS_MENTION_RE.search(body) is not None
        if steps < PROGRESS_MIN_STEPS and not mentions:
            continue

        reason = (
            f"procedure de {steps} etapes numerotees"
            if steps >= PROGRESS_MIN_STEPS
            else "le corps evoque le suivi des taches"
        )
        if not PROGRESS_HEADING_RE.search(body):
            errors.append(
                f"{label} : {reason}, en-tete '**Taches**' absent du bloc de suivi"
            )
        missing = [mk for mk in PROGRESS_MARKERS if mk not in body]
        if missing:
            errors.append(
                f"{label} : {reason}, marqueur(s) d'etat absent(s) "
                f"{' '.join(missing)} — les quatre sont obligatoires"
            )


def markdown_links(text: str) -> list[str]:
    return LINK_RE.findall(text) + REF_DEF_RE.findall(text)


def markdown_links_with_lines(text: str) -> list[tuple[int, str]]:
    """Liens relatifs avec leur numero de ligne, pour situer un ecart."""
    found = [m for r in (LINK_RE, REF_DEF_RE) for m in r.finditer(text)]
    return [(text.count("\n", 0, m.start()) + 1, m.group(1)) for m in found]


def slugify(heading: str) -> str:
    """Reproduit l'algorithme d'ancres de GitHub : retire les balises HTML
    hors du code entre accents graves,
    garde le texte des liens, retire la ponctuation, remplace chaque espace par
    un trait d'union sans fusionner les espaces consecutifs (un tiret cadratin
    entoure d'espaces produit un double tiret)."""
    s = "".join(part if i % 2 else HTML_TAG_RE.sub("", part)
                for i, part in enumerate(CODE_SPAN_RE.split(heading)))
    s = LINK_TEXT_RE.sub(r"\1", s)
    s = s.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    return s.replace(" ", "-")


def heading_anchors(text: str) -> set[str]:
    """Ancres d'un document : slug de chaque titre, ATX ou setext, suffixe -1,
    -2... en cas de doublon, et nom de chaque ancre explicite <a id|name>."""
    titles, anchors, _ = scan_markdown(text)
    anchors.update(slug for _, _, slug in heading_slugs(titles))
    return anchors


def heading_slugs(titles: list[tuple[int, str, int]]) -> list[tuple[int, int, str]]:
    """(ligne, niveau, ancre) de chaque titre, suffixe -1, -2... en cas de
    doublon, comme GitHub et le hook read-anchor."""
    slugs: dict[str, int] = {}
    out = []
    for lineno, heading, level in titles:
        base = slugify(heading)
        n = slugs.get(base, 0)
        out.append((lineno, level, base if n == 0 else f"{base}-{n}"))
        slugs[base] = n + 1
    return out


def scan_markdown(text: str) -> tuple[list[tuple[int, str, int]], set[str], list[tuple[int, str]]]:
    """Titres ATX et setext (ligne, texte, niveau), ancres explicites <a id|name> et
    en-tetes de colonne des tableaux (ligne, texte), hors front-matter de tete
    et blocs de code delimites."""
    lines = text.splitlines()
    titles: list[tuple[int, str, int]] = []
    headers: list[tuple[int, str]] = []
    anchors: set[str] = set()
    start = 0
    if lines and FRONT_MATTER_END_RE.match(lines[0]) and lines[0].startswith("-"):
        start = next((j + 1 for j in range(1, len(lines)) if FRONT_MATTER_END_RE.match(lines[j])), 0)
    fence = ""
    para: list[str] | None = None  # paragraphe en cours, seul a pouvoir devenir un titre setext
    in_block = False  # autre bloc (liste, citation, tableau, code indente) jusqu'a la ligne vide
    for i in range(start, len(lines)):
        line = lines[i]
        m = FENCE_RE.match(line)
        if m:
            mark = m.group(1)
            if not fence:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence):
                fence = ""
            para, in_block = None, False
            continue
        if fence:
            continue
        if not line.strip():
            para, in_block = None, False
            continue
        anchors.update(HTML_ANCHOR_RE.findall(line))
        heading = None
        if (h := ATX_RE.match(line)):
            heading, lineno, level = h.group(2), i + 1, len(h.group(1))
        elif (u := SETEXT_RE.match(line)) and para:
            heading, lineno = " ".join(s.strip() for s in para), i + 1 - len(para)
            level = 1 if u.group(1)[0] == "=" else 2
        if heading is not None:
            titles.append((lineno, heading, level))
            para = None
            continue
        if (TABLE_ROW_RE.match(line) and not in_block and i + 1 < len(lines)
                and TABLE_SEPARATOR_RE.match(lines[i + 1])):
            cells = line.strip().strip("|").split("|")
            headers.extend((i + 1, c.strip()) for c in cells if c.strip())
        if para is None and not in_block:
            if NOT_PARAGRAPH_RE.match(line):
                in_block = True
            else:
                para = []
        if para is not None:
            para.append(line)
    return titles, anchors, headers


def is_proposition_title(text: str) -> bool:
    """Titre ou en-tete dont le debut, ou un sous-titre apres " : " ou " — ",
    est une proposition."""
    head, *subtitles = SUBTITLE_SPLIT_RE.split(text)
    return bool(PROPOSITION_TITLE_RE.match(head)) or any(PROPOSITION_SUBTITLE_RE.match(s) for s in subtitles)


def check_title_style(errors: list[str]) -> None:
    """Titre de section ou en-tete de colonne en groupe nominal ou a
    l'infinitif, jamais en proposition calquee sur l'anglais : « Ce qu'il
    fait » (What it does), « Quand y recourir » (When to use), y compris dans
    un sous-titre (docs/CONVENTIONS.md#19-registre-de-r%C3%A9daction)."""
    for path in tracked_files():
        if path.suffix.lower() != ".md" or path.name == "CHANGELOG.md":
            continue
        text = read(path)
        if text is None:
            continue
        rel = path.relative_to(ROOT).as_posix()
        titles, _, headers = scan_markdown(text)
        for line, title, _ in titles:
            if is_proposition_title(title):
                errors.append(f"{rel}:{line} : titre en proposition '{title}' (groupe nominal ou infinitif attendu)")
        for line, cell in headers:
            if is_proposition_title(cell):
                errors.append(f"{rel}:{line} : en-tete de colonne en proposition '{cell}' (groupe nominal ou infinitif attendu)")


def check_relative_links(errors: list[str]) -> None:
    for path in tracked_files():
        if path.suffix.lower() != ".md":
            continue
        text = read(path)
        if text is None:
            continue
        rel = path.relative_to(ROOT).as_posix()
        for line, target in markdown_links_with_lines(text):
            if EXTERNAL_LINK_RE.match(target) and not target.startswith("#"):
                continue
            # Separer une ancre eventuelle : <chemin>.md#<section>
            link_path, _, anchor = target.partition("#")
            anchor = unquote(anchor)
            if not link_path:
                if anchor not in heading_anchors(text):
                    errors.append(f"{rel}:{line} : ancre interne introuvable '{target}'")
                continue
            resolved = (path.parent / link_path).resolve()
            if not resolved.exists():
                errors.append(f"{rel}:{line} : lien relatif mort '{target}'")
                continue
            if anchor:
                target_text = read(resolved)
                if target_text is not None and anchor not in heading_anchors(target_text):
                    errors.append(f"{rel}:{line} : ancre introuvable '{target}'")


def prose_lines(text: str) -> list[tuple[int, str]]:
    """Lignes de prose (numero, texte) : hors front-matter de tete et blocs de
    code delimites, code entre accents graves retire."""
    lines = text.splitlines()
    start = 0
    if lines and FRONT_MATTER_END_RE.match(lines[0]) and lines[0].startswith("-"):
        start = next((j + 1 for j in range(1, len(lines)) if FRONT_MATTER_END_RE.match(lines[j])), 0)
    out = []
    fence = ""
    for i in range(start, len(lines)):
        m = FENCE_RE.match(lines[i])
        if m:
            mark = m.group(1)
            if not fence:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence):
                fence = ""
            continue
        if not fence:
            out.append((i + 1, CODE_SPAN_RE.sub("", lines[i])))
    return out


def check_section_refs(errors: list[str]) -> None:
    """Un renvoi a une section est un lien vers son ancre, que le hook
    read-anchor sait lire : jamais un § nu, ni un § place apres un lien sans
    ancre (docs/CONVENTIONS.md#110-renvois-%C3%A0-une-section)."""
    for path in tracked_files():
        if path.suffix.lower() != ".md" or path.name == "CHANGELOG.md":
            continue
        text = read(path)
        if text is None:
            continue
        rel = path.relative_to(ROOT).as_posix()
        for line, prose in prose_lines(text):
            for m in SECTION_SIGN_RE.finditer(ANCHORED_LINK_RE.sub("", prose)):
                errors.append(f"{rel}:{line} : renvoi a une section sans lien vers son ancre '{m.group(0)}'")


def sommaire_section(text: str) -> tuple[int, set[str], list[tuple[int, str]]] | None:
    """Ligne du titre "## Sommaire", ancres internes qu'il lie et sections de
    niveau 2 (ligne, ancre) du document ; None sans sommaire."""
    titles, _, _ = scan_markdown(text)
    slugs = heading_slugs(titles)
    start = next((ln for (ln, title, lvl) in titles if lvl == 2 and title.strip() == SOMMAIRE_TITLE), None)
    if start is None:
        return None
    end = next((ln for ln, lvl, _ in slugs if ln > start and lvl <= 2), None)
    body = "\n".join(text.splitlines()[start:(end - 1) if end else None])
    linked = {unquote(t[1:]) for t in markdown_links(body) if t.startswith("#")}
    sections = [(ln, slug) for ln, lvl, slug in slugs if lvl == 2 and ln != start]
    return start, linked, sections


def in_sommaire_scope(rel: str) -> bool:
    """Fichier Markdown lu a la demande : ni point d'entree, ni document
    charge en entier par l'agent hote (SKILL.md, fichier d'agent)."""
    if rel in SOMMAIRE_EXEMPT or rel.startswith(".github/"):
        return False
    parts = rel.split("/")
    if parts[-1] == "SKILL.md" or (parts[0] == "agents" and len(parts) == 2):
        return False
    return True


def check_sommaire(errors: list[str]) -> None:
    """Un fichier Markdown lu a la demande et plus long que SOMMAIRE_MIN_LINES
    ouvre sur un sommaire qui renvoie a chacune de ses sections de niveau 2 :
    l'agent lit le sommaire, puis la seule section utile."""
    for path in tracked_files():
        if path.suffix.lower() != ".md":
            continue
        rel = path.relative_to(ROOT).as_posix()
        if not in_sommaire_scope(rel):
            continue
        text = read(path)
        if text is None:
            continue
        found = sommaire_section(text)
        if found is None:
            n = len(text.splitlines())
            # Une procedure a appliquer integralement, qui contient son propre
            # suivi de progression, se lit d'un bloc : pas de sommaire.
            procedure = any(PROCEDURE_TITLE_RE.match(h) for _, h, _ in scan_markdown(text)[0])
            if n > SOMMAIRE_MIN_LINES and not procedure:
                errors.append(f"{rel} : sommaire absent ({n} lignes, titre '## {SOMMAIRE_TITLE}' attendu)")
            continue
        _, linked, sections = found
        for line, slug in sections:
            if slug not in linked:
                errors.append(f"{rel}:{line} : section '#{slug}' absente du sommaire")


def check_script_refs(errors: list[str]) -> None:
    """Dans un script ou un workflow, un renvoi a une section s'ecrit
    <chemin>.md#<ancre>, lisible tel quel par l'agent ; l'ancre est encodee
    (%C3%A9) dans un fichier en ASCII. Le chemin part du dossier du script,
    a defaut de la racine du depot ; le fichier et l'ancre doivent exister."""
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(SCRIPT_SCAN_EXCLUDE_DIRS):
            continue
        if path.suffix.lower() not in SCRIPT_SUFFIXES and not rel.startswith(".githooks/"):
            continue
        text = read(path)
        if text is None:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for m in SCRIPT_MD_SECTION_RE.finditer(line):
                errors.append(f"{rel}:{i} : renvoi a une section de '{m.group(1)}' sans ancre ('<chemin>.md#<ancre>' attendu)")
            for m in SCRIPT_MD_ANCHOR_RE.finditer(line):
                md, anchor = m.group(1), unquote(m.group(2))
                target = next((c for c in (path.parent / md, ROOT / md) if c.is_file()), None)
                if target is None:
                    errors.append(f"{rel}:{i} : fichier introuvable '{md}'")
                    continue
                target_text = read(target)
                if target_text is not None and anchor not in heading_anchors(target_text):
                    errors.append(f"{rel}:{i} : ancre introuvable '{m.group(0)}'")


def tool_scope(rel: str, sources: list[str]) -> tuple[str, ...] | None:
    """Chemins qu'un fichier d'outil distribue peut lier : son dossier, ou,
    pour un agent, son fichier et agents/docs/<nom>/. None hors d'un outil."""
    for src in sources:
        if not rel.startswith(src + "/"):
            continue
        rest = rel[len(src) + 1:].split("/")
        if src == "agents":
            if rest[0] == "docs" and len(rest) > 2:
                name = rest[1]
            elif len(rest) == 1:
                name = Path(rest[0]).stem
            else:
                return None
            return (f"agents/{name}.md", f"agents/docs/{name}/")
        # Un fichier pose directement sous la source (README) n'est pas un outil.
        return (f"{src}/{rest[0]}/",) if len(rest) > 1 else None
    return None


def check_tool_links(errors: list[str]) -> None:
    """Un outil s'installe isolement (docs/CONVENTIONS.md#17-auto-suffisance-des-outils) : un lien relatif qui
    sort de son dossier mene a un fichier existant dans le depot, mais absent une
    fois l'outil installe."""
    try:
        install = load_install()
        sources = []
        for scope, pairs in install.SCOPES.items():
            hosts = install.SCOPE_AGENTS.get(scope, install.AGENTS)
            for src, _ in pairs:
                sources += sorted({src.format(agent=h) for h in hosts})
    except Exception as exc:
        errors.append(f"scripts/install.py : SCOPES inutilisable ({exc})")
        return
    for path in tracked_files():
        if path.suffix.lower() != ".md":
            continue
        rel = path.relative_to(ROOT).as_posix()
        allowed = tool_scope(rel, sources)
        if allowed is None or install.is_local_source(rel):
            continue
        text = read(path)
        if text is None:
            continue
        for line, target in markdown_links_with_lines(text):
            # Liens externes, ancres seules et placeholders {NOM} ne visent
            # aucun fichier du depot.
            if EXTERNAL_LINK_RE.match(target) or target.startswith("{"):
                continue
            link_path = target.partition("#")[0]
            resolved = (path.parent / link_path).resolve()
            try:
                dest = resolved.relative_to(ROOT).as_posix()
            except ValueError:
                dest = None
            if dest is None or not any(
                dest == a or dest.startswith(a) for a in allowed
            ):
                errors.append(
                    f"{rel}:{line} : lien '{target}' hors du dossier de l'outil, "
                    f"introuvable une fois installe (docs/CONVENTIONS.md#17-auto-suffisance-des-outils)"
                )


# References d'un outil a un autre outil du depot (docs/CONVENTIONS.md#17-auto-suffisance-des-outils).
TOOL_REFERENCE_RES = (
    re.compile(r"\{AGENT_DIR\}/(?:skills|agents)/([a-z0-9][a-z0-9-]*)"),
    re.compile(r"\b(?:skill|agent)\s+`([a-z0-9][a-z0-9-]*)`"),
)
TOOL_TEXT_SUFFIXES = {".md", ".py", ".ps1"}


def check_tool_dependencies(errors: list[str]) -> None:
    """docs/CONVENTIONS.md#17-auto-suffisance-des-outils : un outil qui s'appuie sur un autre outil du depot le
    declare dans la carte de README.md ; la carte ne declare que des
    dependances reelles, entre outils existants."""
    try:
        install = load_install()
        sources = []
        for scope, pairs in install.SCOPES.items():
            hosts = install.SCOPE_AGENTS.get(scope, install.AGENTS)
            for src, _ in pairs:
                sources += sorted({src.format(agent=h) for h in hosts})
        declared = install.declared_dependencies(read(ROOT / "README.md") or "")
    except Exception as exc:
        errors.append(f"scripts/install.py : carte des dependances inutilisable ({exc})")
        return
    tools = {p.stem for p in (ROOT / "agents").glob("*.md")}
    tools |= {p.name for p in (ROOT / "skills").glob("*/") if p.is_dir()}
    tools |= {p.name for p in (ROOT / "statuslines").glob("*/*/") if p.is_dir()}

    found: dict[tuple[str, str], str] = {}  # (outil, dependance) -> fichier:ligne
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() not in TOOL_TEXT_SUFFIXES or tool_scope(rel, sources) is None:
            continue
        owner = install.tool_of(rel)
        text = read(path)
        if text is None:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for regex in TOOL_REFERENCE_RES:
                for name in regex.findall(line):
                    if name in tools and name != owner:
                        found.setdefault((owner, name), f"{rel}:{n}")

    for (owner, name), where in sorted(found.items()):
        if name not in declared.get(owner, []):
            errors.append(
                f"{where} : '{owner}' s'appuie sur '{name}' sans le declarer dans "
                "README.md#d%C3%A9pendances-entre-outils (docs/CONVENTIONS.md#17-auto-suffisance-des-outils)"
            )
    for owner, needed in sorted(declared.items()):
        for name in [owner, *needed]:
            if name not in tools:
                errors.append(f"README.md : carte des dependances, outil inconnu '{name}'")
        for name in needed:
            if name in tools and owner in tools and (owner, name) not in found:
                errors.append(
                    f"README.md : carte des dependances, '{owner}' -> '{name}' declare "
                    f"mais aucune reference de '{owner}' a '{name}' (declaration perimee)"
                )


def check_doc_map(errors: list[str]) -> None:
    docs_dir = ROOT / DOCS_DIR
    if not docs_dir.is_dir():
        return

    doc_map = docs_dir / DOC_MAP
    if not doc_map.is_file():
        errors.append(f"{DOCS_DIR}/{DOC_MAP} manquant")
        return

    map_text = read(doc_map)
    if map_text is None:
        errors.append(f"{DOCS_DIR}/{DOC_MAP} : illisible en UTF-8")
        return

    # Documents enregistres : cibles relatives des lignes de la table, prose exclue.
    table = "\n".join(line for line in map_text.splitlines() if line.startswith("|"))
    registered: set[Path] = set()
    for target in markdown_links(table):
        if EXTERNAL_LINK_RE.match(target):
            continue
        link_path = target.split("#", 1)[0]
        if not link_path.endswith(".md"):
            continue
        registered.add((doc_map.parent / link_path).resolve())

    for doc in sorted(docs_dir.rglob("*.md")):
        rel = doc.relative_to(ROOT).as_posix()
        if doc.name == DOC_MAP:
            continue
        if doc.resolve() not in registered:
            errors.append(f"{rel} : non enregistre dans la table de {DOCS_DIR}/{DOC_MAP}")
        text = read(doc)
        if text is None:
            errors.append(f"{rel} : illisible en UTF-8")
            continue
        if not BACKLINK_RE.search(text):
            errors.append(
                f"{rel} : lien de retour absent"
                f' (attendu : "{BACKLINK_MARKER} : [{DOC_MAP}]({DOC_MAP}).")'
            )


def check_orphan_docs(errors: list[str]) -> None:
    md_files = [p for p in tracked_files() if p.suffix.lower() == ".md"]

    referenced: set[Path] = set()
    for path in md_files:
        text = read(path)
        if text is None:
            continue
        for target in markdown_links(text):
            if EXTERNAL_LINK_RE.match(target):
                continue
            link_path = target.split("#", 1)[0]
            if not link_path or not link_path.endswith(".md"):
                continue
            referenced.add((path.parent / link_path).resolve())

    for path in md_files:
        rel = path.relative_to(ROOT).as_posix()
        if rel in ORPHAN_SCAN_EXCLUDE:
            continue
        if path.resolve() not in referenced:
            errors.append(f"{rel} : aucun autre document Markdown ne le reference")


def check_entry_redirects(errors: list[str]) -> None:
    """Chaque agent hote lit son propre fichier d'entree : ce fichier doit mener
    a AGENTS.md par un lien relatif, sans quoi l'agent ne voit pas les
    instructions."""
    canonical = (ROOT / CANONICAL_INSTRUCTIONS).resolve()
    if not canonical.is_file():
        errors.append(f"{CANONICAL_INSTRUCTIONS} manquant")
        return
    for rel in ENTRY_REDIRECTS:
        path = ROOT / rel
        text = read(path)
        if text is None:
            errors.append(f"{rel} manquant ou illisible : renvoi vers {CANONICAL_INSTRUCTIONS} attendu")
            continue
        link_paths = {
            (path.parent / t.split("#", 1)[0]).resolve()
            for t in markdown_links(text)
            if not EXTERNAL_LINK_RE.match(t) and t.split("#", 1)[0]
        }
        if canonical not in link_paths:
            errors.append(f"{rel} : aucun lien relatif vers {CANONICAL_INSTRUCTIONS}")


def check_no_hardcoded_paths(errors: list[str]) -> None:
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if rel in PATH_SCAN_EXCLUDE:
            continue
        text = read(path)
        if text is None:
            if path.suffix.lower() in UTF8_REQUIRED and path.is_file():
                errors.append(f"{rel} : illisible en UTF-8")
            continue
        for pattern in LOCAL_PATH_PATTERNS:
            for match in pattern.finditer(text):
                errors.append(f"{rel} : chemin local en dur '{match.group(0)}'")


# Prefixe commun des messages d'ecart : '<chemin>[:<ligne>] : ...' ou '<chemin> manquant'.
ISSUE_PREFIX_RE = re.compile(r"^(?P<file>[\w./-]+?)(?::(?P<line>\d+))?(?= :| manquant)")


def escape(text: str, is_property: bool = False) -> str:
    """Echappement des commandes de workflow GitHub."""
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if is_property else text


def annotation(issue: str) -> str:
    """Annotation GitHub d'un ecart, rattachee a son fichier quand il en cite un."""
    props = []
    m = ISSUE_PREFIX_RE.match(issue)
    if m:
        props.append(f"file={escape(m['file'], True)}")
        if m["line"]:
            props.append(f"line={m['line']}")
    props.append("title=validate.py")
    return f"::error {','.join(props)}::{escape(issue)}"


def main() -> int:
    # Un caractere que la sortie ne sait pas coder (pictogramme du journal sur une
    # console cp1252) est echappe : l'ecart reste lisible au lieu d'une trace Python.
    sys.stdout.reconfigure(errors="backslashreplace")
    errors: list[str] = []
    check_skills(errors)
    check_agents(errors)
    check_body_size(errors)
    check_progress_tracking(errors)
    check_relative_links(errors)
    check_section_refs(errors)
    check_sommaire(errors)
    check_script_refs(errors)
    check_title_style(errors)
    check_tool_links(errors)
    check_doc_map(errors)
    check_orphan_docs(errors)
    check_entry_redirects(errors)
    check_no_hardcoded_paths(errors)
    check_inventory(errors)
    check_tool_dependencies(errors)
    check_statuslines(errors)
    check_hooks(errors)
    check_changelog(errors)
    check_placeholders(errors)
    check_local_keys(errors)
    check_scripts_and_config(errors)
    check_ci_tests(errors)

    errors = list(dict.fromkeys(errors))  # un meme ecart peut remonter de deux controles
    if errors:
        print(f"validate.py : {len(errors)} probleme(s)\n")
        for e in errors:
            print(f"  - {e}")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            for e in errors:
                print(annotation(e))
        return 1

    print("validate.py : OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
