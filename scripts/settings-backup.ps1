<#
  Stippla Retouch - keeps the settings a separate Krita on this computer had before Retouch, and puts them back.
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  Krita's settings files have a fixed place per Windows user, so Retouch and any other Krita share them.
  setup.ps1 calls Save-OriginalSettings before its first change; uninstall.ps1 calls Restore-OriginalSettings.
  The backup is made once, in %LOCALAPPDATA%\StipplaRetouch\original-settings, and never overwritten.
#>
$Keep = Join-Path $env:LOCALAPPDATA "StipplaRetouch"
$Original = Join-Path $Keep "original-settings"
$Kritarc = Join-Path $env:LOCALAPPDATA "kritarc"
$NoBom = New-Object System.Text.UTF8Encoding $false

# Every shared file that setup.ps1 or a running Retouch writes. "Local" and "Roaming" are the two AppData folders.
$SharedFiles = @(
    "Local\kritarc", "Local\kritashortcutsrc", "Local\kritadisplayrc", "Local\klanguageoverridesrc", "Local\karboncalligraphyrc",
    "Local\krita.log", "Local\krita-sysinfo.log", "Local\kritacrash.log",
    "Roaming\krita\ai_diffusion\settings.json",
    "Roaming\krita\ai_diffusion\styles\stippla-duzenle-qwen-edit-2509.json",
    "Roaming\krita\ai_diffusion\styles\stippla-foto-realvisxl.json",
    "Roaming\krita\ai_diffusion\database\loras.json",
    "Roaming\krita\ai_diffusion\logs\client.log", "Roaming\krita\ai_diffusion\logs\server.log"
)
# Folders that may be new; removed again only when they are new and empty
$SharedFolders = @("Roaming\krita\ai_diffusion\database\images", "Roaming\krita\ai_diffusion\database", "Roaming\krita\ai_diffusion\logs",
    "Roaming\krita\ai_diffusion\styles", "Roaming\krita\ai_diffusion\presets", "Roaming\krita\ai_diffusion\workflows",
    "Roaming\krita\ai_diffusion\tags", "Roaming\krita\ai_diffusion", "Roaming\krita", "Local\krita\cache\qmlcache", "Local\krita\cache", "Local\krita")

