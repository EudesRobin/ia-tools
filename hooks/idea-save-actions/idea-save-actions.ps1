<#
    Hook PreToolUse (alias Bash, PowerShell) - avant un commit git lance par
    l'agent, applique les Actions on Save de l'IDE JetBrains qui a le
    projet ouvert aux fichiers commites, puis remet dans l'index les fichiers
    entierement indexes que ces actions ont modifies.

    L'IDE est joint par son serveur MCP integre, complete par le plugin
    idea-save-actions (outils ia_tools_find_project et
    ia_tools_run_actions_on_save). Aucun port n'est suppose : les ports a
    l'ecoute en boucle locale des processus de l'IDE sont enumeres, chacun est
    interroge en MCP (Streamable HTTP, /stream) et seuls les serveurs qui
    exposent les deux outils du plugin sont retenus. Parmi eux, seul celui dont
    le projet ouvert contient le depot, le plus specifique en cas de pluralite,
    recoit la demande d'execution.

    Contrat propre a chaque agent hote, choisi par -Agent :
      - claude  : lit tool_input.command ; note de session dans
                  hookSpecificOutput.additionalContext et systemMessage ;
      - copilot : lit tool_input.command ou toolArgs ; note de session sur une
                  ligne de progression {"type":"progress","message":...}.
    Lu aussi : cwd (dossier de depart de la commande, dont les cd et les
    options -C, --git-dir et --work-tree sont suivis).

    Hook distribue : il ne bloque jamais. Code 0 en toutes circonstances, aucune
    decision d'autorisation, erreurs sur la sortie d'erreur (CONVENTIONS.md
    section 3.2). PowerShell 7 requis ; fichier en ASCII. Messages
    sans accents : ils transitent par la console.
