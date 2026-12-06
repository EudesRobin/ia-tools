# ia-tools

<!-- @formatter:off -->
[![CI](https://github.com/EudesRobin/ia-tools/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/EudesRobin/ia-tools/actions/workflows/validate.yml)
[![Dependabot](https://img.shields.io/badge/Dependabot-actif-025E8C?logo=dependabot)](./.github/dependabot.yml)
<!-- @formatter:on -->

Outils pour agents de code — **skills**, **agents**, **hooks** et **status lines** — rédigés en français et publiés sous
licence MIT. Le dépôt les versionne ; un script les installe ou les met à jour pour **Claude Code** (`~/.claude/`) et
pour **Copilot CLI** (`~/.copilot/`). Les changements de chaque version sont décrits dans le
[journal des modifications](./CHANGELOG.md).

## Outils

Chaque outil est décrit en détail — fichiers embarqués, prérequis, paramètres — dans le fichier lié depuis les tableaux
ci-dessous.

### Skills

| Skill                                                    | Rôle                                                                                                                                                                                           |
|----------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`clean-android-tv`](./skills/clean-android-tv/SKILL.md) | Rend un téléviseur ou un boîtier Android TV plus réactif par adb, en désactivant de façon réversible les applications préinstallées inutilisées.                                               |
| [`pull-request`](./skills/pull-request/SKILL.md)         | Crée la branche de travail, committe, pousse et ouvre ou met à jour la *pull request* (PR) GitHub, ou merge en local dans un dépôt sans dépôt distant ; nettoie le dépôt local après le merge. |
| [`rapport-conso`](./skills/rapport-conso/SKILL.md)       | Calcule, à partir de ccusage, les tokens par type et la part de chaque modèle dans la consommation de Claude Code ou de Copilot CLI, sur un jour, une période ou la semaine du quota.          |
| [`release`](./skills/release/SKILL.md)                   | Publie une version selon le versionnage sémantique : clôt la version dans le journal des modifications, livre cette clôture, pose le tag annoté et vérifie la Release.                         |
| [`setup-harness`](./skills/setup-harness/SKILL.md)       | Ajoute la section « Harnais » — lancer / tester / vérifier — dans le fichier d'instructions d'un projet tiers.                                                                                 |

### Agents

Chaque agent produit un constat sourcé et, le cas échéant, un lot de modifications proposées ; aucun ne modifie lui-même
de fichier.

| Agent                                      | Rôle                                                                                                                                          |
|--------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| [`audit-docs`](./agents/audit-docs.md)     | Audite la structure documentaire d'un projet : accessibilité des règles, duplication, solidité du harnais.                                    |
| [`audit-github`](./agents/audit-github.md) | Audite l'hygiène GitHub d'un dépôt : workflows, Dependabot, checks requis, protection de branche, badges.                                     |
| [`audit-outil`](./agents/audit-outil.md)   | Audite une skill, un agent, un hook ou une status line, seul ou avec les outils liés : qualité d'écriture, coût en tokens, données sensibles. |
| [`relecture-fr`](./agents/relecture-fr.md) | Relit un document français : calques de l'anglais, pronoms sans antécédent, fautes d'accord, écarts de registre.                              |

### Hooks

| Hook                                                     | Rôle                                                                                                                                                                    |
|----------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`idea-save-actions`](./hooks/idea-save-actions/HOOK.md) | Applique, avant un commit lancé par l'agent, les *Actions on Save* de l'IDE JetBrains qui a le projet ouvert. **Optionnel** : installé sur demande explicite seulement. |
| [`read-anchor`](./hooks/read-anchor/HOOK.md)             | Restreint la lecture d'un document Markdown à la section que désigne l'ancre d'un lien (`fichier.md#section`).                                                          |
| [`validate-tool`](./hooks/validate-tool/HOOK.md)         | Empêche l'agent de rendre la main tant que `scripts/validate.py` est en échec. **Local au dépôt**, non distribué.                                                       |

### Status lines

Les status lines sont propres à Claude Code.

| Status line                                                         | Affichage                                                                                                                |
|---------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------|
| [`usage-session`](./statuslines/claude/usage-session/STATUSLINE.md) | Modèle, effort, remplissage du contexte, puis quotas de l'abonnement ou coût estimé de la session, sans appel au modèle. |

## Dépendances entre outils

Un outil peut en employer un autre du dépôt plutôt que d'en recopier la logique ; ce tableau est la carte des
dépendances entre outils ([CONVENTIONS.md §1.7](./docs/CONVENTIONS.md#17-auto-suffisance-des-outils)).

| Outil                                  | Dépend de      | Usage                                                            |
|----------------------------------------|----------------|------------------------------------------------------------------|
| [`release`](./skills/release/SKILL.md) | `pull-request` | livrer la clôture de la version par une PR ou par un merge local |

## Prérequis

| Prérequis                                                                                     | Usage                                                                                                        |
|-----------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| Un agent hôte : Claude Code ou Copilot CLI                                                    | utiliser les outils installés                                                                                |
| Python ≥ 3.11                                                                                 | lancer `scripts/install.py` et les scripts embarqués des skills                                              |
| Git (`git`), et le dépôt obtenu par `git clone`                                               | lancer `scripts/install.py` ; employer les skills `pull-request` et `release` et le hook `idea-save-actions` |
| `adb` (platform-tools)                                                                        | employer la skill `clean-android-tv`                                                                         |
| ccusage (`ccusage`), installé par npm (Node.js)                                               | employer la skill `rapport-conso`                                                                            |
| GitHub CLI (`gh`), authentifié                                                                | employer les skills `pull-request` et `release`                                                              |
| PowerShell 5.1 (intégré à Windows) ou 7 (`pwsh`)                                              | employer la status line `usage-session` et les hooks `read-anchor` et `idea-save-actions`                    |
| IDE JetBrains avec serveur MCP et plugin `idea-save-actions` ; JDK 25 pour compiler ce plugin | employer le hook `idea-save-actions`                                                                         |
| `pyyaml` et PowerShell 7 (`pwsh`)                                                             | contribuer au dépôt : lancer `scripts/validate.py` ; employer le hook `validate-tool`                        |

Versions requises, commandes de vérification et d'installation : [PREREQUIS.md](./docs/PREREQUIS.md).

## Installation

Un clone extrait la branche par défaut, `develop`, qui contient les changements pas encore publiés. La dernière version
publiée est celle de la branche `main`, à extraire par `git switch main` avant l'installation.

Le plus simple est de confier l'installation à l'agent hôte, dans une session ouverte à la racine du dépôt :

```text
Installe ou mets à jour les outils de ce dépôt : lance
`python scripts/install.py`, montre-moi son résumé tel quel, puis lance
`python scripts/install.py apply --all`. En cas de conflit, la version du
dépôt remplace la version locale, qui est sauvegardée.
```

Les mêmes commandes se lancent aussi à la main :

```powershell
python scripts/install.py                       # audit : résumé court, n'écrit rien
python scripts/install.py apply --all           # installe ou met à jour, pour les deux agents hôtes
python scripts/install.py apply --confirm <id>,...  # les seuls outils retenus dans l'audit
```

Options du script, hooks optionnels, activation d'une status line, copie manuelle et instructions globales attendues par
certains outils : [SETUP.md](./docs/SETUP.md#sommaire).

## Contribuer

Les instructions du dépôt sont dans [AGENTS.md](./AGENTS.md) ; [DOC_MAP.md](./docs/DOC_MAP.md) rattache chaque tâche à
la section qui la régit. Les règles d'écriture des outils sont dans [CONVENTIONS.md](./docs/CONVENTIONS.md#sommaire).
Branche protégée, commits, PR, validateur, tests et publication des versions :
[CONTRIBUTING.md](./docs/CONTRIBUTING.md#sommaire). Activer une fois par clone les hooks git, qui refusent un commit
tant que le validateur est en échec ou que le message de commit est non conforme :

```powershell
git config core.hooksPath .githooks
```

## Licence

MIT : voir [LICENSE](./LICENSE).
