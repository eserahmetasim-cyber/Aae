# AAE · Eğitim Videosu Kuralları

Bu başlık **motosiklet eğitim içeriği video üretimi**. Her ders tek bir dosyadan
(`content/dersler/*.yml`) sürülür; render ve yayın bu kurallara uyar.

## Format
- **1080×1920** dikey (Reels / Shorts), `yuv420p`, H.264 + AAC, `+faststart` (moov başta).
- Süre: **60 sn varsayılan**, üst sınır 90 sn. Instagram Reels ≤ 300 MB, Stories ≤ 100 MB.
- Kare hızı kaynaktan korunur (Instagram 23–60 fps ister).

## Marka
| | |
|---|---|
| Kanal | `aaemotovlog` · `@aae_motorcycle` |
| Seri adı | `MOTOSİKLET YOL OKULU` (üst bantta, turuncu) |
| Turuncu | `#FF5A1F` — vurgular, seri adı, ders numarası |
| Krem | `#F5F0E8` — ana metin |
| Zemin | `#07090E` — açılış/kapanış kartı, bantlar |
| Font | DejaVu Sans Bold (Türkçe karakterler tam) |

## Anlatım düzeni (her ders)
1. **Açılış kartı** (0–2.6 sn): seri adı + ders no + başlık + alt başlık.
2. **Gövde:** ham çekim üzerinde üst bant (ders no + başlık) ve alt bant (`@aae_motorcycle`).
3. **Adımlar:** ekranda zamanlı geçen 3–6 madde (`adimlar:` listesi). Eğitim içeriğinin özü bu.
4. **Kapanış** (son 3 sn): tek cümle çıkarım + takip çağrısı.

## Ses
- Son miks **-14 LUFS**'a normalize edilir (platformların normalize ettiği hedef),
  tepe -1.5 dBTP. Daha kısık bırakırsan platform sesi yükseltirken gürültüyü de yükseltir.
- **Ses hedefi −18 LUFS, ve `muzik_ses` TEK BAŞINA İŞE YARAMAZ.**
  Zincir `volume=${muzik_ses} … loudnorm=I=${HEDEF_LUFS}` şeklinde: loudnorm
  miksi hedefe **geri çıkarır**. Ölçüldü — `muzik_ses` 0,36 / 0,18 / 0,05
  üçü de −14,1 LUFS veriyor, yani 17 dB'lik bir kısma hiç duyulmuyor.
  `muzik_ses` yalnızca **motor/müzik oranını** kurar; toplam seviye
  `HEDEF_LUFS` ile ayarlanır. Platformlar sesi yukarı çıkarmaz, sadece
  aşağı indirir — daha sessiz teslim edersen öyle çalar. AAE 16.11'de
  "biraz daha kıs" dedi, hedef −14'ten −18'e çekildi.
  Hazır videoyu yeniden render etmeye gerek yok: `-c:v copy -af volume=-4dB`
  görüntüye dokunmadan sesi düşürür (doğrulandı: aynı codec, aynı kare sayısı).
- **Motorun gerçek sesi çok geride kalır** (`kaynak_ses`, varsayılan 0.035), müzik
  üstte (`muzik_ses`, varsayılan 0.36). Oranı sen kurarsın, toplam seviyeyi render oturtur.
- Kaynakta ses yoksa sessiz ses kanalı eklenir — platformlar ses kanalı bekler.
- **Müzik telifi:** yalnızca `scripts/muzik_uret.py` ile üretilmiş parçalar ya da
  hakkı net şekilde temizlenmiş müzik kullanılır. Hazır parça indirip koyma —
  YouTube ve Instagram'da ayrı ayrı iddia yersin.

## Sahne
- Uygun ham çekim yoksa arka plan `sahne:` ile çizilir (`fren` / `viraj`),
  varsayılan **3 boyutlu** (`boyut: 3`).
- **Sahnedeki durum, o anda ekranda yazan adımla aynı şeyi anlatmalı.**
  Viraj sahnesinde `sahne_fazlari` ile hizalanır; aksi halde animasyon
  "KAPANIYOR" derken yazı "açılıyor" diyebiliyor.
