<#
  Stippla Retouch - undoes what setup.ps1 changed outside the Retouch folder.
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  Puts back the Krita settings from before Retouch, removes our two shortcuts and the link to our plugin.
  It deletes no pictures and nothing else in the Retouch folder; Stippla Studio removes the program itself afterwards.
  Safe to run again. Exit code 0 = done, 1 = failed (the message says why; nothing is half restored without a backup).
#>
param([string]$Root = (Resolve-Path "$PSScriptRoot\..").Path)
$ErrorActionPreference = "Stop"
$Root = [IO.Path]::GetFullPath($Root)
. "$PSScriptRoot\settings-backup.ps1"
Assert-KritaClosed

Write-Host "1) Settings"
Restore-OriginalSettings

Write-Host "2) Shortcuts"
$shell = New-Object -ComObject WScript.Shell
$menu = Join-Path ([Environment]::GetFolderPath("Programs")) "Stippla Studio"
foreach ($dir in @([Environment]::GetFolderPath("Desktop"), $menu)) {
    if (-not $dir) { continue }
    $lnk = Join-Path $dir "Stippla Retouch.lnk"
    if ((Test-Path -LiteralPath $lnk) -and $shell.CreateShortcut($lnk).TargetPath.StartsWith((Join-Path $Root "app\"), "OrdinalIgnoreCase")) { Remove-Item -LiteralPath $lnk -Force }
}
if ((Test-Path -LiteralPath $menu) -and -not (Get-ChildItem -LiteralPath $menu -Force)) { [IO.Directory]::Delete($menu) }

Write-Host "3) Plugin link"
$link = Join-Path $Root "profile\resources\pykrita\stippla_retouch"
if ((Test-Path -LiteralPath $link) -and ((Get-Item -LiteralPath $link -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { [IO.Directory]::Delete($link) }  # the link only, never what it points at
Write-Host "Done."
