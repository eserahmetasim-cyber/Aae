# Malzeme Bilimi · 3B

Instagram için malzeme bilimi sayfası. Her bölüm tek konu, dikey 1080×1920,
~45 sn, 3B animasyon + ekranda kısa yazı. Sayfa adı henüz seçilmedi; videoda
kullanıcı adı yok, yalnızca "MALZEME BİLİMİ · 3B" seri etiketi var.

## Üretim

```bash
cd malzeme && npm install          # three.js
node render.mjs 02-dislokasyon.html /tmp/kareler 0 --kareler 1.5,15,33.5   # kontrol kareleri (PNG)
node render.mjs 02-dislokasyon.html /tmp/sessiz.mp4 30                     # tam video (5-9 dk)
python3 seslendir.py ses/02-dislokasyon.txt <piper_ses_klasoru> /tmp/anlatim.wav 46 0.95
./sesle.sh /tmp/sessiz.mp4 /tmp/anlatim.wav muzik/malzeme_atmosfer.mp3 cikti/bolum02.mp4
```

- `motor/temel.js` — ortak 3B temel (sahne, ışık, atom, kenar, kamera, zaman eğrileri)
- `bolumler/NN-konu.js` — bölümün 3B sahnesi ve zaman çizelgesi; sayılar dosyanın başında türetilir
- `NN-konu.html` — bölümün ekrandaki yazıları; ortak görünüm `motor/stil.css`, zamanlama `motor/yazi.js`
- `render.mjs` — başsız Chromium ile kare kare çizer, ffmpeg ile mp4 yapar
- `seslendir.py` — `ses/NN-konu.txt` içindeki anlatımı (satır: `saniye|cümle`) Piper Türkçe sesiyle
  okur, her cümleyi kendi saniyesine oturtur; cümle bir sonrakine taşarsa hata verir
- `sesle.sh` — anlatım −16 LUFS, müzik anlatımın 18 dB altında; ikisi de sabit kazançla
- Müzik: `muzik/malzeme_atmosfer.mp3` (`scripts/muzik_uret.py --stil atmosfer`, kendi üretimimiz)
- Ses modeli depoda değil: `pip install piper-tts`, model `tr_TR-fahrettin-medium`
  (k2-fsa/sherpa-onnx `tts-models` sürümünden `vits-piper-tr_TR-fahrettin-medium.tar.bz2`)

## Kurallar

1. **Her sayı kaynaklı.** Sayı bölüm dosyasının başında türetilir ya da kaynağı
   yazılır. Ders kitabı örneği ile ölçüm ayrışıyorsa ekrana ikisini de kapsayan
   ifade yazılır (örn. "yaklaşık %1").
2. **Şematik olan şematik diye not edilir.** Animasyon bir mekanizma iddia
   etmiyorsa bu bölüm dosyasında yazar.
3. **Şekiller bize ait.** Kitaplardaki şekil kopyalanmaz; 3B sahne sıfırdan çizilir.
4. **İş verisi girmez.** Firma, müşteri, parça, parti, rapor numarası, gerçek
   ölçüm, gerçek parça fotoğrafı, yayımlanmamış tez/makale sonucu ve patent
   içeriği bu sayfada kullanılmaz. Konular genel ders kitabı bilgisiyle anlatılır.
5. **Yerleşim:** yazı ve kafes 250–1460 px bandında; alt 460 px Reels arayüzüne ayrılır.

## Kaynaklar

- Callister & Rethwisch, *Malzeme Bilimi ve Mühendisliği* (bölüm numaraları 9./10. baskıya göre)
- ASM Handbook: Cilt 1 (demir ve çelikler), 2 (demir dışı), 3 (faz diyagramları),
  4 (ısıl işlem), 8 (mekanik testler), 9 (metalografi), 10 (karakterizasyon),
  11 (hasar analizi), 12 (fraktografi), 15 (döküm), 19 (yorulma ve kırılma)
- Dieter, *Mechanical Metallurgy*; Hull & Bacon, *Introduction to Dislocations*

Atıflar bölüm/cilt düzeyindedir. Yayından önce sayfa numarası eldeki baskıdan doğrulanır.

## Müfredat

