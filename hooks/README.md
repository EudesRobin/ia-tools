# hooks

Hooks — scripts déclenchés par des événements de la session de l'agent hôte —
et leur configuration.

Enregistré dans la table de routage : [DOC_MAP.md](../docs/DOC_MAP.md).

## Hooks de ce dépôt

| Hook                                               | Portée                                                                                                                                                                               |
|----------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`idea-save-actions`](./idea-save-actions/HOOK.md) | **Distribué, optionnel.** Applique, avant un commit git lancé par l'agent, les *Actions on Save* de l'IDE JetBrains qui a le projet ouvert, sous Claude Code comme sous Copilot CLI. |
| [`read-anchor`](./read-anchor/HOOK.md)             | **Distribué.** Restreint la lecture d'un document Markdown à la section que désigne l'ancre d'un lien, sous Claude Code comme sous Copilot CLI.                                      |
| [`validate-tool`](./validate-tool/HOOK.md)         | **Local au dépôt.** Lance `scripts/validate.py` en fin de tour et empêche l'agent de rendre la main tant que le validateur est en échec.                                             |

`read-anchor` est installé et enregistré par `scripts/install.py`, pour chaque
agent hôte ([SETUP.md §5](../docs/SETUP.md#5-hooks)).
`idea-save-actions` l'est aussi, mais seulement sur demande explicite : hook
optionnel, il n'est pas inclus dans `apply --all` tant qu'il n'est pas
installé. Il requiert le plugin `idea-save-actions`, à compiler et à installer à part ; ses
sources se trouvent sous `ide-plugins/idea-save-actions/`. `read-anchor` n'agit que si l'agent transmet
l'ancre à l'outil de lecture : la consigne à ajouter aux instructions globales
figure dans le `HOOK.md` de `read-anchor` et dans le template indicatif
[examples/instructions-globales.md](../examples/instructions-globales.md).

`validate-tool` est enregistré dans deux fichiers versionnés du dépôt, un par
agent hôte : `.claude/settings.json` pour Claude Code et
`.github/hooks/validate-tool.json` pour Copilot CLI. Il **n'est pas distribué**
vers `{AGENT_DIR}` et ne demande aucune installation : il s'active à
l'ouverture d'une session dans ce dépôt. La procédure de
[SETUP.md §5](../docs/SETUP.md#5-hooks) ne s'applique donc pas à lui.

## Ajouter un hook distribué

Un hook destiné à `{AGENT_DIR}` se compose de deux parties : d'une part un **script** et son `HOOK.md`, dans un
sous-dossier de `hooks/`, d'autre part un **enregistrement** propre à chaque agent hôte — clé `hooks` du fichier de
paramètres `~/.claude/settings.json` pour Claude Code, fichier d'enregistrement
dédié `~/.copilot/hooks/<nom>.json` pour Copilot CLI. **Ne jamais écraser
`~/.claude/settings.json` en bloc** : n'y merger que les entrées de hook
concernées. Copilot CLI admet aussi une clé `hooks` dans son fichier de
paramètres `~/.copilot/settings.json` ; le fichier d'enregistrement dédié laisse
ce fichier intact. Un fichier d'enregistrement déjà présent n'est pas écrasé non
plus : n'y merger que les entrées de hook concernées.

L'enregistrement est déclaré dans `DISTRIBUTED_HOOKS` de `scripts/install.py`,
qui le merge ainsi ; un hook local au dépôt est inscrit dans `LOCAL_SOURCES`.
La clé `optional` y déclare un hook qui ne s'installe que sur demande
explicite. Un composant qui ne s'installe pas sous `{AGENT_DIR}`, comme le
plugin d'IDE d'un hook, se place sous `ide-plugins/<nom>/`, hors des dossiers
distribués ; le `HOOK.md` en décrit la compilation et l'installation.

Structure du `HOOK.md`, comportement du script et contrat commun aux deux agents
hôtes : [docs/CONVENTIONS.md §3](../docs/CONVENTIONS.md#3-hooks-hooksnomhookmd--script-et-status-lines). Installation et
précautions relatives aux fichiers de paramètres et d'enregistrement :
[SETUP.md §5](../docs/SETUP.md#5-hooks).
