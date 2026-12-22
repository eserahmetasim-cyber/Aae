# Ders konusu önerileri — panelin okuduğu akış

AAE'nin 22 Aralık kuralı: **yeni ders konuları önce panelde onaylanır,
video üretimi ondan sonra başlar.**

## Neden burada duruyor

Panel AAE'nin bilgisayarında çalışıyor. Üretim bulut oturumunda yapılıyor
ve **bulut oturumu panele yazamıyor** — mesaj köprüsü 401 veriyor, doğrudan
yol cihaz izni istiyor. Denendi, olmadı.

Ama iki taraf da aynı depoyu görüyor. O yüzden öneriler buraya, makine
okunur biçimde yazılıyor; panel burayı okuyor. **Depo, bulut oturumu ile
AAE'nin bilgisayarı arasındaki ortak kanaldır.**

## Panelin okuyacağı dosya

    content/oneriler/index.json

`scripts/oneri.py` üretir. Alanları:

| alan | ne |
|---|---|
| `oneri_no` | ders numarası olacak sayı |
| `baslik`, `alt_baslik` | ekranda görünecek başlık |
| `kanca` | ilk cümle |
| `ozet` | konunun tamamı: ne ölçülüyor, hangi sayı çıkıyor |
| `kaynak.tur` | "kendi içinde kapalı geometri" / "dış kaynak" |
| `kaynak.kitap_sayfa` | kitap sayfası; **yoksa `null`** |
| `kaynak.aciklama` | sayfa yoksa SEBEBİ — zorunlu alan |
| `onerilen_tarih` | önerilen yayın günü |
| `durum` | `bekliyor` · `onaylandi` · `reddedildi` |
| `cakisma_taramasi` | dış yayınlara ve 39 derse karşı tarama sonucu |

## Onay nasıl veriliyor

Panelden onaylayınca o önerinin YAML'ında `durum: onaylandi` olur.
Üretim tarafı yalnız **onaylandi** olanları alır; `bekliyor` duran bir
öneriye el sürmez.

`kaynak.aciklama` neden zorunlu: kitap sayfasını boş bırakmak
"kaynak vermeyi unuttum" ile "bu derse kaynak gerekmiyor"u ayırt
edilemez kılıyor. AAE panelde tam bu farkı görebilmeli.

## Komutlar

    python3 scripts/oneri.py     # doğrula + index.json'u üret (0 temiz, 1 hata)

Hata varsa index **yeniden üretilmez**: yarım bir dizin, panele eksik
öneri göstermekten iyidir.