#>
param(
    [string] $Agent = 'claude',
    # Executables des IDE JetBrains, sans extension.
    [string[]] $IdeProcessNames = @(
        'idea64', 'idea', 'pycharm64', 'pycharm', 'webstorm64', 'webstorm',
        'phpstorm64', 'phpstorm', 'goland64', 'goland', 'clion64', 'clion',
        'rider64', 'rider', 'rubymine64', 'rubymine', 'datagrip64', 'datagrip',
        'rustrover64', 'rustrover', 'dataspell64', 'dataspell', 'aqua64', 'aqua'
    )
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# --- Parametres -------------------------------------------------------------
# Delai d'une requete MCP de decouverte et d'identification, en millisecondes.
$ProbeTimeoutMs = 2000
# Delai de l'execution des Actions on Save, en millisecondes ; reste
# sous le delai du hook fixe par l'enregistrement (60 s).
$RunTimeoutMs = 45000
# Chemin MCP Streamable HTTP du serveur integre de l'IDE.
$McpPath = '/stream'
# Outils du plugin idea-save-actions.
$FindTool = 'ia_tools_find_project'
$RunTool = 'ia_tools_run_actions_on_save'

function Get-Field($obj, [string] $name) {
    if ($null -ne $obj -and $obj.PSObject.Properties.Name -contains $name) { return $obj.$name }
    return $null
}

# --- Analyse de la commande ---------------------------------------------------

# Decoupe une ligne de commande en mots : espaces hors guillemets, guillemets
# simples et doubles retires. Entre guillemets doubles, seul \" est un
# echappement, sauf dans un chemin Windows ("C:\dossier\") : les antislashs
# d'un chemin sont conserves. Une partie entre guillemets peut suivre le debut
# d'un mot (--git-dir="C:\mon dossier\.git").
function Split-Words([string] $text) {
    $words = New-Object System.Collections.ArrayList
    $quoted = '"([A-Za-z]:\\[^"]*|(?:[^"\\]|\\.)*)"|''([^'']*)'''
    $mixed = '[^\s"''](?:[^\s"'']|"[A-Za-z]:\\[^"]*"|"(?:[^"\\]|\\.)*"|''[^'']*'')*(?=\s|$)'
    foreach ($m in [regex]::Matches($text, "$quoted|($mixed|\S+)")) {
        if ($m.Groups[1].Success) { [void] $words.Add($m.Groups[1].Value.Replace('\"', '"')) }
        elseif ($m.Groups[2].Success) { [void] $words.Add($m.Groups[2].Value) }
        else {
            [void] $words.Add([regex]::Replace($m.Groups[3].Value, $quoted, {
                param($q) $q.Groups[1].Value.Replace('\"', '"') + $q.Groups[2].Value
            }))
        }
    }
    return , @($words.ToArray())
}

# Options globales de git suivies d'une valeur dans le mot suivant, hors -C,
# --git-dir et --work-tree, qui designent le depot.
$GlobalValueOptions = @('-c', '--namespace', '--config-env', '--attr-source')

# Options de git commit suivies d'une valeur dans le mot suivant.
$CommitValueOptions = @(
    '-m', '-F', '-C', '-c', '-t', '--message', '--file', '--reuse-message',
    '--reedit-message', '--fixup', '--squash', '--author', '--date', '--template',
    '--cleanup', '--trailer', '--pathspec-from-file'
)

# Commandes simples d'une ligne de commande. Les separateurs places entre
# guillemets n'en sont pas ; le corps d'un heredoc, d'une here-string PowerShell
# et une ligne de commentaire, ou une apostrophe est frequente, sont retires.
function Split-Commands([string] $command) {
    $text = [regex]::Replace($command, '<<-?[ \t]*([''"]?)(\w+)\1([^\r\n]*)\r?\n(?:[\s\S]*?\r?\n)??[ \t]*\2(?=[\s);]|$)', '$3')
    $text = [regex]::Replace($text, '@([''"])[ \t]*\r?\n[\s\S]*?\r?\n\1@', "''")
    $text = [regex]::Replace($text, '(?m)^[ \t]*#.*$', '')
    $pattern = '(?:"[A-Za-z]:\\[^"]*"|"(?:[^"\\]|\\.)*"|''[^'']*''|&(?!&)|[^&|;\r\n])+'
    return , @([regex]::Matches($text, $pattern) | ForEach-Object { $_.Value })
}

# Parentheses d'une commande simple, hors guillemets : @{ Open; Text; Close;
# Inner; Substitution }. Open : parentheses ouvertes devant la commande ; Text :
# commande sans elles, sans accolade de bloc, arretee a la premiere parenthese qui
# ferme un sous-shell ; Close : parentheses de ce type ; Inner : parentheses
# ouvertes dans la commande et non refermees, dont un $( si Substitution.
function Read-Nesting([string] $segment) {
    $prefix = [regex]::Match($segment, '^\s*(?:&\s*)?(?:[({]\s*)+').Value
    $text = $segment.Substring($prefix.Length)
    $opened = New-Object System.Collections.Stack
    $close = 0
    $cut = $text.Length
    foreach ($m in [regex]::Matches($text, '"[A-Za-z]:\\[^"]*"|"(?:[^"\\]|\\.)*"|''[^'']*''|\$?\(|\)')) {
        if ($m.Value.EndsWith('(')) { $opened.Push($m.Value) }
        elseif ($m.Value -eq ')') {
            if ($opened.Count -gt 0) { [void] $opened.Pop(); continue }
            if ($close -eq 0) { $cut = $m.Index }
            $close++
        }
    }
    return @{
        Open = $prefix.Split('(').Count - 1; Text = $text.Substring(0, $cut) -replace '\s\}\s*$', ''
        Close = $close; Inner = $opened.Count; Substitution = $opened.Contains('$(')
    }
}

# Chemin de Git Bash (/c/dossier) rendu sous sa forme Windows (C:\dossier), que
# seule comprend un programme natif lance hors de Git Bash.
function Convert-BashPath([string] $path) {
    if ($IsWindows -and $path -match '^/([A-Za-z])(?:/(.*))?$') {
        return $Matches[1].ToUpperInvariant() + ':\' + ([string] $Matches[2]).Replace('/', '\')
    }
    return $path
}

# Dossier atteint depuis $dir par cd ou -C, ou $null quand il ne se deduit pas de
# la commande : variable ou substitution du shell, cd -, chemin relatif a un
# dossier lui-meme inconnu. Le dossier courant n'est jamais suppose a sa place.
function Resolve-Dir($dir, [string] $target) {
    if ($target -eq '$(git rev-parse --show-toplevel)') {
        if (-not $dir) { return $null }
        $top = Invoke-Git $dir @('rev-parse', '--show-toplevel')
        if ($top.Code -ne 0) { return $null }
        return $top.Out.Trim()
    }
    $path = $target -replace '^(~|\$HOME|\$\{HOME\})(?=[\\/]|$)', $HOME.Replace('$', '$$')
    if ($path -eq '-' -or $path -match '[$`]') { return $null }
    $path = Convert-BashPath $path
    if ([IO.Path]::IsPathRooted($path)) { return $path }
    if (-not $dir) { return $null }
    return (Join-Path $dir $path)
}

# Appel 'git add' : @{ Dir; Options; Paths; All; Update; Force; Unresolved }, ou $null
# quand il n'indexe aucun contenu. $i : indice du mot qui suit 'add'.
function Read-Add($dir, [string[]] $options, [string[]] $w, [int] $i) {
    $add = @{ Dir = $dir; Options = $options; Paths = @(); All = $false; Update = $false; Force = $false; Unresolved = (-not $dir) }
    $afterDashes = $false
    for (; $i -lt $w.Count; $i++) {
        $a = $w[$i]
        if ($afterDashes -or -not $a.StartsWith('-')) {
            # Redirection : fin des chemins.
            if (-not $afterDashes -and $a -match '^\d*[<>]') { break }
            if ($a -match '[$`]') { $add.Unresolved = $true } else { $add.Paths += Convert-BashPath $a }
        } elseif ($a -eq '--') { $afterDashes = $true }
        elseif ($a -cmatch '^(--dry-run|--intent-to-add|-[A-Za-z]*[nN][A-Za-z]*)$') { return $null }
        elseif ($a -cmatch '^(--patch|--interactive|--edit|--pathspec-from-file.*|-[A-Za-z]*[pie][A-Za-z]*)$') { $add.Unresolved = $true }
        elseif ($a -cmatch '^(--all|-[A-Za-z]*A[A-Za-z]*)$') { $add.All = $true }
        elseif ($a -cmatch '^(--update|-[A-Za-z]*u[A-Za-z]*)$') { $add.Update = $true }
        elseif ($a -cmatch '^(--force|-[A-Za-z]*f[A-Za-z]*)$') { $add.Force = $true }
    }
    return $add
}

# Premier appel 'git ... commit' de la commande : @{ Dir; Options; All; Paths; Adds },
# ou $null. Dir : dossier du commit, $null s'il est inconnu, deduit de $dir, des
# changements de dossier qui precedent et des -C ; Options : --git-dir et
# --work-tree, ou GIT_DIR et GIT_WORK_TREE, en chemins absolus ; All : -a ou --all ; Paths : chemins nommes
# apres les options ; Adds : appels 'git add' qui precedent.
# $subshells : les parentheses isolent le dossier courant, ce que PowerShell ne
# fait pas.
function Find-Commit([string] $command, $dir, [bool] $subshells) {
    $cdCommands = @('cd', 'chdir', 'pushd', 'Set-Location', 'sl', 'Push-Location')
    $repoVariables = @{ GIT_DIR = '--git-dir'; GIT_WORK_TREE = '--work-tree' }
    $adds = @()
    $exported = @{}
    $scopes = New-Object System.Collections.Stack
    $closing = 0
    foreach ($segment in (Split-Commands $command)) {
        # Sous-shells refermes par la commande precedente.
        for (; $closing -gt 0; $closing--) {
            if ($scopes.Count -eq 0) { continue }
            $scope = $scopes.Pop()
            if ($subshells) { $dir = $scope.Dir; $exported = $scope.Exported }
        }
        $nesting = Read-Nesting $segment
        $closing = $nesting.Close
        for ($n = $nesting.Open + $nesting.Inner; $n -gt 0; $n--) {
            $scopes.Push(@{ Dir = $dir; Exported = $exported.Clone() })
        }
        # Le debut d'une substitution sur plusieurs commandes n'est pas analyse.
        if ($nesting.Substitution) { $dir = $null }
        $w = Split-Words $nesting.Text
        $repoPaths = $exported.Clone()
        $i = 0
        while ($i -lt $w.Count -and ($w[$i] -match '^[A-Za-z_][A-Za-z0-9_]*=' -or $w[$i] -eq '&')) {
            if ($w[$i] -cmatch '^(GIT_DIR|GIT_WORK_TREE)=(.*)$') { $repoPaths[$repoVariables[$Matches[1]]] = $Matches[2] }
            $i++
        }
        if ($i -ge $w.Count) { continue }
        # Variables conservees pour les commandes suivantes.
        if (($w -join ' ') -match '^\$env:(GIT_DIR|GIT_WORK_TREE) ?= ?(.*)$') {
            $exported[$repoVariables[$Matches[1]]] = $Matches[2]
            continue
        }
        if (@('export', 'unset', 'Remove-Item') -contains $w[$i]) {
            foreach ($a in $w) {
                if ($a -cmatch '^(GIT_DIR|GIT_WORK_TREE)=(.*)$') { $exported[$repoVariables[$Matches[1]]] = $Matches[2] }
                elseif ($w[$i] -ne 'export' -and $a -match '^(?:Env:[\\/]?)?(GIT_DIR|GIT_WORK_TREE)$') { $exported.Remove($repoVariables[$Matches[1]]) }
            }
            continue
        }
        # Changement de dossier dans une structure de controle ou une fonction :
        # rien ne dit s'il aura lieu.
        if ($w[$i] -match '^(if|then|else|elif|elseif|while|until|for|foreach|do|try|catch|finally|function)\b|\(\)$') {
            if (@($w | Where-Object { $cdCommands -contains $_.TrimStart('(', '{') }).Count -gt 0) { $dir = $null }
            continue
        }
        if ($cdCommands -contains $w[$i]) {
            $targets = @($w | Select-Object -Skip ($i + 1) | Where-Object { $_ -eq '-' -or -not $_.StartsWith('-') })
            $target = if ($targets.Count -gt 0) { $targets[0] } else { '~' }
            $dir = Resolve-Dir $dir $target
            continue
        }
        if (@('popd', 'Pop-Location') -contains $w[$i]) { $dir = $null; continue }
        if ($w[$i] -notmatch '(^|[\\/])git(\.exe)?$') { continue }
        $i++
        $gitDir = $dir
        while ($i -lt $w.Count -and $w[$i].StartsWith('-')) {
            if ($w[$i] -ceq '-C' -and $i + 1 -lt $w.Count) { $gitDir = Resolve-Dir $gitDir $w[$i + 1]; $i += 2; continue }
            if ($w[$i] -cmatch '^(--git-dir|--work-tree)(?:=(.*))?$') {
                $name = $Matches[1]
                if ($Matches.ContainsKey(2)) { $repoPaths[$name] = $Matches[2] }
                elseif ($i + 1 -lt $w.Count) { $i++; $repoPaths[$name] = $w[$i] }
                $i++
                continue
            }
            if ($GlobalValueOptions -ccontains $w[$i]) { $i++ }
            $i++
        }
        # Comme git, chemins relatifs au dossier atteint par tous les -C, quel que
        # soit l'ordre des options.
        $options = @()
        foreach ($name in $repoPaths.Keys) {
            $path = if ($gitDir) { Resolve-Dir $gitDir $repoPaths[$name] } else { $null }
            if (-not $path) { $gitDir = $null; break }
            $options += "$name=$path"
        }
        if ($i -lt $w.Count -and $w[$i] -eq 'add') {
            $add = Read-Add $gitDir $options $w ($i + 1)
            if ($null -ne $add) { $adds += $add }
            continue
        }
        if ($i -ge $w.Count -or $w[$i] -ne 'commit') { continue }
        $i++
        $all = $false
        $paths = @()
        $afterDashes = $false
        for (; $i -lt $w.Count; $i++) {
            $a = $w[$i]
            if ($afterDashes) { $paths += $a; continue }
            if ($a -eq '--') { $afterDashes = $true; continue }
            if ($a -eq '--all') { $all = $true; continue }
            if ($CommitValueOptions -ccontains $a) { $i++; continue }
            if ($a.StartsWith('--')) { continue }
            if ($a -match '^-[A-Za-z]+$') {
                # Options courtes groupees : -a jusqu'a la premiere option a valeur.
                foreach ($c in $a.Substring(1).ToCharArray()) {
                    if ($c -ceq 'a') { $all = $true }
                    if ('mFCct'.IndexOf($c) -ge 0) { break }
                }
                if ($a -cmatch '^-[^mFCct]*[mFCct]$') { $i++ }
                continue
            }
            if ($a.StartsWith('-')) { continue }
            $paths += $a
        }
        return @{ Dir = $gitDir; Options = $options; All = $all; Paths = $paths; Adds = $adds }
    }
    return $null
}

# --- Git ----------------------------------------------------------------------

function Format-Arg([string] $arg) {
    if ($arg -ne '' -and $arg -notmatch '[\s"]') { return $arg }
    return '"' + ($arg -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
}

# Lance git dans un dossier, sortie lue en UTF-8 : @{ Code; Out }.
function Invoke-Git([string] $dir, [string[]] $arguments) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'git'
    $psi.Arguments = (@('-C', $dir) + $arguments | ForEach-Object { Format-Arg $_ }) -join ' '
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    $err = $p.StandardError.ReadToEndAsync()
    $out = $p.StandardOutput.ReadToEnd()
    $p.WaitForExit()
    [void] $err.Result
    return @{ Code = $p.ExitCode; Out = $out }
}

# Chemins relatifs, separes par NUL (option -z), d'une sortie de git.
function Split-Z([string] $out) {
    return @($out.Split([char]0) | Where-Object { $_ -ne '' })
}

# Depot d'une commande git lancee dans $dir avec les options --git-dir et
# --work-tree de $options : @{ Root; GitDir }, ou $null.
function Get-Repository([string] $dir, [string[]] $options) {
    $r = Invoke-Git $dir ($options + @('rev-parse', '--show-toplevel', '--absolute-git-dir'))
    if ($r.Code -ne 0) { return $null }
    $lines = @($r.Out.Trim() -split '\r?\n')
    # git accepte un --work-tree absent, ou aucune autre commande n'aboutirait.
    if (-not (Test-Path -LiteralPath $lines[0] -PathType Container)) { return $null }
    return @{ Root = $lines[0]; GitDir = $lines[1] }
}

function Test-SameRepository($a, $b) {
    return $null -ne $a -and $null -ne $b -and
        (Get-Key $a.Root) -eq (Get-Key $b.Root) -and (Get-Key $a.GitDir) -eq (Get-Key $b.GitDir)
}

# Avec --git-dir sans --work-tree, git prend le dossier courant pour worktree
# (hors core.worktree), meme s'il appartient a un autre depot : vrai quand
# les fichiers de l'index ne sont donc pas ceux de ce dossier.
function Test-ForeignWorkTree([string] $dir, [string[]] $options, [hashtable] $repo) {
    if ($options.Count -ne 1 -or -not $options[0].StartsWith('--git-dir=')) { return $false }
    if ((Get-Key $repo.Root) -ne (Get-Key $dir)) { return $false }
    $found = Get-Repository $dir @()
    if ($null -eq $found) { return (Split-Path $repo.GitDir -Leaf) -eq '.git' }
    return -not (Test-SameRepository $found $repo)
}

# Fichiers, relatifs a la racine, qu'un appel 'git add' du depot $repo indexera ;
# $repoArgs : options qui designent ce depot.
# --glob-pathspecs : comme dans le shell, * ne franchit pas un dossier.
function Get-AddedFiles([hashtable] $add, [hashtable] $repo, [string[]] $repoArgs) {
    if (-not (Test-SameRepository (Get-Repository $add.Dir $add.Options) $repo)) { return @() }
    $root = $repo.Root
    $from = $add.Dir
    if ($add.Paths.Count -eq 0) {
        if (-not ($add.All -or $add.Update)) { return @() }
        $from = $root
    }
    $list = $repoArgs + @('--glob-pathspecs', 'ls-files', '-z', '--full-name', '-m')
    if (-not $add.Update) {
        $list += '-o'
        if (-not $add.Force) { $list += '--exclude-standard' }
    }
    return @(Split-Z (Invoke-Git $from ($list + @('--') + $add.Paths)).Out |
        Where-Object { Test-Path -LiteralPath (Join-Path $root $_) -PathType Leaf })
}

function Get-Key([string] $path) {
    return $path.Replace('\', '/').TrimEnd('/').ToLowerInvariant()
}

# --- MCP ----------------------------------------------------------------------

# Requete JSON-RPC sur le serveur MCP d'un port. Rend la reponse dont l'id est
# celui de la requete (reponse JSON ou flux SSE), ou $null pour une
# notification ; leve une exception si le serveur ne repond pas en MCP.
function Invoke-Mcp([int] $port, [hashtable] $state, [hashtable] $message, [int] $timeoutMs) {
    $req = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$port$McpPath")
    $req.Method = 'POST'
    $req.Proxy = $null
    $req.Timeout = $timeoutMs
    $req.ReadWriteTimeout = $timeoutMs
    $req.ContentType = 'application/json'
    $req.Accept = 'application/json, text/event-stream'
    if ($state.Session) { $req.Headers.Add('Mcp-Session-Id', $state.Session) }
    $body = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $message -Depth 8 -Compress))
    $stream = $req.GetRequestStream()
    $stream.Write($body, 0, $body.Length)
    $stream.Close()
    $resp = $req.GetResponse()
    try {
        $sid = $resp.Headers['Mcp-Session-Id']
        if ($sid) { $state.Session = $sid }
        $sse = ([string] $resp.ContentType) -like 'text/event-stream*'
        $reader = New-Object System.IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
        $text = $reader.ReadToEnd()
    } finally {
        $resp.Close()
    }
    if (-not $message.ContainsKey('id')) { return $null }
    $candidates = @()
    if ($sse) {
        foreach ($line in $text -split '\r?\n') {
            if ($line.StartsWith('data:')) { $candidates += $line.Substring(5).Trim() }
        }
    } else {
        $candidates += $text
    }
    foreach ($c in $candidates) {
        if (-not $c) { continue }
        $obj = $c | ConvertFrom-Json
        if ((Get-Field $obj 'id') -eq $message.id) { return $obj }
    }
    throw "reponse MCP absente"
}

