# PREREQUIS — programmes et bibliothèques système (hors agents hôtes)

Programmes et bibliothèques **système** requis par certaines skills, par la status line `usage-session` et par
l'outillage du dépôt. Distincts des outils installés (voir [SETUP.md](SETUP.md#sommaire)) : ce sont des binaires ou des
paquets système, pas des fichiers copiés vers `{AGENT_DIR}`.

Enregistré dans la table de routage : [DOC_MAP.md](DOC_MAP.md).

La vérification des prérequis système est à proposer sur un environnement neuf ou incomplet. Python et Git sont
nécessaires à l'installation par `scripts/install.py` ; les autres prérequis ne concernent qu'une skill, une status line
ou la contribution au dépôt. Ne rien installer sans accord : d'abord **vérifier** ce qui manque, en dresser la liste,
puis demander l'accord de l'utilisateur.

Commandes ci-dessous pour **Windows** (`winget`, PowerShell). Sur un autre système, remplacer `winget` par le
gestionnaire de paquets de ce système.

## Sommaire

| Action                                                   | Section à consulter                               |
|----------------------------------------------------------|---------------------------------------------------|
| Repérer les prérequis de chaque outil                    | [Récapitulatif](#récapitulatif)                   |
| Vérifier les prérequis, puis installer ceux qui manquent | [Procédure](#procédure) — **procédure à suivre**  |
| Installer un prérequis donné                             | [Détails](#détails)                               |
| Corriger les accents d'une sortie Python dans la console | [Encodage de la console](#encodage-de-la-console) |

## Récapitulatif

| Prérequis              | Requis par                                                                                                                                                                      | Vérifier                         | Installer (Windows)                                |
|------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------|----------------------------------------------------|
| Python ≥ 3.11 (PATH)   | `scripts/install.py` (installation), `scripts/validate.py` (contribution), `clean-android-tv` (`adb_tv.py`), `pull-request` (`etat_depot.py`), `release` (`journal_version.py`) | `python --version`               | `winget install Python.Python.3.14` (dernière 3.x) |
| Git (PATH)             | clone du dépôt, `scripts/install.py` (historique des révisions), `pull-request`, `release`, hook `idea-save-actions`                                                            | `git --version`                  | `winget install Git.Git`                           |
| GitHub CLI (`gh`)      | `pull-request` (PR, nettoyage post-merge), `release` (CI, Release)                                                                                                              | `gh --version`, `gh auth status` | `winget install GitHub.cli`                        |
| Bibliothèques Python   | `scripts/validate.py`, tests du dépôt, `zizmor` (modification d'un workflow, CI)                                                                                                | `pip show <nom>`                 | voir [Bibliothèques Python](#bibliothèques-python) |
| `adb` (platform-tools) | `clean-android-tv`                                                                                                                                                              | `adb version`                    | `winget install Google.PlatformTools`              |
| ccusage (`ccusage`)    | `rapport-conso` (`rapport_conso.py`)                                                                                                                                            | `ccusage --version`              | voir [ccusage](#ccusage)                           |
| PowerShell 7 (`pwsh`)  | status line `usage-session`, hooks `read-anchor`, `idea-save-actions` et `validate-tool` (contribution au dépôt)                                                                | `pwsh --version`                 | `winget install Microsoft.PowerShell`              |
| IDE JetBrains, JDK 25  | hook optionnel `idea-save-actions` : IDE de build 263 ou ultérieur, serveur MCP activé, plugin `idea-save-actions` ; JDK 25 pour compiler ce plugin                             | `java -version`                  | voir [IDE JetBrains](#ide-jetbrains)               |

## Procédure

1. Vérifier chaque prérequis (colonne « Vérifier »). Lister ce qui manque. L'audit de `scripts/install.py` signale déjà,
   parmi les commandes `git`, `gh`, `adb`, `ccusage` et `pwsh`, celles qui sont absentes du PATH et dont dépendent les
   outils du dépôt qu'il examine. Il ne contrôle ni la version de Python, ni l'authentification de `gh`, ni les
   bibliothèques Python.
2. Demander l'accord avant toute installation. Ne jamais réinstaller un prérequis présent.
3. Après l'installation d'un binaire (Python, Git, adb, ccusage, gh, pwsh) : rouvrir le terminal pour rafraîchir le
   PATH, puis revérifier.

## Détails

### Python

La version 3.11 est le minimum pris en charge : c'est celle que teste la CI ; la dernière version 3.x convient.
L'identifiant winget contient le numéro de version : lancer `winget search Python.Python` pour trouver la version
mineure la plus récente, ou, à défaut, employer `Python.Python.3.14`. Cocher `Add python.exe to PATH` en cas
d'installation manuelle : les scripts requièrent que `python` soit accessible sans chemin absolu.

### Git

`scripts/install.py` lit l'historique git du dépôt pour reconnaître un fichier installé qui reproduit la version du
dépôt telle qu'elle était à une révision antérieure : ce fichier est alors classé `obsolete` et remplacé sans
sauvegarde. Si `git` est absent du PATH, ou si le dépôt provient d'une archive dépourvue du dossier `.git`, cette
reconnaissance est impossible : un tel fichier est classé `conflit`, sauvegardé, puis remplacé. L'historique sert aussi
à reconnaître un outil retiré du dépôt : sans l'historique, cet outil reste en place. Obtenir le dépôt par `git clone`,
non par téléchargement d'une archive ZIP.

### Bibliothèques Python

```powershell
pip install -r requirements-dev.txt
```

Les versions sont épinglées dans [requirements-dev.txt](../requirements-dev.txt), que la CI installe à l'identique et
que Dependabot tient à jour.

| Bibliothèque   | Usage                                                                                                                                                     |
|----------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| `pyyaml`       | `scripts/validate.py` — lecture stricte du front-matter. Requis pour **contribuer** à ce dépôt, pas pour utiliser les outils installés                    |
| `pytest`       | Exécution des tests de `tests/`. Requis pour **contribuer** à ce dépôt, pas pour utiliser les outils installés                                            |
| `pytest-xdist` | Répartition des tests entre plusieurs processus, activée par `pytest.ini`. Requis avec `pytest`                                                           |
| `zizmor`       | Analyse de sécurité des workflows de `.github/workflows/`, lancée par la CI. Requis pour **modifier un workflow**, pas pour utiliser les outils installés |

### adb (platform-tools)

`winget install Google.PlatformTools` dépose `platform-tools` sous `%LOCALAPPDATA%\Microsoft\WinGet\Packages\` et ajoute
ce dossier au PATH. Aucun alias n'est créé dans `WinGet\Links` : un terminal ouvert avant l'installation ne voit pas
`adb` et doit être rouvert.

**Un seul adb sur le PATH.** Une installation manuelle antérieure de `platform-tools` laisse un second binaire, souvent
d'une version différente, ce qui provoque une erreur de correspondance entre client et serveur adb. Contrôler avec
`where.exe adb` et retirer l'entrée surnuméraire.

### ccusage

ccusage s'installe par npm, qui requiert Node.js (`winget install OpenJS.NodeJS.LTS`), avec la commande suivante :

```bash
npm install -g ccusage
```

Pour mettre ccusage à jour, désigner la version par son numéro exact, après lecture de ses notes de version
(<https://github.com/ccusage/ccusage/releases>) : `npm install -g ccusage@<version>`. La télémétrie de ccusage, envoi
quotidien de données anonymes de mesure d'audience, est active par défaut ; `ccusage telemetry disable` la désactive
durablement, ce que la skill `rapport-conso` fait à sa première exécution.

### GitHub CLI

Après l'installation, `gh` doit être authentifié auprès de GitHub : `gh auth status` le vérifie. La commande
`gh auth login`, interactive, est lancée par l'utilisateur lui-même : un agent ne peut pas l'exécuter à la place de
l'utilisateur. Le commit seul, sans push ni PR, n'exige pas `gh`.

### PowerShell 7

Requis par la status line [`usage-session`](../statuslines/claude/usage-session/STATUSLINE.md), par les hooks
[`read-anchor`](../hooks/read-anchor/HOOK.md) et [`idea-save-actions`](../hooks/idea-save-actions/HOOK.md), et par le
hook [`validate-tool`](../hooks/validate-tool/HOOK.md), qui ne s'active que dans une session ouverte sur ce dépôt.
Windows PowerShell 5.1 (`powershell`), intégré à Windows, ne remplace pas PowerShell 7.

### IDE JetBrains

Requis par le seul hook optionnel [`idea-save-actions`](../hooks/idea-save-actions/HOOK.md#installation) : un IDE
JetBrains de build 263 ou ultérieur (IntelliJ IDEA 2026.3, par exemple), dont le serveur MCP intégré est activé, et le
plugin `idea-save-actions` compilé depuis `ide-plugins/idea-save-actions/` par `gradlew buildPlugin`, qui exige un JDK
25 (`winget install EclipseAdoptium.Temurin.25.JDK`). La procédure figure dans le `HOOK.md` du hook.

## Encodage de la console

La console PowerShell corrompt les accents en sortie Python. Avant de lancer un script qui écrit de l'UTF-8 sur la
console :

```powershell
$env:PYTHONIOENCODING="utf-8"; $env:PYTHONUTF8="1"
```

À défaut, écrire la sortie dans un fichier UTF-8.
