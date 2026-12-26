# Stippla Retouch

*Stippla Studio ailesinin görüntü düzenleyicisi.*
Açık kaynak, ücretsiz, abonelik yok. Lisans: GPL-3.0-or-later.

Stippla Retouch is a free, open source image editor for Windows, built on Krita 6.

## Install

You install Stippla Retouch from **Stippla Studio**, the free app that holds all Stippla apps. Download Stippla Studio from [stippla.com](https://stippla.com) and choose Retouch there.

The rest of this page is in Turkish and is meant for developers.

## Ne bu?
Retouch, **Krita 6**'nın üstüne kurulmuş bir Stippla kabuğudur:

- **Tanıdık görüntü düzenleyici düzeni**: araçlar solda; Renk/Örnekler, Özellikler (AI + araç ayarları), Katmanlar/Kanallar/Geçmiş sağda.
  Menü: *Stippla > Standart düzene dön*.
- **Klasik kısayollar**: Krita'nın `classic_shortcuts` şeması + eksikler (Kement **L**, Sihirli Değnek **W**,
  Grupla **Ctrl+G**, Yapay Zekâyla Doldur **Ctrl+Shift+G**, Akıllı Kaldır **Shift+F5**).
  Liste: `config\shortcuts.json`.
- **Klasik fare/kalem davranışı**: "Stippla (Classic)" profili (`config\input`). Seçimde Shift ekler, Alt çıkarır,
  Shift+Alt kesişim alır; tekerlek kaydırır, Alt+tekerlek yakınlaştırır. Tam tablo ve kalan farklar `docs` klasöründe.
- **Araç çubuğu**: gruplu araçlar; gruba basılı tut ya da sağ tıkla. Düzenlemek için *Stippla > Araç Çubuğunu
  Düzenle…* (sırala, grupla, gizle, iki sütun, varsayılana dön). Krita'nın kendi çubuğu: *Settings > Dockers > Toolbox*.
- **Görünüm**: *Stippla > Appearance*: System, Light, Dark. Seçim yapılana kadar Stippla Studio klasöründeki `theme.json` geçerlidir.
  Renkler `theme.py` içinde, Krita'nın renk şemaları `config/color-schemes` içinde (Stippla Dark / Stippla Light).
  Ana sayfadaki düğmeden ve *Stippla > Stippla settings…* penceresinden de değişir. Ortak tasarım kuralları: Stippla Studio klasöründeki `_brand`;
  simgeler `stippla_retouch\icons` içinde, renklerini çalışırken alır. Belge açıkken değiştirilirse durum çubuğunda
  yeniden başlatma notu çıkar: açık belgelerin bazı parçaları ancak yeniden açılınca güncellenir. Ekran görüntüleri: `docs\home-*.png`.
- **Açılış**: Pencere, ilk ekranımız hazır olana kadar gizli kalır (`frame.py`); Krita'nın kendi sayfası ve logoları görünmez.
- **Dil**: *Stippla > Language*: English (varsayılan), Türkçe, Deutsch. Seçim yapılana kadar Stippla Studio klasöründeki
  `language.json` geçerlidir (`{"language": "en"}`, `"tr"` ya da `"de"`). Metinler `i18n.py` içinde; Krita'nın kendi menüleri
  yeniden başlatınca değişir.
- **Nesne Seçimi / Konu Seç**: Krita Vision Tools (Acly, GPL-3.0); `setup.ps1` indirir, sürümü `-VisionVersion`.
- **StipplaRetouch.exe**: `krita.exe` dosyasının kendi logomuz ve adımızla kopyası; `scripts/brand.ps1` üretir, kısayollar bunu açar.
- **Etiketler**: `scripts/labels.ps1` Krita kopyasındaki şema ve profil adlarını nötr adlarla değiştirir; `setup.ps1` çalıştırır.
- **Gömülü adlar**: `scripts/names.ps1` Krita'nın çeviri dosyalarına `config\names.json` içindeki nötr adları yazar (karışım modları,
  fırça dokusu, dosya türleri; İngilizce, Türkçe, Almanca) ve `config\mime` içindeki dosya türü adlarını ekler. Bunun için Krita'nın
  İngilizcesi `en_US` değil `en` olmalı (`i18n.py`). 1998 tarihli geniş gamlı renk profilinin adı yalnızca ekranda değişir (`names.py`);
  profil ve belgelerdeki gerçek adı aynı kalır.
- **Yapay Zekâyla Doldur çubuğu**: Kement (veya herhangi bir seçim) yapınca tuvalin altında çıkar:
  - *Yapay Zekâyla Doldur*: yazdığın şeyi seçime ekler; boş bırakırsan çevresine göre doldurur
  - *Kaldır*: seçimdeki nesneyi siler
  - *Düzenle*: seçili alanı talimatla değiştirir (Qwen Image Edit gibi bir edit modeli ile)
  - Sonuçlar varyasyon olarak gelir: oklarla gez, **Uygula** yeni katman ekler.
  - Krita'nın kendi seçim çubuğu bu yüzden kapalı gelir (`selectionActionBar`); Krita ayarlarından açılırsa açık kalır.