# Appel d'un outil : objet JSON decode du texte renvoye par l'outil. Un refus du
# serveur (isError), par exemple un projectPath hors des projets ouverts, leve
# une exception.
function Invoke-Tool([int] $port, [hashtable] $state, [string] $name, [hashtable] $arguments, [int] $timeoutMs) {
    $state.Id++
    $resp = Invoke-Mcp $port $state @{
        jsonrpc = '2.0'; id = $state.Id; method = 'tools/call'
        params = @{ name = $name; arguments = $arguments }
    } $timeoutMs
    $err = Get-Field $resp 'error'
    if ($null -ne $err) { throw "erreur MCP : $(Get-Field $err 'message')" }
    $result = Get-Field $resp 'result'
    $content = @(Get-Field $result 'content')
    $text = (@($content | Where-Object { (Get-Field $_ 'type') -eq 'text' } | ForEach-Object { $_.text })) -join ''
    if ((Get-Field $result 'isError') -eq $true) { throw "outil $name refuse par le serveur MCP" }
    return ($text | ConvertFrom-Json)
}

# Session MCP ouverte sur un serveur qui expose les deux outils du plugin :
# @{ Port; Session; Id; Server }, ou $null.
function Open-PluginSession([int] $port) {
    $state = @{ Port = $port; Session = $null; Id = 1; Server = '' }
    try {
        $init = Invoke-Mcp $port $state @{
            jsonrpc = '2.0'; id = 1; method = 'initialize'
            params = @{
                protocolVersion = '2025-03-26'; capabilities = @{}
                clientInfo = @{ name = 'idea-save-actions'; version = '1.0.0' }
            }
        } $ProbeTimeoutMs
        $state.Server = [string] (Get-Field (Get-Field (Get-Field $init 'result') 'serverInfo') 'name')
        if ($state.Server -notlike '*MCP Server*') { return $null }
        [void] (Invoke-Mcp $port $state @{ jsonrpc = '2.0'; method = 'notifications/initialized' } $ProbeTimeoutMs)
        $names = @()
        $cursor = $null
        for ($page = 0; $page -lt 10; $page++) {
            $state.Id++
            $params = @{}
            if ($cursor) { $params.cursor = $cursor }
            $list = Invoke-Mcp $port $state @{ jsonrpc = '2.0'; id = $state.Id; method = 'tools/list'; params = $params } $ProbeTimeoutMs
            $result = Get-Field $list 'result'
            $names += @(Get-Field $result 'tools' | ForEach-Object { $_.name })
            $cursor = Get-Field $result 'nextCursor'
            if (-not $cursor) { break }
        }
        if ($names -contains $FindTool -and $names -contains $RunTool) { return $state }
        return $null
    } catch {
        return $null
    }
}