- **İçerik 300–1300 px bandında durur.** Üstte ders bandı, altta adım
  kutuları var. Alt sınır TAHMİN DEĞİL, ölçüldü: adım kutusunun alt kenarı
  `1920 − 140 (alt bant) − 320 (Reels rezervi) = 1460`, üst kenarı ise
  `1460 − satır × punto × 1,3 − 22 (kutu payı)`. İki satırlık adım
  yazılarında bu 1302–1326 arasında çıkıyor, yani **1300 güvenli sınır**.
  Kadraj bu sayılarla KURULUR, gözle değil: önce metre/piksel ölçeği
  (`k = F/D`) seçilir, sonra kameranın yüksekliği `yer çizgisi = 960 + k·göz`
  denkleminden çözülür. Ders 22'de bu yapılmadığı için motosikletin önü
  kadrajdan taşmış ve ön aks işareti hiç görünmemişti.
- **Motosiklet AAE'nin kendi motorudur.** Tüm 3B sahneler
  `assets/adv_motor/adv_motor_ucgen.npz` içindeki onaylı adventure modeli
  (~7300 üçgen, KASKAFA oturumunda Blender'da kuruldu, 14 Kas 2026'da
  onaylandı) `scripts/adv_motor.py` üzerinden kullanır. `sahne3b.motosiklet`
  artık bu modülün önüne geçen ince bir sarmaldır. Elle kurulmuş eski
  yaklaşık motor `sahne3b._motosiklet_yaklasik` adıyla sadece referans olarak
  durur; **hiçbir sahnede kullanılmaz**. Model ölçüleri: aks arası 1.47 m,
  ön teker r=0.345, arka r=0.322, sürücünün kaskı y=1.83, arka sele y=1.00
  (z = −0.85…−0.55). Sahneye yeni figür eklenecekse bu ölçülere bakılır —
  yolcu bir kez eski motorun ölçüleriyle kurulup bagajın içinde oturmuştu.
  Marka logosu ve model numarası yok.
- **Motosiklet orta çizginin üzerinde gitmez**, sağ şeritte durur. Viraj sahnesinde
  şerit içi konum virajla değişir: sola dönen virajda şeridin sağına, sağa dönende
  soluna kayar — görüşü açan gerçek sürüş tekniği budur.
- **Yatış yönü dönüş yönüyle aynıdır.** 3B motorda `yatis > 0` = SOLA yatış
  (`uc_boyut` yuvarlanma ekseninde ölçülüp kareyle doğrulandı). Sola dönen
  sahnede yatış pozitif, sağa dönende negatif olmalı; HUD'daki "MOTOSİKLET
  SOLA/SAĞA" etiketi de bu işaretten türetilir. Kontra sahnesinde kamera
  motorun **arkasında** durur: önden bakan kamerada sola yatış ekranın sağına
  düşüyor ve yazıyla çelişiyormuş gibi okunuyor.
