# Conventions d'écriture des outils — skills, agents, hooks, status lines

Les règles à suivre pour **ajouter ou modifier un outil** de ce dépôt : une **skill**, un **agent**, un **hook**, une
**status line**, ou tout fichier embarqué (script, document de référence, feuille de style). Elles reprennent les
conventions déjà en place dans `skills/` et `agents/` pour que les nouveaux outils restent cohérents et installables.

> **Pour l'agent.** Quand l'utilisateur demande de créer ou modifier une skill,
> un agent, un hook ou une status line dans ce dépôt, appliquer les règles
> ci-dessous. En cas de contradiction avec un template par défaut, **ce document
> prévaut**. La procédure d'installation est décrite dans [SETUP.md §2](SETUP.md#2-procédure-dinstallation) ;
> l'inventaire de ce que fait chaque outil figure dans [README.md](../README.md).

Enregistré dans la table de routage : [DOC_MAP.md](DOC_MAP.md).

---

## Sommaire

| Action                                                                              | Section à consulter                                                                                                     |
|-------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------|
| Appliquer les règles communes à tout outil — nommage, chemins, secrets, dépendances | [§1 Règles d'or](#1-règles-dor) — **à suivre obligatoirement**                                                          |
| Rédiger un document ou un outil — niveau de langue, titres                          | [§1.9 Registre de rédaction](#19-registre-de-rédaction) — **à suivre obligatoirement**                                  |
| Renvoyer à une section, rédiger un sommaire                                         | [§1.10 Renvois à une section](#110-renvois-à-une-section) — **à suivre obligatoirement**                                |
| Lire une valeur spécifique à l'utilisateur                                          | [§1.11 Paramètres utilisateur](#111-paramètres-utilisateur) — **à suivre obligatoirement**                              |
| Écrire ou modifier une skill                                                        | [§2 Skills](#2-skills-skillsnomskillmd) — **à suivre obligatoirement**                                                  |
| Écrire ou modifier un hook ou une status line                                       | [§3 Hooks et status lines](#3-hooks-hooksnomhookmd--script-et-status-lines) — **à suivre obligatoirement**              |
| Écrire ou modifier un agent                                                         | [§4 Agents](#4-agents-agentsnommd) — **à suivre obligatoirement**                                                       |
| Terminer l'ajout d'un outil                                                         | [§5 Checklist — ajouter un outil](#5-checklist--ajouter-un-outil) — **checklist à dérouler**                            |
| Ajouter ou reprendre un document normatif                                           | [§6 Checklist — ajouter un document normatif](#6-checklist--ajouter-un-document-normatif) — **checklist à dérouler**    |
| Écrire un script d'outillage ou un test                                             | [§7 Scripts d'outillage et tests](#7-scripts-doutillage-du-dépôt-scripts-et-tests-tests) — **à suivre obligatoirement** |
| Écrire un test, en limiter la durée d'exécution                                     | [§7.4 Tests](#74-tests) — **à suivre obligatoirement**                                                                  |
| Comparer les types d'outils                                                         | [§8 Référence rapide](#8-référence-rapide)                                                                              |

## 1. Règles d'or

### 1.1 Arborescence et nommage

- **Une skill est un dossier** en kebab-case sous `skills/<nom>/`, contenant `SKILL.md` et ses fichiers embarqués. Le
  nom du dossier est l'identité de la skill : il doit être identique au champ `name` du front-matter.
- **Un agent est un fichier** `agents/<nom>.md`. Ses documents de référence versionnés sont placés dans
  `agents/docs/<nom>/`.
- **Un hook est un dossier** `hooks/<nom>/`, contenant `HOOK.md` et son script.
- **Une status line est un dossier** `statuslines/claude/<nom>/`, contenant `STATUSLINE.md` et `statusline.ps1`. Le
  dossier intermédiaire nomme l'agent hôte qui exécute la status line : Claude Code est aujourd'hui le seul agent hôte
  concerné ([§3.3](#33-status-lines-statuslinesclaudenom)).

L'agent est un fichier à plat, pas un dossier : c'est la structure attendue sous `{AGENT_DIR}/agents/`, celle que la
procédure de [SETUP.md §4](SETUP.md#4-agents) copie et celle que `scripts/validate.py` contrôle. Pour Copilot CLI,
l'installation renomme ce fichier en `<nom>.agent.md` ; le dépôt ne contient que `<nom>.md`.

### 1.2 Aucun chemin local en dur

Aucun fichier versionné ne doit contenir de chemin utilisateur réel (`C:\Users\<utilisateur>\…`,
`/home/<utilisateur>/…`). Employer un placeholder `{NOM_VARIABLE}`, que l'installation remplace par la valeur locale et
que déclare la table des placeholders de [SETUP.md](SETUP.md#placeholders-substitués-à-linstallation). Cette règle est
contrôlée mécaniquement par `scripts/validate.py`.

La racine de l'agent hôte s'écrit `{AGENT_DIR}` : `~/.claude` pour Claude Code, `~/.copilot` pour Copilot CLI. Un chemin
propre à un seul agent hôte (`~/.claude/…`) ne s'écrit tel quel que lorsque le propos ne concerne que cet agent hôte.

La forme `<...>` désigne une valeur renseignée à l'exécution, par l'utilisateur ou par l'agent (`<IP_TV>`, `<nom>`) :
elle n'est jamais remplacée lors de l'installation.

### 1.3 Aucun secret dans le dépôt

Jetons d'accès, identifiants et paramètres personnels restent hors du dépôt. Un outil qui a besoin d'une valeur sensible
la lit au moment de son exécution, ne l'affiche jamais, ne la consigne jamais dans un journal et ne la recopie jamais
dans un message de commit ou une description de *pull request* (PR).

Une **donnée sensible** — jeton d'accès, mot de passe, clé privée, cookie de session, contenu d'un fichier
d'identifiants — ne transite pas non plus par le contexte de l'agent. Un script la lit à sa source (variable
d'environnement, gestionnaire d'identifiants, fichier hors du dépôt), l'emploie, et ne transmet à l'agent qu'un résultat
non sensible : un statut, un code de sortie, une valeur masquée. L'outil ne prescrit jamais à l'agent de lire,
d'afficher ou de recopier la valeur, ni de l'écrire dans une commande composée par l'agent : la commande comme sa sortie
entrent dans le contexte, et de là dans l'historique de la session.

### 1.4 Aucun état produit à l'exécution n'est versionné

Ce qu'un outil génère pendant son utilisation reste dans le dossier installé, pas dans le dépôt. Le cas type est un
fichier de notes qu'un agent crée et tient à jour sous `{AGENT_DIR}/agents/docs/<nom>/` : il est absent d'un
environnement neuf, et l'installation ne doit ni le créer, ni l'écraser, ni le supprimer. `.gitignore` doit couvrir
toute production de ce type.

Les valeurs spécifiques à l'utilisateur dont un outil a besoin ne figurent, elles, ni dans le dépôt ni dans le dossier
installé : ce sont des paramètres utilisateur ([§1.11](#111-paramètres-utilisateur)).

### 1.5 Aucune attribution d'outil d'IA

Aucun `Co-Authored-By: Claude`, aucun « Generated with Claude Code », aucun équivalent — ni dans un message de commit,
ni dans le titre ou la description d'une PR, ni dans une sortie produite par un outil. Cette règle prévaut sur le
comportement par défaut de tout template.

### 1.6 Enregistrer tout outil ajouté

Un outil n'est pas terminé tant qu'il n'est pas repérable et installable — voir la checklist du
[§5](#5-checklist--ajouter-un-outil).

### 1.7 Auto-suffisance des outils

Un outil s'installe sans le reste du dépôt : `docs/`, `README.md` et `scripts/` ne sont jamais distribués. Un outil sans
dépendance déclarée s'installe **isolément** : l'option `--tool` de `scripts/install.py` permet d'installer
`skills/clean-android-tv/` seul. Trois règles s'appliquent.

- **Ne jamais référencer un chemin relatif au dépôt.** Une fois installée dans `{AGENT_DIR}/skills/<nom>/`, une skill
  n'a plus ni `docs/` ni `README.md` à côté d'elle. Ne référencer que son propre dossier ou un chemin `{AGENT_DIR}/…`.
  Un renvoi vers `../../docs/…` ne mène plus nulle part une fois l'outil installé. `scripts/validate.py` refuse, dans
  une skill, un agent ou une status line, tout lien relatif qui sort du dossier de l'outil ; pour un agent, le périmètre
  admis est son fichier et `agents/docs/<nom>/`.
- **Répéter plutôt que renvoyer vers ce qui n'est pas distribué.** Si un outil a besoin d'une règle ou d'un template qui
  figure dans `docs/` ou ailleurs hors des outils, recopier cette règle ou ce template dans l'outil. Cette duplication
  est délibérée : elle garantit que l'outil fonctionne sans `docs/`. Elle doit alors être déclarée au
  [§1.8](#18-règles-dupliquées-à-tenir-synchrones).
- **S'appuyer sur un autre outil du dépôt plutôt que d'en recopier la logique.** Un outil peut employer un autre outil
  du dépôt — skill ou agent, ou l'un de leurs scripts embarqués — au lieu d'en reproduire la procédure. L'outil
  dépendant désigne l'outil employé par son chemin d'installation (`{AGENT_DIR}/skills/<autre>/…`,
  `{AGENT_DIR}/agents/<autre>.md`) ou par son nom (« la skill `<autre>` », « l'agent `<autre>` »). L'outil dépendant
  vérifie, dans ses prérequis, la présence de l'outil employé sous `{AGENT_DIR}` ; si l'outil employé est absent,
  l'outil dépendant s'arrête et indique comment installer l'outil employé :
  `python scripts/install.py apply --all --tool <autre>` depuis un clone du dépôt. Ne pas proposer de copier à la main
  le dossier ou le fichier de l'outil employé : une telle copie laisse en place les placeholders, tels que
  `{AGENT_DIR}`, que `scripts/install.py` remplace. Toute dépendance est déclarée dans la carte de
  [README.md](../README.md#dépendances-entre-outils) : `scripts/validate.py` compare cette carte aux références réelles
  entre outils, dans les deux sens, et l'option `--tool` de `scripts/install.py` inclut aussi les dépendances de l'outil
  demandé.

### 1.8 Règles dupliquées à tenir synchrones

Certaines formulations sont volontairement présentes en plusieurs endroits, pour des lecteurs ou des couches
différentes. Ce n'est pas de la dérive. Quand l'une est modifiée, **mettre à jour toutes ses copies dans le même
changement** :

| Contenu dupliqué                                                                                                                                                                                                                                                                                                                                           | Copies                                                                                                                                                                                                                                                                                              |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Ne jamais écraser en bloc un fichier de paramètres (`settings.json`) ni le fichier d'enregistrement d'un hook pour Copilot CLI : n'y merger que les entrées concernées                                                                                                                                                                                     | [SETUP.md](SETUP.md#copie-et-enregistrement), [hooks/README.md](../hooks/README.md) et [examples/fichiers-de-parametres.md](../examples/fichiers-de-parametres.md) ; pour le seul `~/.claude/settings.json`, chaque `statuslines/claude/<nom>/STATUSLINE.md`                                        |
| Consigne de lire `AGENTS.md` avant toute action                                                                                                                                                                                                                                                                                                            | [AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md) et [.github/copilot-instructions.md](../.github/copilot-instructions.md)                                                                                                                                                                       |
| Règle de suivi des tâches — déclencheur, marqueurs `[ ]` `[~]` `[x]` `[-]`, réaffichage intégral, équivalence des deux suivis                                                                                                                                                                                                                              | [docs/qualite-outils.md §5](qualite-outils.md#5-procédures-et-suivi-de-progression), [examples/instructions-globales.md](../examples/instructions-globales.md) et chaque outil multi-étapes de `skills/` et `agents/`                                                                               |
| Conventions de commit — préfixes admis, 50 mots au plus, sujet sans point final, absence d'attribution d'IA                                                                                                                                                                                                                                                | `scripts/check_commit_msg.py`, [skills/pull-request/conventions-defaut.md](../skills/pull-request/conventions-defaut.md) et [examples/instructions-globales.md](../examples/instructions-globales.md), qui ajoutent la langue, la forme du sujet et le rôle du corps, que le script ne contrôle pas |
| Activation des hooks git (`git config core.hooksPath .githooks`)                                                                                                                                                                                                                                                                                           | [CONTRIBUTING.md §1](CONTRIBUTING.md#1-hooks-git), [README.md](../README.md) et `.githooks/pre-commit`, `.githooks/commit-msg`                                                                                                                                                                      |
| Registre de rédaction — français formel et impersonnel, sans familiarité ni commentaire sur la démarche                                                                                                                                                                                                                                                    | ce document [§1.9](#19-registre-de-rédaction) et [agents/relecture-fr.md](../agents/relecture-fr.md)                                                                                                                                                                                                |
| Tics de rédaction à signaler — « rendre » au sens de *to return*, « la voie » passe-partout, pronom sans antécédent net ou à deux antécédents, virgule entre propositions indépendantes, adjectif sans support nominal, « chez » appliqué à un logiciel, participe sans complément, distributif redoublé, titre ou en-tête de colonne en proposition       | [docs/VOCABULARY.md §7](VOCABULARY.md#7-tics-de-rédaction) et [agents/relecture-fr.md](../agents/relecture-fr.md)                                                                                                                                                                                   |
| Principe sur les termes anglais — garder l'anglais courant, ne pas imposer une traduction rare, poser la question dans le doute, ne pas employer d'anglicisme quand le mot français est courant                                                                                                                                                            | [docs/VOCABULARY.md §1](VOCABULARY.md#1-principe-sur-les-termes-anglais) et [agents/relecture-fr.md](../agents/relecture-fr.md)                                                                                                                                                                     |
| Commande d'enregistrement d'une status line ou d'un hook distribué — interpréteur, options `-NoProfile -NonInteractive -ExecutionPolicy Bypass -File`, chemin écrit avec des slashs ; pour Copilot CLI, seule clé `powershell`, appel par `&` et chemin écrit avec des antislashs                                                                          | `powershell_command()` et `hook_fragment()` de `scripts/install.py`, [SETUP.md §5](SETUP.md#5-hooks) et [§6](SETUP.md#6-status-lines), chaque `statuslines/claude/<nom>/STATUSLINE.md` et chaque `HOOK.md` d'un hook distribué                                                                      |
| Consigne de transmettre l'ancre d'un lien à l'outil de lecture                                                                                                                                                                                                                                                                                             | [hooks/read-anchor/HOOK.md](../hooks/read-anchor/HOOK.md#instruction-à-donner-à-lagent) et [examples/instructions-globales.md](../examples/instructions-globales.md)                                                                                                                                |
| Grille de qualité d'un outil — règles de [qualite-outils.md §1](qualite-outils.md#1-contraintes-de-chargement) à [§9](qualite-outils.md#9-évaluation-et-itération) et [§12](qualite-outils.md#12-ensemble-doutils-liés), dont la délégation à un script et la cohérence d'un ensemble d'outils liés, et checklist du [§11](qualite-outils.md#11-checklist) | [docs/qualite-outils.md](qualite-outils.md#sommaire) et [agents/audit-outil.md](../agents/audit-outil.md)                                                                                                                                                                                           |
| Donnée sensible tenue hors du contexte de l'agent                                                                                                                                                                                                                                                                                                          | ce document [§1.3](#13-aucun-secret-dans-le-dépôt), [agents/audit-outil.md](../agents/audit-outil.md) et [agents/audit-github.md](../agents/audit-github.md)                                                                                                                                        |
| Règle d'accès aux paramètres utilisateur — fichier lu par le seul script de l'outil, valeur jamais transmise à l'agent — et code de lecture de ce fichier, recopié dans le script de chaque outil qui lit un paramètre utilisateur et dans `scripts/install.py`                                                                                            | ce document [§1.11](#111-paramètres-utilisateur), [SETUP.md §8](SETUP.md#8-paramètres-utilisateur), [agents/audit-outil.md](../agents/audit-outil.md) et chaque outil qui lit un paramètre utilisateur, dans ses règles et dans son script                                                          |
| Duplication entre outils exclue des constats, sauf dans un dépôt qui admet la dépendance entre outils                                                                                                                                                                                                                                                      | [agents/audit-outil.md](../agents/audit-outil.md) et [agents/audit-docs.md](../agents/audit-docs.md)                                                                                                                                                                                                |

La ligne relative à la lecture d'`AGENTS.md` s'explique par le chargement des instructions : chaque agent hôte lit son
propre fichier d'entrée, et `AGENTS.md` doit être atteint depuis chacun d'eux. La ligne relative aux fichiers de
paramètres et d'enregistrement, comme celle de l'activation des hooks git, s'explique par les lecteurs de ses copies :
qui installe lit `SETUP.md`, qui écrit un hook lit `hooks/README.md`, qui contribue lit `CONTRIBUTING.md`, qui découvre
le dépôt lit `README.md`, et chaque hook git rappelle la commande qui l'active. Les lignes du suivi des tâches, des
conventions de commit, du registre, des tics de rédaction, des termes anglais, de la commande d'enregistrement, de la
grille de qualité et de la donnée sensible relèvent du [§1.7](#17-auto-suffisance-des-outils), comme la copie de la
règle sur `settings.json` dans `STATUSLINE.md` : ni `docs/` ni `scripts/` ne sont distribués, et aucun outil ne peut y
renvoyer. La ligne de la duplication entre outils en relève aussi : un outil ne s'appuie sur un autre outil que par une
dépendance déclarée, jamais par un lien relatif ; sans dépendance, chacun contient sa copie. La ligne des paramètres
utilisateur en relève à double titre : chaque outil concerné énonce la règle d'accès dans sa documentation, et chaque
script contient son propre code de lecture, que ni les autres outils ni `scripts/install.py` ne peuvent partager
([§1.11](#111-paramètres-utilisateur)). La consigne de transmettre l'ancre d'un lien figure dans le `HOOK.md` distribué,
qui se suffit à lui-même, et dans le template d'instructions globales, que l'utilisateur reprend sans lire le hook. De
même, les templates d'`examples/` se reprennent sans lecture de `docs/` : celui des instructions globales recopie la
règle de suivi des tâches et les conventions de commit, à l'exception de l'absence d'attribution d'IA, qu'assure le
réglage de l'agent hôte ; celui des fichiers de paramètres recopie la règle sur `settings.json`.

### 1.9 Registre de rédaction

Cette règle s'applique à **tout** ce qui est écrit dans ce dépôt : documentation d'outil, documents normatifs,
`README.md`, `AGENTS.md` et ses renvois, ce fichier compris.

- **Français formel et neutre.** Pas de langage familier, pas de réflexion à voix haute, pas de commentaire sur la
  démarche suivie. Concis et impersonnel.
- **Énoncer des exigences, pas des anecdotes.** Écrire « cette étape est obligatoire », pas « ça a déjà posé problème ».
  Documenter ce qui est nécessaire, pas l'historique qui l'a motivé.
- **N'exposer que le résultat.** Ne pas raconter le raisonnement qui a mené à la solution.
- **Termes précis.** Le vocabulaire du projet est fixé par [VOCABULARY.md](VOCABULARY.md#sommaire), qui fait autorité :
  s'y reporter avant d'introduire un terme, et y ajouter tout terme ayant fait l'objet d'une hésitation. Le traitement
  des termes anglais obéit au principe de [VOCABULARY.md §1](VOCABULARY.md#1-principe-sur-les-termes-anglais).
- **Exemples d'une règle générale.** Dans un document normatif, une règle ne prend pour exemple ni un outil du dépôt,
  dont l'évolution est indépendante de celle de la règle, ni un cas emprunté à un domaine étranger au dépôt. Elle
  s'énonce sans exemple quand elle reste claire ; sinon, elle s'illustre par un exemple générique, ou par une valeur de
  la forme `<...>` comme `<script>`. Un outil n'est nommé que pour préciser en quoi il fait exception, comme au
  [§10 de qualite-outils.md](qualite-outils.md#10-écarts-locaux-avec-conventionsmd).
- **Titres en groupe nominal ou à l'infinitif.** Un titre de section ou un en-tête de colonne se rédige en groupe
  nominal — « Fonctionnement », « Exclusions », « Rôle » — ou, s'il désigne une action ou une étape, à l'infinitif —
  « Installer les outils », « 3. Créer la branche ». Il ne se rédige jamais en proposition calquée sur l'anglais : « Ce
  qu'il fait » (*What it does*), « Quand y recourir » (*When to use*), « Où chercher » (*Where to look*), « Incrémenté
  quand » (*Incremented when*). `scripts/validate.py` refuse, hors de `CHANGELOG.md`, un titre ou un en-tête de colonne
  qui commence, après une numérotation éventuelle, par « Ce qu' », « Ce que », « Ce qui », « Quand », « Où »,
  « Pourquoi » ou « Comment » ; il applique le même contrôle, sans tenir compte de la casse, à la partie d'un titre qui
  suit « : » ou « — ».
- **Tout en français.** Un document rédigé en français le reste, même si la demande est formulée dans une autre langue ;
  un nouveau document s'écrit en français.
- **Lignes de 120 caractères.** Dans un fichier Markdown, les lignes d'un paragraphe ou d'un élément de liste se coupent
  à 120 caractères au plus, valeur de la marge droite de l'IDE, et chacune est remplie au maximum. Un paragraphe modifié
  se recoupe en entier, de sorte qu'aucune ligne coupée prématurément ne subsiste. Un lien, cible comprise, et un code
  entre backticks ne se coupent jamais : le retour à la ligne se place avant eux. Aucune ligne ne s'achève sur `«` ni ne
  commence par `»`, `:`, `;`, `?` ou `!`. Un paragraphe ou un élément de liste qu'un lien ou un code fait dépasser 120
  caractères s'entoure des marqueurs `<!-- @formatter:off -->` et `<!-- @formatter:on -->`. Tableaux et blocs de code ne
  sont pas concernés.

Les outils de ce dépôt servent plusieurs agents hôtes — Claude Code et Copilot CLI. Écrire « l'agent » pour désigner
celui qui exécute un outil ; ne nommer Claude ou Copilot que pour un comportement propre à l'un d'eux.

### 1.10 Renvois à une section

Un agent qui suit un lien lit le fichier entier ; muni d'une ancre, le même lien ne lui fait lire que la section visée,
grâce au hook `read-anchor`. Ces règles s'appliquent à tout fichier du dépôt, outils compris, hormis `CHANGELOG.md`.

- **Lien vers une section, jamais de § nu.** Un renvoi à une section est un lien vers son ancre :
  `[§1.7](#17-auto-suffisance-des-outils)` dans le même document,
  `[CONVENTIONS.md §1.9](CONVENTIONS.md#19-registre-de-rédaction)` vers un autre. Une plage comporte un lien sur chacune
  de ses bornes : `[§1](#1-règles-dor) à [§4](#4-agents-agentsnommd)`. Une section non numérotée est désignée par son
  titre. Le signe § ne figure hors d'un lien que dans du code.
- **Lien vers la section concernée.** Un lien qui ne vise qu'une section contient l'ancre de celle-ci. Un lien sans
  ancre vise le fichier entier, que l'agent lit alors d'un bloc ; un lien vers `#sommaire` lui fait lire le sommaire,
  puis la seule section dont la tâche a besoin.
- **Sommaire d'un fichier long.** Un fichier Markdown lu à la demande — document de `docs/`, fichier embarqué d'un
  outil, `HOOK.md`, `STATUSLINE.md` — de plus de 100 lignes s'ouvre, après son introduction, sur une section
  `## Sommaire` qui renvoie à chacune de ses sections de niveau 2. En sont exemptés `SKILL.md` et les fichiers d'agent,
  que l'agent hôte charge en entier ; toute procédure à appliquer intégralement, lue d'un bloc, qui comporte une section
  « Suivi de progression » ; ainsi que `AGENTS.md`, `CLAUDE.md`, `README.md` et `CHANGELOG.md`.
- **Un seul modèle de table pour la table de routage et les sommaires.** Deux colonnes, « Action » et « Section à
  consulter ». L'action s'écrit à l'infinitif (« Ajouter ou modifier une skill ») ; la section à consulter est un lien
  vers son ancre, suivi, quand la section contient une règle impérative, de la mention « — **à suivre
  obligatoirement** », « — **checklist à dérouler** » ou « — **procédure à suivre** ».
- **Sections courtes.** Une section de plus de 50 lignes sans sous-section se découpe en sous-sections regroupées par
  thème, pour qu'un lien vise une portion de 20 à 40 lignes.
- **Renvoi depuis un script ou un workflow.** Dans un commentaire, une docstring ou un message, un renvoi à une section
  s'écrit `chemin.md#ancre`, que l'agent peut passer tel quel à l'outil de lecture. Le chemin part de la racine du dépôt
  pour un script du dépôt, du dossier de l'outil pour un script embarqué. Une ancre accentuée y est encodée,
  `#19-registre-de-r%C3%A9daction` : un message de script s'écrit sans accents, et un script PowerShell en ASCII.

`scripts/validate.py` refuse un § placé hors d'un lien vers une ancre, un fichier long sans sommaire ou dont le sommaire
omet une section de niveau 2 et, dans un script ou un workflow, un renvoi à une section sans ancre ou vers une ancre
introuvable. La longueur des sections n'est pas contrôlée.

### 1.11 Paramètres utilisateur

Un **paramètre utilisateur** est une valeur spécifique à l'utilisateur dont un outil a besoin à l'exécution : jour de
réinitialisation d'un quota, identifiant d'un compte, adresse d'un appareil. Ce paramètre n'est ni versionné ni
installé. Tous les outils le lisent au même emplacement, commun aux agents hôtes :

```text
~/ia-tools-config/local-config.json
```

- **Format.** Un objet JSON plat, composé de paires clé-valeur. Chaque clé est préfixée par le nom de l'outil qui la
  lit : `"rapport-conso.jour_reset": "samedi"`.
- **Déclaration des clés.** Un outil qui lit un paramètre utilisateur déclare ses clés dans une section
  `## Paramètres utilisateur` de son document principal, sous forme d'un tableau à deux colonnes : la clé entre
  backticks, puis le format attendu. `scripts/validate.py` refuse une clé sans le préfixe de l'outil.
- **Lecture par un script seul.** Seul un script lit ce fichier : script Python embarqué d'une skill
  ([§2.4](#24-fichiers-embarqués)), script PowerShell d'un hook ou d'une status line, et `scripts/install.py`. Le script
  emploie la valeur dans sa propre logique et ne transmet à l'agent qu'un statut — paramètre présent, absent ou
  invalide, avec le nom de la clé et le format attendu —, jamais la valeur ni le contenu du fichier.
- **Aucun accès de l'agent.** Un outil ne prescrit jamais à l'agent d'ouvrir, de lire, de rechercher, de modifier ou
  d'afficher ce fichier, ni d'écrire l'une de ses valeurs dans une commande ; les règles de l'outil interdisent
  expressément à l'agent l'accès à ce fichier. L'interdiction vaut pour toute valeur, qu'il s'agisse ou non d'une donnée
  sensible : le script garde la valeur au sein de son propre processus, si bien qu'elle n'entre ni dans le contexte de
  l'agent, ni dans l'historique de la session ([§1.3](#13-aucun-secret-dans-le-dépôt)).
- **Initialisation par l'installation.** `scripts/install.py` vérifie la seule présence des clés déclarées par les
  outils examinés. L'audit nomme chaque clé absente, sans jamais afficher de valeur ; `apply --all` l'ajoute avec une
  valeur provisoire, `<a renseigner : format attendu>`, sans modifier les clés présentes. Un fichier illisible est
  signalé et laissé intact.
- **Renseignement par l'utilisateur.** L'utilisateur remplace lui-même chaque valeur provisoire par sa valeur. Le script
  de l'outil refuse une valeur provisoire comme une valeur invalide. La documentation de l'outil donne, pour chaque clé,
  son nom et le format attendu, jamais une valeur réelle.
- **Fichier de test.** La variable d'environnement `IA_TOOLS_CONFIG`, quand elle est définie, désigne un autre fichier :
  les tests emploient cette variable et ne lisent jamais le fichier réel.
- **Lecteur propre à chaque outil.** Chaque script contient son propre code de lecture du fichier, en application du
  [§1.7](#17-auto-suffisance-des-outils) ; cette duplication est déclarée au
  [§1.8](#18-règles-dupliquées-à-tenir-synchrones).

Pour Claude Code, une règle de refus dans `~/.claude/settings.json` renforce l'interdiction
([SETUP.md §8](SETUP.md#8-paramètres-utilisateur)).

---

## 2. Skills (`skills/<nom>/SKILL.md`)

### 2.1 Front-matter

```yaml
---
name: ma-skill          # OBLIGATOIRE — kebab-case, identique au nom du dossier
description: >-         # OBLIGATOIRE — voir ci-dessous
  Ce que fait la skill, en une phrase. À utiliser quand l'utilisateur
  demande « … », fournit « … », ou pour « … ».
allowed-tools: # FACULTATIF — moindre privilège, voir §2.2
  - Read
  - Bash(git status:*)
model: haiku            # FACULTATIF — voir ci-dessous
---
```

- **`name`** — kebab-case, strictement identique au nom du dossier. Contrôlé par `scripts/validate.py`.
- **`description`** — c'est la chaîne d'après laquelle l'agent décide de déclencher la skill. Deux parties : *ce que
  fait la skill*, puis les **conditions de déclenchement explicites**, introduites par « À utiliser quand… » ou « À
  utiliser pour… ». Les formuler avec les mots que l'utilisateur emploierait réellement, pas avec le vocabulaire interne
  de la skill. La première partie s'écrit **à l'infinitif** — « Convertir un document Markdown… », jamais « Convertit… »
  ni « Cette skill convertit… » : c'est la forme qui désigne une capacité en français, et elle est employée uniformément
  dans tout le dépôt.
- **`allowed-tools`** — facultatif. Il est préférable de le renseigner dans toute nouvelle skill dont le périmètre
  d'outils intégrés est identifiable. Ce champ n'est appliqué que par Claude Code ; Copilot CLI l'ignore, si bien que ce
  champ ne remplace pas les garde-fous énoncés dans le corps de la skill.
- **`model`** — facultatif. Modèle sous lequel Claude Code exécute la skill quand l'utilisateur l'invoque par `/<nom>` ;
  quand l'agent la déclenche de lui-même, la session garde son modèle. Copilot CLI ignore ce champ. Le renseigner par un
  alias générique — `haiku`, `sonnet` — qui désigne toujours la dernière version du modèle, et non par un identifiant
  daté. Ce champ convient à une skill dont le travail du modèle est mineur, le calcul étant confié à un script.

### 2.2 `allowed-tools` — moindre privilège

Quand le champ est renseigné, y lister le **minimum** nécessaire et **restreindre les commandes `Bash`** à un préfixe :
`Bash(git status:*)`, `Bash(adb:*)`. Ne jamais accorder un `Bash` nu, qui revient à ouvrir un interpréteur complet, ni
un interpréteur par son seul nom : `Bash(python:*)` autorise `python -c` et donc l'exécution de tout code. Un script
embarqué est autorisé par son chemin complet ([§2.4](#24-fichiers-embarqués)). N'ajouter `Write` que si la skill écrit
réellement des fichiers.

### 2.3 Structure du corps

Après le front-matter : un titre `#` lisible, une phrase d'introduction, puis les sections utiles dans l'ordre
d'exécution.

- **`## Suivi de progression`** — section placée en tête du corps et avant la procédure, pour une skill de trois étapes
  ou plus ; sa forme et son ordre interne sont fixés par
  [qualite-outils.md §5](qualite-outils.md#5-procédures-et-suivi-de-progression).
- **`## Prérequis`** — ce que la skill requiert, énoncé dans la skill elle-même ; ni la skill ni ses scripts ne
  renvoient vers [PREREQUIS.md](PREREQUIS.md), qui s'adresse à qui développe l'outil dans ce dépôt et n'est pas
  distribué ([§1.7](#17-auto-suffisance-des-outils)).
- **`## Utilisation`** — la commande ou l'appel, dans un bloc de code.
- **`## Instructions`** — le cœur, en **étapes numérotées**, dans l'ordre d'exécution. Chaque étape est impérative et se
  suffit à elle-même. Une skill de **trois étapes ou plus** prescrit en outre de suivre ces étapes dans la liste de
  tâches de la session, selon le protocole de suivi de progression
  ([qualite-outils.md §5.2](qualite-outils.md#52-protocole-de-suivi-de-progression)) : elle fournit sa propre liste de
  phases sous l'en-tête `**Tâches**` plutôt que de réénoncer la règle. Ce qu'elle reprend du protocole se **recopie**
  dans la skill, adapté à sa procédure : le [§1.7](#17-auto-suffisance-des-outils) interdit de renvoyer par un lien à
  [qualite-outils.md](qualite-outils.md#5-procédures-et-suivi-de-progression). Une skill de moins de trois étapes est
  dispensée de ce suivi ; une skill qui couvre plusieurs cas d'usage d'ampleur inégale énumère ceux qui demandent le
  suivi et ceux qui s'en passent, plutôt que de laisser l'agent rejuger la question à chaque exécution.
- **`## Règles`** — les règles impératives, sous forme de liste.
- **`## Limites`** — cas non couverts et comportements connus.

Rédiger les instructions comme des ordres adressés à l'agent (« Lire… », « Vérifier… », « Ne pas… »), pas comme des
conseils. Mettre dans un bloc de code toute commande ou tout template à reproduire tel quel.

### 2.4 Fichiers embarqués

Les scripts, feuilles de style et documents de référence sont placés à côté de `SKILL.md`, dans le dossier de la skill,
et sont référencés par un chemin relatif à ce dossier. La skill appelle le script plutôt que d'en recopier la logique
dans ses instructions. L'installation copie le dossier entier, fichier par fichier ([SETUP.md §3](SETUP.md#3-skills)) :
aucune déclaration n'est nécessaire pour qu'un fichier embarqué soit installé.

**Script embarqué.** Un script de skill s'écrit en Python, avec la seule bibliothèque standard : Python est déjà requis
par l'installation ([PREREQUIS.md](PREREQUIS.md)). Il suit les règles du
[§7](#7-scripts-doutillage-du-dépôt-scripts-et-tests-tests) sur les identifiants, les messages sans accents, la sortie
compacte et les codes de sortie `0` / `1` / `2`.

La skill autorise le script dans `allowed-tools` par une règle contenant son chemin complet, où seuls les arguments
varient : `Bash(python {AGENT_DIR}/skills/<nom>/<script>.py *)`, à laquelle s'ajoute la règle `Bash(python --version)`
pour la vérification du prérequis. Claude Code compare le texte littéral de la commande à cette règle, sans développer
de chemin : la skill prescrit donc d'écrire l'appel exactement sous la forme
`python {AGENT_DIR}/skills/<nom>/<script>.py …`, sans guillemets. Le shell développe lui-même un `~` placé hors
guillemets ; seul Windows PowerShell 5.1 ne le fait pas, et le chemin s'y écrit développé. Un `*` placé avant le chemin
complet laisserait passer tout code, comme `Bash(python:*)`. Un chemin qui contient une espace impose des guillemets :
l'appel passe alors par une demande de confirmation, ce que la section « Utilisation » de la skill signale, sans
renvoyer à la procédure d'installation.

Le script est testé par `tests/test_<script>.py` sans le matériel ni le service qu'il pilote : un faux exécutable y
rejoue des sorties enregistrées. `scripts/validate.py` contrôle la syntaxe du script. Dans un script embarqué, un nom en
majuscules entre accolades serait pris pour un placeholder ([§1.2](#12-aucun-chemin-local-en-dur)), y compris dans une
f-string : l'éviter.

---

## 3. Hooks (`hooks/<nom>/HOOK.md` + script) et status lines

### 3.1 Structure de `HOOK.md`

Pas de front-matter. Sections attendues :

- Titre `# Hook — <nom>` et un paragraphe indiquant ce qui le déclenche.
- **`## Sommaire`** — quand le fichier dépasse 100 lignes ([§1.10](#110-renvois-à-une-section)).
- **`## Fonctionnement`** — comportement, et surtout, dans une sous-section **`### Hors périmètre`**, ce qu'il ne fait
  délibérément pas.
- **`## Installation`** — signaler qu'un hook s'installe en deux temps : copie du script, puis enregistrement. Un hook
  distribué recopie, pour chaque agent hôte, l'entrée à enregistrer. Il ne nomme aucun fichier du dépôt, pas même
  `scripts/install.py` : la procédure d'installation et de mise à jour relève du dépôt, pas de l'outil, et ni `docs/` ni
  `scripts/` ne sont distribués ([§1.7](#17-auto-suffisance-des-outils)). Un hook local au dépôt, jamais installé,
  renvoie à [SETUP.md §2](SETUP.md#2-procédure-dinstallation) plutôt que de recopier la procédure.
- **`## Configuration`** — les paramètres modifiables en tête de script.
- **`## Limites`** — modes de défaillance connus.

### 3.2 Conventions de script

#### 3.2.1 Comportement à l'exécution

- **Ne rien faire quand les conditions ne sont pas réunies.** Vérifier le contexte (extension de fichier, présence d'un
  marqueur de projet, contenu du payload reçu) et sortir silencieusement sinon. Un hook doit être sans effet là où il ne
  s'applique pas.
- **Un hook distribué ne bloque jamais.** Code de sortie 0 en toutes circonstances, les erreurs étant écrites sur la
  sortie d'erreur standard. Un hook installé globalement s'exécute dans tous les projets : une défaillance ne doit
  jamais interrompre le travail en cours.
- **Cas particulier : les hooks de vérification.** Un hook dont l'objet *est* de bloquer, comme `hooks/validate-tool/`,
  bloque volontairement la fin du tour quand son contrôle échoue. C'est la seule catégorie autorisée à le faire, et elle
  est réservée aux hooks enregistrés **au niveau d'un dépôt**, jamais globalement. Un tel hook doit se prémunir contre
  les boucles : il plafonne le nombre de blocages consécutifs dans un même tour, puis se termine sans bloquer. Il ne
  bloque pas non plus en cas d'anomalie d'environnement (interpréteur ou dépendance logicielle absents), qui n'est pas
  un défaut du travail produit.

#### 3.2.2 Contrat d'appel et déclaration

- **Contrat commun aux deux agents hôtes.** Un hook destiné à Claude Code et à Copilot CLI bloque en écrivant sur la
  sortie standard l'objet JSON `{"decision": "block", "reason": "…"}` et en se terminant avec le code 0 : c'est la seule
  forme que les deux agents reconnaissent. Le code 2, bloquant pour Claude Code, ne l'est pour Copilot CLI que sur les
  événements `preToolUse` et `permissionRequest`, où il refuse l'appel d'outil ; sur les autres événements, il ne bloque
  pas l'agent. Sur `preToolUse`, tout autre code non nul refuse aussi l'appel d'outil pour Copilot CLI. La racine du
  projet se lit dans le champ `cwd` du payload, présent pour les deux agents, plutôt que dans une variable
  d'environnement propre à l'un d'eux.
- **Paramètres en tête de script**, pas dispersés dans le corps.
- **Déclaration d'un hook distribué.** Tout dossier `hooks/<nom>/` est soit déclaré dans `DISTRIBUTED_HOOKS` de
  `scripts/install.py`, qui fixe son enregistrement — événement, nom d'outil intégré filtré, filtre `if` propre à Claude
  Code, délai, caractère optionnel —, soit local au dépôt et inscrit dans `LOCAL_SOURCES`. `scripts/validate.py`
  contrôle cette règle. L'événement et le nom d'outil intégré s'écrivent au format de Claude Code (`PreToolUse`,
  `Read`), que Copilot CLI accepte aussi ; le script reçoit le nom de l'agent hôte par un paramètre `-Agent` et produit
  la sortie propre à chacun.
- **Hook optionnel.** Un hook distribué qui requiert un logiciel tiers absent de la plupart des environnements, comme un
  IDE, est déclaré avec `"optional": True` dans `DISTRIBUTED_HOOKS` : `scripts/install.py` ne l'installe que sur demande
  explicite de l'utilisateur, puis le met à jour comme tout autre hook. `scripts/validate.py` contrôle que la clé est un
  booléen.
- **Composant hors de `{AGENT_DIR}`.** Un composant d'un hook qui s'installe ailleurs que sous `{AGENT_DIR}`, comme un
  plugin d'IDE, se place sous `ide-plugins/<nom du hook>/`, dossier jamais distribué ; le `HOOK.md` en décrit la
  compilation et l'installation, et désigne ce dossier par l'URL du dépôt, pas par un lien relatif.

#### 3.2.3 Compatibilité PowerShell

- **PowerShell 7 seul.** Le script d'un hook ou d'une status line, distribué ou local au dépôt, s'exécute sous
  PowerShell 7 (`pwsh`) ; Windows PowerShell 5.1 n'est pas pris en charge. Un hook distribué ne déclare pas
  `#Requires` : le refus de s'exécuter produirait une erreur, alors qu'un tel hook ne doit jamais bloquer l'agent hôte.
- **Fichier en ASCII**, commentaires compris : le script se lit à l'identique quel que soit l'encodage supposé. Un
  caractère non ASCII se construit par son code (`[char]0x2502`). `scripts/validate.py` refuse tout caractère non ASCII
  dans un script PowerShell de `hooks/` ou de `statuslines/`.

### 3.3 Status lines (`statuslines/claude/<nom>/`)

Une status line est un dossier dont Claude Code exécute le script à chaque rafraîchissement de sa barre d'état. Elle est
**propre à Claude Code**, ce que signale le dossier `claude/` de son chemin : `scripts/install.py` ne l'examine pour
aucun autre agent hôte, et `scripts/validate.py` refuse sous `statuslines/` tout dossier qui ne porte pas le nom d'un
agent hôte pour lequel `install.py` gère des status lines. L'installation ne reprend pas ce dossier intermédiaire : la
cible est `~/.claude/statuslines/<nom>/`.

- **`STATUSLINE.md`**, sans front-matter, reprend les sections de `HOOK.md` ([§3.1](#31-structure-de-hookmd)), à ceci
  près que « Affichage » remplace « Fonctionnement » : « Affichage » (avec sa sous-section « Hors périmètre »),
  « Installation », « Configuration » et « Limites ». Comme un hook distribué, il recopie le fragment `statusLine` à
  enregistrer et ne nomme aucun fichier du dépôt, pas même `scripts/install.py`
  ([§1.7](#17-auto-suffisance-des-outils)).
- **`statusline.ps1`** lit le payload JSON sur son entrée standard et écrit une ligne sur sa sortie standard. Il ne fait
  aucun appel au modèle.
- **La status line n'échoue jamais.** Quand le payload est absent, illisible ou incomplet, le script produit un
  affichage réduit et se termine avec le code 0, sans rien écrire sur la sortie d'erreur. Tout champ facultatif du
  payload est lu de façon tolérante.
- **La status line est sans état.** Elle n'écrit aucun fichier : elle s'exécute plusieurs fois par minute.
- **PowerShell 7 et fichier en ASCII**, selon les règles du [§3.2.3](#323-compatibilité-powershell).
- **Paramètres en tête de script** ; la variable d'environnement `NO_COLOR` désactive les couleurs.
- **Tests.** Chaque affichage est vérifié par `tests/test_statusline.py`, sur des payloads couvrant les champs absents
  ou nuls.

---

## 4. Agents (`agents/<nom>.md`)

Un agent est une **manière de réfléchir** réutilisable : une persona spécialisée, avec son propre contexte et un jeu
d'outils restreint, pour une tâche dont le raisonnement se répète alors que les données changent à chaque fois.

Préférer une **skill** quand la tâche est une suite d'étapes fixes avec une sortie unique — c'est le cas de la plupart
des outils. Réserver l'**agent** au cas où c'est l'analyse elle-même qui est réutilisable : `audit-docs` examine des
dépôts différents à chaque appel, mais applique toujours les mêmes critères.

### 4.1 Front-matter

```yaml
---
name: mon-agent         # OBLIGATOIRE — kebab-case, identique au nom du fichier
description: >-         # OBLIGATOIRE — ce qu'il analyse + déclencheurs explicites
  Ce que l'agent analyse et produit. À utiliser quand l'utilisateur
  demande « … », ou délègue directement à l'agent mon-agent.
tools: Read, Grep, Glob # OBLIGATOIRE — moindre privilège
---
```

- **`description`** — c'est d'après elle que l'agent hôte décide de la délégation automatique. Y énoncer les conditions
  de déclenchement aussi explicitement que dans une skill, et, comme pour une skill, en écrire la première partie **à
  l'infinitif** — « Auditer la structure documentaire… », jamais « Audite… » ([§2.1](#21-front-matter)).
- **`tools`** — noms simples d'outils intégrés (`Read`, `Grep`, `Glob`, `Edit`, `Write`, `Bash`), et non les règles
  restreintes à un préfixe `Bash(cmd:*)` des skills. Appliquer le moindre privilège : **omettre `Write`, `Edit` et
  `Bash` sauf besoin réel**. Un agent d'analyse privé d'outil intégré d'écriture ne peut pas rapporter une modification
  qu'il n'a pas faite — c'est une garantie, pas une restriction subie. Ces noms sont ceux de Claude Code ; Copilot CLI
  les fait correspondre aux siens (`read` pour `Read`, `search` pour `Grep` et `Glob`, `edit` pour `Edit` et `Write`,
  `execute` pour `Bash`, `todo` pour `TodoWrite`) et ignore un nom qu'il ne connaît pas. Les écrire sous la forme de
  Claude Code, forme qui vaut pour les deux agents hôtes.
- **Outil de liste de tâches** — l'accorder quand l'agent applique le protocole de suivi de progression
  ([§4.2](#42-corps)), pour que le suivi par l'outil de la session reste disponible là où la session l'expose. Cet outil
  gère une liste d'étapes, pas des fichiers : l'accorder ne contredit pas le moindre privilège d'un agent en lecture
  seule. Son absence n'est pas un défaut — l'agent écrit alors le bloc `**Tâches**` dans sa réponse, suivi équivalent et
  non repli ([qualite-outils.md §5](qualite-outils.md#5-procédures-et-suivi-de-progression)) — mais l'agent doit nommer
  le suivi qui s'applique d'après les outils qu'il a réellement reçus. Le nom exact de l'outil dépend de la session : ne
  pas supposer qu'il est exposé.
- **`model`** — **ne pas renseigner** sauf raison précise et énoncée. Sans ce champ, l'agent hérite du modèle de la
  session, ce qui convient dans presque tous les cas.

### 4.2 Corps

Un titre `#`, une introduction courte qui pose la persona, puis les sections qui décrivent **comment l'agent
raisonne** : ses conventions, ses critères, ses garde-fous, et une procédure numérotée. La `description` du front-matter
dit *quand* l'agent intervient ; le corps dit *comment* il procède.

Un agent dont la procédure compte **trois étapes ou plus** prescrit de suivre ces étapes dans la liste de tâches de la
session, aux mêmes conditions qu'une skill ([§2.3](#23-structure-du-corps)) : protocole recopié et non désigné par un
lien, liste de phases fournie sous l'en-tête `**Tâches**`, cas d'usage énumérés pour un agent qui en couvre plusieurs,
outil de liste de tâches accordé dans `tools` ([§4.1](#41-front-matter)), section dédiée en tête du corps et avant la
procédure. Deux exigences s'ajoutent, propres aux sous-agents : **nommer le suivi** qui s'applique d'après les outils
accordés, et **répéter la liste terminée en tête du rapport final** — l'appelant lit ce rapport, pas le déroulement du
travail. Le protocole complet est décrit dans
[qualite-outils.md §5](qualite-outils.md#5-procédures-et-suivi-de-progression).

Un agent est un outil distribué sans `docs/` : le [§1.7](#17-auto-suffisance-des-outils) s'applique, y compris sa règle
sur les dépendances entre outils.

---

## 5. Checklist — ajouter un outil

Un outil n'est pas terminé tant que tout ceci n'est pas fait :

- [ ] **[README.md](../README.md)** — l'outil figure dans l'inventaire, décrit en une phrase ; le détail reste dans son
  propre fichier.
- [ ] **Status line** — `STATUSLINE.md` et `statusline.ps1` présents, cas d'affichage ajoutés à
  `tests/test_statusline.py`.
- [ ] **[AGENTS.md](../AGENTS.md)** — une règle d'usage est ajoutée **uniquement** si l'outil doit être déclenché dans
  des situations précises.
- [ ] **Front-matter conforme** au [§2](#2-skills-skillsnomskillmd) ou au [§4](#4-agents-agentsnommd) — sans objet pour
  un hook ou une status line —, aucun chemin local en dur, moindre privilège respecté.
- [ ] **Dépendances** — tout autre outil du dépôt qu'emploie l'outil figure dans la carte de
  [README.md](../README.md#dépendances-entre-outils), et sa présence est vérifiée dans les prérequis de l'outil
  dépendant ([§1.7](#17-auto-suffisance-des-outils)).
- [ ] **Prérequis système** — toute commande système qu'exige l'outil figure dans le tableau des prérequis de
  [README.md](../README.md#prérequis), entre backticks dans la première colonne, avec le nom de l'outil entre backticks
  dans la seconde ; une commande que `scripts/install.py` ne reconnaît pas encore s'ajoute à `PREREQUISITE_COMMANDS`.
- [ ] **Aucun secret ni fichier produit à l'exécution** n'est versionné.
- [ ] **Aucune donnée sensible ne transite par le contexte de l'agent** : un script la lit et l'emploie
  ([§1.3](#13-aucun-secret-dans-le-dépôt)).
- [ ] **Paramètres utilisateur déclarés** — chaque clé que lit l'outil figure, avec son format attendu, dans la section
  `## Paramètres utilisateur` de son document principal ([§1.11](#111-paramètres-utilisateur)).
- [ ] **Protocole de suivi de progression** appliqué si la procédure compte trois étapes ou plus — en-tête `**Tâches**`
  et marqueurs `[ ]` `[~]` `[x]` `[-]`, contrôlés par `scripts/validate.py` — ou son omission délibérément assumée
  ([qualite-outils.md §5](qualite-outils.md#5-procédures-et-suivi-de-progression)).
- [ ] **Journal des modifications** — une entrée figure sous `[Non publié]`
  ([CONTRIBUTING.md §4.2](CONTRIBUTING.md#42-journal-des-modifications)).
- [ ] **`python scripts/validate.py` passe.**

## 6. Checklist — ajouter un document normatif

Un document normatif énonce des règles du dépôt — conventions, procédures — ou en explique le *pourquoi* (harnais,
injection de contexte, stratégie de modèles…). Ce n'est pas un outil : aucune règle des
[§1.1](#11-arborescence-et-nommage) à [§4](#4-agents-agentsnommd) ne s'y applique, hormis le registre de rédaction. Il
n'est pas terminé tant que tout ceci n'est pas fait :

- [ ] Il est **enregistré dans [DOC_MAP.md](DOC_MAP.md)**, dans la table « Sections à consulter », par une ligne dont
  l'action s'écrit à l'infinitif et dont le lien vise la section concernée ([§1.10](#110-renvois-à-une-section)).
- [ ] S'il dépasse 100 lignes, il s'ouvre sur un **sommaire** complet, de même forme que la table de routage
  ([§1.10](#110-renvois-à-une-section)).
- [ ] **Aucune liste parallèle dans `AGENTS.md`.** `AGENTS.md` ne renvoie directement à un document normatif que
  lorsqu'une de ses propres règles en dépend — c'est le cas de `CONVENTIONS.md`, cité par le DoD (*Definition of Done*)
  et par la règle de registre, de `VOCABULARY.md`, cité par le DoD, de `SETUP.md`, cité par la règle d'installation, et
  de `CONTRIBUTING.md`, cité par la règle git. Un tel renvoi, ponctuel et justifié, est admis ; une liste parallèle à
  celle de la table ne l'est pas.
- [ ] Il contient son **lien de retour**, sous son introduction :
  `Enregistré dans la table de routage : [DOC_MAP.md](DOC_MAP.md).`
- [ ] Le **registre de rédaction** ([§1.9](#19-registre-de-rédaction)) est respecté.

**Contrôles mécaniques.** `scripts/validate.py` vérifie l'enregistrement dans la table, la présence du lien de retour et
celle d'un sommaire complet. Il refuse aussi un titre ou un en-tête de colonne qui commence par « Ce qu… », « Quand »,
« Où », « Pourquoi » ou « Comment », et un § placé hors d'un lien vers une section. Le reste du registre de rédaction et
du placement des liens **n'est pas** vérifié mécaniquement : ce sont des règles en prose, à appliquer délibérément.

---

## 7. Scripts d'outillage du dépôt (`scripts/`) et tests (`tests/`)

Un script de `scripts/` n'est **pas un outil** : il n'est jamais distribué vers `{AGENT_DIR}` et aucune règle des
[§1.1](#11-arborescence-et-nommage) à [§4](#4-agents-agentsnommd) ne s'y applique, hormis les règles d'or
[§1.2](#12-aucun-chemin-local-en-dur), [§1.3](#13-aucun-secret-dans-le-dépôt), [§1.5](#15-aucune-attribution-doutil-dia)
et le registre de rédaction. Il sert à l'entretien du dépôt lui-même. `validate.py` contrôle les sources ; `install.py`
mène l'installation ([SETUP.md §2](SETUP.md#2-procédure-dinstallation)) ; `check_commit_msg.py` contrôle les messages de
commit pour le hook git `commit-msg` et pour la CI, qui lui soumet en outre le titre et la description d'une PR
([CONTRIBUTING.md §3](CONTRIBUTING.md#3-vérifications-mécaniques)) ; `changelog.py` contrôle le journal des
modifications et en extrait la section d'une version
([CONTRIBUTING.md §4.2](CONTRIBUTING.md#42-journal-des-modifications)).

Les suites de tests `test_*.py` se trouvent sous `tests/`, jamais sous `scripts/`, qui ne contient que les scripts
d'outillage décrits ci-dessus ; `scripts/validate.py` signale une suite de tests placée sous `scripts/`. Écrits avec
pytest ([§7.4](#74-tests)), les tests couvrent les contrôles de `validate.py`, de `check_commit_msg.py` et de
`changelog.py`, l'installation par `install.py`, l'affichage des status lines, les scripts des hooks distribués et les
scripts embarqués des skills ; tout contrôle ajouté à l'un des trois premiers scripts reçoit, dans la suite de tests de
ce script, son cas construit pour échouer. La suite de tests propre à un seul outil est inscrite, avec le dossier de cet
outil, dans le job `changes` de `.github/workflows/validate.yml`, pour ne s'exécuter que si une PR modifie cet outil ;
une suite non inscrite s'exécute à chaque PR ([CONTRIBUTING.md §3](CONTRIBUTING.md#3-vérifications-mécaniques)). Les
règles ci-dessous s'appliquent aux tests comme aux scripts.

### 7.1 Langage et structure

- **Python.** C'est le langage d'outillage du dépôt. PowerShell est réservé aux scripts de hook, où le contrat d'appel
  l'impose, et aux scripts de status line.
- **Racine dérivée du fichier** : `ROOT = Path(__file__).resolve().parent.parent`. Aucun chemin local en dur
  ([§1.2](#12-aucun-chemin-local-en-dur)) ; une valeur propre à la machine est dérivée ou fournie par une option de
  ligne de commande.
- **Identifiants en anglais, textes en français.** Fonctions, variables, constantes, paramètres, options de ligne de
  commande et noms de test sont en anglais ; messages affichés, docstrings et commentaires restent en français. Les clés
  de la sortie `--json` d'`install.py` et ses valeurs énumérées (noms de classe, états de la status line) font
  exception : interface publique, elles ne changent qu'avec une version `MAJEUR`
  ([CONTRIBUTING.md §4.1](CONTRIBUTING.md#41-numérotation)).

### 7.2 Sortie

- **Messages sans accents.** La sortie s'affiche dans une console PowerShell, dont l'encodage par défaut corrompt les
  caractères accentués ([PREREQUIS.md](PREREQUIS.md)). Le vocabulaire reste celui de
  [VOCABULARY.md](VOCABULARY.md#sommaire).
- **Sortie compacte.** Un récapitulatif par classe, le détail seulement pour ce qui appelle une suite. Un contrôle
  verbeux encombre le contexte et cesse d'être relancé.
- **Codes de sortie `0` / `1` / `2`** : `0` le contrôle passe, `1` le contrôle est en échec ou l'usage est erroné, `2`
  anomalie d'environnement — dépendance logicielle absente —, distincte d'un défaut du travail produit. Le code de
  sortie donne le verdict : l'agent n'a pas à relire la sortie pour savoir s'il reste quelque chose à faire. Les tests
  suivent les codes de sortie de pytest, où `0` signifie aussi que tout passe.

### 7.3 Dépendances et DoD

- **Aucune dépendance logicielle nouvelle** sans l'inscrire dans [PREREQUIS.md](PREREQUIS.md).
- **DoD** : les conditions à remplir avant de tenir un script pour terminé figurent dans
  [AGENTS.md](../AGENTS.md#definition-of-done--boucle-de-vérification).

Un script qui écrit hors du dépôt n'écrase jamais un contenu qu'il ne saurait reconstituer : il le signale et laisse
l'utilisateur trancher.

### 7.4 Tests

Les tests s'écrivent avec [pytest](https://docs.pytest.org/) et s'exécutent en parallèle avec
[pytest-xdist](https://pytest-xdist.readthedocs.io/), selon la configuration de [`pytest.ini`](../pytest.ini). Une suite
de tests est un fichier `tests/test_*.py` ; elle se lance par `python -m pytest tests/test_<nom>.py`.

- **Écriture propre à pytest.** Une vérification est une instruction `assert` et la préparation d'un test, une fixture ;
  `unittest.TestCase` n'est pas employé ; de `unittest`, seul le module `mock` l'est. Un dossier temporaire provient de
  la fixture `tmp_path`. Ce qui sert à plusieurs suites se place dans [`tests/conftest.py`](../tests/conftest.py).
- **Un cas, un test.** Des cas indépendants se déclarent par `pytest.mark.parametrize`, pour être répartis entre les
  processus. La fixture `subtests` est réservée aux cas peu coûteux ou qui partagent un même état.
- **Tests indépendants.** Un test ne dépend ni de l'ordre d'exécution ni du résultat d'un autre test. Les tests qui ne
  peuvent pas s'exécuter en même temps portent une même marque `pytest.mark.xdist_group`, qu'un commentaire justifie.
- **Prérequis absent : échec.** Un test dont un prérequis manque échoue avec un message explicite ; le test n'est pas
  ignoré.

Démarrer un processus coûte souvent plus cher que le contrôle qu'il exécute. Un test n'en démarre donc que lorsque le
comportement vérifié dépend de ce démarrage.

- **Script Python exécuté dans le processus du test.** La suite appelle le script au moyen de la fonction `run_script`
  de [`tests/inprocess.py`](../tests/inprocess.py), ou importe la fonction à vérifier ; les faux exécutables Python que
  le script lance s'exécutent eux aussi dans le processus du test (`fakes`). Chaque suite qui emploie `run_script`
  comporte un test de parité, qui compare le résultat obtenu dans le processus du test à celui d'un lancement réel
  (`process=True`).
- **Résultat identique calculé une fois par processus.** Une lecture qui donne le même résultat pour tous les tests
  d'une suite n'est effectuée qu'une fois dans chaque processus de pytest-xdist, à condition de porter sur un état
  qu'aucun test ne modifie.
- **Exception justifiée.** Un commentaire, dans le test, indique ce qui empêche d'appliquer l'une de ces règles.

---

## 8. Référence rapide

| Aspect                        | Skill                                                                | Agent                                                                                     | Hook                                                                                                                                                                                   | Status line                                                                                                                                               |
|-------------------------------|----------------------------------------------------------------------|-------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| Emplacement                   | `skills/<nom>/`                                                      | `agents/<nom>.md`                                                                         | `hooks/<nom>/`                                                                                                                                                                         | `statuslines/claude/<nom>/`                                                                                                                               |
| Fichier canonique             | `SKILL.md` (front-matter)                                            | le fichier lui-même (front-matter)                                                        | `HOOK.md` (sans front-matter)                                                                                                                                                          | `STATUSLINE.md` (sans front-matter)                                                                                                                       |
| Identité                      | `name` identique au nom du dossier                                   | `name` identique au nom du fichier                                                        | nom du dossier                                                                                                                                                                         | nom du dossier                                                                                                                                            |
| Déclenchement                 | `description` / `/nom`                                               | `description` ou délégation explicite                                                     | événement de session                                                                                                                                                                   | rafraîchissement de la barre d'état                                                                                                                       |
| Restriction d'outils intégrés | `allowed-tools` (règles restreintes à un préfixe ; Claude Code seul) | `tools` (noms simples, forme Claude Code)                                                 | garde-fous dans le script                                                                                                                                                              | sans objet : aucun appel au modèle                                                                                                                        |
| Fichiers embarqués            | scripts, styles, références                                          | `agents/docs/<nom>/`                                                                      | le script                                                                                                                                                                              | `statusline.ps1`                                                                                                                                          |
| Installation                  | copie du dossier sous `{AGENT_DIR}/skills/`                          | copie du fichier sous `{AGENT_DIR}/agents/`, renommé en `<nom>.agent.md` pour Copilot CLI | copie **et** enregistrement, propre à chaque agent hôte, menés par `install.py` et inclus dans `--all`, sauf pour un hook optionnel non installé ; hook local au dépôt jamais installé | copie sous `~/.claude/statuslines/` **et** clé `statusLine`, enregistrée par `install.py` sur identifiant confirmé ou mergée à la main ; Claude Code seul |