# Ports TCP a l'ecoute, en boucle locale ou sur toutes les interfaces, des
# processus de l'IDE.
function Get-IdePorts {
    $ids = @(Get-Process -Name $IdeProcessNames -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
    if ($ids.Count -eq 0) { return @() }
    $local = @('127.0.0.1', '::1', '0.0.0.0', '::')
    if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
        return @(Get-NetTCPConnection -State Listen -OwningProcess $ids -ErrorAction SilentlyContinue |
            Where-Object { $local -contains $_.LocalAddress } |
            ForEach-Object { [int] $_.LocalPort } | Sort-Object -Unique)
    }
    if (Get-Command lsof -ErrorAction SilentlyContinue) {
        $out = & lsof -nP -a -iTCP -sTCP:LISTEN -p ($ids -join ',') 2>$null
        return @($out | ForEach-Object {
            $m = [regex]::Match($_, '(127\.0\.0\.1|\[::1\]|\*):(\d+) \(LISTEN\)')
            if ($m.Success) { [int] $m.Groups[2].Value }
        } | Sort-Object -Unique)
    }
    if (Get-Command ss -ErrorAction SilentlyContinue) {
        $out = & ss -Hltnp 2>$null
        return @($out | ForEach-Object {
            $m = [regex]::Match($_, '(127\.0\.0\.1|\[::1\]|\[::\]|0\.0\.0\.0|\*):(\d+)\s.*pid=(\d+),')
            if ($m.Success -and $ids -contains [int] $m.Groups[3].Value) { [int] $m.Groups[2].Value }
        } | Sort-Object -Unique)
    }
    return @()
}

