<#
  Stippla Retouch - gives the program file and Krita's icon files our icon and name.
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  Until our plugin runs, Windows takes the icon and the name from the .exe. So Retouch starts
  through its own copy, StipplaRetouch.exe; krita.exe stays as Krita ships it.
  setup.ps1 runs this after unpacking Krita; running it again does nothing if all is up to date.
#>
param([Parameter(Mandatory)][string]$KritaDir, [Parameter(Mandatory)][string]$Icon, [Parameter(Mandatory)][string]$Picture)
$ErrorActionPreference = "Stop"
$source = Join-Path $KritaDir "bin\krita.exe"
$target = Join-Path $KritaDir "bin\StipplaRetouch.exe"
$stampFile = "$target.stamp"
$stamp = ($PSCommandPath, $source, $Icon, $Picture | ForEach-Object { (Get-FileHash $_ -Algorithm SHA256).Hash }) -join "`n"
if ((Test-Path $target) -and (Test-Path $stampFile) -and ((Get-Content $stampFile -Raw).Trim() -eq $stamp)) { return }

Add-Type -TypeDefinition @"
using System; using System.Collections.Generic; using System.ComponentModel; using System.IO; using System.Runtime.InteropServices; using System.Text;
public static class StipplaExe {
  delegate bool NameProc(IntPtr m, IntPtr type, IntPtr name, IntPtr p);
  delegate bool LangProc(IntPtr m, IntPtr type, IntPtr name, ushort lang, IntPtr p);
  [DllImport("kernel32", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr LoadLibraryEx(string f, IntPtr r, uint flags);
  [DllImport("kernel32")] static extern bool FreeLibrary(IntPtr m);
  [DllImport("kernel32", EntryPoint="EnumResourceNamesW")] static extern bool EnumNames(IntPtr m, IntPtr type, NameProc cb, IntPtr p);
  [DllImport("kernel32", EntryPoint="EnumResourceLanguagesW")] static extern bool EnumLangs(IntPtr m, IntPtr type, IntPtr name, LangProc cb, IntPtr p);
  [DllImport("kernel32", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr BeginUpdateResource(string f, bool deleteAll);
  [DllImport("kernel32", EntryPoint="UpdateResourceW", SetLastError=true)] static extern bool UpdateById(IntPtr h, IntPtr type, IntPtr name, ushort lang, byte[] data, int size);
  [DllImport("kernel32", EntryPoint="UpdateResourceW", CharSet=CharSet.Unicode, SetLastError=true)] static extern bool UpdateByName(IntPtr h, IntPtr type, string name, ushort lang, byte[] data, int size);
  [DllImport("kernel32", SetLastError=true)] static extern bool EndUpdateResource(IntPtr h, bool discard);
  class Entry { public int Type; public int Id; public string Name; public ushort Lang; }

  static void Check(bool ok) { if (!ok) throw new Win32Exception(Marshal.GetLastWin32Error()); }
  static void Put(IntPtr h, Entry e, byte[] data) {
    int n = data == null ? 0 : data.Length;
    Check(e.Name != null ? UpdateByName(h, (IntPtr)e.Type, e.Name, e.Lang, data, n) : UpdateById(h, (IntPtr)e.Type, (IntPtr)e.Id, e.Lang, data, n));
  }
  // a changed file cannot keep Krita's signature: drop it instead of leaving a broken one
  static void Unsign(string file) {
    byte[] b = File.ReadAllBytes(file);
    int pe = BitConverter.ToInt32(b, 60), opt = pe + 24, dirs = opt + (BitConverter.ToUInt16(b, opt) == 0x20b ? 112 : 96), sec = dirs + 32;
    int at = BitConverter.ToInt32(b, sec), size = BitConverter.ToInt32(b, sec + 4);
    if (at == 0) return;
    for (int i = 0; i < 8; i++) b[sec + i] = 0;
    if (at + size >= b.Length - 8) Array.Resize(ref b, at);
    File.WriteAllBytes(file, b);
  }
  static byte[] Node(string key, byte[] value, int valueLength, int type, params byte[][] children) {
    var s = new MemoryStream(); var w = new BinaryWriter(s);
    w.Write((ushort)0); w.Write((ushort)valueLength); w.Write((ushort)type); w.Write(Encoding.Unicode.GetBytes(key + "\0"));
    while (s.Length % 4 != 0) w.Write((byte)0);
    if (value != null) w.Write(value);
    foreach (var c in children) { while (s.Length % 4 != 0) w.Write((byte)0); w.Write(c); }
    var r = s.ToArray(); BitConverter.GetBytes((ushort)r.Length).CopyTo(r, 0); return r;
  }
  static byte[] Version(int[] v, string[] texts) {
    var f = new MemoryStream(); var w = new BinaryWriter(f);
    w.Write(0xFEEF04BD); w.Write(0x00010000);
    for (int i = 0; i < 2; i++) { w.Write((v[0] << 16) | v[1]); w.Write((v[2] << 16) | v[3]); }
    w.Write(0x3F); w.Write(0); w.Write(0x40004); w.Write(1); w.Write(0); w.Write(0); w.Write(0);
    var strings = new List<byte[]>();
    for (int i = 0; i < texts.Length; i += 2) strings.Add(Node(texts[i], Encoding.Unicode.GetBytes(texts[i + 1] + "\0"), texts[i + 1].Length + 1, 1));
    return Node("VS_VERSION_INFO", f.ToArray(), (int)f.Length, 0,
      Node("StringFileInfo", null, 0, 1, Node("040904b0", null, 0, 1, strings.ToArray())),
      Node("VarFileInfo", null, 0, 1, Node("Translation", new byte[] { 9, 4, 0xb0, 4 }, 4, 0)));
  }
  public static void Brand(string file, string ico, int[] version, string[] texts) {
    Unsign(file);
    var old = new List<Entry>();
    IntPtr m = LoadLibraryEx(file, IntPtr.Zero, 2);  // as data
    Check(m != IntPtr.Zero);
    foreach (int t in new[] { 3, 14, 16 })
      EnumNames(m, (IntPtr)t, (mm, ty, name, p) => EnumLangs(mm, ty, name, (a, b, n, lang, q) => {
        bool id = (n.ToInt64() >> 16) == 0;
        old.Add(new Entry { Type = t, Id = id ? n.ToInt32() : 0, Name = id ? null : Marshal.PtrToStringUni(n), Lang = lang }); return true; }, IntPtr.Zero), IntPtr.Zero);
    FreeLibrary(m);
    var group = old.Find(e => e.Type == 14) ?? new Entry { Type = 14, Name = "IDI_ICON1", Lang = 1033 };  // the name Qt looks for
    byte[] d = File.ReadAllBytes(ico); int count = BitConverter.ToUInt16(d, 4);
    IntPtr h = BeginUpdateResource(file, false); Check(h != IntPtr.Zero);
    foreach (var e in old) Put(h, e, null);
    var g = new MemoryStream(); var w = new BinaryWriter(g); w.Write((ushort)0); w.Write((ushort)1); w.Write((ushort)count);
    for (int i = 0; i < count; i++) {
      int o = 6 + 16 * i, size = BitConverter.ToInt32(d, o + 8), at = BitConverter.ToInt32(d, o + 12);
      var img = new byte[size]; Array.Copy(d, at, img, 0, size);
      Put(h, new Entry { Type = 3, Id = i + 1, Lang = group.Lang }, img);
      w.Write(d, o, 12); w.Write((ushort)(i + 1));
    }
    Put(h, group, g.ToArray());
    Put(h, new Entry { Type = 16, Id = 1, Lang = 1033 }, Version(version, texts));
    Check(EndUpdateResource(h, false));
  }
}
"@
$info = (Get-Item $source).VersionInfo
$numbers = [int[]]@($info.FileMajorPart, $info.FileMinorPart, $info.FileBuildPart, $info.FilePrivatePart)
$work = "$target.new"
Copy-Item -Force $source $work
[StipplaExe]::Brand($work, (Resolve-Path $Icon).Path, $numbers, [string[]]@(
    "CompanyName", "Stippla", "FileDescription", "Stippla Retouch", "ProductName", "Stippla Retouch",
    "FileVersion", ($numbers -join "."), "ProductVersion", ($numbers -join "."), "InternalName", "StipplaRetouch",
    "OriginalFilename", "StipplaRetouch.exe", "LegalCopyright", "GPL-3.0-or-later. Based on Krita, (c) the Krita team."))
Move-Item -Force $work $target

# Krita's application icons
Add-Type -AssemblyName System.Drawing
$big = [Drawing.Image]::FromFile((Resolve-Path $Picture).Path)
try {
    foreach ($png in Get-ChildItem (Join-Path $KritaDir "share\icons\hicolor\*x*\apps\krita.png")) {
        $n = [int]($png.Directory.Parent.Name -split "x")[0]
        $bmp = New-Object Drawing.Bitmap $n, $n
        $gfx = [Drawing.Graphics]::FromImage($bmp)
        $gfx.InterpolationMode = "HighQualityBicubic"; $gfx.PixelOffsetMode = "HighQuality"
        $gfx.DrawImage($big, 0, 0, $n, $n); $gfx.Dispose()
        $bmp.Save($png.FullName, [Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
    }
} finally { $big.Dispose() }
$svgz = Join-Path $KritaDir "share\icons\hicolor\scalable\apps\krita.svgz"
if (Test-Path $svgz) {
    $data = [Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $KritaDir "share\icons\hicolor\256x256\apps\krita.png")))
    $svg = [Text.Encoding]::UTF8.GetBytes("<svg xmlns='http://www.w3.org/2000/svg' xmlns:xlink='http://www.w3.org/1999/xlink' viewBox='0 0 256 256'><image width='256' height='256' xlink:href='data:image/png;base64,$data'/></svg>")
    $gz = New-Object IO.Compression.GZipStream ([IO.File]::Create($svgz)), ([IO.Compression.CompressionMode]::Compress)
    $gz.Write($svg, 0, $svg.Length); $gz.Dispose()
}
Set-Content $stampFile $stamp