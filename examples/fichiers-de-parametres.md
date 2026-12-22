# Template des fichiers de paramètres

Réglages **indicatifs** du fichier de paramètres de chaque agent hôte, en complément des instructions globales de
[instructions-globales.md](instructions-globales.md). Ce template n'est ni installé ni mis à jour par
`scripts/install.py`. Les clés se mergent une à une dans le fichier de paramètres existant : ne jamais remplacer ce
fichier par un bloc copié, car ce fichier contient aussi d'autres réglages, dont l'enregistrement des hooks.

Le réglage d'attribution est recommandé : les instructions globales n'énoncent aucune règle sur l'attribution d'IA, et
seul ce réglage retire cette attribution, par la clé `attribution` pour Claude Code et par la clé `includeCoAuthoredBy`
pour Copilot CLI. Les autres clés sont des préférences, données avec une valeur d'exemple à adapter.

## Sommaire

| Action                                                                 | Section à consulter                       |
|------------------------------------------------------------------------|-------------------------------------------|
| Régler Claude Code                                                     | [Claude Code](#claude-code)               |
| Régler Copilot CLI                                                     | [Copilot CLI](#copilot-cli)               |
| Identifier les clés écrites par l'installation ou absentes du template | [Clés hors template](#clés-hors-template) |

## Claude Code

Fichier : `~/.claude/settings.json`.

```json
{
  "$schema": "https://json.schemastore.org/claude-code-settings.json",
  "attribution": false,
  "permissions": {
    "defaultMode": "auto"
  },
  "model": "opus",
  "modelSettings": {
    "claude-opus-5-6": {
      "effortLevel": "medium"
    },
    "claude-sonnet-5-6": {
      "effortLevel": "medium"
    }
  },
  "env": {
    "CLAUDE_CODE_SUBAGENT_MODEL": "sonnet",
    "CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS": "10000"
  },
  "outputStyle": "Concise",
  "autoCompactWindow": 400000,
  "bashOutputMaxChars": 10000,
  "awaySummaryEnabled": false,
  "autoUpdatesChannel": "latest"
}
```

| Clé                                           | Valeur d'exemple | Effet                                                                                                                                                                 |
|-----------------------------------------------|------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `$schema`                                     | schéma public    | complétion et contrôle des clés dans l'éditeur                                                                                                                        |
| `attribution`                                 | `false`          | retire toute attribution d'IA : ligne `Co-Authored-By` d'un commit, mention « Generated with Claude Code » d'une *pull request*, lien de la session claude.ai         |
| `permissions.defaultMode`                     | `"auto"`         | session sans demande d'accord pour les actions courantes ; un classifieur vérifie que chaque commande ou requête réseau correspond à ce que l'utilisateur a demandé   |
| `model`                                       | `"opus"`         | modèle de démarrage, désigné par un alias ou par son identifiant complet                                                                                              |
| `modelSettings.<modèle>.effortLevel`          | `"medium"`       | niveau d'effort enregistré pour chaque modèle, sous son identifiant complet ; la commande `/effort` écrit elle-même cette clé                                         |
| `env.CLAUDE_CODE_SUBAGENT_MODEL`              | `"sonnet"`       | modèle des sous-agents auxquels aucun modèle n'est attribué par ailleurs                                                                                              |
| `env.CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS` | `"10000"`        | limite d'une lecture de fichier, en tokens ; 25 000 par défaut                                                                                                        |
| `outputStyle`                                 | `"Concise"`      | style de sortie intégré : la réponse commence par le résultat, sans préambule, narration ni récapitulatif                                                             |
| `autoCompactWindow`                           | `400000`         | remplissage du contexte, en tokens, qui déclenche la compaction automatique ; 100 000 au moins, plafonné à la fenêtre du modèle ; valeur par défaut adaptée au modèle |
| `bashOutputMaxChars`                          | `10000`          | caractères de la sortie d'une commande transmis directement au contexte, entre 4 000 et 128 000 ; 30 000 par défaut ; le surplus est enregistré dans un fichier       |
| `awaySummaryEnabled`                          | `false`          | supprime le récapitulatif d'une ligne affiché au retour dans le terminal                                                                                              |
| `autoUpdatesChannel`                          | `"latest"`       | canal de mise à jour, `"latest"` par défaut ; `"stable"` suit une version publiée il y a environ une semaine                                                          |

Les limites de lecture de fichier et de sortie de commande, inférieures aux valeurs par défaut, réduisent la part du
contexte consommée par chaque appel d'outil. Une version ancienne de Claude Code refuse la valeur `false` de la clé
`attribution` et ignore alors tout le fichier de paramètres, règles de refus comprises : mettre Claude Code à jour, y
compris dans l'extension d'IDE, avant d'employer cette valeur, ou lui préférer la forme objet équivalente,
`{ "commit": "", "pr": "", "sessionUrl": false }`. La clé `includeCoAuthoredBy`, antérieure à `attribution`, est
obsolète.

## Copilot CLI

Fichier : `~/.copilot/settings.json` pour l'utilisateur, ou `.github/copilot/settings.json` pour un dépôt ; ce second
fichier prévaut. Un réglage inscrit dans `~/.copilot/config.json` est ignoré : ce fichier ne conserve que l'état interne
de Copilot CLI.

```json
{
  "includeCoAuthoredBy": false,
  "defaultPermissionMode": "assisted",
  "model": "auto",
  "effortLevel": "high",
  "transcriptView": "concise"
}
```

| Clé                     | Valeur d'exemple | Effet                                                                                                                                                                                                                                                                                |
|-------------------------|------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `includeCoAuthoredBy`   | `false`          | retire la ligne `Co-authored-by` ajoutée par défaut aux commits de l'agent                                                                                                                                                                                                           |
| `defaultPermissionMode` | `"assisted"`     | mode d'autorisation des nouvelles sessions interactives : un modèle examine les demandes d'autorisation, accorde celles qu'il juge sûres et soumet les autres à l'utilisateur, ce qui rapproche ce mode du mode `auto` de Claude Code ; autres valeurs : `"manual"` et `"allow-all"` |
| `model`                 | `"auto"`         | modèle choisi par Copilot CLI parmi ceux disponibles, de sorte que les nouveaux modèles sont pris en compte sans qu'il faille modifier le réglage ; la commande `/model` écrit cette clé                                                                                             |
| `effortLevel`           | `"high"`         | effort de raisonnement, de `"none"` à `"max"` selon le modèle ; `"medium"` par défaut pour la plupart des modèles                                                                                                                                                                    |
| `transcriptView`        | `"concise"`      | regroupe l'activité des outils en résumés dépliables ; la rédaction des réponses reste inchangée                                                                                                                                                                                     |

Pour Copilot CLI, la clé `autoUpdatesChannel` garde sa valeur par défaut, `"stable"`.

La documentation de Copilot CLI ne décrit aucune clé équivalente au style de sortie, au seuil de compaction automatique,
aux limites de lecture de fichier et de sortie de commande, ni à l'attribution dans la description d'une *pull request*.
La concision des réponses relève alors de la section « Posture des réponses » des instructions globales,
et l'absence d'attribution dans une *pull request*, de la skill `pull-request`, si elle est installée.

## Clés hors template

- `hooks` et `statusLine` : écrites par `scripts/install.py` pour les outils d'ia-tools
  ([SETUP.md §5](../docs/SETUP.md#5-hooks) et [§6](../docs/SETUP.md#6-status-lines)). Pour Copilot CLI, les hooks
  d'ia-tools s'enregistrent dans un fichier dédié, et aucune status line n'est fournie.
- `permissions.deny` : règle de refus interdisant aux outils intégrés de Claude Code qui lisent ou écrivent des fichiers
  l'accès aux paramètres utilisateur ([SETUP.md §8](../docs/SETUP.md#8-paramètres-utilisateur)).
- `autoMode` : description de l'environnement de confiance que consulte le classifieur du mode `auto` de Claude Code —
  dépôts, domaines, branches protégées. Chaque utilisateur la rédige et la tient à jour quand cet environnement change.
- `autoCompactEnabled` : compaction automatique de Claude Code, active par défaut ; le template la laisse active.
