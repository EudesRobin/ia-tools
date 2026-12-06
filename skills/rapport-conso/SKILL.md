---
name: rapport-conso
description: >-
  Produire un rapport de consommation par modèle de Claude Code ou de Copilot
  CLI — tokens d'entrée, de sortie, d'écriture et de lecture de cache, part des
  tokens avec et sans lecture de cache, coût estimé et part du coût estimé —
  au moyen d'une surcouche minimale de ccusage, sur la semaine du quota d'un
  abonnement Claude Pro, Max ou Team, sur un jour ou sur une période choisie ;
  pour les autres rapports, le README de ccusage fait autorité. À utiliser quand
  l'utilisateur demande un rapport de conso, sa consommation ou son usage de
  la semaine, du jour ou de la veille, sa consommation par modèle depuis une
  date (« depuis le 05/12 »), depuis la réinitialisation de son quota
  hebdomadaire, ou un rapport ccusage.
model: haiku
allowed-tools:
  - Bash(python {AGENT_DIR}/skills/rapport-conso/rapport_conso.py *)
  - Bash(python --version)
  - Bash(ccusage --version)
  - Bash(npm install -g ccusage@*)
---

# Rapport de consommation par modèle

Surcouche minimale de [ccusage](https://github.com/ccusage/ccusage) : le script
`rapport_conso.py` lit, par ccusage, les journaux de l'agent demandé — Claude
Code (`claude`) ou Copilot CLI (`copilot`) — sur la période demandée,
additionne la ventilation par modèle que ccusage fournit et produit deux
tableaux : les tokens de chaque modèle par type — entrée, sortie, écriture et
lecture de cache —, puis la part de chaque modèle. Tout autre rapport — par
session, par bloc de cinq heures, par projet — s'obtient directement avec ccusage, dont le
[README](https://github.com/ccusage/ccusage#readme) décrit les commandes et les
options.

Pour Claude Code, le coût est estimé au prix de l'API, que les abonnements
Claude Pro, Max et Team ne facturent pas : ils limitent la consommation sur
une fenêtre de cinq heures, ouverte par le premier message, et sur une
semaine, réinitialisée à un jour et une heure fixes propres à chaque compte.
Pour Copilot CLI, le coût est celui des crédits IA enregistrés, à raison de
0,01 $ par crédit ; pour un appel sans crédits enregistrés, c'est le prix de
l'API. Un abonnement GitHub Copilot décompte ces crédits sur le budget du
plan. La part du coût mesure le poids relatif de chaque modèle dans la
consommation de la période, là où le nombre
brut de tokens est dominé par les lectures de cache.

## Prérequis

- **Python** — vérifier par `python --version`.
- **ccusage installé** — vérifier par `ccusage --version`. S'il est absent,
  proposer à l'utilisateur de l'installer, ce qui requiert Node.js et npm, et
  attendre son accord avant de lancer la commande suivante :

   ```bash
   npm install -g ccusage
   ```

  ccusage n'est jamais lancé par `npx` ni par le tag npm `@latest` : une
  version n'est installée qu'à la demande de l'utilisateur.
- **Paramètres utilisateur**, pour le seul rapport depuis la réinitialisation
  hebdomadaire : voir la section [Paramètres utilisateur](#paramètres-utilisateur).

## Paramètres utilisateur

Pour le rapport depuis la réinitialisation hebdomadaire, le script lit les clés suivantes dans
`~/ia-tools-config/local-config.json`. L'installation ajoute chaque clé absente avec une valeur provisoire, que
l'utilisateur remplace lui-même par sa valeur.

| Clé                         | Format attendu                           |
|-----------------------------|------------------------------------------|
| `rapport-conso.jour_reset`  | jour de la semaine, `lundi` à `dimanche` |
| `rapport-conso.heure_reset` | heure locale au format `HH:MM`           |

## Utilisation

```bash
python {AGENT_DIR}/skills/rapport-conso/rapport_conso.py --agent claude --depuis-reset
python {AGENT_DIR}/skills/rapport-conso/rapport_conso.py --agent {AGENT_HOTE} --jour aujourdhui
python {AGENT_DIR}/skills/rapport-conso/rapport_conso.py --agent {AGENT_HOTE} --jour hier
python {AGENT_DIR}/skills/rapport-conso/rapport_conso.py --agent {AGENT_HOTE} --depuis 05/12 [--jusqu-au 06/12]
```

Écrire l'appel exactement sous cette forme, sans guillemets autour du chemin.
`--agent` désigne l'agent dont ccusage lit les journaux, `claude` ou
`copilot` ; la valeur ci-dessus est celle de l'agent hôte pour lequel la skill
est installée. `--depuis-reset` ne vaut que pour `claude`.
Une date sans année désigne la plus récente qui ne dépasse pas aujourd'hui.

## Instructions

1. **Traduire la demande en arguments.** Passer `--agent {AGENT_HOTE}`, sauf
   demande expresse du rapport d'un autre agent — `claude` pour Claude Code,
   `copilot` pour Copilot CLI. La semaine en cours, la semaine du
   quota ou le quota hebdomadaire correspondent à `--depuis-reset` ;
   aujourd'hui et hier, à `--jour` ; une date ou une plage de dates, à
   `--depuis` et `--jusqu-au`. Pour `copilot`, qui n'a pas de quota
   hebdomadaire, une demande portant sur la semaine se traduit par `--depuis`
   suivi de la date d'il y a six jours. Une demande qu'aucune de ces formes ne couvre
   relève directement de ccusage : donner à l'utilisateur le lien du README
   de ccusage.
2. **Lancer le script et restituer sa sortie telle quelle**, sans recalcul ni
   commentaire sur les chiffres : recopier à l'identique les titres, les
   tableaux et la note qui les suit, sans en réécrire ni en résumer aucun
   élément.
    - Code de sortie `1` ou `2` : restituer le message d'erreur tel quel ; pour
      un paramètre utilisateur absent ou invalide, rappeler la clé et le format
      attendu, d'après le tableau de la section [Paramètres utilisateur](#paramètres-utilisateur).
    - Ligne `MISE_A_JOUR_DISPONIBLE installee=<x> disponible=<y>` en tête de
      sortie : demander à l'utilisateur s'il souhaite mettre ccusage à jour, en
      lui donnant le lien des notes de version,
      <https://github.com/ccusage/ccusage/releases>. Après accord seulement,
      installer la version annoncée, désignée par son numéro exact :

      ```bash
      npm install -g ccusage@<y>
      ```

    - Ligne `TELEMETRIE_DESACTIVEE` en tête de sortie : signaler à
      l'utilisateur que la télémétrie de ccusage, envoi quotidien de données
      anonymes de mesure d'audience, était active par défaut, et que le script
      vient de la désactiver de façon durable par `ccusage telemetry disable` ;
      `ccusage telemetry enable` la rétablit.

## Règles

- Ne jamais ouvrir, lire, rechercher, modifier ni afficher
  `~/ia-tools-config/local-config.json`, ni y écrire une valeur dans une
  commande : seul le script lit ce fichier, et il n'en restitue jamais le
  contenu.
- Ne jamais calculer soi-même une part ou un total : le script effectue tout le
  calcul.
- Ne jamais installer ni mettre à jour ccusage sans l'accord de l'utilisateur,
  ni par le tag npm `@latest`.

## Limites

- **Précision à la journée.** ccusage agrège par jour : le jour de la
  réinitialisation est compté en entier, y compris avant l'heure de
  réinitialisation.
- **Deux agents couverts.** Le rapport porte sur les journaux de Claude Code
  ou de Copilot CLI, jamais sur les deux à la fois. ccusage lit aussi ceux
  d'autres agents — Codex, Gemini CLI, entre autres —, dont les abonnements
  suivent les règles de facturation et les limites de leur propre fournisseur ;
  `ccusage <agent> daily` donne le rapport de chacun de ces agents.
- **Télémétrie.** Le script désactive la télémétrie de ccusage pour chacune de
  ses exécutions et, s'il la trouve active, la désactive aussi de façon
  durable ; une
  désactivation par variable d'environnement (`DO_NOT_TRACK`) est respectée
  telle quelle.
- **Tarifs embarqués.** Le prix de l'API est calculé hors ligne, avec les
  tarifs de la version installée de ccusage. Un modèle absent de ces tarifs
  est compté à 0 $ ; le rapport le marque « (tarif inconnu) ».
- **Lecture expérimentale des journaux de Copilot CLI.** ccusage qualifie
  d'expérimentale sa lecture des journaux de Copilot CLI ; les appels d'une
  session interrompue sans arrêt normal peuvent manquer
  ([guide Copilot CLI de ccusage](https://ccusage.com/guide/copilot/)).
- **Modèle employé.** Le champ `model` du front-matter n'est appliqué que par
  Claude Code, et seulement quand l'utilisateur invoque `/rapport-conso` ;
  quand l'agent déclenche la skill de lui-même, et dans Copilot CLI, la
  session garde son modèle.
