<#
  Stippla Retouch - kurulum / güncelleme betiği
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  Ne yapar (tekrar çalıştırmak güvenlidir):
    1. Krita 6 taşınabilir sürümünü ve eklentileri <Retouch>\_downloads içine indirir (oradaysa ve sağlaması doğruysa indirmez)
    2. Krita'yı  <Retouch>\app\krita  içine açar
    3. Krita kaynak klasörünü <Retouch>\profile\resources yapar (eklentiler, fırçalar, çalışma alanları orada)
    4. Stippla Retouch eklentisini kaynak klasörüne bağlar (junction: kod değişince yeniden kurmaya gerek yok)
    5. kritarc'ta klasik kısayol şemasını, klasik fare/kalem profilini ve eklentileri açar
    6. AI eklentisini mevcut ComfyUI sunucusuna (127.0.0.1:8188) bağlar
    7. Masaüstü ve Başlat menüsüne "Stippla Retouch" kısayolu koyar
  Krita'nın ayar dosyaları Windows kullanıcısı başına ortaktır: ilk değişiklikten önce yedeklenir (settings-backup.ps1),
  uninstall.ps1 geri koyar. Herhangi bir NTFS sürücüde ve boşluklu klasörde çalışır.
  Çıkış kodu: 0 = tamam, 1 = hata (mesaj nedenini söyler).
