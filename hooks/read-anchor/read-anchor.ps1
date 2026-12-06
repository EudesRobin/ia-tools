<#
    Hook PreToolUse (alias Read) - lit la seule section d'un document Markdown
    designee par l'ancre d'un lien : <chemin>.md#<section>.

    L'agent passe a l'outil de lecture le chemin avec son ancre. Le hook retire
    l'ancre, cherche le titre correspondant et restreint la lecture aux lignes
    de sa section, sous-sections comprises. Sans ancre, ou si la lecture est
    deja restreinte, il ne fait rien ; une ancre introuvable est retiree et le
    fichier est lu en entier.

    Les deux agents hotes l'appellent sur PreToolUse, matcher Read, payload
    JSON sur stdin. Contrat propre a chaque agent hote, choisi par -Agent :
      - claude  : lit tool_input.file_path ; produit
                  hookSpecificOutput.updatedInput (file_path, offset = premiere
                  ligne, limit = nombre de lignes), qui remplace l'entree
                  entiere ;
      - copilot : lit tool_input.path (outil view) ; produit modifiedArgs (path,
                  view_range = premiere et derniere ligne), ou
                  file_path/offset/limit si ce sont les cles recues.
    Lus aussi : cwd (chemin relatif), toolArgs (format natif de Copilot CLI).

    Hook distribue : il ne bloque jamais. Code 0 en toutes circonstances, erreurs
    sur la sortie d'erreur (docs/CONVENTIONS.md#32-conventions-de-script). Compatible PowerShell 5.1
    et 7 ; fichier en ASCII. Messages sans accents : ils transitent par la
    console.
#>
param([string] $Agent = 'claude')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# --- Parametres -------------------------------------------------------------
# Extensions traitees ; toute autre lecture est laissee intacte.
$Extensions = @('.md', '.markdown')

function Get-Field($obj, [string] $name) {
    if ($null -ne $obj -and $obj.PSObject.Properties.Name -contains $name) { return $obj.$name }
    return $null
}

# Ancre a la maniere de GitHub (comme slugify de scripts/validate.py) : balises
# HTML retirees hors du code entre accents graves, texte des liens conserve,
# ponctuation retiree, chaque espace devient un tiret.
function Get-Slug([string] $heading) {
    $parts = [regex]::Split($heading, '(`+[^`]*`+)')
    for ($k = 0; $k -lt $parts.Count; $k += 2) { $parts[$k] = [regex]::Replace($parts[$k], '<[^>]*>', '') }
    $s = $parts -join ''
    $s = [regex]::Replace($s, '!?\[([^\]]*)\]\([^)]*\)', '$1')
    $s = $s.Trim().ToLowerInvariant()
    $s = [regex]::Replace($s, '[^\w\s-]', '')
    return $s.Replace(' ', '-')
}

