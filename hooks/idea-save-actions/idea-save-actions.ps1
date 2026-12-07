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
    Lu aussi : cwd (dossier de la commande).

    Hook distribue : il ne bloque jamais. Code 0 en toutes circonstances, aucune
    decision d'autorisation, erreurs sur la sortie d'erreur (CONVENTIONS.md
    section 3.2). Compatible PowerShell 5.1 et 7 ; fichier en ASCII. Messages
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
# echappement : les antislashs d'un chemin Windows sont conserves.
function Split-Words([string] $text) {
    $words = New-Object System.Collections.ArrayList
    foreach ($m in [regex]::Matches($text, '"((?:[^"\\]|\\.)*)"|''([^'']*)''|(\S+)')) {
        if ($m.Groups[1].Success) { [void] $words.Add($m.Groups[1].Value.Replace('\"', '"')) }
        elseif ($m.Groups[2].Success) { [void] $words.Add($m.Groups[2].Value) }
        else { [void] $words.Add($m.Groups[3].Value) }
    }
    return , @($words.ToArray())
}

# Options de git commit suivies d'une valeur dans le mot suivant.
$CommitValueOptions = @(
    '-m', '-F', '-C', '-c', '-t', '--message', '--file', '--reuse-message',
    '--reedit-message', '--fixup', '--squash', '--author', '--date', '--template',
    '--cleanup', '--trailer', '--pathspec-from-file'
)

# Premier appel 'git ... commit' de la commande : @{ Dirs; All; Paths }, ou
# $null. Dirs : valeurs successives de -C ; All : -a ou --all ; Paths :
# chemins nommes apres les options.
function Find-Commit([string] $command) {
    foreach ($segment in [regex]::Split($command, '&&|\|\||;|\||\r?\n')) {
        $w = Split-Words $segment
        $i = 0
        while ($i -lt $w.Count -and ($w[$i] -match '^[A-Za-z_][A-Za-z0-9_]*=' -or $w[$i] -eq '&')) { $i++ }
        if ($i -ge $w.Count -or $w[$i] -notmatch '(^|[\\/])git(\.exe)?$') { continue }
        $i++
        $dirs = @()
        while ($i -lt $w.Count -and $w[$i].StartsWith('-')) {
            if ($w[$i] -ceq '-C' -and $i + 1 -lt $w.Count) { $dirs += $w[$i + 1]; $i += 2; continue }
            if ($w[$i] -ceq '-c' -and $i + 1 -lt $w.Count) { $i += 2; continue }
            $i++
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
        return @{ Dirs = $dirs; All = $all; Paths = $paths }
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
    $commit = Find-Commit $command
    if ($null -eq $commit) { exit 0 }

    # Dossier du depot : cwd, puis chaque -C, relatif au precedent.
    $dir = [string] (Get-Field $payload 'cwd')
    if (-not $dir) { $dir = (Get-Location).Path }
    foreach ($d in $commit.Dirs) {
        if ([IO.Path]::IsPathRooted($d)) { $dir = $d } else { $dir = Join-Path $dir $d }
    }
    $top = Invoke-Git $dir @('rev-parse', '--show-toplevel')
    if ($top.Code -ne 0) {
        # Hors d'un depot, git signale lui-meme l'erreur. Un dossier introuvable
        # tel qu'ecrit est le plus souvent une variable du shell, que le hook ne
        # developpe pas : le commit peut alors aboutir, sans Actions on Save.
        if (-not (Test-Path -LiteralPath $dir)) {
            Write-Note "commit detecte, mais depot git introuvable depuis $dir ; Actions on Save non appliquees, commit poursuivi."
        }
        exit 0
    }
    $root = $top.Out.Trim()

    # Fichiers du commit : indexes, et modifies hors index si -a ou chemins nommes.
    $staged = @(Split-Z (Invoke-Git $root @('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z')).Out)
    $unstagedArgs = @('diff', '--name-only', '--diff-filter=ACMR', '-z')
    $unstaged = @(Split-Z (Invoke-Git $root $unstagedArgs).Out)
    $selected = @($staged)
    if ($commit.All) {
        $selected += $unstaged
    } elseif ($commit.Paths.Count -gt 0) {
        # Chemins nommes relatifs au dossier de la commande ; sortie relative a la racine.
        $selected += Split-Z (Invoke-Git $dir ($unstagedArgs + @('--') + $commit.Paths)).Out
    }
    $unstagedKeys = @{}
    foreach ($f in $unstaged) { $unstagedKeys[(Get-Key $f)] = $true }
    $files = [ordered]@{}
    foreach ($rel in $selected) {
        $k = Get-Key $rel
        if (-not $files.Contains($k)) { $files[$k] = $rel }
    }
    if ($files.Count -eq 0) { exit 0 }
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
        if (-not $isStaged) { continue }
        if ($unstagedKeys.ContainsKey((Get-Key $rel))) { $partial += $rel } else { $restage += $rel }
    }
    if ($restage.Count -gt 0) {
        [void] (Invoke-Git $root (@('add', '--') + $restage))
    }
    $notes = @()
    if ($modifiedKeys.Count -gt 0) {
        $notes += "$($modifiedKeys.Count) fichier(s) modifie(s) par les Actions on Save de l'IDE"
    }
    if ($restage.Count -gt 0) { $notes += "remis dans l'index : $($restage -join ', ')" }
    if ($partial.Count -gt 0) {
        $notes += "partiellement indexes, laisses en l'etat (modification hors index) : $($partial -join ', ')"
    }
    if ($tie) { $notes += 'plusieurs IDE ont ce depot ouvert ; le premier trouve a ete retenu' }
    if ($notes.Count -gt 0) { Write-Note (($notes -join ' ; ') + '.') }
    exit 0
} catch {
    [Console]::Error.WriteLine("idea-save-actions : " + $_.Exception.Message + " ; commit poursuivi.")
    exit 0
} finally {
    foreach ($s in $sessions) { Close-Session $s }
}