#>
param(
    [string]$Root = (Resolve-Path "$PSScriptRoot\..").Path,
    [string]$KritaVersion = "6.0.5",
    [string]$KritaSha256 = "94e980e55a3841e4b5222e283bbaa604ebb44df94aef6eceb069642e0994b484",
    [string]$AiVersion = "2.0.1",
    [string]$AiSha256 = "5b46e24f2b3cb2c7bbb9d343872093f394ba1991527731e6ff4cd4ab475c7cd7",
    [string]$VisionVersion = "3.0.0",
    [string]$VisionSha256 = "8aab7aa45079e2e01a635f24340eb15684d4fbe56776e04d458cd8f44353c190",
    [string]$ComfyUiDir = "",   # bu bilgisayardaki ComfyUI (main.py'nin klasörü); boşsa config\retouch.json olduğu gibi kalır
    [switch]$Offline,           # hiçbir şey indirme: üç zip _downloads içinde olmalı
    [switch]$NoShortcut
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Root = [IO.Path]::GetFullPath($Root)
. "$PSScriptRoot\settings-backup.ps1"

# Eklenti bağlantısı (junction) NTFS ister: hiçbir şeye dokunmadan önce bak
$format = try { ([IO.DriveInfo][IO.Path]::GetPathRoot($Root)).DriveFormat } catch { "" }
if ($format -ne "NTFS") {
    throw (Select-Text "Retouch needs a drive formatted as NTFS. This one is not: $Root" `
        "Retouch için NTFS biçimli bir sürücü gerekir. Bu sürücü NTFS değil: $Root" "Retouch braucht ein Laufwerk mit NTFS. Dieses hat keins: $Root")
}
Assert-KritaClosed
# Sabitlenmiş sağlama yalnızca kendi sürümü içindir: başlatıcı daha yeni bir sürüm isteyebilir
if ($AiVersion -ne "2.0.1" -and -not $PSBoundParameters.ContainsKey("AiSha256")) { $AiSha256 = "" }
if ($VisionVersion -ne "3.0.0" -and -not $PSBoundParameters.ContainsKey("VisionSha256")) { $VisionSha256 = "" }
if ($KritaVersion -ne "6.0.5" -and -not $PSBoundParameters.ContainsKey("KritaSha256")) { $KritaSha256 = "" }

$Downloads = Join-Path $Root "_downloads"
$AppDir    = Join-Path $Root "app"
$KritaDir  = Join-Path $AppDir "krita"
$Resources = Join-Path $Root "profile\resources"
$PyKrita   = Join-Path $Resources "pykrita"
New-Item -ItemType Directory -Force $Downloads, $AppDir, $PyKrita | Out-Null

function Get-File($Url, $Dest, $Sha) {
    if (Test-Path -LiteralPath $Dest) {
        if (-not $Sha -or (Get-FileHash -LiteralPath $Dest -Algorithm SHA256).Hash -eq $Sha) { Write-Host "  var: $Dest"; return }
        Write-Host "  SHA-256 uyuşmuyor, yeniden indirilecek: $Dest"
    }
    if ($Offline) { throw "Offline: missing or damaged: $Dest" }
    Write-Host "  indiriliyor: $Url"
    & curl.exe -L --fail --retry 3 -o "$Dest.part" $Url
    if ($LASTEXITCODE -ne 0) { throw "İndirme başarısız: $Url" }
    if ($Sha -and ($got = (Get-FileHash -LiteralPath "$Dest.part" -Algorithm SHA256).Hash) -ne $Sha) {
        Remove-Item -LiteralPath "$Dest.part" -Force
        throw "SHA-256 mismatch: $Url ($got)"
    }
    Move-Item -Force "$Dest.part" $Dest
}

Write-Host "1) Krita $KritaVersion"
$kZip = Join-Path $Downloads "krita-x64-$KritaVersion.zip"
Get-File "https://download.kde.org/stable/krita/$KritaVersion/krita-x64-$KritaVersion.zip" $kZip $KritaSha256

$kritaExe = Join-Path $KritaDir "bin\krita.exe"
$stamp = Join-Path $KritaDir ".stippla-version"
if (-not (Test-Path $kritaExe) -or ((Get-Content $stamp -ErrorAction SilentlyContinue) -ne $KritaVersion)) {
    Write-Host "  açılıyor..."
    $tmp = Join-Path $AppDir "_extract"
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    Add-Type -AssemblyName System.IO.Compression.FileSystem  # Expand-Archive binlerce dosyada çok yavaş
    [IO.Compression.ZipFile]::ExtractToDirectory($kZip, $tmp)
    $inner = Get-ChildItem $tmp -Directory | Select-Object -First 1
    $src = if (Test-Path (Join-Path $tmp "bin\krita.exe")) { $tmp } else { $inner.FullName }
    Remove-Item -Recurse -Force $KritaDir -ErrorAction SilentlyContinue
    Move-Item $src $KritaDir
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    Set-Content $stamp $KritaVersion
}

# Kendi logomuz ve adimizla acilan program dosyasi: StipplaRetouch.exe (krita.exe oldugu gibi kalir)
$appExe = Join-Path $KritaDir "bin\StipplaRetouch.exe"
try { & "$PSScriptRoot\brand.ps1" -KritaDir $KritaDir -Icon (Join-Path $Root "config\retouch.ico") -Picture (Join-Path $Root "config\retouch-1024.png") }
catch { Write-Warning "StipplaRetouch.exe: $_" }
if (-not (Test-Path $appExe)) { $appExe = $kritaExe }

# Krita kopyasinda gorunen sema/profil adlari
& "$PSScriptRoot\labels.ps1" -KritaDir $KritaDir

# Krita'nin icine gomulu karisim modu, dosya turu ve metin adlari
& "$PSScriptRoot\names.ps1" -KritaDir $KritaDir -Config (Join-Path $Root "config")

Write-Host "2) Generative AI for Krita $AiVersion"
$aiZip = Join-Path $Downloads "krita_ai_diffusion-$AiVersion.zip"
Get-File "https://github.com/Acly/krita-ai-diffusion/releases/download/v$AiVersion/krita_ai_diffusion-$AiVersion.zip" $aiZip $AiSha256
$aiStamp = Join-Path $PyKrita "ai_diffusion\.stippla-version"
if ((Get-Content $aiStamp -ErrorAction SilentlyContinue) -ne $AiVersion) {
    Remove-Item -Recurse -Force (Join-Path $PyKrita "ai_diffusion") -ErrorAction SilentlyContinue
    Expand-Archive -Path $aiZip -DestinationPath $PyKrita -Force
    Set-Content $aiStamp $AiVersion
}

# Nesne Secimi: Krita Vision Tools (Acly, GPL-3.0), modelleri icinde
$vZip = Join-Path $Downloads "krita_vision_tools-windows-x64-$VisionVersion.zip"
Get-File "https://github.com/Acly/krita-vision-tools/releases/download/v$VisionVersion/krita_vision_tools-windows-x64-$VisionVersion.zip" $vZip $VisionSha256
$vStamp = Join-Path $PyKrita "vision_tools\.stippla-version"
if ((Get-Content $vStamp -ErrorAction SilentlyContinue) -ne $VisionVersion) {
    Remove-Item -Recurse -Force (Join-Path $PyKrita "vision_tools") -ErrorAction SilentlyContinue
    Expand-Archive -Path $vZip -DestinationPath $PyKrita -Force
    Set-Content $vStamp $VisionVersion
}

Write-Host "3) Stippla Retouch eklentisi"
$link = Join-Path $PyKrita "stippla_retouch"
$target = Join-Path $Root "src\pykrita\stippla_retouch"
if (Test-Path $link) {
    $item = Get-Item $link -Force
    if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Remove-Item -Recurse -Force $link }
    elseif ("$($item.Target)" -ne $target) { [IO.Directory]::Delete($link) }  # Retouch klasörü taşınmış: yalnızca bağlantıyı sil
}
if (-not (Test-Path $link)) { New-Item -ItemType Junction -Path $link -Target $target | Out-Null }
Copy-Item -Force (Join-Path $Root "src\pykrita\stippla_retouch.desktop") $PyKrita

# Bu bilgisayarın kendi ayarı: pakete girmez, varsa olduğu gibi kalır
$ownConfig = Join-Path $Root "config\retouch.json"
if (-not (Test-Path -LiteralPath $ownConfig)) { Copy-Item (Join-Path $Root "config\retouch.default.json") $ownConfig }
if ($ComfyUiDir) {
    if (-not (Test-Path -LiteralPath (Join-Path $ComfyUiDir "main.py"))) { throw "ComfyUI not found (no main.py): $ComfyUiDir" }
    $own = Get-Content -LiteralPath $ownConfig -Raw -Encoding UTF8 | ConvertFrom-Json
    # Tam yol: Stippla Studio bu komutu kendi klasöründen çalıştırır
    $own | Add-Member -Force comfyui_launch @("cmd.exe", "/c", (Join-Path $Root "scripts\start-comfyui.cmd"))
    $own | Add-Member -Force comfyui_dir ([IO.Path]::GetFullPath($ComfyUiDir))
    [IO.File]::WriteAllText($ownConfig, ($own | ConvertTo-Json -Depth 5), $NoBom)
}

Write-Host "4) kritarc ayarları"
function Set-IniValues($Path, [hashtable]$Values) {
    # Values: @{ "" = @{key=val}; "group" = @{key=val} }  ("" = dosyanın başı, grupsuz)
    # not "$lines = if ...": PowerShell unrolls an empty list to $null there
    $lines = [System.Collections.Generic.List[string]]::new()
    if (Test-Path $Path) { foreach ($l in @(Get-Content $Path -Encoding UTF8)) { $lines.Add([string]$l) } }
    foreach ($group in $Values.Keys) {
        foreach ($key in $Values[$group].Keys) {
            $val = $Values[$group][$key]
            $start = 0; $end = $lines.Count
            if ($group) {
                $gi = $lines.IndexOf("[$group]")
                if ($gi -lt 0) { $lines.Add(""); $lines.Add("[$group]"); $gi = $lines.Count - 1 }
                $start = $gi + 1
            }
            for ($i = $start; $i -lt $lines.Count; $i++) { if ($lines[$i].StartsWith("[")) { $end = $i; break } else { $end = $lines.Count } }
            if ($start -ge $lines.Count) { $end = $lines.Count }
            $found = $false
            for ($i = $start; $i -lt $end; $i++) {
                if ($lines[$i] -like "$key=*") { $lines[$i] = "$key=$val"; $found = $true; break }
            }
            if (-not $found) { $lines.Insert($end, "$key=$val") }
        }
    }
    # KConfig and Python both choke on a BOM: write UTF-8 without one
    [IO.File]::WriteAllLines($Path, $lines, (New-Object System.Text.UTF8Encoding $false))
}
$kritarc = Join-Path $env:LOCALAPPDATA "kritarc"
Save-OriginalSettings  # ilk ortak değişiklikten önce; varsa eskisinin üstüne yazmaz
Set-IniValues $kritarc @{
    "" = @{ "ResourceDirectory" = ($Resources -replace "\\", "/"); "currentInputProfile" = "Stippla (Classic)"; "zoomHorizontal" = "true" }
    "Shortcut Schemes" = @{ "Current Scheme" = "classic_shortcuts" }
    "python" = @{ "enable_ai_diffusion" = "true"; "enable_stippla_retouch" = "true"; "enable_vision_tools" = "true" }
}

# İlk açılış: kritadisplayrc yokken Krita OpenGL denemesi yapıyor ve Python eklentileriyle birlikte
# pencere hiç açılmadan takılıyor (Krita 6.0.5, bu makinede denendi). Başarılı bir açılışın yazdığı değeri önceden koy.
$displayrc = Join-Path $env:LOCALAPPDATA "kritadisplayrc"
if (-not (Test-Path $displayrc)) {
    [IO.File]::WriteAllText($displayrc, "[General]`r`ncanvasState=OPENGL_SUCCESS`r`n", (New-Object System.Text.UTF8Encoding $false))
}

# Krita'nın klasik şemasında olmayan kısayollar (Krita'nın kendi "özel kısayol" dosyası).
# Liste config\shortcuts.json içinde; eklenti de aynı dosyayı okur.
$shortcutKeys = [ordered]@{}
$shortcutJson = Get-Content (Join-Path $Root "config\shortcuts.json") -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($p in $shortcutJson.PSObject.Properties) { if (-not $p.Name.StartsWith("_")) { $shortcutKeys[$p.Name] = $p.Value } }
Set-IniValues (Join-Path $env:LOCALAPPDATA "kritashortcutsrc") @{ "Shortcuts" = $shortcutKeys }

# Fare/kalem profili "Stippla (Classic)": kullanıcı Krita'da değiştirdiyse yalnızca yeni sürüm gelince yenilenir (yedekli)
$inputDir = Join-Path $Resources "input"
New-Item -ItemType Directory -Force $inputDir | Out-Null
# eski adli profil: icindeki ayarlar kalir, yalnizca adi degisir
$oldProfile = Join-Path $inputDir "stipplaphotoshop.profile"; $newProfile = Join-Path $inputDir "stipplaclassic.profile"
if (Test-Path $oldProfile) {
    if (-not (Test-Path $newProfile)) {
        $t = [IO.File]::ReadAllText($oldProfile) -replace "(?m)^name=Stippla \(Photoshop\)", "name=Stippla (Classic)"
        [IO.File]::WriteAllText($newProfile, $t, (New-Object System.Text.UTF8Encoding $false))
    }
    Move-Item -Force $oldProfile "$oldProfile.bak"
}
foreach ($src in Get-ChildItem (Join-Path $Root "config\input") -Filter *.profile) {
    $dst = Join-Path $inputDir $src.Name
    $ver = { param($f) if ((Get-Content $f -Raw) -match "(?m)^stippla=(\d+)") { [int]$Matches[1] } else { 0 } }
    if (-not (Test-Path $dst)) { Copy-Item $src.FullName $dst }
    elseif ((& $ver $dst) -lt (& $ver $src.FullName)) { Copy-Item -Force $dst "$dst.bak"; Copy-Item -Force $src.FullName $dst }
}

# Dil: ilk kurulumda Krita da Stippla Studio dilinde acilsin (yoksa Ingilizce). Sonrasini eklenti yonetir.
$langFile = Join-Path $env:LOCALAPPDATA "klanguageoverridesrc"
if (-not (Test-Path $langFile)) {
    $lang = "en"
    try { $lang = (Get-Content (Join-Path (Split-Path $Root) "language.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).language } catch { }
    $lang = switch ($lang) { "tr" { "tr" } "de" { "de" } default { "en" } }
    Set-IniValues $langFile @{ "Language" = @{ "krita" = $lang; "StipplaRetouch" = $lang } }
}

# Stippla Dark / Stippla Light renk semalari
$schemes = Join-Path $Resources "color-schemes"
New-Item -ItemType Directory -Force $schemes | Out-Null
Copy-Item -Force (Join-Path $Root "config\color-schemes\*.colors") $schemes

Write-Host "5) AI eklentisini ComfyUI'ye bağla"
$aiData = Join-Path $env:APPDATA "krita\ai_diffusion"
New-Item -ItemType Directory -Force $aiData | Out-Null
$aiSettings = Join-Path $aiData "settings.json"
$defaults = Get-Content (Join-Path $Root "config\ai_diffusion.settings.json") -Raw | ConvertFrom-Json
$current = if (Test-Path $aiSettings) { Get-Content $aiSettings -Raw -Encoding UTF8 | ConvertFrom-Json } else { [pscustomobject]@{} }
foreach ($p in $defaults.PSObject.Properties) {
    if (-not $current.PSObject.Properties[$p.Name]) { $current | Add-Member -NotePropertyName $p.Name -NotePropertyValue $p.Value }
    elseif ($p.Name -in @("server_mode", "server_url")) { $current.($p.Name) = $p.Value }
}
$aiStyles = Join-Path $aiData "styles"
New-Item -ItemType Directory -Force $aiStyles | Out-Null
Copy-Item -Force (Join-Path $Root "config\styles\*.json") $aiStyles
[IO.File]::WriteAllText($aiSettings, ($current | ConvertTo-Json -Depth 10), (New-Object System.Text.UTF8Encoding $false))

if (-not $NoShortcut) {
    Write-Host "6) Kısayollar"
    $shell = New-Object -ComObject WScript.Shell
    $icon = Join-Path $Root "config\retouch.ico"
    $places = @([Environment]::GetFolderPath("Desktop"), (Join-Path ([Environment]::GetFolderPath("Programs")) "Stippla Studio"))
    foreach ($dir in $places) {
        New-Item -ItemType Directory -Force $dir | Out-Null
        $lnk = $shell.CreateShortcut((Join-Path $dir "Stippla Retouch.lnk"))
        $lnk.TargetPath = $appExe
        $lnk.Arguments = "--nosplash"
        $lnk.WorkingDirectory = $Root
        $lnk.IconLocation = "$icon,0"
        $lnk.Description = "Stippla Retouch - Stippla Studio"
        $lnk.Save()
    }
}
Write-Host "Tamam. Stippla Retouch: $appExe"