# Titres (ATX et setext) et ancres explicites <a id="..."> ou <a name="...">,
# hors front-matter YAML de tete et blocs de code delimites. Rend
# @(titres, ancres) : titres @{ Line; Level; Slug }, ancres @{ Line; Id },
# lignes numerotees a partir de 1, dans l'ordre du document.
function Get-Targets([string[]] $lines) {
    $headings = New-Object System.Collections.ArrayList
    $anchors = New-Object System.Collections.ArrayList
    $seen = @{}
    $fence = ''
    # Paragraphe en cours, seul a pouvoir devenir un titre setext : indice de sa
    # premiere ligne ; -1 hors paragraphe ; -2 dans un autre bloc (liste,
    # citation, tableau, code indente) jusqu'a la prochaine ligne vide.
    $para = -1
    $i = 0
    if ($lines.Count -gt 0 -and $lines[0] -match '^---\s*$') {
        for ($j = 1; $j -lt $lines.Count; $j++) {
            if ($lines[$j] -match '^(---|\.\.\.)\s*$') { $i = $j + 1; break }
        }
    }
    for (; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        $m = [regex]::Match($line, '^ {0,3}(`{3,}|~{3,})')
        if ($m.Success) {
            $mark = $m.Groups[1].Value
            if ($fence -eq '') { $fence = $mark }
            elseif ($mark[0] -eq $fence[0] -and $mark.Length -ge $fence.Length) { $fence = '' }
            $para = -1
            continue
        }
        if ($fence -ne '') { continue }
        if ($line -match '^\s*$') { $para = -1; continue }
        foreach ($a in [regex]::Matches($line, '<a\s[^>]*?\b(?:id|name)\s*=\s*["'']([^"'']+)["'']')) {
            [void] $anchors.Add(@{ Line = $i + 1; Id = $a.Groups[1].Value.ToLowerInvariant() })
        }
        $level = 0
        $text = ''
        $at = $i
        $h = [regex]::Match($line, '^ {0,3}(#{1,6})\s+(.*?)(\s+#+)?\s*$')
        $u = [regex]::Match($line, '^ {0,3}(=+|-+)\s*$')
        if ($h.Success) {
            $level = $h.Groups[1].Value.Length
            $text = $h.Groups[2].Value
        } elseif ($u.Success -and $para -ge 0) {
            $level = 2
            if ($u.Groups[1].Value[0] -eq '=') { $level = 1 }
            $text = ($lines[$para..($i - 1)] | ForEach-Object { $_.Trim() }) -join ' '
            $at = $para
        }
        if ($level -gt 0) {
            $base = Get-Slug $text
            $k = 0
            if ($seen.ContainsKey($base)) { $k = $seen[$base] }
            $seen[$base] = $k + 1
            $slug = $base
            if ($k -gt 0) { $slug = "$base-$k" }
            [void] $headings.Add(@{ Line = $at + 1; Level = $level; Slug = $slug })
            $para = -1
            continue
        }
        if ($para -eq -1) {
            $para = $i
            if ($line -match '^ {0,3}([-*+]|\d+[.)])(\s|$)|^ {0,3}>|^ {0,3}\||^ {4}') { $para = -2 }
        }
    }
    return @(, @($headings.ToArray()) + , @($anchors.ToArray()))
}

# Section designee par l'ancre : @(premiere ligne, derniere ligne), ou $null.
# Premiere cible du document dont le nom egale l'ancre, titre ou ancre
# explicite. Un titre couvre ses sous-sections, jusqu'au titre suivant de
# niveau egal ou superieur. Une ancre explicite placee sur un titre, ou suivie
# seulement de lignes vides avant lui, designe la section de ce titre a partir
# de sa propre ligne ; ailleurs, elle court jusqu'a la fin de la section qui la
# contient.
function Find-Section([string[]] $lines, [string] $anchor) {
    $targets = Get-Targets $lines
    $headings = $targets[0]
    $anchors = $targets[1]
    $start = 0
    $owner = -1
    for ($k = 0; $k -lt $headings.Count; $k++) {
        if ($headings[$k].Slug -eq $anchor) { $start = $headings[$k].Line; $owner = $k; break }
    }
    foreach ($a in $anchors) {
        if ($a.Id -ne $anchor) { continue }
        if ($start -eq 0 -or $a.Line -lt $start) { $start = $a.Line; $owner = -1 }
        break
    }
    if ($start -eq 0) { return $null }
    $level = 7
    if ($owner -ge 0) {
        $level = $headings[$owner].Level
    } else {
        $next = -1
        for ($k = 0; $k -lt $headings.Count; $k++) {
            if ($headings[$k].Line -ge $start) { $next = $k; break }
        }
        $blank = ($next -ge 0)
        if ($blank) {
            for ($j = $start; $j -lt $headings[$next].Line - 1; $j++) {
                if ($lines[$j] -notmatch '^\s*$') { $blank = $false; break }
            }
        }
        if ($blank) {
            $owner = $next
            $level = $headings[$next].Level
        } else {
            for ($k = $headings.Count - 1; $k -ge 0; $k--) {
                if ($headings[$k].Line -lt $start) { $level = $headings[$k].Level; break }
            }
        }
    }
    foreach ($h in $headings) {
        if ($h.Line -gt $start -and ($owner -lt 0 -or $h.Line -gt $headings[$owner].Line) -and $h.Level -le $level) {
            return @($start, ($h.Line - 1))
        }
    }
    return @($start, $lines.Count)
}

