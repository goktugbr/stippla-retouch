<#
  Stippla Retouch - makes the package for another computer: a zip with a "Retouch" folder and only the files listed here.
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  make-package.ps1            source only; setup.ps1 downloads the rest
  make-package.ps1 -Offline   with the three pinned downloads, so setup.ps1 needs no internet
#>
param([switch]$Offline, [string]$OutDir)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..").Path
if (-not $OutDir) { $OutDir = Join-Path (Split-Path $Root) "Retouch-builds" }
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

if ([IO.File]::ReadAllText("$Root\src\pykrita\stippla_retouch\__init__.py") -notmatch '__version__ = "([\d.]+)"') { throw "no version in __init__.py" }
$version = $Matches[1]
$include = @("LICENSE", "NOTICE.md", "README.md", "docs\input-comparison.md",
    "config\ai_diffusion.settings.json", "config\brand.json", "config\names.json", "config\retouch.default.json", "config\shortcuts.json",
    "config\retouch.ico", "config\retouch-1024.png", "config\color-schemes\*.colors", "config\input\*.profile", "config\mime\*.xml", "config\styles\*.json",
    "scripts\*.ps1", "scripts\start-comfyui.cmd", "src\pykrita\stippla_retouch.desktop", "src\pykrita\stippla_retouch\*.py", "src\pykrita\stippla_retouch\icons\*")
$files = foreach ($i in $include) {
    $found = @(Get-ChildItem (Join-Path $Root $i) -File)
    if (-not $found) { throw "missing: $i" }
    $found
}

# Nothing personal may leave this computer; only the public address of the repository may contain the user name
$repo = (Get-Content "$Root\config\brand.json" -Raw -Encoding UTF8 | ConvertFrom-Json).repo
$private = "[A-Za-z]:[\\/]+(Users|Stippla|ComfyUI)|[\w.+-]+@[\w-]+\.[A-Za-z]{2,}|" + [regex]::Escape($env:USERNAME)
foreach ($f in $files | Where-Object { $_.Extension -notin ".png", ".ico" }) {
    $number = 0
    foreach ($line in [IO.File]::ReadAllLines($f.FullName)) {
        $number++
        if ($line.Replace($repo, "") -match $private) { throw "personal detail in $($f.FullName):${number}: $($Matches[0])" }
    }
}

$zips = @()
if ($Offline) {
    $setup = [IO.File]::ReadAllText("$PSScriptRoot\setup.ps1")
    $pin = { param($n) if ($setup -match "\`$$n = `"([^`"]+)`"") { $Matches[1] } else { throw "no $n in setup.ps1" } }
    $zips = @(@("krita-x64-$(& $pin KritaVersion).zip", (& $pin KritaSha256)), @("krita_ai_diffusion-$(& $pin AiVersion).zip", (& $pin AiSha256)),
        @("krita_vision_tools-windows-x64-$(& $pin VisionVersion).zip", (& $pin VisionSha256)))
    foreach ($z in $zips) { if ((Get-FileHash -LiteralPath "$Root\_downloads\$($z[0])" -Algorithm SHA256).Hash -ne $z[1]) { throw "checksum of $($z[0]) is wrong" } }
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$name = "StipplaRetouch-$version" + $(if ($Offline) { "-offline" }) + ".zip"
$out = Join-Path $OutDir $name
$part = "$out.part"
if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part -Force }
$zip = [IO.Compression.ZipFile]::Open($part, "Create")
try {
    foreach ($f in $files | Sort-Object FullName -Unique) {
        $entry = "Retouch/" + ($f.FullName.Substring($Root.Length + 1) -replace "\\", "/")
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $f.FullName, $entry, "Optimal")
    }
    foreach ($z in $zips) { [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$Root\_downloads\$($z[0])", "Retouch/_downloads/$($z[0])", "NoCompression") }
    $w = New-Object IO.StreamWriter ($zip.CreateEntry("Retouch/VERSION").Open())
    $w.Write("$version`n"); $w.Dispose()
} finally { $zip.Dispose() }
Move-Item -Force -LiteralPath $part $out
$hash = (Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText("$out.sha256", "$hash  $name`n")
Write-Host "$out"
Write-Host ("{0:N0} bytes, SHA-256 {1}" -f (Get-Item -LiteralPath $out).Length, $hash)
