# AGENTS.md — ia-tools

Dépôt public d'outils pour agents de code (skills, agents, hooks, status lines), installés dans le dossier racine de
chaque agent hôte, noté `{AGENT_DIR}` : `~/.claude/` pour Claude Code, `~/.copilot/` pour Copilot CLI. Ce fichier est la
**seule source d'instructions qui fasse autorité** dans le dépôt ; [CLAUDE.md](./CLAUDE.md) et
[.github/copilot-instructions.md](./.github/copilot-instructions.md) ne font qu'y renvoyer.

## Lecture préalable obligatoire

Avant toute action dans ce dépôt, lire la table de routage [`docs/DOC_MAP.md`](./docs/DOC_MAP.md). Toute action s'entend
au sens large : planifier, créer ou modifier un fichier, relire un document ou du code, répondre à une question,
committer, lancer une commande, installer des outils. Quand une tâche est déléguée à un sous-agent, lui transmettre
cette consigne. La table rattache chaque tâche au document qui la régit et indique la conduite à tenir quand aucun ne
s'applique ; elle fait partie de ces instructions. Seule exception à cette lecture préalable : l'installation ou la mise
à jour des outils locaux, entièrement régie par la section suivante.

## ARRÊT — installation ou mise à jour des outils locaux

**S'arrêter avant toute action** quand l'utilisateur demande d'installer, de mettre à jour, de déployer ou de
synchroniser des outils. L'installation, qui couvre aussi la mise à jour, est menée par `scripts/install.py`, que
l'agent conduit en trois temps :

1. lancer son audit, `python scripts/install.py`, et montrer son résumé tel quel ;
2. recueillir l'accord de l'utilisateur, soit sur `apply --all`, qui, après sauvegarde, remplace aussi chaque édition
   locale par la version du dépôt et supprime les fichiers ajoutés localement et les outils retirés restés intacts, soit
   sur les seuls identifiants que l'utilisateur retient ; une demande qui prescrit déjà `apply --all` vaut accord ;
   `--all` enregistre aussi les hooks distribués, en mergeant leur seule entrée, et ajoute les clés de paramètres
   utilisateur absentes avec une valeur provisoire, sans qu'aucune valeur déjà renseignée soit affichée ni lue par
   l'agent ; la clé `statusLine`, que `--all` n'écrit jamais, exige en outre l'accord explicite de l'utilisateur sur son
   identifiant ; il en va de même d'un hook optionnel non installé, que `--all` ignore ;
3. lancer la commande `apply` qu'indique le résumé, ou `apply --confirm` avec les identifiants retenus.

La procédure complète figure dans [SETUP.md §2](./docs/SETUP.md#2-procédure-dinstallation), à consulter seulement si la
sortie du script ne suffit pas. Ne rien copier à la main, ne jamais écrire de script temporaire de comparaison et ne pas
lire le contenu des fichiers comparés.

## Definition of Done — boucle de vérification

Une modification n'est terminée que lorsque toutes les conditions propres à son type de fichier, énumérées ci-dessous,
sont remplies. Chaque contrôle — validateur, test, `zizmor`, CI — se mène en boucle : le lancer, lire le résultat
obtenu, corriger les défauts relevés, puis relancer le contrôle jusqu'à ce qu'il passe.

Tant qu'une condition n'est pas remplie, ne pas passer à une autre tâche, ne pas proposer de commit, ne pas annoncer la
modification comme faite. Ne jamais contourner l'échec d'un contrôle en supprimant ou en affaiblissant ce contrôle.

- **Document Markdown** — `python scripts/validate.py` passe ; chaque lien relatif ajouté ou modifié mène à une cible
  existante ; le registre ([CONVENTIONS.md §1.9](./docs/CONVENTIONS.md#19-registre-de-rédaction)) et le vocabulaire
  ([VOCABULARY.md](./docs/VOCABULARY.md#sommaire)) sont respectés ; le document a été relu par l'agent `relecture-fr` ;
  les écarts signalés dans les passages modifiés ont été corrigés ; la suite à donner aux écarts hors périmètre a été
  proposée à l'utilisateur selon la consigne qui clôt le rapport de l'agent. Pour un nouveau fichier sous `docs/`, la
  checklist [CONVENTIONS.md §6](./docs/CONVENTIONS.md#6-checklist--ajouter-un-document-normatif) est en outre déroulée.
- **Skill, agent, hook, status line** — `python scripts/validate.py` passe et la checklist
  [CONVENTIONS.md §5](./docs/CONVENTIONS.md#5-checklist--ajouter-un-outil) est entièrement cochée ; pour une status
  line, `python -m pytest tests/test_statusline.py` passe également.
- **Script** (`scripts/*.py`, `tests/*.py`, `skills/**/*.py`, `hooks/**/*.ps1`, `statuslines/**/*.ps1`) — le script a
  été lancé en situation réelle d'utilisation et sa sortie a été lue ; tout contrôle ajouté ou modifié a d'abord été
  observé en échec sur un cas construit pour échouer. La suite de tests `tests/test_<script>.py`, si elle existe, passe
  sous pytest ; pour `validate.py`, `check_commit_msg.py` et `changelog.py`, ce cas est inscrit dans cette suite.
- **Plugin d'IDE** (`ide-plugins/<nom>/`) — `./gradlew buildPlugin`, lancé dans le dossier du plugin, réussit ;
  l'archive produite a été installée dans l'IDE et le hook du même nom, essayé en situation réelle avec ce plugin.
- **Workflow** (`.github/workflows/*.yml`) — `zizmor --offline .github/workflows` passe, et il a été constaté sur la
  *pull request* que la CI passe.

Quel que soit le type de fichier, toute modification de `skills/`, `agents/`, `hooks/`, `statuslines/`, `ide-plugins/`
ou `scripts/install.py` a en outre son entrée sous `[Non publié]` dans le journal des modifications
([CONTRIBUTING.md §4.2](./docs/CONTRIBUTING.md#42-journal-des-modifications)).

[CONTRIBUTING.md §3](./docs/CONTRIBUTING.md#3-vérifications-mécaniques) précise ce que contrôlent le validateur, les
hooks git et la CI, et ce qu'aucun mécanisme ne contrôle.

## Git

Avant de committer ou d'ouvrir une PR, lire [CONTRIBUTING.md](./docs/CONTRIBUTING.md#sommaire), qui traite notamment de
la branche protégée, des hooks git à activer, de l'absence d'attribution d'IA et de la validation de l'outil par
l'utilisateur avant tout commit et tout push. Si la skill `pull-request` est installée, c'est elle qui mène la
livraison.

## Registre

Toute documentation et toute skill de ce dépôt sont rédigées en français, dans un registre formel et factuel, y compris
dans un nouveau fichier et quelle que soit la langue de la demande
([CONVENTIONS.md §1.9](./docs/CONVENTIONS.md#19-registre-de-rédaction)). Le vocabulaire fixé par
[VOCABULARY.md](./docs/VOCABULARY.md#sommaire) s'applique aussi aux réponses que l'agent adresse à l'utilisateur.
