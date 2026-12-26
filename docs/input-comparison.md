# Alışılmış görüntü düzenleyici davranışıyla karşılaştırma: fare, kalem ve kısayollar

22.12.2026. Testler yalıtılmış bir kopyada, programa gönderilen yapay fare/klavye olaylarıyla yapıldı; gerçek kalem tabletle denenmedi.
Ayarların yeri: `config\input\stipplaclassic.profile` (fare/kalem), `config\shortcuts.json` (kısayollar), `gestures.py` (Krita'nın kendisinde olmayanlar).

## Seçim

| Hareket | Alışılmış davranış | Retouch şimdi | Durum |
|---|---|---|---|
| Shift + çiz (Kement, Dikdörtgen, Elips, Değnek) | seçime ekler | aynı | **düzeltildi** (önceden Çizgi aracına geçiyordu) |
| Alt + çiz | seçimden çıkarır | aynı | çalışıyor |
| Shift+Alt + çiz | kesişim | aynı (Dikdörtgen, Elips, Kement'te denendi) | çalışıyor |
| Ok tuşları (seçim aracında) | seçimi 1 px oynatır, Shift ile 10 px | aynı | **eklendi** |
| Ctrl + katman küçük resmi | pikselleri seçer | aynı | çalışıyor |
| Ctrl+Shift+I | seçimi ters çevirir | komut çalışıyor | kısayol tuşuna basılarak denenmedi |

## Görünüm

| Hareket | Alışılmış davranış | Retouch şimdi | Durum |
|---|---|---|---|
| Boşluk + sürükle | kaydırır | aynı | çalışıyor |
| Ctrl+Boşluk / Alt+Boşluk | yakınlaştırır | aynı | **eklendi** |
| Alt + tekerlek | yakınlaştırır | aynı | **eklendi** |
| Tekerlek | yukarı/aşağı kaydırır; Ctrl ile yana, Shift ile hızlı | aynı | **değişti** (önceden yakınlaştırıyordu) |
| Ctrl+0 / Ctrl+1 | sığdır / %100 | aynı | **düzeltildi** |

## Boyama ve taşıma

| Hareket | Alışılmış davranış | Retouch şimdi | Durum |
|---|---|---|---|
| [ ] | fırça boyutu | aynı | çalışıyor |
| Alt + tık (fırçada) | renk alır | aynı | çalışıyor |
| Shift + tık | son noktadan düz çizgi | aynı | **eklendi** |
| Shift + sürükle | yatay/dikey düz çizgi | düz çizgi, 15 derecelik adımlarla | küçük fark |
| Alt + sağ tuşla sürükle | fırça boyutu ve sertliği | yalnızca boyut | küçük fark |
| Rakamlar (5, 45, 0) | opaklık %50, %45, %100 | aynı | **eklendi** |
| E / B | silgi / fırça | aynı | **düzeltildi** |
| X / D | renkleri değiştir / varsayılan | aynı | çalışıyor |
| Ctrl basılı | geçici Taşı aracı | aynı; imleç tuşa değil fareye basınca değişir | **eklendi** |
| Ctrl+Z / Ctrl+Alt+Z | geri al | aynı | **düzeltildi** |

## Dönüştürme (Ctrl+T)

| Hareket | Alışılmış davranış | Retouch şimdi | Durum |
|---|---|---|---|
| Köşeden sürükle | orantılı | aynı | **düzeltildi** |
| Shift + köşe | serbest ölçek | orantılı kalır | **yapılamadı**: Krita'da Shift hep orantılıdır. Serbest ölçek için araç ayarlarındaki zincir düğmesi |
| Enter / Esc | uygula / vazgeç, önceki araca dön | aynı | **düzeltildi** |

## "Krita" yazan yerler

Pencere başlıkları, iletiler, menüler ve ipuçları "Stippla Retouch" der. Bilerek kalanlar: Hakkında kutuları (GPL gereği) ve dosya yolları.
Program dosyasının (`krita.exe`) kendi adı hâlâ "Krita digital painting application": Görev Yöneticisi ve "Birlikte aç" listesi bunu gösterebilir.