function Close-Session([hashtable] $state) {
    if (-not $state.Session) { return }
    try {
        $req = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$($state.Port)$McpPath")
        $req.Method = 'DELETE'
        $req.Proxy = $null
        $req.Timeout = 1000
        $req.Headers.Add('Mcp-Session-Id', $state.Session)
        $req.GetResponse().Close()
    } catch {
        # Fermeture facultative : le serveur expire la session de lui-meme.
    }
}

# --- Sortie -------------------------------------------------------------------

# JSON en ASCII : la sortie ne depend pas de l'encodage de la console.
function Write-Json($value) {
    $json = ConvertTo-Json -InputObject $value -Depth 6 -Compress
    $json = [regex]::Replace($json, '[^\x00-\x7F]', { param($c) '\u{0:x4}' -f [int][char]$c.Value })
    [Console]::Out.WriteLine($json)
}

# Note de session, sans decision d'autorisation : le commit suit son cours.
function Write-Note([string] $note) {
    $text = "idea-save-actions : $note"
    if ($Agent -eq 'copilot') {
        Write-Json ([ordered]@{ type = 'progress'; message = $text })
    } else {
        Write-Json ([ordered]@{
            hookSpecificOutput = [ordered]@{ hookEventName = 'PreToolUse'; additionalContext = $text }
            systemMessage      = $text
        })
    }
}