- **İSTİSNA — yan rüzgâr.** Aşağıdaki "yatan motosikletin yolu da bükülür"
  kuralının tek istisnası yan rüzgârdır (`ruzgar` sahnesi, Ders 21). Orada
  yatış bir dönüş üretmez; rüzgârın yan kuvvetini dengeler. Motosiklet
  **yatık hâlde düz gider** ve bu doğrudur. Gereken yan kuvvet `tan(yatış)`
  kadardır (10° → ağırlığın %18'i). Sahneyi "düzeltip" yolu büktürme.
- **Yatan motosikletin yolu da bükülür.** Yatış varsa yol düz kalamaz; dönüş
  yarıçapı fizikten gelir (`R = v² / (g · tan λ)`) ve yol yatışla aynı yöne
  kıvrılır. Sabit hız seçilirken kadraj gözetilir: çok düşük hız virajı öyle
  sertleştirir ki yol birkaç metrede kadrajdan çıkar.
- **Motosiklet şeritten taşmaz.** "Dışarı taşıyor" gibi hata anlatan fazlarda
  bile kenar çizgisine yanaşılır, çizgi geçilmez — hatayı şerit içinde göster.
- **Kask kapalı (full face) kasktır, küre değil.** Kafa kalıbı "ara oval":
  önden arkaya yanlardan uzun, arkadan bakışta daireden dar ve yüksek. Arkadan
  dört şey okunmalı — yukarı daralan kabuk, tepeye yakın spoiler, altında egzoz
  delikleri, en altta ense rulosu. Önde çene barı öne taşar, vizör açıklığı
  gözleri kapsar.
- **Sürücünün kaskında AAE yazar.** Yazı arkaya ve iki yana, kabuk yüzeyine
  sarılarak konur; düz düzlemde bırakılırsa kaskın siluetinden taşıyor.
  Teğet düzlemin sağ ekseni `cross(bakış, yukarı)` — ters sırada yazı aynalanır.
  Kabuğa oturan koyu yamalar (havalandırma ağzı, vizör çerçevesi) kabuğun
  **dışında** durmalı; içeride bırakılınca ressam sıralaması onları siluet
  kenarına taşıyor.
- **Viraj sahnesi kapalı daire değil.** Yol üç parçalı: düz giriş, yay, düz
  çıkış. "Gazı kademeli aç" adımında viraj biter ve yol düzleşir; motosiklet
  teğet noktasına varmadan doğrulmaya başlar — yol düzken yatık duramaz.
- Kayboluş noktası elle kaydırılmaz; bakış çizgisinin virajın iç yamacını nerede
  kestiğinden **hesaplanır**. Yamaç sahnede sabit durur, ileri geri yürümez.
- Kamera açısı `kamera:` ile seçilir (`yan` / `kask` / `takip` / `degisken`).
- `gunduz: true` uzağı okunur kılar; gece sahnede sis yakında başlar.
- Dışarıdan görüntü alınmaz. Stok klip kullanılacaksa lisansı ticari kullanıma
  ve her iki platforma açık olmalı.

## Kalite (30.11'den sonraki dersler)

AAE 30.11'de yayını günde bire düşürdü ve gerekçesini söyledi: daha
gerçekçi, daha kaliteli içerik. Kazanılan zaman şuraya harcanıyor.

- **Her 3B sahnede GÖLGE var.** `sahne3b.golge(s, x, z, zemin=...)`.
  Bu çizicide gölge haritası yok; yüzeyler yalnız Lambert + sis ile
  boyanıyor, o yüzden gölgesiz motosiklet yerin ÜSTÜNDE duruyormuş gibi
  görünüyordu. Eklenen şey gerçek bir izdüşüm değil: ışık yönüne göre
  kaydırılmış ve uzatılmış bir elips. Kaydırma ışığın kendisinden
  hesaplanıyor (`uc_boyut.ISIK`), elle verilmiyor.
- **Render'dan ÖNCE iki bağımsız denetim.** Kontak föyü çıkınca iki alt
  ajan paralel koşar:
  1. **Türev denetçisi** — dersin varsayımlarını alır, sayıları KENDİ
     türetir, sonra iddia edilenlerle karşılaştırır. Önce türetmesi,
     sonra karşılaştırması istenir; aksi hâlde onay yanlılığı olur.
  2. **Kadraj denetçisi** — kontak föyüne bakar, üst üste binme, taşma,
     okunaksızlık, kesilme arar. "Bulmak için zorlama" diye yazılır.
  Gerekçe: 17, 19, 20, 21, 22, 24, 25, 26, 27'de yerleşim çakışması
  çıktı ve hepsini ben kendi işimi denetleyerek buldum — geç ve pahalı.
  Bağımsız göz daha ucuz.
- **`sahne3b.py`'ye her dokunuşta `scripts/sahne_denetim.py` koşar.**
  Her sahneden bir kare üretmeyi dener (~30 sn, 28 sahne). Sebebi:
  19 Kasım'da ders 12'nin faz bloğu, ders 13 yazılırken kazara silindi
  ve hata **13 gün sessizce bekledi** — kuyruk o derse gelene kadar o
  sahne hiç çalıştırılmadı. 1 Aralık'ta günlük yayın `NameError` ile
  düştü ve o günün yayını kayboldu. Tek kare üretmek bu sınıfın
  tamamını yakalıyor: eksik ad, bozuk imza, kırık veri.
  İş akışında da var ama koşuyu **düşürmüyor**: bozuk sahne bugünkü
  ders değilse diğer dersler yayınlanmaya devam etmeli.
- **Bir ifade düzeltilince HER YERDE düzeltilir.** Bir denetçi bir
  sözcüğü yanlış bulduğunda o sözcük genelde dört yerde birden durur:
  rozet, alt başlık, ADIM YAZISI ve ders metni. Ders 27'de "gereken boş
  yol"u rozette düzeltip adım yazısında bıraktım; ders 28'de "iki katı
  hız"ı rozette düzeltip adım yazısında bıraktım. İkisi de render'dan
  sonra kontak föyünde çıktı ve ikisi de yeniden render'a mal oldu.
  Düzeltmeden sonra `grep` ile YAML'in tamamı taranır.
- **Bulgular kayda geçer.** Denetçi haklıysa düzeltilir; haksızsa neden
  haksız olduğu yazılır, yoksa aynı yanlış alarm geri gelir.

## İsimlendirme
```
output/YYYY-MM-DD_ders<NN>_<slug>_v<N>.mp4
örn. 2026-10-03_ders01_acil-fren_v1.mp4
```

## Geriye dönük üretim yok
- **Biten ders bitmiştir.** Format, yerleşim, müzik ya da sahne değişikliği
  yapıldığında onaylı kütüphanedeki eski dersler yeniden üretilmez; değişiklik
  yalnızca o günden sonra üretilen derslere uygulanır.
- Sebep: altı dersi yeniden üretmek bir saat sürüyor ve her küçük düzeltmede
  bunu yapmak üretimi durduruyor. Seride ufak biçim farkları olması, yeni ders
  çıkmamasından iyidir.
- İstisna: derste **yanlış bilgi** ya da yayını engelleyecek teknik bir kusur
  varsa o ders tek başına yeniden üretilir. Estetik fark bu kapsamda değil.
- Eski bir dersi yine de yenilemek gerekirse bu açıkça istenir.

## Yayın kuralları
- **YouTube:** varsayılan `private`. Başlık/açıklamaya `#Shorts` otomatik eklenir.
  Herkese açmak ayrı ve bilinçli bir adım.
- **Instagram:** yayınlanan Reel **anında herkese açıktır** — geri alınamaz.
  `egitim-videosu` iş akışında Instagram **hiçbir zaman kendiliğinden çalışmaz**;
  her seferinde elle seçilir (`yayin: instagram` veya `hepsi`).
- **Yayın saati cron'a değil, YouTube'un `publishAt`'ine bağlıdır.**
  GitHub cron bir saat garantisi vermez: 17 Kas'ta `0 6 * * *` slotu
  **15:21 UTC**'de çalıştı — 9 saat 21 dakika gecikme. Dakikayı saat
  başından kaydırmak bu büyüklükte bir gecikmeyi çözmez. Çözüm: video
  **private** yüklenir ve `status.publishAt` ile bir sonraki yayın saatine
  programlanır; CI ne zaman koşarsa koşsun video tam o saatte kendiliğinden
  açılır. YouTube `publishAt`'i yalnızca `privacyStatus=private` ile kabul
  eder; istenen gizlilik public olsa bile zamanlı yayında private'a çekilir.
- **Günde BİR ders: 10:00 (İstanbul).** AAE 30.11'de tek yayına döndü.
  Geçmiş: 09:00 tek (16.11) → 10:00+14:00 ikili (19.11) → yine tek (30.11).
  Sebep üretim hızı: ders başına ~45 dakika (render dahil), ikili yayın
  kuyruğu 8 Aralık'ta boşaltıyordu. Tek cron: `20 4 * * *` → 10:00.
  Saatler tek yerde: `yayin_sirasi.GUNLUK_SAATLER`.
  **Çalışma saati yayın saati değildir:** cron hedeften 2 saat 40 dakika
  önce başlatılıyor ki gecikmeye pay kalsın. Pay yetmezse (çalışma hedef
  saatten sonra başlarsa) `sonraki_saat()` ertesi güne kaydırır — ders
  atlanmaz, yalnızca bir gün geriye düşer. Slot sabitlenmiştir; "ilk uygun
  slotu seç" mantığı iki çalışma birbirine yaklaşırsa aynı saate iki video
  koyabilirdi. Saatler tek yerde: `yayin_sirasi.GUNLUK_SAATLER`.
- **7 GÜN TUZAĞI — hattın en kırılgan noktası.** Google Cloud'daki OAuth
  izin ekranının "Publishing status" değeri **"Testing"** kalırsa Google
  refresh token'ı **7 gün sonra iptal ediyor** ve yayın hattı sessizce
  ölüyor. "In production" olmak zorunda. Erken yakalamak için
  `publish_youtube.py` artık jetonu **sınıyor**: `--kuru` çalıştırma bile
  `refresh_token → access_token` takası yapıyor (YouTube'a hiçbir şey
  yazmaz) ve jeton ölmüşse `invalid_grant`'i yakalayıp ne yapılacağını
  adım adım yazıyor. Gerçek yüklemede de bu sınama **yüklemeden önce**
  koşuyor, yani hata 17 dakikalık render'ın sonunda değil başında çıkıyor.
  Jeton yenilendiğinde `YT_REFRESH_TOKEN` secret'i de güncellenmeli;
  eski jeton geri gelmez.
- **Google Cloud'da YouTube Data API v3 ETKİN olmalı.** OAuth'un çalışması
  yetmiyor: 21.11'de iki zamanlanmış çalışma da jeton geçerliyken, video
  render edilmişken `accessNotConfigured` ile düştü — API projede açık
  değildi. `publish_youtube.py` artık bunu **kuru çalıştırmada** yakalıyor
  (`apiyi_dogrula`, tek ucuz okuma isteği) ve hatayı ham `HttpError`
  yerine açılış bağlantısıyla birlikte yazıyor. Kuralın genel hâli:
  **yayın hattının her ön koşulu kuru çalıştırmada sınanabilmeli**;
  sınanamayan bir koşul, ilk gerçek yayında patlar.
- **Kuyruk tükenmeden önce uyarır.** Ders bitince `gunluk-yayin.yml`
  hata VERMEZ (ders bitmesi arıza değil) — ama o yüzden de kimse fark
  etmez ve yayın sessizce durur. İş akışı artık her koşuda kuyruk
  derinliğini basıyor (`yayin_sirasi.py --kalan`) ve **6 derse düşünce
  `::warning::`** veriyor: günde iki yayınla ~3 gün, yeni ders üretmeye
  yetecek ön bilgi. Kuyruk tamamen boşaldığında da `::notice::` değil
  `::warning::`. Genel kural: **sessizce duran bir hat, hata veren bir
  hattan kötüdür.**
- **Oturumlar arası koordinasyon `content/oturumlar.yml` üzerinden yürür.**
  Altı oturum aynı kanala çalışıyor ve birbirlerini göremiyor — bu oturum
  `list_sessions`'ta altıdan yalnızca ikisini görebiliyor, yani oturum mesajı
  güvenilir bir kanal değil. Kim ne yapar, hangi platformun sahibi kim, kim
  neye dokunmaz: hepsi o defterde. **Bir platformun tek sahibi vardır.**
  Denetim `python3 scripts/sistem_kontrol.py` (0 temiz · 1 uyarı · 2 çakışma);
  günlük yayın iş akışı bu denetimden geçmeden yayın yapmaz.
- **İki platform iki ayrı kuyruktur.** `yayin_sirasi.py --platform youtube|instagram`.
  Kuyruk eskiden platformdan habersizdi: Instagram oturumu bir dersi
  kaydettiği anda YouTube iş akışı o dersi atlıyor ve ders YouTube'a hiç
  gitmiyordu.
- **Günlük yayın bu kuralın bilinçli istisnasıdır — ama yalnızca YouTube için.**
  `gunluk-yayin` iş akışı her gün 10:00'da (İstanbul) sıradaki dersi
  YouTube'a `public` olarak yayınlar. **Instagram zamanlanmış çalışmada
  KAPALIDIR**: AAE 16.11'de Instagram'ı başka bir oturumun her gün Instagram
  Business Suite üzerinden elle planladığını bildirdi; iş akışı da atsaydı aynı
  ders kanalda iki kez çıkardı ve Reel geri alınamaz. Elle çalıştırmada
  (`workflow_dispatch`) Instagram açılır kutudan seçilebilir. Tek freni Secret'ların varlığıdır: Secret yoksa o platform
  atlanır ve ders sırada kalır. Durdurmak için iş akışını GitHub Actions'tan
  devre dışı bırak ya da ilgili Secret'ı sil.
- Sıra `content/yayin_kaydi.json` içinde tutulur ve her yayından sonra depoya
  geri yazılır. "En küçük numaralı ders" mantığı her gün aynı videoyu yayınlardı.
- Elle yüklerken: önce YouTube'a private yükle, videoyu orada izle, sonra
  Instagram'a gönder.
- Caption ≤ 2200 karakter, ≤ 30 etiket, ≤ 20 `@` anma.

## Sırlar
Kod içine **hiçbir** anahtar yazılmaz. Hepsi GitHub Secrets:
`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `IG_USER_ID`, `IG_ACCESS_TOKEN`.
`client_secret.json`, `.env` ve token dosyaları `.gitignore`'da.

## Büyük dosyalar
`videos/` altındaki ham çekim **Git LFS** ile takip edilir (`.gitattributes`).
GitHub web yüklemesi 25 MB, normal `git push` 100 MB sınırlıdır.
