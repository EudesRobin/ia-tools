# SETUP — installer ou mettre à jour les outils

Procédure d'installation et de mise à jour des outils de ce dépôt pour chaque agent hôte : Claude Code et Copilot CLI.
**Le dépôt est la source de vérité** : un outil n'admet aucune personnalisation hors des placeholders, et une édition
locale est sauvegardée, puis remplacée par la version du dépôt ([§2](#2-procédure-dinstallation)).

Enregistré dans la table de routage : [DOC_MAP.md](DOC_MAP.md).

> **Prérequis système** (Python ≥ 3.11, Git, `adb`, PowerShell, bibliothèque
> `pyyaml`) — dépendances logicielles que requièrent certaines skills,
> la status line `usage-session` et l'outillage du dépôt : voir
> [PREREQUIS.md](PREREQUIS.md). Python et Git sont nécessaires à
> l'installation décrite ci-dessous ; les autres ne concernent qu'une skill, une
> status line ou la contribution au dépôt.

## Sommaire

| Action                                                      | Section à consulter                                                                |
|-------------------------------------------------------------|------------------------------------------------------------------------------------|
| Identifier les agents hôtes, les cibles et les placeholders | [§1 Agents hôtes, cibles et placeholders](#1-agents-hôtes-cibles-et-placeholders)  |
| Installer ou mettre à jour les outils                       | [§2 Procédure d'installation](#2-procédure-dinstallation) — **procédure à suivre** |
| Installer une skill                                         | [§3 Skills](#3-skills)                                                             |
| Installer un agent                                          | [§4 Agents](#4-agents)                                                             |
| Installer et enregistrer un hook                            | [§5 Hooks](#5-hooks)                                                               |
| Installer et enregistrer une status line                    | [§6 Status lines](#6-status-lines)                                                 |
| Vérifier l'installation                                     | [§7 Après installation](#7-après-installation)                                     |
| Renseigner les paramètres utilisateur d'un outil            | [§8 Paramètres utilisateur](#8-paramètres-utilisateur)                             |

## 1. Agents hôtes, cibles et placeholders

### Agents hôtes

Seuls Claude Code et Copilot CLI sont pris en charge. Les intégrations aux IDE ne le sont pas : certaines lisent aussi
`~/.claude` ou `~/.copilot`, mais la procédure ne repose pas sur ce comportement.

| Agent hôte  | Option    | `{AGENT_DIR}` | Nom d'un agent installé                             |
|-------------|-----------|---------------|-----------------------------------------------------|
| Claude Code | `claude`  | `~/.claude`   | `<nom>.md`                                          |
| Copilot CLI | `copilot` | `~/.copilot`  | `<nom>.agent.md` — extension exigée par Copilot CLI |

Sous Windows, `~` désigne `C:\Users\<utilisateur>`.

### Cibles

La cible d'un outil est l'emplacement, sous `{AGENT_DIR}`, où l'installation écrit cet outil ; les fichiers situés à cet
emplacement sont les fichiers installés, que l'installation compare à la version du dépôt
([§2](#2-procédure-dinstallation)). L'enregistrement d'un hook ou d'une status line, indiqué après le signe `+`,
n'appartient pas à la cible : il est traité aux [§5](#5-hooks) et [§6](#6-status-lines).

| Type              | Source du dépôt             | Cible                                                                                                                            |
|-------------------|-----------------------------|----------------------------------------------------------------------------------------------------------------------------------|
| Skill             | `skills/<nom>/`             | `{AGENT_DIR}/skills/<nom>/`                                                                                                      |
| Agent             | `agents/<nom>.md`           | `{AGENT_DIR}/agents/<nom>.md`, ou `<nom>.agent.md` pour Copilot CLI                                                              |
| Documents d'agent | `agents/docs/<nom>/`        | `{AGENT_DIR}/agents/docs/<nom>/`                                                                                                 |
| Hook              | `hooks/<nom>/`              | `{AGENT_DIR}/hooks/<nom>/` + entrée mergée dans `~/.claude/settings.json` ou dans `~/.copilot/hooks/<nom>.json` ([§5](#5-hooks)) |
| Status line       | `statuslines/claude/<nom>/` | `~/.claude/statuslines/<nom>/` + clé `statusLine` de `~/.claude/settings.json` ([§6](#6-status-lines)) ; Claude Code seul        |

Le front-matter des skills et des agents est commun aux deux agents hôtes : Copilot CLI fait correspondre les noms des
outils intégrés de Claude Code aux siens et ignore `allowed-tools`. Seul le nom du fichier d'agent diffère.

**Non distribué.** `docs/`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `scripts/`, `tests/`, `examples/`, `.claude/`,
`.github/`, `hooks/README.md` et `hooks/validate-tool/` régissent le dépôt lui-même ou s'adressent à son lecteur, et ne
sont jamais copiés vers `{AGENT_DIR}`. Le hook `validate-tool` est délibérément **local au dépôt** — voir
[hooks/validate-tool/HOOK.md](../hooks/validate-tool/HOOK.md). Les templates
[examples/instructions-globales.md](../examples/instructions-globales.md) et
[examples/fichiers-de-parametres.md](../examples/fichiers-de-parametres.md) sont indicatifs : ils se reprennent à la
main dans les instructions globales et dans le fichier de paramètres de l'agent hôte ([§7](#7-après-installation)).

### Placeholders substitués à l'installation

La substitution des placeholders est la **seule** différence légitime entre le contenu d'un fichier du dépôt et celui du
fichier installé. Le dépôt contient des placeholders `{NOM_VARIABLE}` que l'installation remplace par la valeur propre à
l'agent hôte visé.

| Placeholder    | Valeur                                                                                                                                          |
|----------------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| `{AGENT_DIR}`  | `~/.claude` pour Claude Code, `~/.copilot` pour Copilot CLI ; le chemin absolu de la racine que vise `--target`, quand cette option est fournie |
| `{AGENT_HOTE}` | `claude` pour Claude Code, `copilot` pour Copilot CLI, selon l'agent hôte pour lequel le fichier est installé                                   |

Tout placeholder ajouté se déclare dans la fonction `variables()` de `scripts/install.py`, sans quoi il n'est pas
substitué. La forme `<...>` désigne une valeur renseignée à l'exécution et n'est jamais substituée.

## 2. Procédure d'installation

L'installation est menée par **`scripts/install.py`**. Ne pas la reproduire à la main, ne pas écrire de comparaison ad
hoc et ne pas lire le contenu des fichiers comparés : le script substitue les placeholders, compare chaque fichier du
dépôt au fichier installé, classe les écarts, écrit ce que l'utilisateur a confirmé et vérifie ses écritures, pour
chaque agent hôte. La session lance l'audit, transmet son résumé, recueille l'accord de l'utilisateur et lance
l'écriture ([ci-dessous](#rôle-de-la-session)).

```powershell
python scripts/install.py                          # audit : résumé court, n'écrit rien
python scripts/install.py apply --all              # écrit tous les outils, éditions locales comprises
python scripts/install.py apply --confirm <id>,... # n'écrit que ces outils
python scripts/install.py --scope skills,agents --agent copilot
python scripts/install.py apply --all --tool clean-android-tv
```

Le périmètre par défaut est `skills,agents,hooks,statusline`, tous outils compris, pour les agents hôtes
`claude,copilot`. Le périmètre `statusline` n'est examiné que pour Claude Code, seul agent hôte doté de status lines.
`--agent` restreint l'installation aux agents hôtes nommés. `--tool` restreint l'examen et l'écriture aux outils nommés,
séparés par des virgules, et à celles de leurs dépendances qui relèvent du périmètre examiné. Ces dépendances sont
déclarées dans la carte de [README.md](../README.md#dépendances-entre-outils)
([CONVENTIONS.md §1.7](CONVENTIONS.md#17-auto-suffisance-des-outils)) ; le script signale chaque dépendance ainsi
ajoutée. `--target` permet de viser une autre racine que `~/.claude` ou `~/.copilot` et n'est admis qu'avec un seul
agent hôte. Une racine dont le chemin contient une espace oblige à appeler les scripts embarqués par un chemin entre
guillemets, forme que ne couvre plus la règle `allowed-tools` de leur skill
([CONVENTIONS.md §2.4](CONVENTIONS.md#24-fichiers-embarqués)). `--json` produit la même sortie au format JSON. Les
options `--apply`, `--outil` et `--diff` sont retirées depuis la version 2.0.0 : le script les refuse et indique ce qui
en tient lieu.

**Chaque agent hôte est traité séparément.** Le classement et les écritures sont propres à chacun.

**Le dépôt l'emporte.** Un outil n'admet aucune personnalisation hors des placeholders. `apply` traite un outil d'un
bloc : il écrit ses fichiers `absent` et `obsolete`, ainsi que ses fichiers en `conflit`, et supprime ses fichiers en
`local seul` ; la version locale d'un fichier remplacé ou supprimé est d'abord sauvegardée. Un outil `retire` est
supprimé de la même façon. Une skill ou un agent créé par l'utilisateur sous le nom d'un outil du dépôt est traité comme
un fichier en `conflit` : sauvegardé, puis remplacé. Pour épargner un outil, lancer `apply --confirm` avec les seuls
identifiants des autres outils ; l'outil épargné reste signalé à chaque audit.

### Classes d'écarts

| Classe       | Définition                                                                                                                                                             | Action d'`apply`                                                                         |
|--------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| `identique`  | le fichier du dépôt, placeholders substitués, et le fichier installé ne diffèrent pas                                                                                  | rien                                                                                     |
| `absent`     | le fichier installé n'existe pas                                                                                                                                       | l'écrit, avec `--all` ou l'identifiant de l'outil                                        |
| `obsolete`   | le fichier installé est une révision antérieure du dépôt, ou une copie manuelle dont les placeholders n'ont pas été substitués : installation intacte devenue obsolète | la remplace, avec `--all` ou l'identifiant de l'outil                                    |
| `conflit`    | l'écart ne s'explique ni par les placeholders ni par une révision : **édition locale manuelle**, ou outil de l'utilisateur portant le nom d'un outil du dépôt          | sauvegarde la version locale, puis la remplace, avec `--all` ou l'identifiant de l'outil |
| `local seul` | fichier présent seulement en local, dans le dossier d'un outil du dépôt ; les outils étrangers au dépôt ne sont pas examinés                                           | sauvegarde le fichier, puis le supprime, avec `--all` ou l'identifiant de l'outil        |
| `retire`     | outil supprimé ou renommé dans le dépôt, encore présent en local, dont chaque fichier est une révision antérieure du dépôt, placeholders substitués                    | sauvegarde ses fichiers, puis les supprime, avec `--all` ou l'identifiant de l'outil     |

La version locale d'un fichier en `conflit` ou en `local seul`, ou celle d'un outil `retire`, est sauvegardée, sous le
même chemin relatif, dans `{AGENT_DIR}/.ia-tools-backup/<horodatage>/`, avant d'être remplacée ou supprimée ; ce dossier
n'est jamais examiné. Une sauvegarde impossible laisse le fichier installé intact et figure parmi les échecs d'écriture.
Les dossiers devenus vides sont supprimés.

Un outil retiré dont un fichier installé ne correspond à aucune révision du dépôt — édition locale, ou outil désormais
fourni par un autre dépôt — est laissé en place et signalé pour information. La reconnaissance d'un outil retiré exige
l'historique git du dépôt ([PREREQUIS.md](PREREQUIS.md#git)) ; `--tool` n'examine aucun outil retiré.

### Rapport du script

- **Validation préalable.** Le script lance `scripts/validate.py` avant tout examen. Si la validation échoue, `apply`
  n'écrit rien. Une anomalie d'environnement (`pyyaml` absent) est signalée sans bloquer l'installation.
- **Résumé court**, sans contenu de fichier : une ligne par agent hôte, qui compte ses outils par état — `a_jour`,
  `a_installer`, `a_mettre_a_jour`, `retire`, `conflit`, `illisible`, `optionnel`, puis `installe`, `mis_a_jour`,
  `supprime` ou `echec` après `apply` —, puis une ligne par outil à traiter, sous un identifiant court, avec le nombre
  de fichiers concernés. Chaque fichier en `conflit` y est nommé, sur une ligne qui annonce sa sauvegarde et son
  remplacement ; chaque fichier à supprimer, ou le dossier d'un outil `retire`, sur une ligne qui annonce sa sauvegarde
  et sa suppression. Une section propose l'enregistrement de chaque hook distribué absent ou périmé, sous son propre
  identifiant, inclus dans `--all` ([§5](#5-hooks)) ; une autre, chaque hook optionnel non installé, sous un
  identifiant, jamais inclus dans `--all` ([§5](#5-hooks)) ; une autre, l'ajout des clés de paramètres utilisateur
  absentes, sous un seul identifiant, inclus dans `--all` ([§8](#8-paramètres-utilisateur)) ; une dernière,
  l'enregistrement de la clé `statusLine`, sous un identifiant par status line ([§6](#6-status-lines)). Suivent, pour
  information, les fichiers illisibles, le fichier de paramètres utilisateur illisible, les fichiers d'enregistrement de
  hook illisibles, les outils retirés laissés en place, les échecs d'écriture, l'indisponibilité de l'historique git et
  les prérequis système absents du PATH pour les outils examinés, puis la commande `apply` à lancer.
- **Identifiants sans état stocké.** Un identifiant est tiré de l'état examiné : il change dès que l'un des fichiers
  installés de l'outil est modifié. `apply` refait l'audit et refuse tout identifiant inconnu ou périmé, sans rien
  écrire.
- **Écritures vérifiées.** Chaque fichier écrit par `apply` est relu et comparé à la version du dépôt, placeholders
  substitués. Une écriture impossible, ou un fichier relu qui diffère, classe l'outil en `echec`, sans interrompre le
  traitement des autres outils. `apply` refait ensuite l'audit et affiche ce qui reste.
- **Version installée.** Après une installation complète pour un agent hôte, `apply` enregistre la version des outils
  dans `version-ia-tools.json`, que d'autres programmes peuvent lire ; ce fichier est placé à côté du fichier de
  paramètres utilisateur ([§8](#8-paramètres-utilisateur)) :

  ```json
  {
    "claude": {"version": "3.0.1", "additional_unpublished_changes": false},
    "copilot": {"version": "3.0.0", "additional_unpublished_changes": false}
  }
  ```

  `version` reprend la version publiée la plus récente de [CHANGELOG.md](../CHANGELOG.md) ;
  `additional_unpublished_changes` vaut `true` quand la section `[Non publié]` de ce journal contient des changements,
  installés en plus de cette version. Une installation est complète quand `apply` est lancé sans `--tool`, `--scope` ni
  `--target`, ne rencontre aucun échec, ni aucun fichier ou enregistrement de hook illisible, et ne laisse aucun outil
  ni hook non optionnel à traiter : un outil optionnel non installé et la clé `statusLine` en attente n'empêchent pas
  l'enregistrement. Sinon, la valeur précédente, qui désigne la dernière installation complète, est conservée ; `audit`
  n'écrit rien. Une version introuvable dans le journal, ou une écriture impossible, compte parmi les échecs. La sortie
  texte affiche la version enregistrée ; avec `--json`, la clé `version_enregistree` de chaque agent hôte contient
  l'objet écrit, ou `null`.

Code de sortie : `0` si la validation n'est pas en échec — une validation impossible en raison d'une anomalie
d'environnement ne compte pas comme un échec — et qu'aucun conflit ni échec d'écriture ou d'enregistrement de la version
ne reste pour aucun agent hôte, `1` sinon. Un prérequis absent ou un historique git indisponible n'influe pas sur ce
code.

### Rôle de la session

L'agent conduit l'installation en trois temps, décrits dans
[AGENTS.md](../AGENTS.md#arrêt--installation-ou-mise-à-jour-des-outils-locaux) : audit, accord de l'utilisateur, puis
`apply`. Les points suivants précisent cette procédure :

- **Périmètre par défaut.** Une demande qui ne précise ni le périmètre ni les agents hôtes (« mets à jour mes outils »)
  prend les valeurs par défaut du script.
- **Conflits et suppressions.** Le résumé nomme chaque fichier en conflit, dont la version locale sera sauvegardée, puis
  remplacée, chaque fichier qui sera sauvegardé, puis supprimé, et chaque fichier d'enregistrement de hook qui sera
  sauvegardé, puis complété.
- **Audit unique.** `apply` refait lui-même l'audit : ne pas relancer l'audit avant l'écriture.
- **Récapitulatif.** Une fois `apply` terminé, récapituler par agent hôte, en reprenant le résumé qu'affiche `apply`.
- **Aucune action.** Un audit dont le code de sortie vaut `0` et qui n'affiche aucune action clôt la procédure : il n'y
  a rien à confirmer ni à écrire.

## 3. Skills

`--scope skills` parcourt chaque dossier **fichier par fichier**, pas seulement `SKILL.md` : un fichier embarqué présent
uniquement dans le dépôt est classé `absent` et ajouté par `apply` ; un fichier présent uniquement dans la cible d'une
skill du dépôt est classé `local seul`, sauvegardé, puis supprimé par `apply` ([§2](#2-procédure-dinstallation)). Les
skills étrangères au dépôt — celles de l'utilisateur, ou celles que l'agent hôte synchronise lui-même — ne sont pas
examinées.

La conformité du front-matter — `name` identique au nom du dossier — relève de `scripts/validate.py`, que
`scripts/install.py` lance avant tout examen ([§2](#2-procédure-dinstallation)).

## 4. Agents

`--scope agents` couvre ensemble `agents/<nom>.md` et `agents/docs/<nom>/`. Pour Copilot CLI, le fichier d'agent est
installé sous le nom `<nom>.agent.md` ; ses documents de référence gardent leur nom. Une édition locale d'un fichier
d'agent, de ses champs `tools` ou `model` par exemple, est remplacée comme toute autre par la version du dépôt
([§2](#2-procédure-dinstallation)) ; elle reste lisible dans la sauvegarde.

## 5. Hooks

### Copie et enregistrement

Un hook distribué s'installe en deux temps : la copie du script, puis l'enregistrement du hook. `scripts/install.py`
mène les deux.

- Scripts : copiés dans `{AGENT_DIR}/hooks/<nom>/` ([§2](#2-procédure-dinstallation)).
- Enregistrement, propre à chaque agent hôte :
    - Claude Code : clé `hooks` du fichier de paramètres `~/.claude/settings.json`. **Ne jamais écraser
      `~/.claude/settings.json` en bloc** : n'y merger que les entrées de hook concernées.
    - Copilot CLI : fichier d'enregistrement dédié `~/.copilot/hooks/<nom>.json`. Copilot CLI admet aussi une clé
      `hooks` dans `~/.copilot/settings.json`, son fichier de paramètres ; le dépôt retient le fichier d'enregistrement,
      qui laisse `~/.copilot/settings.json` intact. Un fichier d'enregistrement déjà présent n'est pas écrasé non plus :
      n'y merger que les entrées de hook concernées.

L'entrée de chaque hook est déclarée dans `DISTRIBUTED_HOOKS` de `scripts/install.py` : événement, nom d'outil intégré
filtré, filtre `if` propre à Claude Code, délai. `install.py` lit le fichier d'enregistrement et attribue à chaque hook
l'un des états `enregistre` (l'entrée attendue est présente et seule à désigner le hook), `absent`, `perime` (une entrée
désigne le script du hook mais diffère de l'entrée attendue) ou `illisible` (JSON invalide ou clé `hooks` mal formée).
Pour les états `absent` et `perime`, l'audit propose une action sous son propre identifiant, **incluse dans `--all`**.
`apply` installe alors le hook, sauvegarde le fichier d'enregistrement dans
`{AGENT_DIR}/.ia-tools-backup/<horodatage>/`, retire les entrées qui désignent déjà le script du hook, ajoute l'entrée
attendue à la fin de son événement, puis relit le fichier. Les autres clés et les autres entrées sont conservées dans
leur ordre ; le reformatage du fichier, indenté de deux espaces, est la seule autre modification. Un fichier `illisible`
n'est jamais écrit : il est signalé pour information. Un fichier absent est créé.

### Commande enregistrée

Le hook est enregistré pour les deux agents hôtes sous le même événement et le même matcher, au format de Claude Code
(`PreToolUse`, `Read` ou `Bash|PowerShell`) ; sous l'événement `PreToolUse`, Copilot CLI applique la sémantique de
filtre de Claude Code. Pour Claude Code, la commande enregistrée lance le script par son chemin absolu, écrit avec des
slashs (`C:/chemin/vers/script.ps1`), avec l'interpréteur `pwsh` (PowerShell 7) et les options
`-NoProfile -NonInteractive -ExecutionPolicy Bypass -File` ([§6](#6-status-lines)) : Claude Code passe la commande à
Git Bash quand Git Bash est installé, et Git Bash traite l'antislash comme un caractère d'échappement ; Windows accepte
le slash comme séparateur. Pour Copilot CLI, qui lance ses hooks par PowerShell, l'entrée ne contient que la clé
`powershell` : cette clé lance le script par l'opérateur `&`, dans la session PowerShell de l'agent hôte, sans démarrer
d'interpréteur supplémentaire, et le désigne par son chemin absolu, écrit avec des antislashs, séparateur natif de
Windows. Dans le fichier JSON, chaque antislash est doublé (`C:\\chemin\\vers\\script.ps1`) : `install.py` double ces
antislashs en écrivant le fichier ; une entrée écrite à la main doit aussi les doubler.

### Hook optionnel

Un hook déclaré **optionnel** (clé `optional` de `DISTRIBUTED_HOOKS`) ne s'installe que sur demande explicite de
l'utilisateur ; c'est le cas de `idea-save-actions`, qui requiert un IDE JetBrains et le plugin `idea-save-actions`.
Tant que ni ses fichiers ni son enregistrement ne sont présents pour un agent hôte, il est à l'état `optionnel` :
l'audit le signale dans une section à part, sous un identifiant, sans en faire une anomalie, et `apply --all` l'ignore,
sauf s'il est nommé par `--tool`. `apply --confirm <id>` copie ses fichiers et l'enregistre. Une fois installé, il est
examiné et mis à jour comme tout autre hook, `--all` compris.

### Hook retiré ou local au dépôt

Un hook retiré du dépôt voit ses fichiers supprimés comme ceux de tout outil retiré ([§2](#2-procédure-dinstallation)),
mais pas son enregistrement, à retirer à la main.

Le hook `validate-tool` est local au dépôt ([§1](#1-agents-hôtes-cibles-et-placeholders)) : il n'est ni copié ni
enregistré par `scripts/install.py`.

## 6. Status lines

Chaque status line est propre à un agent hôte, nommé dans son chemin source : `statuslines/claude/<nom>/` pour Claude
Code, seul agent hôte concerné aujourd'hui. Elle s'installe en deux temps : la copie du script, puis l'enregistrement de
la clé `statusLine`.

- Script : copié dans `~/.claude/statuslines/<nom>/` par `scripts/install.py` ([§2](#2-procédure-dinstallation)). Le
  dossier `claude/` de la source n'est pas repris dans la cible : celle-ci, sous `~/.claude/`, est déjà propre à Claude
  Code.
- Enregistrement : clé `statusLine` de `~/.claude/settings.json`. `scripts/install.py` lit la clé et lui attribue l'un
  des états `enregistree` (elle désigne une status line du dépôt), `perimee` (la clé lance une status line du dépôt par
  `powershell` au lieu de `pwsh`), `absente`, `autre` (elle désigne un autre script) ou `illisible` (JSON invalide).
  Pour les états `absente` et `autre`, l'audit propose une action par status line du dépôt, chacune sous son propre
  identifiant ; pour l'état `perimee`, il propose le remplacement de la clé. **`--all` n'inclut jamais ces actions** :
  seul `apply --confirm <id>`, sur accord explicite de l'utilisateur, en exécute une, et une demande qui prescrit
  `apply --all` ne vaut pas cet accord. Une fois l'identifiant confirmé, `apply` installe la status line, sauvegarde
  `settings.json` dans `{AGENT_DIR}/.ia-tools-backup/<horodatage>/`, puis n'écrit dans `settings.json` que la clé
  `statusLine`, en conservant les autres clés et leur ordre, et relit le fichier ; le reformatage du fichier, indenté de
  deux espaces, est la seule autre modification. Un fichier `illisible` n'est jamais écrit. L'état de cette clé n'influe
  pas sur le code de sortie.

La commande du fragment a la forme suivante :

```text
pwsh -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "<chemin absolu du script installé, avec des slashs>"
```

L'interpréteur est `pwsh` (PowerShell 7). `-ExecutionPolicy Bypass` fait admettre le script quelle que soit la stratégie
d'exécution du poste. Une mise à jour du script ne demande aucune modification de la clé.

## 7. Après installation

- Skills et agents : le `name` apparaît dans la liste des outils à la **prochaine session** de l'agent hôte, pas
  immédiatement. Vérifier sa présence dans chaque agent hôte : liste des skills et des agents d'une session Claude
  Code ; commandes `/skills` et `/agent` de Copilot CLI.
- Hooks : tester le déclenchement réel dans une nouvelle session. La présence du script et de son enregistrement ne
  prouve pas que le hook fonctionne.
- Instructions globales : un outil peut requérir une consigne dans les instructions globales de l'agent hôte, comme le
  hook `read-anchor`, qui n'agit que si l'agent hôte transmet l'ancre d'un lien à l'outil de lecture. Le `HOOK.md` ou le
  `SKILL.md` de l'outil donne cette consigne ; le template indicatif
  [examples/instructions-globales.md](../examples/instructions-globales.md) la réunit avec d'autres règles d'usage
  général, à reprendre à la main dans `~/.claude/CLAUDE.md` ou `~/.copilot/copilot-instructions.md`.
- Fichier de paramètres : le template indicatif
  [examples/fichiers-de-parametres.md](../examples/fichiers-de-parametres.md) propose, pour chaque agent hôte, des
  réglages à merger clé par clé dans `~/.claude/settings.json` ou `~/.copilot/settings.json` : le retrait de
  l'attribution d'IA, par la clé `attribution` à `false` pour Claude Code et par la clé `includeCoAuthoredBy` à `false`
  pour Copilot CLI, puis des préférences données en exemple. Le template d'instructions globales n'énonce aucune règle
  sur cette attribution : sans ce réglage, l'agent hôte ajoute la sienne par défaut.
- Status line : elle s'affiche au rafraîchissement suivant de la barre d'état, sans redémarrage. Vérifier qu'elle
  apparaît et que ses valeurs sont renseignées.

## 8. Paramètres utilisateur

Un outil qui a besoin d'une valeur spécifique à l'utilisateur la lit dans un fichier commun à Claude Code et à Copilot
CLI ([CONVENTIONS.md §1.11](CONVENTIONS.md#111-paramètres-utilisateur)) :

```text
~/ia-tools-config/local-config.json
```

Ce fichier est un objet JSON de paires clé-valeur. À chaque installation ou mise à jour, `scripts/install.py` vérifie la
seule présence des clés que déclarent les outils examinés, dans la section « Paramètres utilisateur » de leur
documentation. L'audit nomme chaque clé absente, avec l'outil qui la lit et le format attendu, sans jamais afficher de
valeur ; `apply --all`, ou `--confirm` avec l'identifiant du bloc « parametres utilisateur a initialiser », crée le
fichier au besoin et y ajoute chaque clé absente avec une valeur provisoire de la forme suivante :

```json
{
  "<outil>.<clé>": "<a renseigner : format attendu>"
}
```

Les clés déjà présentes ne sont pas modifiées, et un fichier illisible est signalé puis laissé intact. L'utilisateur
remplace ensuite chaque valeur provisoire par sa valeur ; tant qu'il ne l'a pas fait, le script de l'outil refuse la
valeur provisoire comme invalide et rappelle la clé et le format attendu.

Seul le script de l'outil lit ce fichier ; l'agent ne l'ouvre jamais. Pour Claude Code, une règle de refus dans
`~/.claude/settings.json` interdit en outre cet accès aux outils intégrés qui lisent ou écrivent des fichiers ; elle ne
couvre pas une commande shell. N'y merger que la clé `permissions.deny`, sans écraser le fichier :

```json
{
  "permissions": {
    "deny": [
      "Read(~/ia-tools-config/**)",
      "Edit(~/ia-tools-config/**)"
    ]
  }
}
```

Copilot CLI n'offre pas de règle équivalente : seule l'interdiction écrite dans chaque outil s'applique.
