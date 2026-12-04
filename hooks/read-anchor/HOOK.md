# Hook — `read-anchor`

Restreint la lecture d'un document Markdown à la section que désigne l'ancre
d'un lien (`docs/SETUP.md#5-hooks`), sous Claude Code comme sous Copilot CLI.
Il se déclenche sur l'événement **`PreToolUse`** de l'outil de lecture, désigné
par son alias `Read` chez les deux agents hôtes.

Sans ce hook, l'agent qui suit un lien vers une section lit le fichier entier.
Avec lui, il ne lit que la section visée, sous-sections comprises, en un seul
appel.

## Ce qu'il fait

- Reçoit l'appel de lecture avant son exécution. Si le chemin lu se termine par
  une ancre (`fichier.md#section`), il retire l'ancre, cherche le titre
  correspondant et restreint la lecture aux lignes de sa section : du titre
  jusqu'à la ligne qui précède le titre suivant de niveau égal ou supérieur,
  ou jusqu'à la fin du fichier.
- Reconnaît les titres ATX (`#` à `######`) et les titres soulignés, dits
  setext : `===` pour le niveau 1, `---` pour le niveau 2, sous un paragraphe.
  Un `---` précédé d'une ligne vide reste un séparateur.
- Calcule l'ancre d'un titre à la manière de GitHub : balises HTML retirées
  hors des extraits de code entre accents graves, texte des liens conservé,
  ponctuation retirée, lettres accentuées conservées, chaque espace remplacée
  par un tiret ; un titre en double reçoit le suffixe `-1`, `-2`, etc. Une
  ancre encodée dans l'URL (`d%C3%A9pendances`) est décodée.
- Reconnaît aussi les ancres explicites `<a id="…">` et `<a name="…">`. Placée
  sur la ligne d'un titre, ou suivie seulement de lignes vides avant lui, une
  telle ancre désigne la section de ce titre, à partir de la ligne de l'ancre ;
  ailleurs, elle désigne la suite de la section qui la contient. Quand un titre
  et une ancre explicite portent le même nom, celui des deux qui apparaît en
  premier dans le document l'emporte.
- Ignore les lignes d'un bloc de code délimité (```` ``` ```` ou `~~~`) et
  celles du front-matter YAML de tête.
- Transmet à l'agent hôte les arguments de lecture modifiés, sous la forme
  propre à chaque agent hôte. Les deux agents hôtes appellent le hook sur
  l'événement `PreToolUse`, avec le matcher `Read`, et lui passent le payload
  JSON sur son entrée standard ; le paramètre `-Agent`, fixé par
  l'enregistrement, désigne l'agent hôte et choisit la sortie :

  | Agent hôte | `-Agent` | Chemin lu dans le payload | Restriction déjà présente | Sortie | Arguments transmis |
  |---|---|---|---|---|---|
  | Claude Code | `claude` | `tool_input.file_path` | `tool_input.offset` ou `tool_input.limit` | `hookSpecificOutput.updatedInput` | `file_path` sans l'ancre ; `offset`, première ligne de la section ; `limit`, nombre de lignes de la section |
  | Copilot CLI | `copilot` | `tool_input.path` | `tool_input.view_range` | `modifiedArgs` | `path` sans l'ancre ; `view_range`, première et dernière ligne de la section |

  Les numéros de ligne commencent à 1. Les autres arguments reçus sont
  conservés : `updatedInput` remplace l'entrée entière de l'outil. Le hook
  n'ajoute aucun contexte : l'agent reçoit le seul résultat de la lecture. Le
  script lit aussi `cwd`, pour résoudre un chemin relatif, et, à défaut de
  `tool_input`, le champ `toolArgs` du format natif de Copilot CLI, objet ou
  chaîne JSON.
- **Ancre introuvable** : l'ancre est retirée et le fichier est lu en entier.
  Pour lire tout le fichier malgré une ancre trouvée, l'agent passe le chemin
  sans ancre.

### Ce qu'il ne fait délibérément pas

- **Il ne bloque jamais.** Code de sortie 0 en toutes circonstances ; une erreur
  est écrite sur la sortie d'erreur et la lecture est laissée intacte. Il
  n'émet aucune décision d'autorisation : la lecture suit le circuit
  d'autorisation habituel de l'agent hôte.
- **Il ne touche pas** à une lecture sans ancre, à une lecture déjà restreinte
  (`offset`, `limit` ou `view_range` fournis), à un fichier dont le nom contient
  réellement `#`, à un fichier absent, ni à un fichier autre que Markdown
  (`.md`, `.markdown`).
- **Il ne reconnaît pas** un titre souligné sous un élément de liste, une
  citation ou un tableau, ni une ancre définie autrement que par la balise
  `<a>`.

## Instruction à donner à l'agent

