<#
  Stippla Retouch - neutral display names in our Krita copy
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  Changes only names that Krita shows in its settings, never keys, buttons or program code. Safe to run again.
#>
param([Parameter(Mandatory)][string]$KritaDir)
$ErrorActionPreference = "Stop"
$share = Join-Path $KritaDir "share\krita"
$utf8 = New-Object System.Text.UTF8Encoding $false

# Krita shows a shortcut scheme under its file name
$schemes = @{ "photoshop_compatible" = "classic_shortcuts"; "clip_studio_paint_compatible" = "illustration_shortcuts"; "paint_tool_sai_compatible" = "painting_shortcuts" }
foreach ($name in $schemes.Keys) {
    $old = Join-Path $share "shortcuts\$name.shortcuts"
    if (Test-Path $old) { Move-Item -Force $old (Join-Path $share "shortcuts\$($schemes[$name]).shortcuts") }
}

function Set-Label($File, $Pattern, $Text) {
    if (-not (Test-Path $File)) { return }
    $before = [IO.File]::ReadAllText($File)
    $after = $before -replace $Pattern, $Text
    if ($after -cne $before) { [IO.File]::WriteAllText($File, $after, $utf8) }
}
Set-Label (Join-Path $share "input\photoshopcompatible.profile") "(?m)^name=Photoshop Compatible" "name=Classic"
Set-Label (Join-Path $share "input\clipstudiopaintcompatible.profile") "(?m)^name=Clip Studio Paint Compatible" "name=Illustration"
Set-Label (Join-Path $share "input\painttoolsaicompatible.profile") "(?m)^name=Paint Tool Sai Compatible" "name=Painting"
Set-Label (Join-Path $share "pykrita\kritapykrita_photobash_images.desktop") "(?m)^Name\[de\]=Krita-PhotoShop-Bilder" "Name[de]=Krita-Photobash-Bilder"
