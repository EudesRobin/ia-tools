# Qualité d'écriture des outils — skills, agents, hooks, status lines

Les règles qui disent si un outil est **bien écrit**, par opposition à **correctement structuré**. La structure —
arborescence, front-matter, moindre privilège, enregistrement — est régie par [CONVENTIONS.md](CONVENTIONS.md#sommaire),
qui **prévaut sur ce document en cas de contradiction**. Le [§10](#10-écarts-locaux-avec-conventionsmd) recense les
écarts connus.

Enregistré dans la table de routage : [DOC_MAP.md](DOC_MAP.md).

## Sommaire

| Action                                                  | Section à consulter                                                            |
|---------------------------------------------------------|--------------------------------------------------------------------------------|
| Repérer les sections applicables à un type d'outil      | [Portée](#portée)                                                              |
| Respecter les contraintes de chargement du front-matter | [§1 Contraintes de chargement](#1-contraintes-de-chargement)                   |
| Réduire le coût d'un outil en contexte                  | [§2 Concision et coût en contexte](#2-concision-et-coût-en-contexte)           |
| Limiter la longueur du document canonique               | [§3 Découpage](#3-découpage--limiter-la-longueur-du-document-canonique)        |
| Ajuster la latitude laissée à l'agent                   | [§4 Latitude laissée à l'agent](#4-latitude-laissée-à-lagent)                  |
| Décrire une procédure et son suivi de progression       | [§5 Procédures et suivi de progression](#5-procédures-et-suivi-de-progression) |
| Rédiger le contenu d'un outil                           | [§6 Règles de contenu](#6-règles-de-contenu)                                   |
| Écrire un script embarqué                               | [§7 Scripts embarqués](#7-scripts-embarqués)                                   |
| Désigner un outil MCP dans une skill ou un agent        | [§8 Références aux outils MCP](#8-références-aux-outils-mcp)                   |
| Évaluer et améliorer un outil                           | [§9 Évaluation et itération](#9-évaluation-et-itération)                       |
| Repérer les points où `CONVENTIONS.md` prévaut          | [§10 Écarts locaux](#10-écarts-locaux-avec-conventionsmd)                      |
| Vérifier la qualité d'un outil avant sa livraison       | [§11 Checklist](#11-checklist) — **checklist à dérouler**                      |
| Concevoir un ensemble d'outils liés                     | [§12 Ensemble d'outils liés](#12-ensemble-doutils-liés)                        |

## Portée

Les sections ne s'appliquent pas toutes aux quatre types d'outil.

| Section                                                                        | Skill            | Agent            | Hook                                           | Status line                                            |
|--------------------------------------------------------------------------------|------------------|------------------|------------------------------------------------|--------------------------------------------------------|
| [§1](#1-contraintes-de-chargement) Contraintes de chargement                   | oui              | oui              | non — `HOOK.md` n'a pas de front-matter        | non — `STATUSLINE.md` n'a pas de front-matter          |
| [§2](#2-concision-et-coût-en-contexte) Concision                               | oui              | oui              | oui                                            | oui                                                    |
| [§3](#3-découpage--limiter-la-longueur-du-document-canonique) Découpage        | oui              | oui              | rarement — `HOOK.md` reste court               | rarement — `STATUSLINE.md` reste court                 |
| [§4](#4-latitude-laissée-à-lagent) Latitude laissée à l'agent                  | oui              | oui              | non — le comportement d'un hook est son script | non — le comportement d'une status line est son script |
| [§5](#5-procédures-et-suivi-de-progression) Procédures et suivi de progression | oui              | oui              | non                                            | non                                                    |
| [§6](#6-règles-de-contenu) Règles de contenu                                   | oui              | oui              | oui                                            | oui                                                    |
| [§7](#7-scripts-embarqués) Scripts embarqués                                   | oui              | rarement         | oui — c'est la section qui le concerne le plus | oui — c'est la section qui la concerne le plus         |
| [§8](#8-références-aux-outils-mcp) Références aux outils MCP                   | oui              | oui              | non                                            | non                                                    |
| [§9](#9-évaluation-et-itération) Évaluation                                    | oui              | oui              | oui                                            | oui                                                    |
| [§12](#12-ensemble-doutils-liés) Ensemble d'outils liés                        | dans un ensemble | dans un ensemble | dans un ensemble                               | dans un ensemble                                       |

---

## 1. Contraintes de chargement

Ces contraintes sont contrôlées au chargement de l'outil. Les enfreindre ne produit aucune erreur visible : l'outil est
ignoré silencieusement.

**`name`**

- 64 caractères au plus.
- Minuscules, chiffres et traits d'union uniquement.
- Aucune balise XML.
- Ne doit contenir ni `anthropic`, ni `claude` : ce sont des mots réservés. C'est une contrainte de chargement,
  distincte de la règle de rédaction de [CONVENTIONS.md §1.9](CONVENTIONS.md#19-registre-de-rédaction), qui réserve le
  nom « Claude » en prose aux comportements propres à Claude Code.

**`description`**

- Non vide, 1 024 caractères au plus.
- Aucune balise XML.
- Énonce *ce que fait l'outil* **et** *quand y recourir*.

## 2. Concision et coût en contexte

Le contexte est une ressource partagée. Seuls le `name` et la `description` de chaque outil installé sont chargés au
démarrage ; le corps ne l'est qu'une fois l'outil jugé pertinent. La `description` est donc peu coûteuse et le corps
coûteux — et une fois chargé, ce corps entre en concurrence avec l'historique de la conversation.

L'hypothèse par défaut est que **l'agent est déjà compétent**. N'ajouter que ce qu'il ne sait pas. Pour chaque
paragraphe : est-il nécessaire ? relève-t-il de la connaissance générale ? justifie-t-il son coût ?

Une instruction concise montre la commande à lancer. Elle n'explique ni ce qu'est le programme invoqué, ni à quoi il
sert, ni comment l'installer : l'agent le sait déjà.

## 3. Découpage : limiter la longueur du document canonique

Le document canonique — `SKILL.md` ou le fichier d'un agent — est une vue d'ensemble qui renvoie au détail. Un fichier
embarqué ne coûte rien tant qu'il n'est pas lu : c'est ce qui rend le découpage gratuit.

- **Corps de moins de 500 lignes.** Au-delà, répartir le détail dans des fichiers embarqués.
- **Références à un seul niveau.** Le document canonique renvoie directement à chaque fichier embarqué. Quand un fichier
  embarqué renvoie à un autre, l'agent hôte peut survoler le second au lieu de le lire, et agir à partir d'une
  information incomplète.
- **Sommaire au-delà de 100 lignes.** Un fichier de référence long s'ouvre par un sommaire, pour que sa portée reste
  visible même en lecture partielle.
- **Organiser par domaine, pas par ordre de lecture, et nommer les fichiers en conséquence.** Chaque fichier embarqué
  couvre un domaine que son nom décrit, et n'est ouvert que si la tâche relève de ce domaine. Un nom qui ne marque qu'un
  rang, comme `annexe1.md`, ne dit pas quand ouvrir le fichier.

## 4. Latitude laissée à l'agent

Ajuster la précision de l'instruction à la fragilité de la tâche.

| Latitude | Forme                               | Cas                                                                      |
|----------|-------------------------------------|--------------------------------------------------------------------------|
| Large    | Prose, points d'attention           | Plusieurs approches valables ; la décision dépend du contexte            |
| Moyenne  | Template, ou script paramétré       | Un pattern est préférable, une part de variation est acceptable          |
| Étroite  | Une commande exacte, sans paramètre | L'opération est fragile, la constance est critique, la séquence est fixe |

Une opération fragile appelle « lancer exactement cette commande, sans ajouter d'option ». Un examen ouvert appelle une
liste de points d'attention, et non un script. La plupart des outils de ce dépôt relèvent à juste titre de la latitude
étroite : la choisir délibérément, pas par défaut.

## 5. Procédures et suivi de progression

### 5.1 Procédures

Décomposer une opération complexe en étapes numérotées, dans l'ordre d'exécution. Des étapes explicites empêchent qu'une
vérification soit omise.

### 5.2 Protocole de suivi de progression

Le protocole régit le suivi d'une procédure dans ce dépôt : la progression reste visible pendant l'exécution de la
procédure, et aucune étape n'est abandonnée en silence. Un outil réellement multi-étapes, dont la séquence comporte
une vérification que l'agent risque d'omettre, prescrit ce qui suit.

1. **Ouvrir la liste avant la première action** de la procédure, une ligne par étape, formulée à l'impératif. Les
   marqueurs sont exactement `[ ]` non commencée, `[~]` en cours, `[x]` terminée, `[-]` abandonnée ; une étape
   abandonnée s'accompagne d'une raison courte sur la même ligne. Une étape est marquée `[~]` dès que son travail est
   engagé, et plusieurs peuvent l'être en même temps lorsqu'elles sont réellement menées en parallèle — le marqueur
   décrit ce qui est en cours, pas une intention.

2. **Réafficher la liste entière à chaque changement d'état** : une étape démarre, une étape se termine, une étape est
   ajoutée après avoir été découverte en cours de route, une étape est abandonnée. Plusieurs changements survenant dans
   une même réponse donnent lieu à un seul réaffichage de la liste à jour, pas à un par changement. La forme affichée
   est toujours :

   ```markdown
   **Tâches**
   - [x] Étape terminée
   - [~] Étape en cours
   - [ ] Étape non commencée
   ```

3. **Faire de la vérification une étape comme les autres, et nommer la preuve à laquelle elle s'adosse.** Une étape
   n'est marquée `[x]` que sur une preuve réelle — un contrôle qui passe, une ligne réellement lue, un accord explicite
   de l'utilisateur —, jamais sur une simple déclaration : `[x] Valider les outils — le validateur passe` est adossé au
   validateur ; `[x] Valider les outils` seul ne l'est pas.

4. **Clore sur la liste terminée.** La dernière réponse de la tâche se termine par la liste dans son état final, pour
   qu'une étape omise y apparaisse comme non terminée. La liste est un artefact de travail, pas un résumé : ne jamais
   la reconstituer après coup pour une tâche qui n'a pas été suivie pendant son déroulement.

### 5.3 Deux suivis et champ d'application

**Les deux suivis.** Quand la session expose son propre outil de liste de tâches, l'agent crée la liste et la met à jour
avec cet outil, qui l'affiche ; le bloc Markdown ne s'écrit pas en double à côté. Quand la session n'expose aucun outil
de liste de tâches, le bloc s'écrit dans la réponse. Les deux suivis satisfont le protocole **à égalité** : aucun n'est
un repli ni un échec, et un outil ne prescrit pas d'en préférer un. Un outil qui nomme le suivi applicable le déduit de
ce que la session expose réellement, et non d'une hypothèse sur la session.

**Champ d'application.** Le suivi s'impose dès que le travail compte trois étapes distinctes ou plus, touche plusieurs
fichiers ou modules, ou se déroule en phases. En deçà — une modification en une seule étape, une commande unique, une
question directe — le formalisme coûterait plus qu'il ne rapporterait ([§2](#2-concision-et-coût-en-contexte)). Pour un
outil qui couvre **plusieurs cas d'usage d'ampleur inégale** — certains en plusieurs étapes, d'autres réduits à une
lecture ou à un appel unique — trancher dans l'outil : énumérer les cas qui demandent le suivi et ceux qui s'en passent,
une fois pour toutes, plutôt que de laisser l'agent rejuger la question à chaque exécution.

### 5.4 Emplacement de la section de suivi

Le protocole occupe une **section dédiée**, intitulée « Suivi de progression — impératif » ou « — indicatif », placée
**en tête de l'outil** : après l'introduction, avant la procédure. Elle se lit donc avant la première action au lieu
d'être découverte au milieu des étapes. Elle comporte, dans cet ordre : la déclaration du nombre de phases, les
marqueurs et l'obligation de réaffichage, le suivi applicable, la liste `**Tâches**`, puis la phase de vérification et
ce à quoi elle s'adosse. Le paragraphe d'ouverture reprend ce template impératif. Seuls s'y adaptent la désignation de
la tâche et le nombre de phases (« Cet audit se déroule en sept phases »), le titre de la section qui décrit ces phases
(« Procédure » pour un agent, « Instructions » pour une skill), la phrase sur la session dans un agent, comme indiqué
ci-dessous, et, pour un outil à plusieurs cas d'usage, l'énoncé des cas qui demandent le suivi, avec la liste à ouvrir
pour chacun ; une précision sur le déroulement des phases peut compléter la première phrase du template :

```markdown
Cet audit se déroule en sept phases, décrites dans la section « Procédure ».
Avant toute action, ouvrir la liste ci-dessous, puis la réafficher en entier à
chaque changement d'état. Les marqueurs sont `[ ]` non commencée, `[~]` en
cours, `[x]` terminée et `[-]` abandonnée ; une phase abandonnée s'accompagne
d'une raison courte sur la même ligne. Plusieurs phases ne sont marquées `[~]`
en même temps que si elles sont réellement menées en parallèle. Quand la session
expose un outil de liste de tâches, créer la liste et la mettre à jour avec cet
outil, qui l'affiche ; sinon, l'écrire dans la réponse. Les deux formes se
valent.
```

Dans un agent dont le champ `tools` déclare l'outil de liste de tâches, la phrase sur la session est remplacée par
celle-ci : « Cet agent déclare un outil de liste de tâches dans son champ `tools` : quand la session le lui accorde,
créer la liste et la mettre à jour avec cet outil, qui l'affiche ; sinon, l'écrire dans la réponse. »

### 5.5 Rédaction du suivi dans l'outil

**Liste et procédure.** Chaque ligne de la liste reprend le titre de la phase de même numéro dans la procédure, au
besoin précisé : « Phase 1 : établir l'état du dépôt et de la PR » pour une phase intitulée « Établir l'état ». Le
lecteur retrouve ainsi chaque ligne dans la procédure, qui suit. Les entrées numérotées de la procédure s'appellent
« phases », dans la liste comme dans le corps de l'outil. Un outil qui couvre plusieurs cas d'usage fournit une liste
par cas suivi ; chaque liste numérote ses lignes « Phase 1 », « Phase 2 »… d'après la procédure de son cas, et un renvoi
à la phase d'un autre cas nomme ce cas (« comme à la phase 2 de l'intervention »). Une ligne cochée, y compris dans un
exemple, reprend le libellé entier de sa ligne de liste, suivi de sa preuve.

**Formulation.** Dire dans l'outil si le suivi est **impératif** (« toujours suivre cette procédure ») ou **indicatif**
([§6](#6-règles-de-contenu)). L'outil ne réénonce pas la règle : il déclare conduire une tâche en plusieurs phases,
recopie les marqueurs et l'obligation de réaffichage, et fournit sa propre liste de phases sous l'en-tête `**Tâches**`.
Ne pas nommer l'outil de liste de tâches — écrire « la liste de tâches de la session », car le nom change d'un
environnement à l'autre. Si la session conditionne l'accès à sa liste de tâches au champ `tools` d'un agent, inscrire
l'outil de liste de tâches dans ce champ ([CONVENTIONS.md §4.1](CONVENTIONS.md#41-front-matter)).

**Auto-suffisance.** Une skill ou un agent est distribué sans `docs/` et ne peut pas renvoyer vers ce document
([CONVENTIONS.md §1.7](CONVENTIONS.md#17-auto-suffisance-des-outils)). Le protocole se **recopie** dans l'outil, adapté
à sa procédure, au lieu d'être cité par un lien.

### 5.6 Boucles de vérification

La boucle — lancer le contrôle, lire le résultat, corriger les défauts relevés, puis relancer le contrôle — est le
levier de qualité le plus fort. Faute de contrôle, la boucle s'appuie sur des critères : l'agent relit un guide de
style, y compare son travail et reprend cette comparaison après chaque correction. Énoncer la boucle, sa condition de
sortie (« ne poursuivre qu'une fois que le contrôle passe », ou, pour une boucle de critères, « ne poursuivre qu'une
fois qu'aucun écart au guide ne subsiste ») et le point de retour en cas d'échec (« reprendre à la phase 2 »).

## 6. Règles de contenu

- **Aucune information datée.** Ne pas écrire « avant telle version, employer l'ancienne interface ». Énoncer la méthode
  courante, et reléguer ce qui est dépassé dans une section à part si le contexte historique est nécessaire.
- **Terminologie constante.** Choisir un terme et s'y tenir. C'est l'objet de [VOCABULARY.md](VOCABULARY.md#sommaire) :
  un vocabulaire flottant dégrade la lecture.
- **Ne pas offrir de catalogue d'options.** Donner une valeur par défaut, puis nommer l'exception qui la remplace,
  plutôt que de proposer une liste de choix équivalents.
- **Templates.** Fournir le format de sortie explicitement, et le marquer **impératif** (« reproduire ce template tel
  quel ») ou **indicatif** (« une valeur par défaut raisonnable, à adapter »). Un template non marqué est ambigu.
- **Exemples.** Quand la qualité de la sortie dépend de la forme, donner des couples entrée/sortie concrets. Un exemple
  transmet la forme visée plus fidèlement qu'une description de cette forme.
- **Points de décision explicites.** Quand un outil couvre plusieurs cas qui ne suivent pas les mêmes étapes, nommer le
  critère qui départage ces cas, et consacrer à chacun sa section et sa liste d'étapes. Quand la partie propre à un cas
  grossit, la déplacer dans un fichier dédié et prescrire de ne lire ce fichier que lorsque la tâche relève de ce cas.

## 7. Scripts embarqués

Un script préécrit est plus fiable que du code produit à la volée, ne consomme aucun contexte tant qu'il n'a rien
affiché, et garantit la constance d'une exécution à l'autre.

- **Confier au script ce qui est déterministe.** Une étape dont le résultat ne dépend d'aucun jugement — extraire,
  compter, comparer, filtrer une sortie volumineuse, convertir un format, enchaîner une séquence fixe de commandes — se
  confie à un script plutôt qu'à l'agent. Chaque lecture et chaque appel d'outil évités sont autant de tokens épargnés,
  et le script n'affiche que la synthèse dont l'agent a besoin pour décider. L'agent garde ce qui demande un jugement :
  choisir, arbitrer, rédiger, interpréter un cas imprévu. Le script n'est plus une option mais une obligation dès qu'une
  donnée sensible est en jeu ([CONVENTIONS.md §1.3](CONVENTIONS.md#13-aucun-secret-dans-le-dépôt)).
- **Gérer les erreurs dans le script plutôt que de les renvoyer à l'agent.** Traiter les cas d'erreur — fichier
  absent, autorisation refusée — au lieu de laisser remonter une exception que l'agent devra interpréter.
- **Aucune constante injustifiée.** Chaque délai, chaque nombre de tentatives, chaque seuil est assorti d'un commentaire
  qui explique sa valeur. Une valeur que l'auteur ne sait pas justifier est une valeur sur laquelle l'agent ne peut pas
  raisonner non plus.
- **Dire si le script se lance ou se lit** : « lancer `<script>` pour … » ou « lire `<script>` pour … ». Sans précision,
  le script est à lancer.
- **Déclarer les dépendances logicielles.** Ne pas supposer en silence qu'un paquet ou un programme est installé :
  l'outil énonce lui-même ce qu'il requiert. [PREREQUIS.md](PREREQUIS.md) s'adresse à qui développe l'outil dans ce
  dépôt ; ni l'outil ni ses scripts n'y renvoient, car `docs/` n'est pas distribué
  ([CONVENTIONS.md §1.7](CONVENTIONS.md#17-auto-suffisance-des-outils)).
- **Passer par un état intermédiaire contrôlable.** Pour une opération par lot, destructive ou à fort enjeu, procéder en
  trois temps, *planifier, valider, appliquer* : faire écrire un plan dans un fichier, le valider par un script, et ne
  l'appliquer qu'ensuite. Les erreurs sont détectées avant toute modification, et le plan se reprend sans que les
  fichiers d'origine soient touchés.
- **Rendre les messages de validation précis.** Un message qui désigne le fichier, le champ, la valeur trouvée et la
  valeur attendue permet de corriger l'erreur sans autre recherche ; « validation en échec » ne dit rien.

## 8. Références aux outils MCP

Pour désigner un outil MCP dans une skill ou un agent, employer la forme qualifiée `Serveur:nom_outil`. Sans le préfixe
de serveur, la résolution du nom de l'outil MCP peut échouer, en particulier quand plusieurs serveurs MCP sont
connectés.

## 9. Évaluation et itération

**L'emploi réel prime.** La mise à l'épreuve de référence est l'emploi de l'outil installé, sur du travail réel : dans
ce dépôt, un outil modifié est installé puis validé par l'utilisateur avant tout commit et tout push
([CONTRIBUTING.md §2](CONTRIBUTING.md#2-commits-et-pull-requests)).

**Les scénarios d'évaluation sont facultatifs** : les suggérer à l'utilisateur quand l'outil s'y prête, sans les exiger.
Quand ils sont retenus, les construire avant de rédiger l'outil, pour que l'outil réponde à des défaillances observées
et non supposées :

1. Faire traiter des tâches représentatives **sans** l'outil, et relever les défaillances précises et le contexte
   manquant.
2. Construire au moins trois scénarios couvrant ces manques.
3. Établir le résultat de référence sans l'outil.
4. Écrire le minimum d'instructions qui comble les manques.
5. Rejouer les scénarios avec l'outil, comparer les résultats obtenus au résultat de référence, puis affiner les
   instructions.

Un scénario tient en quelques lignes : les outils chargés, la demande, les fichiers d'entrée, et le comportement attendu
sous forme d'énoncés observables. Rien n'automatise ici l'exécution de ces scénarios : elle est manuelle.

**Itérer avec deux sessions.** Employer une session pour écrire et affiner l'outil, et une session neuve pour
l'**utiliser** sur du travail réel. Observer la seconde et en reporter les constats dans la première : quel fichier a
été lu en premier, quelle référence n'a jamais été ouverte, quelle règle énoncée n'a pas été appliquée. Réorganiser
l'outil d'après le comportement observé, pas d'après une supposition — une règle ignorée demande en général à être
rendue plus visible ou formulée plus fermement, pas à être répétée.

## 10. Écarts locaux avec `CONVENTIONS.md`

Ce document est une synthèse de règles d'écriture d'usage général. Pour chacune de ces règles qui appelle une précision,
le tableau ci-dessous indique si ce dépôt la reprend telle quelle, en restreint la portée ou s'en écarte ; c'est
[CONVENTIONS.md](CONVENTIONS.md#sommaire) qui fait autorité.

| Règle générale                                                                                    | Position de ce dépôt                                                                                                                                                                                                                                                                               |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `description` à la troisième personne (« Convertit un document… »)                                | Ce dépôt écrit les `description` des skills et des agents à l'**infinitif** (« Convertir un document Markdown… »), forme idiomatique en français pour désigner une capacité. [CONVENTIONS.md §2.1](CONVENTIONS.md#21-front-matter) et [§4.1](CONVENTIONS.md#41-front-matter) font autorité         |
| Nom d'outil formé sur un verbe en -ing (`processing-pdfs`)                                        | Ce dépôt emploie le groupe nominal ou le verbe d'action — `clean-android-tv`, `setup-harness`                                                                                                                                                                                                      |
| `allowed-tools` obligatoire                                                                       | [CONVENTIONS.md §2.1](CONVENTIONS.md#21-front-matter) le rend facultatif ; le moindre privilège de son [§2.2](CONVENTIONS.md#22-allowed-tools--moindre-privilège) s'applique dès que le champ est renseigné                                                                                        |
| Liste de déclencheurs incluant la forme `/nom`                                                    | [CONVENTIONS.md §2.1](CONVENTIONS.md#21-front-matter) exige « À utiliser quand… », formulé avec les mots de l'utilisateur ; la forme `/nom` n'est pas requise                                                                                                                                      |
| Placeholder de la racine de l'agent hôte, pour un outil installable sous plusieurs environnements | **Reprise.** Les outils sont installés pour Claude Code et Copilot CLI : la racine de l'agent hôte s'écrit `{AGENT_DIR}` ([CONVENTIONS.md §1.2](CONVENTIONS.md#12-aucun-chemin-local-en-dur))                                                                                                      |
| Prose neutre quant à l'agent hôte (« l'agent », jamais « Claude »)                                | **Reprise**, avec une réserve : [CONVENTIONS.md §1.9](CONVENTIONS.md#19-registre-de-rédaction) admet de nommer Claude ou Copilot pour un comportement propre à l'un d'eux                                                                                                                          |
| Au moins trois scénarios d'évaluation pour chaque outil                                           | **Non reprise.** Les scénarios sont facultatifs, suggérés à l'utilisateur et jamais exigés ; l'emploi de l'outil installé, validé par l'utilisateur avant tout commit et tout push ([CONTRIBUTING.md §2](CONTRIBUTING.md#2-commits-et-pull-requests)), fait foi ([§9](#9-évaluation-et-itération)) |
| Séparateurs de chemin en `/` sans exception                                                       | **Non reprise.** Ce dépôt ne fixe aucune convention de séparateur et n'a aucun script embarqué qui construise un chemin absolu ; la règle serait sans objet                                                                                                                                        |

## 11. Checklist

Les items marqués **[mécanique]** sont vérifiés par `scripts/validate.py`. Les autres relèvent du jugement : rien ne les
vérifie mécaniquement ; leur application ne repose que sur la prose de ce document.

### 11.1 Qualité de base

- [ ] **[mécanique]** `name` tient en 64 caractères et n'emploie que des minuscules, des chiffres et des traits d'union.
- [ ] **[mécanique]** `name` et `description` ne contiennent aucune balise XML.
- [ ] **[mécanique]** `description` est non vide et tient en 1 024 caractères.
- [ ] **[mécanique]** Le corps tient en moins de 500 lignes.
- [ ] `name` ne contient ni `anthropic` ni `claude`.
- [ ] `description` énonce ce que fait l'outil **et** ses conditions de déclenchement.
- [ ] Le détail est scindé en fichiers embarqués plutôt que de gonfler le corps.
- [ ] Les références sont à un seul niveau depuis le document canonique.
- [ ] Tout fichier de référence de plus de 100 lignes s'ouvre par un sommaire.
- [ ] Toute information datée est reléguée dans une section dédiée.
- [ ] La terminologie est constante et conforme à [VOCABULARY.md](VOCABULARY.md#sommaire).
- [ ] Les exemples sont concrets plutôt qu'abstraits.
- [ ] La latitude laissée à l'agent correspond à la fragilité de la tâche.
- [ ] Les procédures sont numérotées et comportent une condition de sortie.
- [ ] **[mécanique]** Un outil multi-étapes comporte l'en-tête `**Tâches**` et les quatre marqueurs `[ ]` `[~]` `[x]`
  `[-]` ([§5](#5-procédures-et-suivi-de-progression)).
- [ ] La liste de phases fournie par l'outil correspond réellement à sa procédure, et l'omission du suivi, quand elle a
  lieu, est délibérée et assumée.

### 11.2 Scripts embarqués

- [ ] Les étapes déterministes sont confiées à un script, et l'agent ne garde que ce qui demande un jugement.
- [ ] Les données sensibles sont lues et employées par un script, sans transiter par le contexte de l'agent
  ([CONVENTIONS.md §1.3](CONVENTIONS.md#13-aucun-secret-dans-le-dépôt)).
- [ ] Le script traite ses propres cas d'erreur.
- [ ] Chaque constante est justifiée par un commentaire.
- [ ] Les dépendances logicielles sont déclarées.
- [ ] Le document dit si le script se lance ou se lit.
- [ ] Une validation existe pour toute opération destructive ou par lot.

### 11.3 Ensemble d'outils liés

À dérouler quand l'outil est lié à un autre ([§12](#12-ensemble-doutils-liés)).

- [ ] Chaque fichier partagé n'est écrit que par un seul outil, et aucune étape n'est orpheline ni décrite des deux
  côtés de façon divergente.
- [ ] Quand plusieurs `description` couvrent la même demande, le point d'entrée est désigné : les autres outils le
  nomment dans leur `description` et comportent une consigne de renvoi vers lui.
- [ ] Quand une procédure fait intervenir plusieurs outils, elle est suivie dans une seule liste de tâches, et ce qu'un
  outil transmet au suivant est désigné de la même façon dans les deux outils.
- [ ] Chaque outil n'a que les accès que son rôle exige.
- [ ] Chaque dépendance est déclarée à l'endroit que fixent les conventions du dépôt.

### 11.4 Mise à l'épreuve

- [ ] L'outil a été employé sur du travail réel, dans une session neuve, pas seulement sur des cas construits.
- [ ] Si l'outil s'y prête, des scénarios d'évaluation, facultatifs, ont été suggérés à l'utilisateur.

## 12. Ensemble d'outils liés

Un outil peut être lié à un autre : un agent appelle une skill par son nom, une skill lance le script embarqué d'un
autre outil, deux outils lisent ou écrivent le même fichier. Chacun peut alors être bien écrit pris seul, et l'ensemble
mal agencé. Les règles qui suivent s'ajoutent aux [§1](#1-contraintes-de-chargement) à [§9](#9-évaluation-et-itération),
qui s'appliquent à chaque outil de l'ensemble ; la donnée sensible relève de
[CONVENTIONS.md §1.3](CONVENTIONS.md#13-aucun-secret-dans-le-dépôt).

1. **Un seul outil en écriture par fichier.** Écrire, archiver ou corriger un fichier partagé relève d'un seul outil ;
   les autres le lisent. Une étape retirée d'un outil est reprise par un autre ; deux outils qui décrivent la même étape
   la décrivent dans les mêmes termes.
2. **Point d'entrée.** Quand plusieurs `description` couvrent la même demande, l'un des outils est désigné comme point
   d'entrée ; les autres le nomment dans leur `description` et comportent, en tête de leur corps, une consigne de renvoi
   vers lui. Cette consigne indique la conduite à tenir si la session ne peut pas transmettre elle-même la demande au
   point d'entrée, et ne fait recopier aucune donnée sensible dans la demande transmise.
3. **Enchaînement des outils.** Quand une procédure fait intervenir plusieurs outils, elle est suivie dans une seule
   liste de tâches, où figure chaque étape qui écrit un fichier. Ce qu'un outil transmet au suivant — fichier, dossier,
   sortie de script — est désigné de la même façon dans les deux outils, et l'outil suivant le réutilise sans relire la
   source dont il est tiré.
4. **Moindre privilège.** Chaque outil n'a que les accès que son rôle exige : un outil qui ne fait qu'analyser n'a pas
   d'accès en écriture, même si un autre outil de l'ensemble en a.
5. **Dépendances déclarées.** Chaque dépendance est déclarée à l'endroit que fixent les conventions du dépôt, et
   l'absence d'un outil requis est traitée comme une erreur.

L'agent `audit-outil` applique ces règles dans son mode multi-outils, qui s'active quand plusieurs outils lui sont
désignés ou que l'outil audité est lié à un autre outil du même dépôt.
