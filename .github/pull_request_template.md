## Contexte

<!-- Le problème ou le besoin auquel répond la PR, en une à trois phrases ; PR ou issues liées (#n). -->

## Changements

- <!-- Changement significatif, formulé du point de vue de qui installe les outils. -->

## Vérification

<!-- Retirer une case dont le point est sans objet pour la modification ; la case de `scripts/validate.py` vaut pour toute modification et demeure. Ne cocher une case conservée qu'une fois son point effectivement vérifié : une case vide signale un point applicable mais non réalisé ; la section « Détail » indique pourquoi il ne l'a pas été. -->

- [ ] `python scripts/validate.py` passe
- [ ] Les suites de tests `tests/test_*.py` concernées passent ; tout contrôle ajouté ou modifié a d'abord été observé
  en échec sur un cas construit pour échouer
- [ ] Outil modifié installé par `scripts/install.py` dans chaque agent hôte concerné, puis essayé en situation réelle
  avant le commit
- [ ] Passages modifiés relus par l'agent `relecture-fr`, écarts corrigés
- [ ] Entrée ajoutée au journal des modifications (modification de `skills/`, `agents/`, `hooks/`, `statuslines/`,
  `ide-plugins/` ou `scripts/install.py`)
- [ ] `zizmor --offline .github/workflows` passe (workflow modifié)

Essais validés :

- <!-- Cas essayé en situation réelle et approuvé par l'utilisateur au cours de la session, en plus des cases
  ci-dessus : scénario, puis résultat observé. Un cas par ligne ; retirer « Essais validés » et sa liste si aucun cas
  n'a été à la fois essayé et approuvé. -->

Détail :

- <!-- Commande lancée ou essai réel, et résultat observé. -->
