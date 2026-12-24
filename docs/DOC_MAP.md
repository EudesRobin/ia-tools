# Table de routage de la documentation

L'autorité de routage de ce dépôt : chaque tâche est rattachée à la section qui la régit, et cette table indique la
conduite à tenir quand aucune ligne ne couvre la tâche. [AGENTS.md](../AGENTS.md), atteint par chaque agent hôte —
directement ou par un fichier de renvoi —, impose la lecture de cette table : elle fait partie de la chaîne
d'instructions ; ce n'est pas du contexte facultatif.

Certaines lignes pointent vers une **règle impérative**, à suivre obligatoirement ; les autres pointent vers des
sections de contexte, à consulter au besoin — explication des règles, prérequis, état des contrôles. La documentation
propre à une skill ou à un agent donné se trouve à côté de l'outil qu'elle décrit, pas ici (voir
[CONVENTIONS.md §6](CONVENTIONS.md#6-checklist--ajouter-un-document-normatif)).

## Sections à consulter

| Action                                                                                                                              | Section à consulter                                                                                                     |
|-------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------|
| Appliquer les règles communes à tout outil — nommage, chemins, secrets, dépendances                                                 | [CONVENTIONS.md §1](CONVENTIONS.md#1-règles-dor) — **à suivre obligatoirement**                                         |
| Ajouter ou modifier une skill                                                                                                       | [CONVENTIONS.md §2](CONVENTIONS.md#2-skills-skillsnomskillmd) — **à suivre obligatoirement**                            |
| Ajouter ou modifier un hook ou une status line                                                                                      | [CONVENTIONS.md §3](CONVENTIONS.md#3-hooks-hooksnomhookmd--script-et-status-lines) — **à suivre obligatoirement**       |
| Ajouter ou modifier un agent                                                                                                        | [CONVENTIONS.md §4](CONVENTIONS.md#4-agents-agentsnommd) — **à suivre obligatoirement**                                 |
| Terminer l'ajout ou la modification d'un outil                                                                                      | [CONVENTIONS.md §5](CONVENTIONS.md#5-checklist--ajouter-un-outil) — **checklist à dérouler**                            |
| Juger si un outil est *bien écrit* — concision, découpage, latitude laissée à l'agent, suivi de progression, évaluation             | [qualite-outils.md](qualite-outils.md#sommaire)                                                                         |
| Rédiger un document, quel qu'il soit — niveau de langue, forme des énoncés                                                          | [CONVENTIONS.md §1.9](CONVENTIONS.md#19-registre-de-rédaction) — **à suivre obligatoirement**                           |
| Choisir un terme, ou hésiter sur un mot                                                                                             | [VOCABULARY.md](VOCABULARY.md#sommaire) — **à suivre obligatoirement**                                                  |
| Renvoyer à une section, rédiger un sommaire ou une table de routage                                                                 | [CONVENTIONS.md §1.10](CONVENTIONS.md#110-renvois-à-une-section) — **à suivre obligatoirement**                         |
| Lire dans un outil une valeur spécifique à l'utilisateur — paramètre utilisateur                                                    | [CONVENTIONS.md §1.11](CONVENTIONS.md#111-paramètres-utilisateur) — **à suivre obligatoirement**                        |
| Ajouter ou reprendre un document normatif sous `docs/`                                                                              | [CONVENTIONS.md §6](CONVENTIONS.md#6-checklist--ajouter-un-document-normatif) — **checklist à dérouler**                |
| Modifier un template d'`examples/` — instructions globales, fichiers de paramètres                                                  | [CONVENTIONS.md §1.8](CONVENTIONS.md#18-règles-dupliquées-à-tenir-synchrones) — **à suivre obligatoirement**            |
| Ajouter ou modifier un script d'outillage sous `scripts/` ou un test sous `tests/`                                                  | [CONVENTIONS.md §7](CONVENTIONS.md#7-scripts-doutillage-du-dépôt-scripts-et-tests-tests) — **à suivre obligatoirement** |
| Comprendre les hooks du dépôt, leur enregistrement pour chaque agent hôte, et distinguer un hook distribué d'un hook local au dépôt | [hooks/README.md](../hooks/README.md)                                                                                   |
| Installer ou mettre à jour les outils dans `{AGENT_DIR}` (Claude Code, Copilot CLI)                                                 | [SETUP.md §2](SETUP.md#2-procédure-dinstallation) — **procédure à suivre**                                              |
| Activer les hooks git                                                                                                               | [CONTRIBUTING.md §1](CONTRIBUTING.md#1-hooks-git) — **à suivre obligatoirement**                                        |
| Committer, ouvrir ou mettre à jour une *pull request*                                                                               | [CONTRIBUTING.md §2](CONTRIBUTING.md#2-commits-et-pull-requests) — **à suivre obligatoirement**                         |
| Savoir ce que contrôlent le validateur, les hooks git et la CI                                                                      | [CONTRIBUTING.md §3](CONTRIBUTING.md#3-vérifications-mécaniques)                                                        |
| Ajouter une entrée au journal des modifications                                                                                     | [CONTRIBUTING.md §4.2](CONTRIBUTING.md#42-journal-des-modifications) — **à suivre obligatoirement**                     |
| Publier une version — choisir son numéro, poser son tag                                                                             | [CONTRIBUTING.md §4](CONTRIBUTING.md#4-publier-une-version) — **procédure à suivre**                                    |
| Vérifier ou installer un prérequis système (Python, Git, bibliothèques, `adb`, `gh`, `pwsh`)                                        | [PREREQUIS.md](PREREQUIS.md#sommaire)                                                                                   |

Un lien lu avec son ancre ne charge que la section qu'elle désigne. Un document long s'ouvre sur un sommaire de même
forme que cette table : un lien vers `#sommaire` fait lire le sommaire du document, puis la seule section dont la tâche
a besoin ([CONVENTIONS.md §1.10](CONVENTIONS.md#110-renvois-à-une-section)).

Les sections de [CONVENTIONS.md](CONVENTIONS.md#sommaire) fixent l'arborescence et le nommage, la structure de
`SKILL.md`, de `HOOK.md`, de `STATUSLINE.md` et des fichiers d'agent, le front-matter, le moindre privilège sur l'accès
aux outils, le traitement des secrets et des chemins locaux, ainsi que les checklists d'enregistrement. `CONVENTIONS.md`
prévaut sur tout template par défaut avec lequel il entrerait en contradiction.

[qualite-outils.md](qualite-outils.md#sommaire) se place en dessous : il traite de la **qualité** d'un outil —
concision, découpage, latitude laissée à l'agent, suivi de progression — là où `CONVENTIONS.md` traite de sa
**structure**. À lire quand la question est « cet outil est-il bien écrit ? » et non « où va ce fichier ? ».
`CONVENTIONS.md` l'emporte sur tout point où les deux divergent ; ces divergences sont recensées au
[§10 de qualite-outils.md](qualite-outils.md#10-écarts-locaux-avec-conventionsmd).

L'inventaire de ce que fait chaque outil figure dans [README.md](../README.md), qui s'adresse à un lecteur humain et ne
fait pas partie de la chaîne d'instructions.

## Tâche non couverte

Si une tâche n'est couverte ni par une ligne ci-dessus, ni par une règle d'[AGENTS.md](../AGENTS.md), ne pas deviner en
silence. Signaler le manque à l'utilisateur et proposer où définir la règle absente — une nouvelle ligne dans cette
table, une nouvelle règle dans `AGENTS.md`, ou un nouveau document normatif selon
[CONVENTIONS.md §6](CONVENTIONS.md#6-checklist--ajouter-un-document-normatif) — avant de poursuivre.
