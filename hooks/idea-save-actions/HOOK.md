# Hook — `idea-save-actions`

Applique les *Actions on Save* d'un IDE JetBrains aux fichiers d'un commit git
lancé par l'agent, sous Claude Code comme sous Copilot CLI. Il se déclenche sur
l'événement **`PreToolUse`** des outils d'exécution de commandes, `Bash` et
`PowerShell`, quand la commande appelle `git commit` ou `git -C <dossier>
commit`.

Sans ce hook, un fichier écrit par l'agent part dans le commit sans les *Actions on Save* que l'IDE applique à un
enregistrement explicite : mise en
forme du code, optimisation des imports, réarrangement du code, etc. Avec lui,
l'IDE qui a le projet ouvert applique, avant le commit, toutes les *Actions on
Save* activées dans ce projet, quelles qu'elles soient.

Ce hook est **optionnel** : il requiert un IDE JetBrains et le plugin `idea-save-actions`,
et ne s'installe que sur demande explicite.

## Sommaire

| Action                                               | Section à consulter                                    |
|------------------------------------------------------|--------------------------------------------------------|
| Comprendre le comportement du hook et ses exclusions | [Fonctionnement](#fonctionnement)                      |
| Installer le plugin de l'IDE, puis le hook           | [Installation](#installation) — **procédure à suivre** |
| Modifier les réglages du script                      | [Configuration](#configuration)                        |
| Connaître les modes de défaillance                   | [Limites](#limites)                                    |

## Fonctionnement

- Reçoit la commande avant son exécution et y cherche un appel `git … commit`,
  y compris dans une commande composée (`&&`, `;`, `|`) et après les options
  globales de git (`-C <dossier>`, `-c <clé>=<valeur>`). Toute autre commande
  est laissée intacte, sans sortie.
- Détermine le dépôt — dossier `cwd` du payload, puis chaque `-C` — et les
  fichiers du commit : les fichiers indexés, ajoutés ou modifiés, auxquels
  s'ajoutent les fichiers suivis modifiés hors de l'index quand la commande
  comporte `-a` ou `--all`, ou ceux des chemins qu'elle nomme. Les fichiers
  supprimés sont ignorés.
- Joint l'IDE par son **serveur MCP intégré**, complété par le plugin
  `idea-save-actions` (voir [Installation](#installation)), **sans supposer de
  port** :
    1. il liste les processus des IDE JetBrains en cours d'exécution, puis les
       ports TCP sur lesquels ils écoutent ;
    2. il ouvre une session MCP (*Streamable HTTP*, chemin `/stream`) sur chacun
       de ces ports et ne retient que les serveurs MCP qui exposent les deux
       outils du plugin ; un port d'une autre nature échoue à la poignée de main
       et est écarté ;
    3. il demande à chaque serveur retenu, par l'outil `ia_tools_find_project`, si
       le dépôt appartient à un projet ouvert dans cette instance de l'IDE, et
       retient le projet le plus spécifique, c'est-à-dire celui dont le dossier
       de base est le plus profond ; chaque appel transmet aussi la racine du
       dépôt dans le paramètre `projectPath` : le serveur MCP l'exige quand
       plusieurs projets sont ouverts, et refuse l'appel quand ce chemin
       n'appartient à aucun de ces projets ;
    4. il demande au **seul** serveur dont le projet a été retenu, par l'outil
       `ia_tools_run_actions_on_save`, d'appliquer les *Actions on Save* aux
       fichiers du commit, puis d'écrire ces fichiers sur le disque. Aucun autre
       serveur ne reçoit cette demande.
- Remet dans l'index, par `git add`, les fichiers entièrement indexés que l'IDE
  a modifiés : le commit contient alors leur version mise en forme. Un fichier
  partiellement indexé, qui comporte aussi une modification hors de l'index, est
  laissé en l'état et signalé.
- Ajoute à la session une **note**, sans jamais bloquer le commit, quand aucun
  IDE ne tourne, quand aucun serveur MCP n'expose les outils du plugin, quand le dépôt
  n'est ouvert dans aucun IDE joignable, quand les *Actions on Save* échouent,
  ou pour indiquer les fichiers modifiés et remis dans l'index. Le paramètre
  `-Agent`, fixé par l'enregistrement, choisit la forme de la note :

  | Agent hôte  | `-Agent`  | Commande lue dans le payload           | Note de session                                                                        |
  |-------------|-----------|----------------------------------------|----------------------------------------------------------------------------------------|
  | Claude Code | `claude`  | `tool_input.command`                   | `hookSpecificOutput.additionalContext`, lue par le modèle, et `systemMessage`, affiché |
  | Copilot CLI | `copilot` | `tool_input.command`, sinon `toolArgs` | ligne de progression `{"type":"progress","message":"…"}`, affichée dans la chronologie |

Le plugin, de son côté, ne traite que les fichiers qui appartiennent au projet. Il
laisse de côté un fichier dont l'IDE détient des modifications non écrites
sur le disque : les y écrire écraserait la version écrite par l'agent.

### Hors périmètre

- **Il ne bloque jamais.** Code de sortie 0 en toutes circonstances, aucune
  décision d'autorisation ; une erreur est écrite sur la sortie d'erreur et le
  commit suit son cours. Copilot CLI refuse l'outil quand un hook `PreToolUse`
  sort avec un code non nul : le hook n'en produit jamais.
- **Il ne choisit jamais un projet par défaut.** Un serveur MCP dont aucun
  projet ouvert ne contient le dépôt n'est pas sollicité, même s'il est le
  seul joignable.
- **Il ne joint aucun serveur distant** : les requêtes visent `127.0.0.1`.
- **Il ne traite pas** les commits lancés hors de l'agent, ni une commande qui
  n'appelle git que par un alias ou par un script.
- **Il ne développe pas les variables du shell.** Un dossier `-C` désigné par une
  variable (`git -C "$REPO" commit`) est introuvable tel qu'écrit : la note signale
  alors ce dossier introuvable, et les *Actions on Save* ne sont pas appliquées.

## Installation

Le hook s'installe en trois temps, pour chaque agent hôte : le plugin dans
l'IDE, la copie du script, puis l'enregistrement du hook.

### Plugin de l'IDE

Prérequis : un IDE JetBrains de build 263 ou ultérieur (IntelliJ IDEA 2026.3,
par exemple), dont le serveur MCP intégré est activé (*Settings › Tools › MCP
Server*), et un JDK 25 pour compiler le plugin.

Les sources du plugin se trouvent dans le dossier `ide-plugins/idea-save-actions/`
du dépôt [ia-tools](https://github.com/EudesRobin/ia-tools). Depuis ce dossier :

```shell
./gradlew buildPlugin
```

La compilation télécharge la plateforme IntelliJ ; l'option
`-PplatformLocalPath=<dossier d'installation de l'IDE>` compile contre un IDE
déjà installé, sans ce téléchargement. L'archive produite,
`build/distributions/idea-save-actions-<version>.zip`, s'installe dans l'IDE par *Settings › Plugins › ⚙ › Install
Plugin from Disk…*. Le plugin ajoute au
serveur MCP les outils `ia_tools_find_project` et
`ia_tools_run_actions_on_save`.

### Script et enregistrement

| Agent hôte  | Script                                | Enregistrement                                                              |
|-------------|---------------------------------------|-----------------------------------------------------------------------------|
| Claude Code | `~/.claude/hooks/idea-save-actions/`  | entrée `PreToolUse` mergée dans la clé `hooks` de `~/.claude/settings.json` |
| Copilot CLI | `~/.copilot/hooks/idea-save-actions/` | fichier dédié `~/.copilot/hooks/idea-save-actions.json`                     |

Ne jamais écraser `~/.claude/settings.json` en bloc : n'y merger que l'entrée du
hook. L'entrée attendue pour Claude Code a la forme suivante, avec un hook par
filtre `if` :

```json
{
  "matcher": "Bash|PowerShell",
  "hooks": [
    {
      "type": "command",
      "if": "Bash(git commit*)",
      "command": "pwsh -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"<chemin absolu du script, avec des slashs>\" -Agent claude",
      "timeout": 60
    }
  ]
}
```

Les quatre filtres `if` sont `Bash(git commit*)`, `Bash(git -C * commit*)`,
`PowerShell(git commit*)` et `PowerShell(git -C * commit*)` : le filtre `if`
n'admet qu'une règle, qui ne nomme qu'un outil. Pour Copilot CLI, l'entrée
attendue, placée dans le fichier dédié de version `1` sous l'événement
`PreToolUse`, a la forme suivante :

```json
{
  "type": "command",
  "matcher": "Bash|PowerShell",
  "powershell": "& \"<chemin absolu du script, antislashs doublés>\" -Agent copilot",
  "timeoutSec": 60
}
```

#### Interpréteur et chemin du script

Pour Claude Code, l'interpréteur est `pwsh` s'il est présent, sinon
`powershell`, et le chemin s'écrit avec des slashs (`C:/chemin/vers/idea-save-actions.ps1`) : Claude Code passe la
commande à Git Bash quand Git Bash est installé, et Git Bash traite l'antislash
comme un caractère d'échappement ; Windows accepte le slash comme séparateur.
Pour Copilot CLI, qui lance ses hooks par PowerShell, la clé `powershell`
suffit à lancer le script dans la session PowerShell de l'agent hôte, sans
démarrer d'interpréteur supplémentaire ; dans cette clé, le chemin s'écrit avec
des antislashs, séparateur natif de Windows, doublés dans le JSON (`C:\\chemin\\vers\\idea-save-actions.ps1`). Sous
l'événement `PreToolUse`, Copilot CLI
applique la sémantique de filtre de Claude Code : `Bash` y désigne aussi les
outils `bash` et `powershell` de Copilot CLI.

## Configuration

Réglages en tête de script :

- `$ProbeTimeoutMs` — délai d'une requête MCP de découverte ou
  d'identification (2 000 ms par défaut) ;
- `$RunTimeoutMs` — délai de l'application des *Actions on Save* (45 000 ms par
  défaut), inférieur au délai du hook fixé par l'enregistrement (60 s) ;
- `$McpPath` — chemin MCP du serveur intégré (`/stream`).

Le paramètre `-IdeProcessNames` liste les exécutables des IDE JetBrains
recherchés (`idea64`, `pycharm64`, `webstorm64`, etc.). Le paramètre `-Agent`,
`claude` ou `copilot`, est fixé par l'enregistrement et choisit la forme de la
note.

## Limites

- **Les ports sont lus sur le système.** Sous Windows, par
  `Get-NetTCPConnection` ; ailleurs, par `lsof`, à défaut par `ss`. Sans aucune
  de ces commandes, aucun IDE n'est trouvé et la note le signale.
- **Copilot CLI n'ajoute pas de contexte sur `PreToolUse`.** La note y est une
  ligne de progression, affichée à l'utilisateur mais non transmise au modèle.
- **Le filtre `if` de Claude Code est indicatif.** Une commande qu'il ne sait
  pas découper déclenche le hook quel que soit le filtre ; le script vérifie
  alors lui-même la présence de `git commit` et se termine aussitôt sinon.
- **Le plugin s'appuie sur une API interne de la plateforme** : le gestionnaire
  des *Actions on Save* (`ActionsOnSaveManager`), celui qu'emploie l'IDE à
  chaque enregistrement explicite. Une version future de la plateforme peut
  exiger une mise à jour du plugin.
- **Plusieurs IDE ouverts sur le même dépôt** au même niveau de dossier : le
  premier trouvé est retenu, et la note le signale.
- **La suppression du script ne retire pas l'enregistrement.** Pour
  désinstaller le hook, retirer aussi son entrée de `~/.claude/settings.json`
  et le fichier `~/.copilot/hooks/idea-save-actions.json`, puis désinstaller
  le plugin de l'IDE.
- **Messages sans accents.** Les notes et le message d'erreur du script sont
  sans accents : le script est écrit en ASCII, car PowerShell 5.1 lit un
  script sans BOM selon la page de codes ANSI du système (Windows-1252 sur un
  Windows en français), ce qui altère les accents d'un fichier UTF-8.