- **Ana sayfa**: Yeni dosya, Aç, Panodan yeni, hazır boyutlar (A4, A3, Full HD, 4K,
  Instagram, Pafta A1), küçük resimli son dosyalar (üzerine gelince sabitle ve kaldır, sağ tıkla klasörde göster; arama), her yere sürükle-bırak.
- Yapay zeka stilleri: *Ana Fotoğraf (RealVisXL)* (Doldur/Kaldır) ve *Düzenle (Qwen Image Edit 2509)*
  (4 adımlı Lightning LoRA ile, bu makinede ~3 dk). Kaynak: `config\styles`, setup bunları AI eklentisine kopyalar.
- Yapay zeka tamamen yerel: bu bilgisayardaki **ComfyUI** (127.0.0.1:8188) kullanılır,
  [Generative AI for Krita](https://github.com/Acly/krita-ai-diffusion) eklentisi üzerinden.

## Privacy
Retouch has no account and no sign-in of its own, and it sends us nothing: no usage data, no crash reports. After installation it does
not connect to the internet by itself. If something crashes or you have an idea, we only know if you tell us, on GitHub.

What connects when you ask for it:
- **Setup** downloads Krita (download.kde.org) and two add-ons (github.com), unless they come with the package.
- **Links** open in your browser. Pasting or dropping a picture from a web page can fetch it from that page.
- **The AI plugin** (Generative AI for Krita) has its own update check and a lookup of LoRA files on civitai.com. Both are off; its settings
  can turn them on. The same settings offer an online service with its own account and the download of AI models. Retouch uses neither.
- **G'MIC** can update its filters from gmic.eu, **Krita** can show its news, and its plugin importer can fetch an add-on you name. All only when you choose it.
- **ComfyUI**, if you use AI Fill, is a separate program with its own connections. Retouch talks to it on this computer. Prompts written in
  Turkish are translated there, on this computer; for that, ComfyUI downloads a list of language packs and, once, the files for Turkish.

Retouch 0.2.4 and older had the update check and the civitai lookup on. The first start of 0.2.5 turns them off once;
if you turn one on again, it stays on. After a crash, older versions also asked Microsoft's server for debug symbols; 0.2.5 does not.
The crash log stays on your computer. Details: `offline.py`.

**Türkçe:** Hesap ve giriş yok, bize hiçbir veri gelmez. Retouch kurulduktan sonra kendiliğinden internete bağlanmaz; yukarıdakiler yalnızca sen
isteyince bağlanır. Çökme ya da fikir olursa GitHub'dan yazman yeterli.

## Klasörler
```
Retouch\
  src\pykrita\stippla_retouch\   Stippla eklentisi (asıl kodumuz)
  config\                        varsayılan ayarlar, marka, simge; retouch.json bu bilgisayarın kendi ayarıdır (pakete girmez)
  scripts\setup.ps1              kurulum/güncelleme (tekrar çalıştırmak güvenli)
  scripts\uninstall.ps1          Retouch'tan önceki Krita ayarlarını geri koyar, kısayolları siler
  scripts\make-package.ps1       başka bilgisayar için paket (zip) yapar
  app\krita\                     Krita (indirilen, dokunulmaz)
  profile\resources\             Krita kaynakları: eklentiler, fırçalar, çalışma alanları
  _downloads\                    indirilen arşivler
```

## Kurulum
Retouch klasöründe, PowerShell'de: `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`

NTFS biçimli herhangi bir sürücüde çalışır. `_downloads` içindeki zipler sağlaması doğruysa kullanılır; `-Offline` hiçbir şey indirmez.
Krita'nın ayar dosyalarının yeri Windows kullanıcısı başına sabittir, yani bilgisayardaki başka bir Krita ile ortaktır. Kurulum bunları ilk
değişiklikten önce `%LOCALAPPDATA%\StipplaRetouch` içine yedekler, `scripts\uninstall.ps1` geri koyar.
Paket: `scripts\make-package.ps1` (internetsiz kurulum için `-Offline`), çıktı Retouch'un yanındaki `Retouch-builds` klasöründe.

## ComfyUI
Kapalıysa çubuktaki **ComfyUI'yi başlat** düğmesi `scripts\start-comfyui.cmd` dosyasını çalıştırır
(yalnızca 127.0.0.1, günlük: `logs\comfyui.log`). ComfyUI'nin yeri `config\retouch.json` içindeki `comfyui_dir` alanıdır;
kurulumda `setup.ps1 -ComfyUiDir "<main.py'nin klasörü>"` ile de verilir. ComfyUI yoksa Retouch bunu bir satırla söyler, geri kalan her şey çalışır.

## Geliştirme
Eklenti klasörü `profile\resources\pykrita\stippla_retouch` bir junction'dır; `src` altında değiştirdiğin kod
Retouch yeniden açılınca devreye girer. Günlük: `profile\resources\stippla_retouch.log`. `STIPPLA_RETOUCH_DEV=<klasör>` ile açınca o klasördeki
`probe.py` Krita içinde çalıştırılır (sonuç `probe.out`): test ve hata ayıklama için.

## Lisans ve teşekkür
GPL-3.0-or-later. Krita (krita.org, GPL-3.0) ve Generative AI for Krita (Acly, GPL-3.0) üzerine kuruludur.
Bkz. NOTICE.md.
