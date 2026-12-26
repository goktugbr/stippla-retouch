<#
  Stippla Retouch - neutral names for blend modes, file types and texts that are built into Krita
  Part of Stippla Studio. SPDX-License-Identifier: GPL-3.0-or-later

  Krita looks up every text it shows in a translation catalog. config\names.json holds our texts; this script
  puts them into the English, Turkish and German catalogs of our Krita copy. Krita has no English catalog, so
  it gets one with only these texts; the language must then be "en", because Krita skips catalogs for "en_US".
  File type names that come from Qt are replaced through config\mime\stippla-names.xml.
  Program code, file formats and the internal names stored in documents stay as they are. Safe to run again.
#>
param([Parameter(Mandatory)][string]$KritaDir, [Parameter(Mandatory)][string]$Config)
$ErrorActionPreference = "Stop"

Add-Type -TypeDefinition @"
using System; using System.Collections.Generic; using System.IO; using System.Text;
public static class StipplaCatalog {
  static readonly Encoding U = new UTF8Encoding(false);
  static int I(byte[] b, int at) { return BitConverter.ToInt32(b, at); }
  static int Compare(byte[] a, byte[] b) {
    for (int i = 0; i < Math.Min(a.Length, b.Length); i++) if (a[i] != b[i]) return a[i] - b[i];
    return a.Length - b.Length;
  }
  // texts: key, text, key, text...  A key is the English text, or context + \u0004 + English text.
  public static bool Merge(string file, string language, string[] texts) {
    var all = new Dictionary<string, KeyValuePair<byte[], byte[]>>();
    byte[] old = File.Exists(file) ? File.ReadAllBytes(file) : null;
    if (old != null) {
      if (old.Length < 28 || (uint)I(old, 0) != 0x950412deu) throw new InvalidDataException("not a little-endian .mo file: " + file);
      int n = I(old, 8), o = I(old, 12), t = I(old, 16);
      for (int i = 0; i < n; i++) {
        var k = new byte[I(old, o + 8 * i)]; Array.Copy(old, I(old, o + 8 * i + 4), k, 0, k.Length);
        var v = new byte[I(old, t + 8 * i)]; Array.Copy(old, I(old, t + 8 * i + 4), v, 0, v.Length);
        all[U.GetString(k)] = new KeyValuePair<byte[], byte[]>(k, v);
      }
    } else {
      string head = "Project-Id-Version: krita\nMIME-Version: 1.0\nContent-Type: text/plain; charset=UTF-8\n" +
        "Content-Transfer-Encoding: 8bit\nLanguage: " + language + "\nPlural-Forms: nplurals=2; plural=(n != 1);\n";
      all[""] = new KeyValuePair<byte[], byte[]>(new byte[0], U.GetBytes(head));
    }
    for (int i = 0; i < texts.Length; i += 2) all[texts[i]] = new KeyValuePair<byte[], byte[]>(U.GetBytes(texts[i]), U.GetBytes(texts[i + 1]));

    var list = new List<KeyValuePair<byte[], byte[]>>(all.Values);
    list.Sort((a, b) => Compare(a.Key, b.Key));  // gettext searches by byte order
    var s = new MemoryStream(); var w = new BinaryWriter(s);
    int count = list.Count, at = 28 + 16 * count;
    foreach (int x in new[] { unchecked((int)0x950412de), 0, count, 28, 28 + 8 * count, 0, 28 + 16 * count }) w.Write(x);
    foreach (var e in list) { w.Write(e.Key.Length); w.Write(at); at += e.Key.Length + 1; }
    foreach (var e in list) { w.Write(e.Value.Length); w.Write(at); at += e.Value.Length + 1; }
    foreach (var e in list) { w.Write(e.Key); w.Write((byte)0); }
    foreach (var e in list) { w.Write(e.Value); w.Write((byte)0); }
    byte[] made = s.ToArray();
    if (old != null && Convert.ToBase64String(old) == Convert.ToBase64String(made)) return false;
    Directory.CreateDirectory(Path.GetDirectoryName(file));
    File.WriteAllBytes(file + ".new", made);
    if (old != null) File.Delete(file);
    File.Move(file + ".new", file);
    return true;
  }
}
"@

$names = Get-Content (Join-Path $Config "names.json") -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($lang in "en", "tr", "de") {
    $texts = New-Object System.Collections.Generic.List[string]
    foreach ($n in $names) {
        $texts.Add($(if ($n.context) { $n.context + [char]4 + $n.text } else { $n.text }))
        $texts.Add($n.$lang)
    }
    if ([StipplaCatalog]::Merge((Join-Path $KritaDir "bin\locale\$lang\LC_MESSAGES\krita.mo"), $lang, $texts.ToArray())) { Write-Host "  adlar: $lang" }
}

# Qt reads extra file type descriptions from "data" next to the program
$mime = Join-Path $KritaDir "bin\data\mime\packages"
New-Item -ItemType Directory -Force $mime | Out-Null
Copy-Item -Force (Join-Path $Config "mime\stippla-names.xml") $mime