| # | Konu | Kanca | Kaynak |
|---|---|---|---|
| **A. Temel** | | | |
| 01 | Demirde HMK → YMK | Isıtınca küçülen metal | Callister 3, 9; ASM 3 |
| 02 | Dislokasyon | Metal neden eğilir, cam neden kırılır? | Callister 4, 7 |
| 03 | Kayma sistemleri (YMK, HMK, SDH) | Alüminyum folyo olur, magnezyum çatlar | Callister 7 |
| 04 | Tane sınırı ve Hall–Petch | Küçük tane, güçlü metal | Callister 7; Dieter |
| 05 | Gerilme–gerinim eğrisi, %0,2 akma | Tek eğride bir malzemenin kimliği | Callister 6; ASM 8 |
| 06 | Boyun verme | Çubuk neden tam ortadan incelir? | Dieter; ASM 8 |
| **B. Çelik** | | | |
| 07 | Fe–C diyagramı | Çeliğin haritası | Callister 9; ASM 3 |
| 08 | Perlit ve martenzit | Aynı çelik, iki soğutma, iki sertlik | Callister 10 |
| 09 | Su verme ve temperleme | Sertleştir, sonra neden yumuşat? | Callister 10, 11; ASM 4 |
| 10 | Sertleşebilirlik ve bor | Milyonda 20 bor çeliği nasıl değiştirir? | Callister 11; ASM 1, 4 |
| 11 | Dekarbürizasyon | Yüzeyi yumuşayan çelik | ASM 4 |
| 12 | İnklüzyonlar | Çeliğin içindeki yabancılar | ASM 1, 9 |
| **C. Alüminyum ve döküm** | | | |
| 13 | Al–Si ötektiği ve modifikasyon | İğneden lifçiğe: bir tutam stronsiyum | ASM 2, 15 |
| 14 | Dendrit ve SDAS | Metal nasıl donar? | Callister 9; ASM 15 |
| 15 | T6 ve çökelme sertleşmesi | Fırında bekleyince sertleşen alüminyum | Callister 11; ASM 4 |
| 16 | Gözenek ve hidrojen | Dökümdeki baloncuk nereden gelir? | ASM 15 |
| 17 | Yeniden kristalleşme | Dövülen metal kendini nasıl yeniler? | Callister 7 |
| 18 | Dökme demirde grafit şekli | Lamel mi küre mi? | Callister 11; ASM 1 |
| **D. Kırılma** | | | |
| 19 | Sünek kırılma | Kap ve koni | Callister 8; ASM 12 |
| 20 | Gevrek kırılma | Parlak yüzey kötü haberdir | Callister 8; ASM 12 |
| 21 | Yorulma: plaj izleri ve striasyon | Kırık yüzeyi nasıl okunur? | Callister 8; ASM 11, 12, 19 |
| 22 | Gerilme yığılması | Keskin köşe neden düşmandır? | Callister 8; ASM 19 |
| 23 | Sünek–gevrek geçiş | Soğukta cam gibi kırılan çelik | Callister 8 |
| 24 | Hidrojen gevrekliği | En küçük atom, en sinsi hasar | ASM 11 |
| **E. Karakterizasyon** | | | |
| 25 | XRD ve Bragg yasası | Atom düzlemleri nasıl ölçülür? | Callister 3; ASM 10 |
| 26 | SEM ve EDS | Elektronla bakmak | ASM 10 |
| 27 | DSC | Erimeyi ısıyla dinlemek | ASM 10 |
| 28 | Brinell ve Vickers | Bir izden dayanım okumak | Callister 6; ASM 8 |
| 29 | Tane boyutu ölçümü | Taneleri saymak | ASTM E112; ASM 9 |

## Bölüm 01 · gönderi metni

**Isıtınca küçülen metal 🔥**

Demir 912 °C'ye kadar her metal gibi genleşir. Tam o sıcaklıkta atomları yeniden
dizilir: hacim merkezli kübik (HMK) kafes, yüzey merkezli kübik (YMK) kafese
döner. YMK daha sıkı bir dizilimdir (doluluk 0,68 → 0,74), bu yüzden demir
ısınırken yaklaşık %1 küçülür. Dilatometre eğrisindeki basamak budur.

Önemi: YMK demir (ostenit) %2,14'e kadar karbon çözer, HMK demir (ferrit) en çok
%0,022. Çeliğe su verme bu yüzden ostenitten başlar.

Not: Doluluk oranları sabit yarıçaplı küre modeline göredir. Gerçekte YMK'de
atomlar arası mesafe biraz büyür, bu yüzden küçülme %8 değil yaklaşık %1'dir.
Animasyondaki atom geçişi şematiktir.

Kaynak: Callister & Rethwisch, Malzeme Bilimi ve Mühendisliği, Bölüm 3 ve 9 ·
ASM Handbook, Cilt 3

#malzemebilimi #metalurji #çelik #kristalyapı #mühendislik

## Bölüm 02 · gönderi metni

**Metal eğilir, cam kırılır. Neden? 🔩**

Kusursuz bir kristali kaydırmak için bir düzlemdeki bütün bağları aynı anda
koparmak gerekirdi. Bu hesap, ölçülen dayanımın yüzlerce katını verir. Gerçek
metalde ise fazladan yarım bir atom düzlemi vardır: kenar dislokasyonu (⊥).
Kuvvet gelince bağlar tek tek kopup yeniden kurulur ve kusur adım adım ilerler.
Atomlar yerinde kalır, ilerleyen kusurdur. Yüzeye varınca geriye bir atomluk
basamak kalır: kalıcı şekil değişimi bu basamakların toplamıdır.

Camda düzenli atom düzlemi olmadığı için dislokasyon kayamaz; cam eğilmez, çatlar.

Not: Kafes anlaşılır olsun diye basit kübik çizildi; gerçek metaller YMK, HMK
ya da SDH yapıdadır. Cam da tek tür atomlu düzensiz bir ağ olarak şematik çizildi.

Kaynak: Callister & Rethwisch, Malzeme Bilimi ve Mühendisliği, Bölüm 4, 7 ve 12 ·
Dieter, Mechanical Metallurgy · Hull & Bacon, Introduction to Dislocations

#malzemebilimi #metalurji #dislokasyon #mühendislik #kristal