function Select-Text([string]$En, [string]$Tr, [string]$De) {
    $lang = "en"
    try { $lang = (Get-Content -LiteralPath (Join-Path (Split-Path $Root) "language.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).language } catch { }
    switch ($lang) { "tr" { $Tr } "de" { $De } default { $En } }
}

function Get-SharedPath([string]$Name) {
    $base, $rest = $Name -split "\\", 2
    Join-Path $(if ($base -eq "Local") { $env:LOCALAPPDATA } else { $env:APPDATA }) $rest
}

function Assert-KritaClosed {
    if (Get-Process -Name "krita", "StipplaRetouch" -ErrorAction SilentlyContinue) {
        throw (Select-Text "Close Retouch (and Krita, if it is open) and try again." `
            "Retouch'ı (açıksa Krita'yı da) kapatıp yeniden dene." "Schließe Retouch (und Krita, falls geöffnet) und versuche es erneut.")
    }
}

# The Retouch folder the settings point at now, or $null
function Get-ActiveRetouch {
    if (-not (Test-Path -LiteralPath $Kritarc)) { return }
    if ([IO.File]::ReadAllText($Kritarc) -match "(?m)^ResourceDirectory=(.+?)[/\\]profile[/\\]resources[/\\]?\r?$") {
        $folder = $Matches[1] -replace "/", "\"
        if (Test-Path -LiteralPath (Join-Path $folder "src\pykrita\stippla_retouch")) { $folder }
    }
}

function Save-OriginalSettings {
    if (Test-Path -LiteralPath (Join-Path $Original "manifest.json")) { return }
    # Retouch from before this script: what is there now is ours, not the user's original
    $ours = [bool](Get-ActiveRetouch) -or ((Test-Path -LiteralPath $Kritarc) -and [IO.File]::ReadAllText($Kritarc) -match "(?m)^enable_stippla_retouch=true")
    $new = "$Original.new"  # becomes the backup only when it is complete
    if (Test-Path -LiteralPath $new) { Remove-Item -LiteralPath $new -Recurse -Force }
    New-Item -ItemType Directory -Force $new | Out-Null
    $files = foreach ($name in $SharedFiles) {
        $path = Get-SharedPath $name
        $there = Test-Path -LiteralPath $path
        $hash = ""
        if ($there -and -not $ours) {
            $copy = Join-Path $new $name
            New-Item -ItemType Directory -Force (Split-Path $copy) | Out-Null
            Copy-Item -LiteralPath $path $copy
            $hash = (Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash
        }
        [pscustomobject]@{ name = $name; existed = $there; sha256 = $hash }
    }
    $folders = @($SharedFolders | Where-Object { -not (Test-Path -LiteralPath (Get-SharedPath $_)) })
    $manifest = [pscustomobject]@{ version = 1; saved = (Get-Date -Format s); original_known = -not $ours; files = @($files); new_folders = $folders }
    [IO.File]::WriteAllText((Join-Path $new "manifest.json"), ($manifest | ConvertTo-Json -Depth 5), $NoBom)
    Move-Item -LiteralPath $new $Original
}

# Takes "key=value" lines out of one group ("" = before the first group), only where the value is still ours
function Remove-IniValues([string]$Path, [string]$Group, [hashtable]$Values) {
    if (-not (Test-Path -LiteralPath $Path)) { return }
    $at = ""
    $lines = foreach ($line in [IO.File]::ReadAllLines($Path)) {
        if ($line -match "^\[(.+)\]\s*$") { $at = $Matches[1] }
        elseif ($at -eq $Group -and $line -match "^([^=]+)=(.*)$" -and $Values.ContainsKey($Matches[1]) -and $Values[$Matches[1]] -eq $Matches[2]) { continue }
        $line
    }
    [IO.File]::WriteAllLines($Path, [string[]]@($lines), $NoBom)
}

# offline.py in our plugin switches the automatic connections off once and notes here what was on before.
# The note goes too, so that a later install does it again.
function Restore-NetworkDefaults([bool]$OriginalKnown, [string]$Done) {
    $marker = Join-Path $Keep "network-defaults.json"
    if (-not (Test-Path -LiteralPath $marker)) { return }
    $was = Get-Content -LiteralPath $marker -Raw -Encoding UTF8 | ConvertFrom-Json
    $ai = Get-SharedPath "Roaming\krita\ai_diffusion\settings.json"
    if (-not $OriginalKnown -and (Test-Path -LiteralPath $ai)) {  # with a backup, the whole file has been put back already
        $now = Get-Content -LiteralPath $ai -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($key in $was.switched_off) { if ($now.PSObject.Properties[$key] -and $now.$key -eq $false) { $now.$key = $true } }
        [IO.File]::WriteAllText($ai, ($now | ConvertTo-Json -Depth 10), $NoBom)
    }
    New-Item -ItemType Directory -Force $Done | Out-Null
    Move-Item -LiteralPath $marker $Done
}

function Restore-OriginalSettings {
    $active = Get-ActiveRetouch
    if ($active -and $active.TrimEnd("\") -ne $Root.TrimEnd("\")) {
        Write-Host "  settings belong to another Retouch, left as they are: $active"
        return
    }
    $file = Join-Path $Original "manifest.json"
    if (-not (Test-Path -LiteralPath $file)) {
        if (-not $active) { Write-Host "  nothing to put back"; return }
        Save-OriginalSettings  # installed before this script existed
    }
    $m = Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($f in $m.files) {  # check the whole backup before the first change
        if ($f.sha256 -and (Get-FileHash -LiteralPath (Join-Path $Original $f.name) -Algorithm SHA256).Hash -ne $f.sha256) { throw "Settings backup is damaged: $($f.name)" }
    }
    $done = Join-Path $Keep ("undone-" + (Get-Date -Format "yyyy-MM-dd_HHmmss"))  # Retouch's own last settings, in case they are wanted back
    foreach ($f in $m.files) {
        $path = Get-SharedPath $f.name
        if (Test-Path -LiteralPath $path) {
            $copy = Join-Path $done $f.name
            New-Item -ItemType Directory -Force (Split-Path $copy) | Out-Null
            Copy-Item -LiteralPath $path $copy
        }
        if ($f.sha256) {
            New-Item -ItemType Directory -Force (Split-Path $path) | Out-Null
            Copy-Item -LiteralPath (Join-Path $Original $f.name) $path -Force
        } elseif (-not $f.existed -and (Test-Path -LiteralPath $path)) { Remove-Item -LiteralPath $path -Force }
    }
    if (-not $m.original_known) {  # no copy of the original: take out only what Retouch put in
        Remove-IniValues $Kritarc "" @{ "ResourceDirectory" = (Join-Path $Root "profile\resources") -replace "\\", "/"; "currentInputProfile" = "Stippla (Classic)" }
        Remove-IniValues $Kritarc "Shortcut Schemes" @{ "Current Scheme" = "classic_shortcuts" }
        Remove-IniValues $Kritarc "python" @{ "enable_stippla_retouch" = "true"; "enable_ai_diffusion" = "true"; "enable_vision_tools" = "true" }
        foreach ($theme in "Stippla Dark", "Stippla Light") { Remove-IniValues $Kritarc "theme" @{ "Theme" = $theme } }
        $keys = @{}
        $json = Get-Content -LiteralPath (Join-Path $Root "config\shortcuts.json") -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($p in $json.PSObject.Properties) { $keys[$p.Name] = $p.Value }
        Remove-IniValues (Get-SharedPath "Local\kritashortcutsrc") "Shortcuts" $keys
    }
    Restore-NetworkDefaults $m.original_known $done
    foreach ($name in $m.new_folders) {
        $path = Get-SharedPath $name
        if ($name -like "*\qmlcache" -and (Test-Path -LiteralPath $path)) { Get-ChildItem -LiteralPath $path -File | Where-Object { $_.Extension -in ".qmlc", ".jsc" } | Remove-Item -Force }  # Krita's compiled screens
        if ((Test-Path -LiteralPath $path) -and -not (Get-ChildItem -LiteralPath $path -Force)) { [IO.Directory]::Delete($path) }
    }
    New-Item -ItemType Directory -Force $done | Out-Null
    Move-Item -LiteralPath $Original (Join-Path $done "original-settings")  # the next setup makes a fresh backup
    Write-Host "  settings put back; Retouch's own last settings are kept in $done"
}