Le hook n'agit que si l'agent transmet l'ancre à l'outil de lecture. Un agent la
retire d'ordinaire. Ajouter aux instructions globales de chaque agent hôte
(`~/.claude/CLAUDE.md`, `~/.copilot/copilot-instructions.md`) une consigne de
cette forme :

```markdown
Pour lire la section d'un document Markdown désignée par l'ancre d'un lien
(`fichier.md#section`), passer à l'outil de lecture le chemin avec son ancre,
tel quel, sans `offset` ni `limit` : le hook `read-anchor` restreint alors la
lecture à cette section.
```

Le dépôt ia-tools propose un modèle indicatif d'instructions globales qui porte
cette consigne : `examples/instructions-globales.md`. Il n'est ni installé ni
mis à jour par l'installation.

## Installation

Le hook s'installe en deux temps : la copie du script, puis l'enregistrement du
hook. Depuis un clone du dépôt ia-tools, `python scripts/install.py apply --all`
mène les deux, pour chaque agent hôte ; la procédure complète figure dans le
`docs/SETUP.md` de ce dépôt.

| Agent hôte | Script | Enregistrement |
|---|---|---|
| Claude Code | `~/.claude/hooks/read-anchor/` | entrée `PreToolUse` mergée dans la clé `hooks` de `~/.claude/settings.json` |
| Copilot CLI | `~/.copilot/hooks/read-anchor/` | fichier dédié `~/.copilot/hooks/read-anchor.json` |

Ne jamais écraser `~/.claude/settings.json` en bloc : n'y merger que l'entrée du
hook. L'entrée attendue pour Claude Code a la forme suivante :

```json
{
  "matcher": "Read",
  "hooks": [
    {
      "type": "command",
      "if": "Read(//**/*.md#*)",
      "command": "pwsh -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"<chemin absolu du script, en barres obliques>\" -Agent claude",
      "timeout": 10
    },
    {
      "type": "command",
      "if": "Read(//**/*.markdown#*)",
      "command": "pwsh -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"<chemin absolu du script, en barres obliques>\" -Agent claude",
      "timeout": 10
    }
  ]
}
```

Une entrée de hook par extension traitée (`.md`, `.markdown`) : le filtre
`if`, qui n'admet qu'une règle, ne déclenche chaque entrée que pour un fichier
de son extension suivi d'une ancre. Pour Copilot CLI, l'entrée attendue,
placée dans le fichier dédié de version `1` sous l'événement `PreToolUse`, a la
forme suivante :

```json
{
  "type": "command",
  "matcher": "Read",
  "powershell": "& \"<chemin absolu du script, en contre-obliques>\" -Agent copilot",
  "timeoutSec": 10
}
```

Le hook est donc enregistré chez les deux agents hôtes sur l'événement
`PreToolUse`, avec le matcher `Read`. Pour Claude Code, l'interpréteur est
`pwsh` s'il est présent, sinon `powershell`, et le chemin s'écrit en barres
obliques : Claude Code passe la commande à Git Bash quand il est installé. Pour
Copilot CLI, qui lance ses hooks par PowerShell, la seule clé `powershell` lance
le script dans la session PowerShell de l'agent hôte, sans démarrer
d'interpréteur supplémentaire ; le chemin s'y écrit en contre-obliques,
séparateur natif de Windows.

## Configuration

Un seul réglage, en tête de script : `$Extensions`, extensions des fichiers
traités (`.md` et `.markdown` par défaut). Sous Claude Code, une extension
ajoutée exige aussi son filtre `if`, déclaré dans `DISTRIBUTED_HOOKS` de
`scripts/install.py`. Le paramètre `-Agent`, `claude` ou `copilot`, est fixé
par l'enregistrement et choisit la forme de la sortie.

## Limites

- **Copilot CLI ne filtre que par nom d'outil.** Le script y est lancé à chaque
  lecture et se termine aussitôt quand la lecture ne vise pas une section
  d'un fichier Markdown ; le démarrage du script reste un coût, réduit par
  l'appel dans la session PowerShell de l'agent hôte, qui évite un nouvel
  interpréteur.
- **La clé `powershell` de Copilot CLI** suppose une stratégie d'exécution qui
  admet les scripts locaux, comme `RemoteSigned`, défaut de PowerShell 7 sous
  Windows.
- **Un hook retiré du dépôt** voit ses fichiers supprimés par l'installation,
  mais pas son enregistrement : l'entrée est à retirer à la main.
- **Un seul hook de réécriture par outil.** Sous Claude Code, si plusieurs hooks
  `PreToolUse` réécrivent l'entrée de `Read`, une seule réécriture s'applique,
  sans garantie sur celle qui est retenue.
- Les messages sont écrits **sans accents** : ils transitent par la console.
