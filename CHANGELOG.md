# Journal des modifications

Les changements notables de chaque version, du point de vue de qui installe les outils. Le format suit
[Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), avec des rubriques repérées par un emoji et rapprochées des
préfixes de commit ; la numérotation des versions et la liste des rubriques sont décrites dans
[CONTRIBUTING.md](docs/CONTRIBUTING.md#4-publier-une-version).

## [Non publié]

## [3.1.0] - 2027-01-01

### 🚀 Nouveautés

- `scripts/install.py` enregistre la version des outils installés dans `version-ia-tools.json`, à côté du fichier de
  paramètres utilisateur, après chaque installation complète des outils pour un agent hôte
  ([SETUP.md](docs/SETUP.md#rapport-du-script)). Une installation existante est enregistrée au prochain `apply --all`
  sans `--tool`, `--scope` ni `--target`. La clé `additional_unpublished_changes` y vaut `true` quand les outils
  installés comportent aussi des changements pas encore publiés.

### 🧹 Maintenance

- `scripts/install.py` : commentaires alignés sur le vocabulaire du dépôt.

## [3.0.1] - 2026-12-25

### 🐛 Corrections

- Hook `idea-save-actions` : les *Actions on Save* s'appliquent désormais quand la commande change de dossier avant le
  commit (`cd <dossier> && git commit`), y compris par un chemin de Git Bash (`/c/dossier`), également reconnu après
  `git -C`. Auparavant, le hook ignorait ce changement de dossier et pouvait traiter les fichiers d'un autre dépôt.
- Hook `idea-save-actions` : les fichiers qu'indexe un `git add` placé avant le commit dans la même commande sont
  désormais traités.
- Hook `idea-save-actions` : une note signale tout commit pour lequel aucun dépôt git n'est trouvé ; le hook se
  terminait jusqu'ici sans rien signaler dans la plupart des cas.
- Hook `idea-save-actions` : sous Claude Code, le hook se déclenche désormais aussi quand une option globale de git
  autre que `-C` précède `commit` (`git -c <clé>=<valeur> commit`) et quand la commande appelle `git.exe`. Relancer
  `python scripts/install.py`, puis la commande `apply` qu'indique son résumé, pour mettre à jour l'enregistrement du
  hook (#182).
- Hook `idea-save-actions` : un commit lancé avec `--git-dir` ou `--work-tree` est désormais détecté, que la valeur de
  l'option suive un `=` ou occupe le mot suivant, et son dépôt est déterminé d'après ces options. Auparavant, le hook ne
  détectait pas ce commit, ou ignorait l'option et pouvait traiter les fichiers du dépôt du dossier courant. Une note
  signale `--git-dir` employé sans `--work-tree` hors de la racine du worktree (#185).
- Hook `idea-save-actions` : les variables `GIT_DIR` et `GIT_WORK_TREE` définies dans la commande sont désormais prises
  en compte, de même qu'un changement de dossier dans un sous-shell (`(cd <dossier> && git commit)`). Un changement de
  dossier placé dans une structure de contrôle donne lieu à une note. Dans ces cas, le hook pouvait jusqu'ici traiter
  les fichiers du dépôt du dossier courant.
- Hook `idea-save-actions` : sous Claude Code, le hook ne se déclenche plus deux fois pour une même commande Bash qui
  contient `$()`, des backticks ou une variable. Relancer `python scripts/install.py`, puis la commande `apply`
  qu'indique son résumé, pour mettre à jour l'enregistrement du hook.

### 📝 Documentation

- `HOOK.md` du hook `idea-save-actions` : formulations ambiguës corrigées (#184).
- `SETUP.md` et `hooks/README.md` : les règles sur la conduite de l'installation par l'agent et sur la déclaration d'un
  hook n'y sont plus répétées ; un renvoi mène au document qui les fixe.

### 🧹 Maintenance

- Skills `clean-android-tv`, `pull-request`, `release` et `setup-harness`, agents `audit-docs`, `audit-github`,
  `audit-outil` et `relecture-fr` : consigne de suivi de progression reformulée, sans changement de comportement (#188).
- DoD (`AGENTS.md`) : il couvre désormais les plugins d'IDE et exige l'entrée du journal ainsi que, pour un document
  Markdown, la réussite de `scripts/validate.py`.
- `scripts/changelog.py` : une PR qui modifie `ide-plugins/` doit comporter une entrée du journal.
- `scripts/validate.py` : un document de `docs/` doit figurer dans la table de `DOC_MAP.md` ; un lien placé dans la
  prose de ce fichier ne suffit plus.

## [3.0.0] - 2026-12-23

### 💥 Action requise

- Status line `usage-session`, hooks `read-anchor` et `idea-save-actions` : PowerShell 7 (`pwsh`) est requis ; Windows
  PowerShell 5.1 n'est plus pris en charge. Installer PowerShell 7 (`winget install Microsoft.PowerShell`), puis
  relancer `python scripts/install.py` : l'audit signale tout hook et toute clé `statusLine` dont la commande emploie
  encore l'interpréteur `powershell`. Le remplacement de la clé `statusLine` se confirme par son identifiant ; `--all`
  ne l'inclut pas.

### 🔄 Modifications

- Template des fichiers de paramètres : le niveau d'effort est enregistré pour Opus 5.6 et Sonnet 5.6, à `medium`, et ne
  l'est plus pour Opus 5.5 et Sonnet 5.5.
- Template d'instructions globales : il ne contient plus de règle sur l'attribution d'IA ; cette attribution est
  désormais retirée par le seul réglage de l'agent hôte : clé `attribution` à `false` pour Claude Code, clé
  `includeCoAuthoredBy` à `false` pour Copilot CLI.

### 🐛 Corrections

- Template des fichiers de paramètres : la clé `attribution` à `false` remplace les chaînes vides de `commit` et de
  `pr` et retire aussi le lien de la session claude.ai (ligne `Claude-Session`), que Claude Code ajoute aux commits
  d'une session cloud ou Remote Control, même quand `attribution.commit` est vide. Une version ancienne de Claude Code
  refuse cette valeur et ignore alors tout le fichier de paramètres.
- Skill `release` : quand la skill `pull-request` manque, la copie à la main de son dossier n'est plus proposée ; cette
  copie laissait en place les placeholders, que `scripts/install.py` remplace (#170).

### 🧹 Maintenance

- Skill `release` : la phrase sur le refus d'un dépôt dont aucun dépôt distant ne s'appelle `origin` indique que le
  refus
  porte sur le dépôt, et non sur ses dépôts distants ; une phrase qui comportait deux deux-points est reprise (#175).

## [2.6.0] - 2026-12-08

### 🔄 Modifications

- Agent `relecture-fr` : un titre ou un en-tête de colonne à l'infinitif qui désigne une action ou une étape n'est plus
  relevé comme un écart ; seul le titre en proposition calquée sur l'anglais l'est encore (#136).
- Agent `relecture-fr` : la flèche « → » ou le signe « = » employés comme connecteurs dans une phrase sont relevés, hors
  code et formules (#144).
- Agent `relecture-fr` : l'adjectif ou le participe détaché en tête de consigne et « à défaut » suivi d'une autre
  forme que ce qu'il remplace sont relevés (#158).

### 🐛 Corrections

- Hook `validate-tool` : un compteur de blocages non numérique ne produit plus d'erreur PowerShell et repart de zéro ;
  un compteur inaccessible en écriture, qui rendait l'anti-boucle inopérant, fait rendre la main avec un avertissement
  (#145).

### 📝 Documentation

- Hook `validate-tool` : dans `HOOK.md`, la flèche « → » employée comme connecteur cède la place au deux-points (#144).
- Hook `validate-tool` : dans `HOOK.md`, l'ordre de recherche de la racine du projet est énoncé par « à défaut » suivi
  de la même forme que ce qu'il remplace (#158).

### 🧹 Maintenance

- Agent `audit-outil` : deux formulations ambiguës reprises, le pronom de « puis le relancer » et « faire sauter une
  vérification » (#137).
- `scripts/install.py` : dans les commentaires, « fichier installé » remplace « cible » pour désigner le fichier
  présent dans `{AGENT_DIR}`, et « version du dépôt » remplace « rendu », calque de *rendered*, conformément au
  vocabulaire du dépôt (#149, #161).
- Hook `idea-save-actions` : dans un commentaire du script, « renvoyé » remplace « rendu », calque de *returned* (#161).
- Agents `audit-docs`, `audit-github`, `audit-outil` et `relecture-fr` : la section « Cas d'utilisation » devient « Cas
  d'usage », terme fixé par le vocabulaire du dépôt ; `relecture-fr` propose ce titre en exemple (#142).
- Skills `clean-android-tv`, `pull-request`, `release` et `setup-harness`, agents `audit-docs`, `audit-github` et
  `audit-outil` : la flèche « → » et le signe « = » employés comme connecteurs dans la prose cèdent la place au verbe ou
  au connecteur qu'ils remplaçaient, conformément au vocabulaire du dépôt (#144).
- Skills `clean-android-tv`, `pull-request` et `release`, agent `audit-github` : un adjectif détaché en tête de
  consigne et « à défaut » suivi d'une autre forme que ce qu'il remplace cèdent la place à une subordonnée ou à la
  forme attendue ; dans `audit-github`, « patterns » remplace « motifs » pour une recherche par Grep, conformément au
  vocabulaire du dépôt (#158).

## [2.5.0] - 2026-12-07

### 🚀 Nouveautés

- Agent `relecture-fr` : quand l'appelant désigne les passages modifiés, les écarts relevés ailleurs dans le document
  sont rapportés à part, dans une section « Écarts hors périmètre ». Quand le rapport comporte de tels écarts ou des
  récurrences, il se clôt sur la suite à proposer à l'utilisateur : une issue GitHub si le dépôt a un dépôt distant sur
  GitHub, sinon une seconde branche de travail, et, rarement, la correction de ces écarts dans la branche en cours.

### 🔄 Modifications

- Skill `pull-request` : dans les conventions par défaut, la modification des instructions exécutées par un agent se
  classe d'après son effet — `feat`, `fix` ou `refactor` — et non plus sous `docs`, réservé au texte destiné au seul
  lecteur humain.

### 🐛 Corrections

- Skill `pull-request` : après le merge, une branche locale dont la PR a fait l'objet d'un rebase sur GitHub par
  « Update branch » n'est plus classée `divergente`. Quand chacun de ses commits a son équivalent, de même contenu, dans
  la PR mergée, la branche est classée `equivalente` et supprimable comme une branche `identique` ; pour une branche
  `divergente`, `commits_locaux` ne compte plus que les commits sans équivalent dans la PR (#107).
- Skill `release` : l'intitulé de la phase 7 et la description se lisent « vérifier la Release ou, dans un dépôt sans
  dépôt distant, le tag », sans l'ambiguïté de « le tag sans dépôt distant ».
- Skill `release` : la description nomme l'objet livré, « livrer cette clôture », là où le pronom « la » admettait deux
  antécédents (#112).
- Agent `audit-github` : la règle du bloc `permissions` se lit sans ambiguïté. Sans bloc au niveau du workflow, tout job
  dépourvu de son propre bloc donne lieu à un constat, même quand d'autres jobs en comportent un ; l'absence de bloc au
  niveau du workflow, quand chaque job a le sien, reste une suggestion mineure. La gravité « majeur » vise un job
  dépourvu de bloc propre, et non plus « un workflow sans bloc » (#115).
- Skill `clean-android-tv` : la phase 4 et le template du journal nomment le journal (« Le journal suit le template du
  journal »), là où les pronoms « Il », « l' » et « le » admettaient deux antécédents (#116).
- Agents `audit-docs`, `audit-github`, `audit-outil` et `relecture-fr` : la section « Cas d'utilisation » s'ouvre sur
  « À employer pour… », là où la phrase introduite par « Pour » n'avait pas de proposition principale (#120).
- Agent `audit-github` : la forme de citation d'un réglage lu par l'API GitHub, `sortie gh api <chemin>, champ <champ>`,
  n'est plus coupée par un retour à la ligne. La phrase qui la contient nomme ce que désigne chaque citation, « la règle
  enfreinte » et « le réglage en cause » ; la rubrique « Réglages en ligne » du rapport « se limite à l'état des
  réglages » (#122).
- Agent `audit-github` : « Réglages du dépôt sur GitHub » remplace « Réglages en ligne » dans tout l'agent, rubrique
  du rapport comprise. Le libellé désigne les réglages que lit l'API GitHub, par opposition à ceux que contiennent
  les fichiers du dépôt (#131).

### 🧹 Maintenance

- Skill `pull-request` : le terme « worktree » remplace « arbre de travail », conformément au vocabulaire du dépôt.
- Skill `release` : le terme « worktree » remplace « copie de travail », conformément au vocabulaire du dépôt (#111).
- Skills, agents et hooks : « porter » au sens de contenir cède la place à « contenir », « comporter » ou à un verbe
  plus précis, règle de suivi des tâches comprise : une phase abandonnée « s'accompagne d'une raison courte » et une
  phase en cours « est marquée `[~]` » (#113).

## [2.4.0] - 2026-12-06

### 🚀 Nouveautés

- Skill `rapport-conso` : rapport de consommation par modèle de Claude Code ou de Copilot CLI, calculé à partir de
  ccusage, depuis la réinitialisation hebdomadaire du quota Claude, sur un jour ou depuis une date. Il donne, par
  modèle, les tokens d'entrée, de sortie, d'écriture et de lecture de cache, la part des tokens avec et sans lecture de
  cache, le coût (prix de l'API pour Claude Code, crédits IA pour Copilot CLI) et la part de ce coût. Installée pour un
  agent hôte, la skill rapporte par défaut la consommation de cet agent. La skill requiert ccusage, installé par npm ;
  le script signale une version plus récente sans l'installer et désactive durablement la télémétrie de ccusage quand
  elle est active. La skill s'exécute sous Haiku quand elle est invoquée par `/rapport-conso` dans Claude Code.
- Paramètres utilisateur : les valeurs spécifiques à l'utilisateur dont un outil a besoin se renseignent dans
  `~/ia-tools-config/local-config.json`, commun à Claude Code et à Copilot CLI, que seuls les scripts lisent
  (`docs/SETUP.md`, section 8). Un outil déclare ses clés dans une section « Paramètres utilisateur » de sa
  documentation ; à l'installation ou à la mise à jour, `scripts/install.py` nomme les clés absentes, sans afficher
  aucune valeur, et `apply --all` les ajoute avec une valeur provisoire, sans modifier les clés présentes.
- Le champ `model` est admis dans le front-matter d'une skill.
- Placeholder `{AGENT_HOTE}`, remplacé à l'installation par `claude` ou `copilot` selon l'agent hôte visé.
- Hook optionnel `idea-save-actions`, pour Claude Code et Copilot CLI : avant un commit git lancé par l'agent, l'IDE
  JetBrains qui a le projet ouvert applique ses *Actions on Save* aux fichiers du commit, qui sont remis dans l'index.
  Le hook joint l'IDE par son serveur MCP intégré, sans port supposé, et ne sollicite que l'instance dont un projet
  ouvert contient le dépôt ; sans IDE joignable, une note s'ajoute à la session et le commit suit son cours. Le hook
  requiert le plugin `idea-save-actions` (`ide-plugins/idea-save-actions/`), à compiler et à installer dans l'IDE.
- `scripts/install.py` : un hook déclaré optionnel n'est installé que sur demande explicite (`apply --confirm <id>`, ou
  `apply --all --tool <nom>`) ; l'audit le signale à part, sans le compter comme une anomalie, et une fois installé il
  est mis à jour comme tout autre outil.
- Hook `read-anchor`, pour Claude Code et Copilot CLI : la lecture d'un document par un lien vers une section
  (`fichier.md#section`) est restreinte à cette section, sous-sections comprises ; une ancre introuvable laisse lire le
  fichier entier. Le hook requiert que l'agent hôte transmette l'ancre à l'outil de lecture, consigne donnée dans le
  `HOOK.md` de `read-anchor`.
- `examples/instructions-globales.md` : template indicatif des instructions globales de Claude Code et de Copilot CLI ;
  il comporte cette consigne et d'autres règles d'usage général. `examples/fichiers-de-parametres.md` : template
  indicatif des réglages de chaque agent hôte — retrait de l'attribution d'IA des commits, mode d'autorisation, modèle
  et effort, style de sortie, compaction, limites de lecture et de sortie de commande. Ni l'un ni l'autre n'est installé
  ou mis à jour par `scripts/install.py`.

### 🔄 Modifications

- `relecture-fr` signale aussi le pronom à deux antécédents possibles, « chez » appliqué à un logiciel, le participe
  privé de son complément, le distributif redoublé (« chaque… une à une »), le titre de section rédigé en proposition («
  Ce qu'il fait »), « quoi faire », « rompre » une règle, « porter » au sens de contenir et « rendre » un rapport.
- Agents d'audit et `relecture-fr` : sections renommées (« Cas d'utilisation », « Exclusions », « Procédure ») ; phase
  « rédiger le rapport » des agents d'audit et « rédiger le constat » de `relecture-fr`.
- `pull-request`, `release`, `setup-harness` et `audit-docs` écrivent « CI » au lieu d'« intégration continue » ; les
  preuves de phase de `release` deviennent « la CI passe » et « sans CI ».
- Section « Suivi de progression » des agents et des skills réécrite sur un template commun : phases rattachées à la
  section qui les décrit, forme du suivi déduite de ce que la session expose ; chaque ligne de la liste reprend le titre
  de sa phase, et chaque exemple de ligne cochée le libellé entier de la ligne de liste correspondante. La liste du cas
  « vérification d'une intervention antérieure » de `clean-android-tv` numérote ses lignes « Phase 1 », « Phase 2 »…
- `scripts/install.py` installe et enregistre les hooks distribués, y compris par `apply --all` : l'entrée du hook est
  mergée dans la clé `hooks` de `~/.claude/settings.json` ou dans `~/.copilot/hooks/<nom>.json`, après sauvegarde, sans
  toucher aux autres clés ni aux autres entrées. Une entrée périmée est remplacée ; un fichier illisible n'est jamais
  écrit.
- `audit-outil` : un mode multi-outils audite des outils liés entre eux, comme un agent et les skills qu'il invoque.
  Outre la grille appliquée à chacun, ce mode vérifie que chaque fichier partagé n'est écrit que par un seul outil, puis
  juge le point d'entrée et la consigne de renvoi des autres outils, l'enchaînement des outils, le moindre privilège de
  chacun et la déclaration des dépendances. Ses constats figurent dans une rubrique « Cohérence de l'ensemble » du
  rapport.
- `pull-request` : une case de vérification sans objet est retirée de la description de la PR quand le template ou les
  conventions du projet prévoient ce retrait.
- `pull-request` et `release` suppriment du dossier git leurs fichiers de travail (messages de commit et de merge, titre
  et description de PR, notes de version), par la nouvelle option `--cleanup` d'`etat_depot.py` et de
  `journal_version.py`, avant de rendre la main. Le post-merge supprime aussi les fichiers de travail qu'une livraison
  antérieure a laissés.
- `pull-request` : la description d'une PR recense, à la suite des cases de vérification du template, les cas essayés en
  situation réelle et approuvés par l'utilisateur au cours de la session, même si le template ne les prévoit pas.

### 🐛 Corrections

- `release` : les notes d'une version, reprises dans la PR de publication, la Release et le tag, ont désormais leurs
  lignes coupées recollées. GitHub affiche chaque retour à la ligne d'une Release ou d'une description de PR : un
  journal à largeur fixe y apparaissait avec des entrées coupées en cours de phrase. Un tag posé avec des notes non
  recollées reste conforme.

### 📝 Documentation

- Renvois à une section écrits en liens vers son ancre, que le hook `read-anchor` sait lire, dans les documents comme
  dans les outils `clean-android-tv`, `audit-outil`, `read-anchor`, `idea-save-actions` et `usage-session` :
  `reference-adb.md`, `paquets.md`, les `HOOK.md` et `STATUSLINE.md` de plus de 100 lignes s'ouvrent sur un sommaire, et
  les sections longues de `reference-adb.md` sont découpées en sous-sections. Les scripts et les workflows renvoient à
  une section par `chemin.md#ancre`.
- `read-anchor` : la consigne à donner à l'agent couvre aussi le lien vers une section du même document (`#section`),
  dont l'agent complète la cible par le chemin du document ; le hook ne traite pas un lien sans nom de fichier.
- Un prérequis est désigné par « requérir », non plus par « supposer », dans `audit-outil`, `read-anchor`,
  `clean-android-tv` (`reference-adb.md`) et la documentation ; le plugin d'IDE du hook `idea-save-actions` est désigné
  par son nom, et non plus comme « plugin compagnon ». Le tableau des prérequis du README indique l'usage de chaque
  prérequis par un verbe d'action.

### 🧹 Maintenance

- `scripts/validate.py` refuse un renvoi à une section qui n'est pas un lien vers son ancre, un fichier Markdown de plus
  de 100 lignes lu à la demande sans sommaire complet, à l'exception d'une procédure lue d'un bloc, et, dans un script
  ou un workflow, un renvoi à une section sans ancre ou vers une ancre introuvable. La table de routage et les sommaires
  suivent un même modèle à deux colonnes, « Action » et « Section à consulter ».
- CI lancée au push sur `main`, et non plus sur `develop` : une PR vers `develop`, à jour avec `develop` avant son
  merge, est déjà contrôlée.
- `scripts/validate.py` reconnaît comme cibles d'un lien vers une section les titres soulignés et les ancres
  `<a id="…">`, ignore les titres des blocs de code et du front-matter, et calcule comme GitHub l'ancre d'un titre qui
  contient un lien, selon les mêmes règles que le hook `read-anchor`.
- Documents, outils et workflows reformatés : tableaux alignés, retours à la ligne, espaces des listes YAML ; ni le
  contenu ni le rendu ne changent.
- `scripts/changelog.py --version` recolle les lignes coupées : les Releases du dépôt présentent une ligne par entrée.
- CI plus rapide : les tests s'exécutent en jobs parallèles, agrégés par le check `CI / validation`, et, sur une PR, le
  test d'un seul outil ne s'exécute que si la PR modifie cet outil. `tests/test_validate.py` exécute en parallèle ses
  cas construits pour échouer.

## [2.3.0] - 2026-11-22

### 🔄 Modifications

- `clean-android-tv`, `pull-request`, `release` et `scripts/install.py` : Python 3.11 au minimum, au lieu de 3.10,
  arrivé en fin de vie.
- `release` : un projet dont la branche par défaut est une branche d'intégration (`develop`) distincte de la branche de
  publication (`main`) est pris en charge. La clôture de la version est livrée sur la branche d'intégration, une
  nouvelle phase ouvre la PR de publication vers la branche de publication, et le tag est posé sur celle-ci. Le script
  `journal_version.py` relève la branche de publication (`publication`, option `--publication`) et la nouvelle étape
  `publication`.
- `pull-request` : une PR peut viser une autre branche que la branche par défaut (`etat_depot.py --base`). En
  post-merge, les branches protégées ne sont plus proposées à la suppression ; une branche d'intégration mergée par une
  PR de publication est ainsi conservée.
- `audit-github` : quand les conventions distinguent une branche de publication de la branche par défaut, la protection
  de chacune des deux est vérifiée.

### 🐛 Corrections

- `pull-request` : sous Windows et macOS, un template de PR n'est plus signalé deux fois sous deux casses différentes ;
  sous Linux, un template dont le nom ne suit pas la casse attendue est désormais détecté.

### 🧹 Maintenance

- Intégration continue sous Python 3.11, version minimale qu'exigent les versions récentes de `zizmor`.
- Développement sur la branche `develop`, branche par défaut ; `main` n'avance qu'à la publication d'une version, par la
  PR de publication de `develop` vers `main`. Le check `CI / source` refuse une PR vers `main` venue d'une autre branche
  que `develop` de ce dépôt.

## [2.2.0] - 2026-11-12

### 🔄 Modifications

- `pull-request` : la PR créée est assignée à l'utilisateur authentifié dans `gh`, et la vérification de la PR publiée
  contrôle cette assignation.

## [2.1.0] - 2026-10-29

### 🔄 Modifications

- `pull-request` : la demande de pousser la branche, d'ouvrir ou de mettre à jour une PR vaut accord ; la skill publie
  la PR sans présenter au préalable son titre ni sa description, et n'indique que son URL.
- `release` : la PR de clôture est ouverte sans accord supplémentaire, la demande de publier une version valant demande
  de PR.

## [2.0.0] - 2026-10-24

### 💥 Action requise

- `install.py` : les options `--apply`, `--outil` et `--diff` sont refusées. Un prompt ou un script qui les emploie doit
  passer à `apply --all` au lieu de `--apply`, à `--tool` au lieu de `--outil` ; l'audit, qui nomme chaque fichier à
  traiter, remplace `--diff`.

### 🔥 Suppressions

- `install.py` : options `--apply` (obsolète depuis la version 1.7.0), `--outil` (obsolète depuis la version 1.3.0) et
  `--diff`.

### 📝 Documentation

- La procédure d'installation n'est plus appelée « merge intelligent » : aucune fusion n'a lieu, car la version du dépôt
  l'emporte toujours.

## [1.8.0] - 2026-10-24

### 🚀 Nouveautés

- `install.py` : l'audit signale les commandes système absentes du PATH (`git`, `gh`, `adb`, `pwsh` ou `powershell`)
  dont dépendent les outils examinés, ainsi qu'un historique git indisponible ; il n'installe rien.

## [1.7.0] - 2026-10-24

### 🚀 Nouveautés

- `install.py` : commandes `audit` (par défaut) et `apply`. L'audit présente chaque outil à écrire sous un identifiant
  court. `apply --all` écrit tous les outils, `apply --confirm <id>,...` les seuls outils désignés ; `apply` refuse un
  identifiant périmé et n'écrit alors rien.
- `install.py` : un outil supprimé ou renommé dans le dépôt est reconnu dans `{AGENT_DIR}` (classe `retire`). Intact, il
  est sauvegardé, puis supprimé par `apply` ; modifié localement, il est laissé en place et signalé.
- `install.py` : `apply --confirm <id>` enregistre la clé `statusLine` de `settings.json`, avec l'identifiant que
  propose l'audit quand cette clé est absente ou désigne un autre script. Le fichier est sauvegardé, puis seule cette
  clé est posée ; `--all` ne l'écrit jamais.

### 🔄 Modifications

- `install.py` : le dépôt l'emporte sur toute édition locale. Un fichier en conflit est sauvegardé sous
  `{AGENT_DIR}/.ia-tools-backup/`, puis remplacé par la version du dépôt, au lieu de bloquer l'écriture de son outil.
- `install.py` : la sortie est un résumé court qui ne cite jamais le contenu d'un fichier ; chaque fichier en conflit y
  est nommé. `--diff <chemin>` donne la classe du fichier et l'identifiant de son outil au lieu du diff complet.
- `install.py` : un fichier présent uniquement en local, dans le dossier d'un outil du dépôt, est sauvegardé, puis
  supprimé par `apply`, au lieu d'être seulement signalé ; `--apply` ne supprime rien.
- `install.py` : une copie manuelle dont les placeholders n'ont pas été substitués est classée `obsolete` et remplacée
  par `apply --all`, au lieu d'être signalée en conflit.
- `release` : la commande d'installation de `pull-request` qu'elle indique emploie la nouvelle syntaxe d'`install.py`.

### ⏳ Obsolescences

- `install.py --apply` : supplanté par `install.py apply --all`, qui remplace en outre les éditions locales, là où
  `--apply` laisse intacts les outils en conflit ; il sera retiré dans une prochaine version `MAJEUR`.

### 📝 Documentation

- `usage-session` : `STATUSLINE.md` décrit l'enregistrement de la clé `statusLine` par `install.py`, sur identifiant
  confirmé.
- Vocabulaire : un contrôle « passe » ou est « en échec » ; « au vert » et « au rouge » ne s'emploient plus.
  `clean-android-tv`, `pull-request`, `release`, `setup-harness` et `audit-docs` sont alignés sur ce vocabulaire.

## [1.6.0] - 2026-10-13

### 🔄 Modifications

- `relecture-fr` : signale explicitement l'anglicisme employé alors que le mot français est courant ; sa liste des
  termes anglais admis est alignée sur celle du dépôt.

### 📝 Documentation

- Hooks : l'enregistrement pour Copilot CLI passe par le fichier dédié `~/.copilot/hooks/<nom>.json`, qui laisse
  `~/.copilot/settings.json` intact ; comme `~/.claude/settings.json`, ce fichier n'est jamais écrasé en bloc et ne
  reçoit que les entrées de hook concernées.
- `install.py` : sa documentation précise qu'une validation impossible en raison d'une anomalie d'environnement
  n'empêche pas le code de sortie `0`.

## [1.5.0] - 2026-10-13

### 🚀 Nouveautés

- `pull-request` : post-merge, nettoyage du dépôt local après le merge d'une *pull request* (PR) — retour sur la branche
  par défaut mise à jour, retrait des worktrees et suppression des branches locales mergées, selon un plan accepté par
  l'utilisateur. Une branche n'est supprimée d'office que si son head est identique à celui de la PR mergée, ce qui
  couvre aussi les merges par squash ou par rebase ; un worktree qui contient des fichiers ignorés est signalé avant son
  retrait. `etat_depot.py` acquiert l'option `--post-merge`.
- `release` : nouvelle skill qui publie une version d'un projet GitHub — numéro proposé selon le versionnage sémantique
  d'après le journal des modifications, clôture de la version livrée par une *pull request* (PR) menée par la skill
  `pull-request`, dont `release` dépend, tag annoté posé après le merge sur le commit vérifié, Release vérifiée. La
  publication reprend à la bonne étape d'après la branche par défaut distante, les tags distants et la Release. Son
  script `journal_version.py` exige Python 3.10 ou une version ultérieure.
- `pull-request` : livraison locale, pour un dépôt sans dépôt distant — après le commit, merge de la branche de travail
  sur la branche par défaut par un commit de merge (`--no-ff`), selon la règle du projet, puis suppression de la
  branche.
- `release` : publication dans un dépôt sans dépôt distant — clôture mergée sur la branche par défaut par la livraison
  locale de la skill `pull-request`, vérification sans intégration continue, tag annoté local portant les notes de la
  version, vérifié par `--release`. `journal_version.py` affiche la clé `distant`, refuse des dépôts distants sans
  `origin`, et `--check` bloque sur une modification non committée.
- `audit-github` : nouvel agent qui audite l'hygiène GitHub d'un dépôt — actions épinglées par SHA, permissions
  minimales, injections, secrets et fuites possibles dans les workflows, Dependabot, checks requis, badges. La version
  de PowerShell n'y produit que des avertissements mineurs. Sans `Bash`, l'agent lit les réglages en ligne dans la
  sortie de `gh api` que l'appelant lui fournit et, à défaut, les marque « non vérifié ».
- `audit-outil` : audite aussi les status lines, avec leur colonne dans le tableau de portée de la grille de qualité.

### 🔄 Modifications

- `install.py` : `--tool` installe aussi les dépendances déclarées des outils nommés, et le signale. Un outil du dépôt
  peut désormais s'appuyer sur un autre outil du dépôt plutôt que d'en recopier la logique ; la carte de ces dépendances
  figure dans `README.md`.
- `audit-outil`, `audit-docs` : la logique recopiée d'un outil voisin devient un constat quand les conventions du dépôt
  audité admettent la dépendance entre outils.
- `audit-outil` : vérifie que les dépendances logicielles d'un outil — paquets et programmes qu'il suppose installés —
  sont énoncées dans l'outil lui-même, sans renvoi vers un document du dépôt qui n'est pas distribué avec lui.

### 📝 Documentation

- `audit-outil` : sa phase sur les données sensibles s'intitule « vérifier » au lieu de « contrôler ».
- Status line `usage-session` et hooks : « merger » remplace « fusionner » pour l'ajout d'une clé ou d'entrées de hook
  dans `settings.json`.
- `pull-request`, `release`, `setup-harness`, `audit-outil` : formulations du protocole de suivi et de la grille de
  qualité alignées sur celles de `docs/qualite-outils.md`, sans changement de comportement.
- Hook local `validate-tool` : sa documentation dit « en échec » au lieu de « au rouge », terme désormais écarté pour
  qualifier l'état d'un contrôle.

### 🧹 Maintenance

- `install.py` : ses messages disent « merger » au lieu de « fusionner ».
- Dépôt GitHub : les tags ne peuvent plus être déplacés ni supprimés, toute action d'un workflow doit être épinglée par
  le SHA d'un commit, et les mises à jour de sécurité de Dependabot sont activées : elles sont proposées dès leur
  publication, sans le délai de 30 jours imposé aux autres mises à jour.
- `scripts/validate.py` vérifie que l'intégration continue lance chaque test `tests/test_*.py`.
- Hook local `validate-tool` et hook git `pre-commit` : leurs messages et commentaires disent « en échec » au lieu de
  « rouge ».
- Tests du dépôt (`tests/`) : leurs docstrings et commentaires disent « observé en échec » et « cas construit pour
  échouer » au lieu de « vu en rouge » et « cas volontairement cassé ».

## [1.4.1] - 2026-10-10

### 🐛 Corrections

- `audit-outil`, `relecture-fr` : leurs descriptions distinguent deux relectures, celle de la conception d'un outil
  (`audit-outil`) et celle de la langue d'un texte (`relecture-fr`), afin qu'une demande de relecture soit confiée au
  bon agent.
- `clean-android-tv` : la description couvre les boîtiers Android TV, NVIDIA Shield compris, et non plus les seuls
  téléviseurs.
- `pull-request` : la description couvre la mise à jour d'une *pull request* existante et place la création de la
  branche de travail avant le commit.
- `audit-docs` : la description couvre la vérification du DoD (*Definition of Done*) ou du harnais d'un projet.
- `setup-harness` : description corrigée — registre et construction de la phrase —, sans changement de déclenchement.

## [1.4.0] - 2026-10-09

### 🚀 Nouveautés

- `audit-outil` : nouvel agent qui audite une skill, un agent ou un hook — qualité d'écriture, étapes à confier à un
  script pour réduire le coût en tokens, données sensibles exposées au contexte de l'agent. Il rend un constat sourcé et
  un lot de modifications proposées, sans modifier aucun fichier.
- `clean-android-tv` : vérification d'une intervention antérieure, sans modification de l'appareil — comparaison au
  journal, mesure sur 24 heures, section datée ajoutée au journal. Le journal est nommé d'après l'appareil et placé dans
  le dossier désigné par l'utilisateur.
- `install.py` : état de chaque outil par agent hôte — à jour, à installer, à mettre à jour, en conflit —, validation
  des sources par `validate.py` avant tout examen, `--apply` refusé si elle échoue, et relecture de chaque fichier
  écrit. Une écriture impossible est signalée au lieu d'interrompre le script. La sortie `--json` comporte désormais les
  clés `validation`, `outils` et `echecs`.
- `clean-android-tv` : script embarqué `adb_tv.py`, en lecture seule sur l'appareil — sonde des ports, relevé initial
  qui écrit le journal, état résident ou en cache d'un paquet, contrôle du lot de désactivations au regard les paquets
  critiques, comparaison de l'appareil au journal. Il exige Python 3.10 ou une version ultérieure.
- `pull-request` : script embarqué `etat_depot.py`, en lecture seule — état du dépôt et de la PR, fichiers de
  conventions, hook git `commit-msg` et templates de PR repérés, fichiers sensibles modifiés signalés par leur nom. Il
  exige Python 3.10 ou une version ultérieure.

### 🔄 Modifications

- `audit-docs` : déroulé ramené à sept phases, toutes menées en une seule exécution — le choix d'une structure de départ
  revient à l'utilisateur après le rapport ; ajout d'une étape d'élimination des faux positifs ; rapport au format
  imposé, avec une échelle de gravité définie ; dérive évaluée seulement sur un rapport d'audit antérieur fourni par
  l'appelant.
- `audit-outil` : l'absence de scénarios d'évaluation n'est plus relevée comme un constat. Ces scénarios deviennent
  facultatifs et sont seulement suggérés ; l'emploi de l'outil installé, sur du travail réel, fait foi.
- `pull-request` : gh n'est plus requis pour un commit seul, et un dépôt sans dépôt distant est pris en charge. Le
  versionnement du template indicatif est proposé avant la publication. Une correction de la PR rétablissant le contenu
  validé ne demande pas de nouvel accord. Les instructions globales qui se déclarent prioritaires l'emportent sur les
  règles du projet.

### 🐛 Corrections

- `clean-android-tv` : la liste blanche d'économie d'énergie est contrôlée avant tout réglage d'activité en background,
  qu'elle rend inopérant. Netflix y est inscrit par le système sur le NVIDIA Shield et sur un téléviseur TCL : le
  réglage n'est plus proposé, et l'arrêt forcé n'est présenté qu'après vérification de sa tenue au redémarrage.
- `clean-android-tv` : la désactivation d'un composant isolé est refusée à l'UID `shell` sous Android 8, même sur une
  application système ; l'effet de `RUN_IN_BACKGROUND` se vérifie après redémarrage et sur 24 heures ; le statut mémoire
  et le swap se lisent à durée de fonctionnement voisine.
- `clean-android-tv` : prise en compte de l'expiration de l'autorisation adb après sept jours à partir d'Android 11, du
  changement d'adresse du téléviseur, du démarrage automatique du lanceur tiers et du lanceur d'origine redéclaré par le
  constructeur.
- `clean-android-tv` : les fichiers de référence sont lus à la phase qui les cite, et non plus d'emblée. Le remplacement
  du lanceur d'origine devient une étape du déroulé. Un contrôle en échec après un groupe de désactivations ramène à la
  phase 5, et un stockage saturé est suivi d'une conduite à tenir. Le journal suit un template impératif, et le lot
  soumis à l'utilisateur un template indicatif. « en background » remplace « en fond ».
- `pull-request` : le message de commit et le titre de la PR sont lus dans un fichier, et non plus passés entre
  guillemets doubles, où le shell altérait une apostrophe inversée ou un `$`. En cas de conflit, le rebase est annulé et
  les fichiers en conflit sont présentés à l'utilisateur.
- `setup-harness` : l'écriture du bloc Harnais est vérifiée par relecture du fichier cible, ou par `git diff` dans un
  projet versionné. Le fichier cible est déterminé et lu avant la proposition, ce qui évite une section en double. Les
  commandes que le projet déclare lui-même sont retenues en priorité, et `allowed-tools` est renseigné.
- `audit-docs` : le rapport nomme le mécanisme réel de l'audit documentaire et signale que le verdict du validateur du
  projet reste à observer par l'appelant. L'évaluation de la dérive compare les constats à ceux du rapport antérieur.
  Les manques ne sont dits massifs qu'en l'absence conjointe de la table de routage, des conventions d'écriture et du
  DoD ; un élément isolé absent peut être créé. L'inventaire couvre les fichiers d'instructions hors de la racine, et
  les liens sont relevés en une seule recherche.

### 🔒 Sécurité

- `pull-request` : `allowed-tools` restreint aux commandes employées, le script embarqué n'étant autorisé que par son
  chemin complet ; `git push`, `git pull`, `git rebase`, `gh pr create` et `gh pr edit` restent soumis à une demande de
  confirmation dans Claude Code. L'URL du dépôt distant n'est plus affichée, et les fichiers sensibles sont exclus du
  diff lu par l'agent.
- `clean-android-tv` : `Bash(python:*)`, qui permettait d'exécuter tout code par `python -c`, est remplacé par
  l'autorisation du seul script `adb_tv.py`, désigné par son chemin complet. L'appel s'écrit sans guillemets, avec le
  chemin non développé.

### 📝 Documentation

- `audit-docs` : les points qu'examine l'agent s'appellent désormais des critères ; « contrôle » n'y désigne plus un
  point examiné.
- `audit-docs`, `audit-outil`, `relecture-fr`, `clean-android-tv`, `pull-request`, `setup-harness` : la phase qui ne
  passe à `[x]` que sur une preuve s'appelle désormais phase de vérification, et non plus contrôle.

## [1.3.0] - 2026-10-03

### 🔄 Modifications

- `scripts/install.py` : l'option `--outil`, qui restreint l'installation aux outils nommés, est renommée `--tool`.

### ⏳ Obsolescences

- `scripts/install.py` : l'option `--outil`, ancien nom de `--tool`, reste acceptée avec un avertissement ; elle sera
  retirée dans une prochaine version `MAJEUR`.

### 📝 Documentation

- `AGENTS.md` ne porte plus que les règles utiles à presque toute session ; la contribution — hooks git, commits, *pull
  requests*, contrôles automatiques, publication d'une version — est décrite dans `docs/CONTRIBUTING.md`.

### 🧹 Maintenance

- Intégration continue : chaque contrôle s'exécute même si un contrôle antérieur échoue ; les workflows sont analysés
  par `zizmor` ; les messages de commit ainsi que le titre et la description d'une *pull request* sont contrôlés ;
  chaque écart s'affiche en annotation sur le diff.
- `scripts/install.py` est couvert par des tests sur une cible temporaire, pour Claude Code et Copilot CLI.
- Journal des modifications `CHANGELOG.md`, contrôlé par `scripts/changelog.py` ; une *pull request* qui modifie un
  outil ou `scripts/install.py` doit y ajouter une entrée, et le push d'un tag de version crée la Release GitHub avec la
  section de cette version.
- Identifiants des scripts de `scripts/` en anglais, y compris les options (`--range`, `--require-entry`) et les
  variables de l'intégration continue ; les messages restent en français.

## [1.2.0] - 2026-10-02

### 🚀 Nouveautés

- Skill `pull-request` : commit, branche de travail, push et *pull request* GitHub par `gh`, selon les conventions et le
  template de PR du projet, à défaut selon des conventions et un template embarqués.

## [1.1.0] - 2026-10-01

### 🚀 Nouveautés

- Status line `usage-session` pour Claude Code : remplissage du contexte et quotas affichés en permanence, sans appel au
  modèle.

### 📝 Documentation

- Règle relative à `settings.json` précisée pour Copilot CLI.

## [1.0.0] - 2026-09-27

### 🚀 Nouveautés

- Skills `clean-android-tv` et `setup-harness`.
- Agents `audit-docs` et `relecture-fr`.
- Hook `validate-tool`, enregistré localement dans le dépôt.
- `scripts/install.py` : installation et mise à jour par merge intelligent pour Claude Code et Copilot CLI.

### 🧹 Maintenance

- `scripts/validate.py`, ses tests, l'intégration continue et les hooks git `pre-commit` et `commit-msg`, pour
  contribuer au dépôt.

[Non publié]: https://github.com/EudesRobin/ia-tools/compare/3.1.0...HEAD
[3.1.0]: https://github.com/EudesRobin/ia-tools/compare/3.0.1...3.1.0
[3.0.1]: https://github.com/EudesRobin/ia-tools/compare/3.0.0...3.0.1
[3.0.0]: https://github.com/EudesRobin/ia-tools/compare/2.6.0...3.0.0
[2.6.0]: https://github.com/EudesRobin/ia-tools/compare/2.5.0...2.6.0
[2.5.0]: https://github.com/EudesRobin/ia-tools/compare/2.4.0...2.5.0
[2.4.0]: https://github.com/EudesRobin/ia-tools/compare/2.3.0...2.4.0
[2.3.0]: https://github.com/EudesRobin/ia-tools/compare/2.2.0...2.3.0
[2.2.0]: https://github.com/EudesRobin/ia-tools/compare/2.1.0...2.2.0
[2.1.0]: https://github.com/EudesRobin/ia-tools/compare/2.0.0...2.1.0
[2.0.0]: https://github.com/EudesRobin/ia-tools/compare/1.8.0...2.0.0
[1.8.0]: https://github.com/EudesRobin/ia-tools/compare/1.7.0...1.8.0
[1.7.0]: https://github.com/EudesRobin/ia-tools/compare/1.6.0...1.7.0
[1.6.0]: https://github.com/EudesRobin/ia-tools/compare/1.5.0...1.6.0
[1.5.0]: https://github.com/EudesRobin/ia-tools/compare/1.4.1...1.5.0
[1.4.1]: https://github.com/EudesRobin/ia-tools/compare/1.4.0...1.4.1
[1.4.0]: https://github.com/EudesRobin/ia-tools/compare/1.3.0...1.4.0
[1.3.0]: https://github.com/EudesRobin/ia-tools/compare/1.2.0...1.3.0
[1.2.0]: https://github.com/EudesRobin/ia-tools/compare/1.1.0...1.2.0
[1.1.0]: https://github.com/EudesRobin/ia-tools/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/EudesRobin/ia-tools/releases/tag/1.0.0
