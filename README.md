# ia-tools

[![CI](https://github.com/EudesRobin/ia-tools/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/EudesRobin/ia-tools/actions/workflows/validate.yml)
[![Dependabot](https://img.shields.io/badge/Dependabot-actif-025E8C?logo=dependabot)](./.github/dependabot.yml)

Outils pour agents de code — **skills**, **agents**, **hooks** et **status
lines** — rédigés en français et publiés sous licence MIT. Le dépôt les
versionne ; un script les installe ou les met à jour pour **Claude Code**
(`~/.claude/`) et pour **Copilot CLI** (`~/.copilot/`). Les changements de
chaque version sont décrits dans le [journal des modifications](./CHANGELOG.md).

## Outils

### Skills

| Skill                                                    | Rôle                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
|----------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`clean-android-tv`](./skills/clean-android-tv/SKILL.md) | Rend un téléviseur ou un boîtier Android TV plus réactif par adb : libère la mémoire vive en désactivant les applications préinstallées inutilisées, de façon réversible, et vérifie qu'une intervention antérieure tient toujours. Embarque `reference-adb.md`, `paquets.md` et `adb_tv.py`, script de relevés en lecture seule.                                                                                                                                                                                                                                                                                                                                                                            |
| [`pull-request`](./skills/pull-request/SKILL.md)         | Crée la branche de travail, y committe les modifications, la pousse, puis ouvre ou met à jour la *pull request* GitHub par `gh` ; dans un dépôt sans dépôt distant, merge la branche de travail sur la branche par défaut. Applique les conventions et le template de PR du projet. Après le merge de la PR, nettoie le dépôt local : branche par défaut mise à jour, worktrees retirés, branches mergées supprimées, branches protégées conservées. Embarque `conventions-defaut.md` et `template-pr.md`, appliqués quand le projet ne déclare ni conventions ni template de PR ; `post-merge.md`, procédure du nettoyage post-merge ; `etat_depot.py`, script qui relève, en lecture seule, l'état du dépôt et, en fin de skill, supprime les fichiers de travail écrits dans le dossier git. |
| [`release`](./skills/release/SKILL.md)                   | Publie une version d'un projet GitHub ou d'un dépôt sans dépôt distant : propose le numéro de version selon le versionnage sémantique, à partir du journal des modifications au format Keep a Changelog, clôt la version dans le journal et livre cette clôture par une *pull request* ou par un merge local, ouvre la PR de publication de la branche d'intégration vers la branche de publication quand le projet les distingue, puis pose le tag annoté après le merge et vérifie la Release ou, dans un dépôt sans dépôt distant, le tag. Embarque `journal_version.py`, script qui relève l'état du journal et des tags, clôt la version, en extrait les notes et, en fin de skill, supprime les fichiers de travail écrits dans le dossier git.                                       |
| [`setup-harness`](./skills/setup-harness/SKILL.md)       | Ajoute la section « Harnais » — lancer / tester / vérifier — dans le fichier d'instructions d'un projet tiers (`AGENTS.md`, à défaut celui de l'agent hôte).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |

### Agents

| Agent                                      | Rôle                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
|--------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`audit-docs`](./agents/audit-docs.md)     | Audite la structure documentaire d'un projet : accessibilité des règles, duplication, solidité du harnais. Produit un constat étayé et un lot de modifications à appliquer ; n'écrit rien lui-même.                                                                                                                                                                                                                                                                                                                     |
| [`audit-github`](./agents/audit-github.md) | Audite l'hygiène GitHub d'un dépôt : épinglage des actions, permissions, injections et fuites possibles dans les workflows, Dependabot, checks requis, badges, version de PowerShell déclarée — la compatibilité PowerShell ne donne lieu qu'à des avertissements. Les réglages du dépôt sur GitHub (protection de branche, rulesets) se lisent dans la sortie de `gh api` que l'appelant fournit. Produit un constat sourcé `fichier:ligne` et un lot de modifications proposées ; n'écrit rien lui-même.              |
| [`audit-outil`](./agents/audit-outil.md)   | Audite une skill, un agent, un hook ou une status line : qualité d'écriture, étapes à confier à un script pour réduire le coût en tokens, données sensibles exposées au contexte de l'agent. Audite aussi un ensemble d'outils liés, comme un agent et ses skills, sur sa cohérence : un seul outil en écriture par fichier, point d'entrée, enchaînement des outils, moindre privilège, dépendances déclarées. Produit un constat sourcé `fichier:ligne` et un lot de modifications proposées ; n'écrit rien lui-même. |
| [`relecture-fr`](./agents/relecture-fr.md) | Relit un document français dans un contexte neuf et y relève les calques de l'anglais, les pronoms sans antécédent, les fautes d'accord et les écarts de registre. Produit un constat sourcé `fichier:ligne` ; n'écrit rien lui-même.                                                                                                                                                                                                                                                                                   |

### Hooks

| Hook                                                     | Rôle                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
|----------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`idea-save-actions`](./hooks/idea-save-actions/HOOK.md) | Applique, avant un commit git lancé par l'agent, les *Actions on Save* activées dans l'IDE JetBrains qui a le projet ouvert — mise en forme, imports, etc. —, puis remet dans l'index les fichiers modifiés, sous Claude Code comme sous Copilot CLI. Joint l'IDE par son serveur MCP intégré, sans port supposé, et ne sollicite que l'instance dont un projet ouvert contient le dépôt ; IDE absent : note dans la session, commit poursuivi. Suppose le plugin compagnon `ide-plugins/idea-save-actions/`. **Optionnel** : installé sur demande explicite seulement. |
| [`read-anchor`](./hooks/read-anchor/HOOK.md)             | Restreint la lecture d'un document Markdown à la section que désigne l'ancre d'un lien (`fichier.md#section`), sous-sections comprises, sous Claude Code comme sous Copilot CLI ; une ancre introuvable laisse lire le fichier entier. Script PowerShell sans appel au modèle, déclenché avant chaque lecture. Suppose que l'agent transmette l'ancre : consigne à ajouter aux instructions globales, donnée dans `HOOK.md`.                                                                                                                                            |
| [`validate-tool`](./hooks/validate-tool/HOOK.md)         | Lance `scripts/validate.py` en fin de tour et empêche l'agent de rendre la main tant que le validateur est en échec, sous Claude Code comme sous Copilot CLI. **Local au dépôt**, non distribué.                                                                                                                                                                                                                                                                                                                                                                        |

### Status lines

Chaque status line est propre à un agent hôte, nommé dans son chemin :
`statuslines/claude/` pour Claude Code, seul agent hôte concerné aujourd'hui.

| Status line                                                         | Affichage                                                                                                                                                                                                                                                                 |
|---------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`usage-session`](./statuslines/claude/usage-session/STATUSLINE.md) | Modèle, effort, remplissage du contexte en pourcentage et en tokens, puis quotas de l'abonnement sur 5 h et sur 7 jours ou, en facturation API, coût estimé de la session, sur une ligne alignée à droite. Script PowerShell sans appel au modèle : aucun token consommé. |

## Dépendances entre outils

Un outil peut s'appuyer sur un autre outil du dépôt plutôt que d'en recopier la
logique : l'outil dépendant vérifie la présence de l'outil employé et s'arrête
si celui-ci est absent. Ce tableau est la carte de ces dépendances :
`scripts/validate.py` la compare aux références réelles entre outils, et
l'option `--tool` de `scripts/install.py` inclut aussi les dépendances de
l'outil demandé.

| Outil                                  | Dépend de      | Pour                                                                         |
|----------------------------------------|----------------|------------------------------------------------------------------------------|
| [`release`](./skills/release/SKILL.md) | `pull-request` | livrer la clôture de la version par une *pull request* ou par un merge local |

## Arborescence

```
ia-tools/
├── AGENTS.md            instructions du dépôt, seule autorité
├── CLAUDE.md            renvoi vers AGENTS.md (point d'entrée de Claude Code)
├── README.md            ce fichier
├── CHANGELOG.md         journal des modifications, une section par version
├── LICENSE              licence MIT
├── requirements-dev.txt  dépendances Python épinglées pour contribuer
├── docs/                règles d'écriture, installation (SETUP.md), prérequis
├── skills/              une skill par sous-dossier
├── agents/              un agent par fichier ; agents/docs/<nom>/ pour ses références
├── hooks/               un hook par sous-dossier ; hooks/README.md décrit leur enregistrement
├── statuslines/claude/  une status line par sous-dossier, propre à Claude Code
├── ide-plugins/         plugins d'IDE compagnons d'un hook, compilés à part, non installés
├── examples/           template indicatif d'instructions globales, non installé
├── scripts/             outillage du dépôt (réservé au développement, non installé)
│   ├── validate.py      validateur des sources
│   ├── install.py       installation des outils pour chaque agent hôte
│   ├── check_commit_msg.py  contrôle des messages de commit
│   └── changelog.py     contrôle du journal des modifications, notes d'une version
├── tests/               tests des scripts, des scripts embarqués et des status lines
├── .githooks/           hooks git pre-commit et commit-msg (à activer dans chaque clone)
├── .claude/             configuration Claude Code du dépôt (enregistrement du hook local)
└── .github/             renvoi pour Copilot (copilot-instructions.md),
                         enregistrement du hook local (hooks/), intégration
                         continue (workflows/) et Dependabot (dependabot.yml)
```

## Prérequis

| Prérequis                                                                                                                                      | Nécessaire pour                                                                                                                                                                                                                 |
|------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Un agent hôte : Claude Code ou Copilot CLI                                                                                                     | utiliser les outils installés                                                                                                                                                                                                   |
| Python ≥ 3.11                                                                                                                                  | lancer `scripts/install.py`, le script `adb_tv.py` de la skill `clean-android-tv`, le script `etat_depot.py` de la skill `pull-request` et le script `journal_version.py` de la skill `release`                                 |
| Git (`git`), et le dépôt obtenu par `git clone`                                                                                                | reconnaître une installation obsolète ou un outil retiré, que `scripts/install.py` ne distingue pas d'une édition locale sans l'historique git ; utiliser les skills `pull-request` et `release` et le hook `idea-save-actions` |
| `adb` (platform-tools)                                                                                                                         | la skill `clean-android-tv`                                                                                                                                                                                                     |
| GitHub CLI (`gh`), authentifié                                                                                                                 | la skill `pull-request`, pour pousser la branche et ouvrir une PR, puis nettoyer le dépôt local en post-merge ; la skill `release`, pour vérifier la CI, puis créer et vérifier la Release                                      |
| PowerShell 5.1 (intégré à Windows) ou 7 (`pwsh`)                                                                                               | la status line `usage-session` et les hooks `read-anchor` et `idea-save-actions`                                                                                                                                                |
| IDE JetBrains de build 263 ou ultérieur, serveur MCP activé, plugin `ide-plugins/idea-save-actions/` installé ; JDK 25 pour compiler le plugin | le hook `idea-save-actions`                                                                                                                                                                                                     |
| `pyyaml` et PowerShell 7 (`pwsh`)                                                                                                              | contribuer au dépôt : `scripts/validate.py` et hook `validate-tool`                                                                                                                                                             |

Ce tableau sert aussi de carte à `scripts/install.py` : chaque commande qu'il
reconnaît (`git`, `gh`, `adb`, `pwsh`), nommée entre backticks dans la première
colonne, est requise par chaque outil nommé entre backticks dans la seconde ;
PowerShell 5.1 (`powershell`) tient lieu de `pwsh`. L'audit signale les
commandes absentes du PATH pour les outils examinés. Commandes de vérification
et d'installation : [PREREQUIS.md](./docs/PREREQUIS.md).

## Installation

Un clone extrait la branche par défaut, `develop`, qui porte les changements
pas encore publiés. La dernière version publiée est celle de la branche
`main`, à extraire par `git switch main` avant l'installation.

### Par le script

```powershell
python scripts/install.py                  # audit : résumé court, n'écrit rien
python scripts/install.py apply --all      # installe ou met à jour, pour les deux agents hôtes
python scripts/install.py apply --all --agent copilot            # un seul agent hôte
python scripts/install.py apply --all --tool clean-android-tv    # un seul outil et ses dépendances
python scripts/install.py apply --confirm <id>,...              # les seuls outils retenus
```

L'audit donne, pour chaque agent hôte, le nombre d'outils dans chaque état — à
jour, à installer, à mettre à jour, en conflit —, puis une ligne par outil à
écrire, sous un identifiant court, et la commande `apply` à lancer. Le script
valide d'abord les sources du dépôt et n'écrit rien si la validation échoue ;
chaque fichier écrit est relu et comparé à la version du dépôt, placeholders
substitués.

Une installation locale obsolète est remplacée par la version du dépôt. Le
dépôt l'emporte aussi sur un fichier modifié à la main, signalé en conflit :
`apply` le sauvegarde sous `{AGENT_DIR}/.ia-tools-backup/`, puis le remplace par
la version du dépôt. Un fichier ajouté à la main dans le dossier d'un outil du
dépôt, ou un outil retiré du dépôt resté intact, est sauvegardé de la même
façon, puis supprimé ; un outil retiré modifié localement est laissé en place.
Un hook distribué est copié, puis enregistré par `apply --all` : son entrée est
mergée dans la clé `hooks` de `~/.claude/settings.json` pour Claude Code, dans
le fichier dédié `~/.copilot/hooks/<nom>.json` pour Copilot CLI, après
sauvegarde du fichier et sans toucher aux autres clés ni aux autres entrées.
Un hook optionnel, comme `idea-save-actions`, n'est copié et enregistré que sur
demande explicite : l'audit le signale à part, sans en faire une anomalie, et
`apply --all` l'ignore tant qu'il n'est pas installé, sauf s'il est nommé par
`--tool` ; `apply --confirm <id>` l'installe. Une fois installé, il est mis à
jour comme tout autre outil.
Hors de la clé `hooks`, le script n'écrit dans `~/.claude/settings.json` que la
clé `statusLine`, et seulement après confirmation par l'utilisateur de
l'identifiant proposé : une status line copiée par `apply --all` reste inactive
tant que cette clé n'est pas enregistrée ([ci-dessous](#activer-une-status-line)).
Procédure détaillée : [SETUP.md](./docs/SETUP.md#2-procédure-dinstallation).

Sans le script, un outil s'installe par simple copie, avec les outils dont il
dépend ([carte](#dépendances-entre-outils)) : le dossier
`skills/<nom>/` sous `{AGENT_DIR}/skills/`, le fichier `agents/<nom>.md` sous
`{AGENT_DIR}/agents/` — renommé `<nom>.agent.md` pour Copilot CLI —, le dossier
`statuslines/claude/<nom>/` sous `~/.claude/statuslines/`, le dossier
`hooks/<nom>/` sous `{AGENT_DIR}/hooks/`, suivi de l'enregistrement du hook
décrit dans son `HOOK.md`. `{AGENT_DIR}` vaut
`~/.claude` pour Claude Code et `~/.copilot` pour Copilot CLI. Une copie
manuelle ne remplace pas les placeholders `{…}` qu'un outil pourrait contenir :
le script reste la méthode de référence. Une skill ou un agent apparaît à la
session suivante ; une status line, au rafraîchissement qui suit
l'enregistrement de sa clé `statusLine`.

### Activer une status line

Une status line est facultative. `install.py apply --all` copie son script avec
les autres outils, mais Claude Code ne l'affiche qu'une fois la clé
`statusLine` enregistrée dans `~/.claude/settings.json`, et `--all` n'écrit
jamais cette clé.

1. Lancer l'audit :

   ```powershell
   python scripts/install.py --scope statusline --agent claude
   ```

   Si la clé `statusLine` est absente ou désigne un autre script, la sortie
   propose son enregistrement sous un identifiant, dans une section distincte.
   Une clé déjà présente désigne alors une autre status line : ne la remplacer
   que si cette status line n'est plus souhaitée.
2. Lancer `python scripts/install.py apply --confirm <id>`, où `<id>` est
   l'identifiant que propose l'audit. Le script installe la status line,
   sauvegarde `settings.json` sous `~/.claude/.ia-tools-backup/`, puis n'écrit
   dans `settings.json` que la clé `statusLine`, sans toucher aux autres clés.
3. La status line apparaît au rafraîchissement suivant, sans redémarrage.

Retirer la clé `statusLine` désactive la status line. Ce qu'elle affiche et ses
paramètres sont décrits dans son
[STATUSLINE.md](./statuslines/claude/usage-session/STATUSLINE.md).

### Instructions globales

Certains outils supposent une consigne dans les instructions globales de l'agent
hôte : le hook `read-anchor`, par exemple, n'agit que si l'agent transmet à
l'outil de lecture l'ancre d'un lien. Le template
[instructions-globales.md](./examples/instructions-globales.md) réunit ces
consignes et d'autres règles d'usage général. Il est indicatif : il se reprend
en tout ou partie dans `~/.claude/CLAUDE.md` ou
`~/.copilot/copilot-instructions.md`, car il n'est ni installé ni mis à jour par
`scripts/install.py`.

### Par un prompt

Dans une session de l'agent hôte ouverte à la racine du dépôt, le prompt
ci-dessous suffit : la sortie du script indique à l'agent chaque commande à
lancer, sans qu'il ait à lire `docs/SETUP.md` ni le contenu des fichiers
comparés. Un modèle moins coûteux, choisi par `/model`, permet de mener
l'installation.

```text
Installe ou mets à jour les outils de ce dépôt : lance
`python scripts/install.py`, montre-moi son résumé tel quel, puis lance
`python scripts/install.py apply --all`. En cas de conflit, la version du
dépôt remplace la version locale, qui est sauvegardée.
```

Pour épargner un outil, demander à l'agent d'attendre l'accord de l'utilisateur
avant `apply`, puis citer les identifiants des outils à écrire : l'agent lance
`apply --confirm <id>,...`.

L'audit signale aussi les prérequis système absents du PATH pour les outils
examinés, sans rien installer : [PREREQUIS.md](./docs/PREREQUIS.md) donne la
commande d'installation de chacun.

## Contribuer

Les instructions du dépôt sont dans [AGENTS.md](./AGENTS.md). Les règles
d'écriture des outils sont dans [CONVENTIONS.md](./docs/CONVENTIONS.md) ;
[DOC_MAP.md](./docs/DOC_MAP.md) rattache chaque tâche à la section qui la régit.
Branche protégée, commits, *pull requests*, contrôles automatiques et
publication des versions : [CONTRIBUTING.md](./docs/CONTRIBUTING.md). Activer
une fois par clone les hooks git, qui refusent un commit tant que le validateur
est en échec ou que le message de commit est non conforme :

```powershell
git config core.hooksPath .githooks
```

Le hook `validate-tool` lance aussi le validateur en fin de tour d'une session
ouverte dans le dépôt. Lancement manuel du validateur et des tests :

```powershell
python scripts/validate.py
python tests/test_validate.py
python tests/test_check_commit_msg.py
python tests/test_changelog.py
python tests/test_install.py
python tests/test_statusline.py
python tests/test_adb_tv.py
python tests/test_etat_depot.py
python tests/test_journal_version.py
```

## Licence

MIT : voir [LICENSE](./LICENSE).