# JSON en ASCII : la sortie ne depend pas de l'encodage de la console.
function Write-Json($value) {
    $json = ConvertTo-Json -InputObject $value -Depth 6 -Compress
    $json = [regex]::Replace($json, '[^\x00-\x7F]', { param($c) '\u{0:x4}' -f [int][char]$c.Value })
    [Console]::Out.WriteLine($json)
}

try {
    $reader = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), [Text.Encoding]::UTF8)
    $raw = $reader.ReadToEnd()
    if ([string]::IsNullOrWhiteSpace($raw)) { exit 0 }
    $payload = $raw | ConvertFrom-Json

    # Entree de l'outil : tool_input (format Claude), toolArgs (format natif de
    # Copilot CLI), objet ou chaine JSON.
    $toolArgs = Get-Field $payload 'tool_input'
    if ($null -eq $toolArgs) { $toolArgs = Get-Field $payload 'toolArgs' }
    if ($toolArgs -is [string]) { $toolArgs = $toolArgs | ConvertFrom-Json }
    if ($null -eq $toolArgs) { exit 0 }

    # Forme des arguments : file_path/offset/limit (Read) ou path/view_range (view).
    $pathKey = $null
    foreach ($key in @('file_path', 'path')) {
        if ($toolArgs.PSObject.Properties.Name -contains $key) { $pathKey = $key; break }
    }
    if ($null -eq $pathKey) { exit 0 }
    $viewShape = ($pathKey -eq 'path')
    foreach ($key in @('offset', 'limit', 'view_range')) {
        if ($null -ne (Get-Field $toolArgs $key)) { exit 0 }  # lecture deja restreinte
    }

    $target = [string] $toolArgs.$pathKey
    $cut = $target.LastIndexOf('#')
    if ($cut -lt 0) { exit 0 }
    $basePath = $target.Substring(0, $cut)
    $anchor = $target.Substring($cut + 1)
    if ($Extensions -notcontains [IO.Path]::GetExtension($basePath).ToLowerInvariant()) { exit 0 }

    $cwd = [string] (Get-Field $payload 'cwd')
    $full = $target
    $fullBase = $basePath
    if (-not [IO.Path]::IsPathRooted($basePath) -and $cwd) {
        $full = Join-Path $cwd $target
        $fullBase = Join-Path $cwd $basePath
    }
    # Un fichier dont le nom contient reellement '#' est lu tel quel.
    if (Test-Path -LiteralPath $full -PathType Leaf) { exit 0 }
    if (-not (Test-Path -LiteralPath $fullBase -PathType Leaf)) { exit 0 }

    $anchor = [Uri]::UnescapeDataString($anchor).ToLowerInvariant()
    $lines = [IO.File]::ReadAllLines($fullBase, [Text.Encoding]::UTF8)
    $section = $null
    if ($anchor) { $section = Find-Section $lines $anchor }

    # Arguments recus, chemin sans ancre, puis plage de la section.
    $newArgs = [ordered]@{}
    foreach ($p in $toolArgs.PSObject.Properties) { $newArgs[$p.Name] = $p.Value }
    $newArgs[$pathKey] = $basePath
    if ($null -ne $section) {
        if ($viewShape) {
            $newArgs['view_range'] = @($section[0], $section[1])
        } else {
            $newArgs['offset'] = $section[0]
            $newArgs['limit'] = $section[1] - $section[0] + 1
        }
    }

    if ($Agent -eq 'copilot') {
        Write-Json ([ordered]@{ modifiedArgs = $newArgs })
    } else {
        Write-Json ([ordered]@{
            hookSpecificOutput = [ordered]@{
                hookEventName = 'PreToolUse'
                updatedInput  = $newArgs
            }
        })
    }
    exit 0
} catch {
    [Console]::Error.WriteLine("read-anchor : " + $_.Exception.Message + " ; lecture laissee intacte.")
    exit 0
}