# --- Programme ----------------------------------------------------------------

$sessions = @()
try {
    $reader = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), [Text.Encoding]::UTF8)
    $raw = $reader.ReadToEnd()
    if ([string]::IsNullOrWhiteSpace($raw)) { exit 0 }
    $payload = $raw | ConvertFrom-Json

    $toolArgs = Get-Field $payload 'tool_input'
    if ($null -eq $toolArgs) { $toolArgs = Get-Field $payload 'toolArgs' }
    if ($toolArgs -is [string]) { $toolArgs = $toolArgs | ConvertFrom-Json }
    $command = [string] (Get-Field $toolArgs 'command')
    if (-not $command) { exit 0 }
    $cwd = [string] (Get-Field $payload 'cwd')
    if (-not $cwd) { $cwd = (Get-Location).Path }
    $commit = Find-Commit $command (Convert-BashPath $cwd) ((Get-Field $payload 'tool_name') -ne 'PowerShell')
    if ($null -eq $commit) { exit 0 }

    $dir = $commit.Dir
    if (-not $dir) {
        Write-Note 'commit detecte, mais depot git introuvable : son dossier depend du shell (variable, substitution, cd -, popd, structure de controle) ; Actions on Save non appliquees, commit poursuivi.'
        exit 0
    }
    $repo = Get-Repository $dir $commit.Options
    if ($null -eq $repo) {
        $from = (@($dir) + $commit.Options) -join ' '
        Write-Note "commit detecte, mais depot git introuvable depuis $from ; Actions on Save non appliquees, commit poursuivi."
        exit 0
    }
    if (Test-ForeignWorkTree $dir $commit.Options $repo) {
        Write-Note "commit detecte, mais --git-dir (ou GIT_DIR) est employe sans --work-tree (ou GIT_WORK_TREE) hors de la racine de son worktree ($dir) ; Actions on Save non appliquees, commit poursuivi. Preciser --work-tree, ou employer -C."
        exit 0
    }
    $root = $repo.Root
    # Depot designe par des options : elles accompagnent chaque appel de git.
    $repoArgs = @()
    if ($commit.Options.Count -gt 0) { $repoArgs = @("--git-dir=$($repo.GitDir)", "--work-tree=$root") }

    # Fichiers du commit : indexes, et modifies hors index si -a ou chemins nommes.
    $staged = @(Split-Z (Invoke-Git $root ($repoArgs + @('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z'))).Out)
    $unstagedArgs = $repoArgs + @('diff', '--name-only', '--diff-filter=ACMR', '-z')
    $unstaged = @(Split-Z (Invoke-Git $root $unstagedArgs).Out)
    $selected = @($staged)
    if ($commit.All) {
        $selected += $unstaged
    } elseif ($commit.Paths.Count -gt 0) {
        # Chemins nommes relatifs au dossier de la commande ; sortie relative a la racine.
        $selected += Split-Z (Invoke-Git $dir ($unstagedArgs + @('--') + $commit.Paths)).Out
    }
    # Le hook s'execute avant la commande : les fichiers de ses git add ne sont pas
    # encore indexes. Elle les indexera elle-meme, mis en forme.
    $addedKeys = @{}
    $addNote = ''
    foreach ($add in $commit.Adds) {
        if ($add.Unresolved) {
            $addNote = 'fichiers d''un git add interactif ou dependant du shell non determines, Actions on Save non appliquees a ces fichiers'
            continue
        }
        foreach ($f in @(Get-AddedFiles $add $repo $repoArgs)) {
            $selected += $f
            $addedKeys[(Get-Key $f)] = $true
        }
    }
    $unstagedKeys = @{}
    foreach ($f in $unstaged) { $unstagedKeys[(Get-Key $f)] = $true }
    $files = [ordered]@{}
    foreach ($rel in $selected) {
        $k = Get-Key $rel
        if (-not $files.Contains($k)) { $files[$k] = $rel }
    }
    if ($files.Count -eq 0) {
        if ($addNote) { Write-Note "$addNote ; commit poursuivi." }
        exit 0
    }
    $absolute = @($files.Values | ForEach-Object { [IO.Path]::GetFullPath((Join-Path $root $_)) })

    # Decouverte des serveurs MCP qui hebergent le plugin.
    $ports = @(Get-IdePorts)
    if ($ports.Count -eq 0) {
        Write-Note 'aucun IDE JetBrains en cours d''execution ; Actions on Save non appliquees, commit poursuivi.'
        exit 0
    }
    foreach ($port in $ports) {
        $s = Open-PluginSession $port
        if ($null -ne $s) { $sessions += $s }
    }
    if ($sessions.Count -eq 0) {
        Write-Note 'aucun serveur MCP d''IDE avec le plugin idea-save-actions (serveur MCP desactive ou plugin absent) ; Actions on Save non appliquees, commit poursuivi.'
        exit 0
    }

    # Identification : le projet ouvert le plus specifique qui contient le depot.
    # projectPath, que les outils du plugin n'emploient pas, est exige par le
    # serveur MCP quand plusieurs projets sont ouverts : la racine du depot,
    # chemin interieur a un projet ouvert, lui suffit. Hors de tout projet
    # ouvert, le serveur refuse l'appel et l'instance est ecartee.
    $best = $null
    $bestDepth = -1
    $tie = $false
    foreach ($s in $sessions) {
        try {
            $r = Invoke-Tool $s.Port $s $FindTool @{ repositoryPath = $root; projectPath = $root } $ProbeTimeoutMs
        } catch {
            continue
        }
        if ((Get-Field $r 'status') -ne 'match') { continue }
        $depth = @(([string] $r.projectBasePath).Replace('\', '/').Split('/') | Where-Object { $_ }).Count
        if ($depth -gt $bestDepth) { $best = $s; $bestDepth = $depth; $tie = $false }
        elseif ($depth -eq $bestDepth) { $tie = $true }
    }
    if ($null -eq $best) {
        Write-Note "le depot $root n'est ouvert dans aucun IDE joignable ; Actions on Save non appliquees, commit poursuivi."
        exit 0
    }

    try {
        $r = Invoke-Tool $best.Port $best $RunTool @{ repositoryPath = $root; projectPath = $root; files = $absolute } $RunTimeoutMs
    } catch {
        $r = [pscustomobject] @{ status = 'error'; message = $_.Exception.Message }
    }
    $status = [string] (Get-Field $r 'status')
    if ($status -ne 'ok') {
        $why = [string] (Get-Field $r 'message')
        if (-not $why) { $why = $status }
        Write-Note "echec des Actions on Save ($why) ; commit poursuivi."
        exit 0
    }

    # Remise dans l'index des fichiers entierement indexes que l'IDE a modifies.
    $modifiedKeys = @{}
    foreach ($m in @(Get-Field $r 'modified')) { $modifiedKeys[(Get-Key $m)] = $true }
    $restage = @()
    $partial = @()
    foreach ($rel in $files.Values) {
        $abs = Get-Key ([IO.Path]::GetFullPath((Join-Path $root $rel)))
        if (-not $modifiedKeys.ContainsKey($abs)) { continue }
        $isStaged = @($staged | Where-Object { (Get-Key $_) -eq (Get-Key $rel) }).Count -gt 0
        if (-not $isStaged -or $addedKeys.ContainsKey((Get-Key $rel))) { continue }
        if ($unstagedKeys.ContainsKey((Get-Key $rel))) { $partial += $rel } else { $restage += $rel }
    }
    if ($restage.Count -gt 0) {
        [void] (Invoke-Git $root ($repoArgs + @('add', '--') + $restage))
    }
    $notes = @()
    if ($modifiedKeys.Count -gt 0) {
        $notes += "$($modifiedKeys.Count) fichier(s) modifie(s) par les Actions on Save de l'IDE"
    }
    if ($restage.Count -gt 0) { $notes += "remis dans l'index : $($restage -join ', ')" }
    if ($partial.Count -gt 0) {
        $notes += "partiellement indexes, laisses en l'etat (modification hors index) : $($partial -join ', ')"
    }
    if ($addNote) { $notes += $addNote }
    if ($tie) { $notes += 'plusieurs IDE ont ce depot ouvert ; le premier trouve a ete retenu' }
    if ($notes.Count -gt 0) { Write-Note (($notes -join ' ; ') + '.') }
    exit 0
} catch {
    [Console]::Error.WriteLine("idea-save-actions : " + $_.Exception.Message + " ; commit poursuivi.")
    exit 0
} finally {
    foreach ($s in $sessions) { Close-Session $s }
}
