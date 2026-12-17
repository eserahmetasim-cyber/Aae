# videos/ — gerçek çekim buraya

Bu dizine koyduğun her video, derslerde **gerçek çekim** olarak
kullanılabilir. İki yol var:

## 1. Dersin tamamı gerçek çekim
Ders dosyasına yaz:

```yaml
kaynak: videos/surus.mp4
baslangic: 12        # klibin kaçıncı saniyesinden başlasın
```

Bu zaten çalışıyordu, yeni bir şey değil.

## 2. Karma kurgu — gerçek çekim + 3B sahne kesmeli (YENİ)
Ders dosyasında `sahne:` kalır, yanına `cekimler:` eklenir:

```yaml
sahne: banket
baslangic: 0          # karma kurguda 0 olmak ZORUNDA
cekimler:
  - t: 0              # dersin zaman çizgisinde nerede başlıyor
    sure: 4           # kaç saniye sürüyor
    dosya: videos/viraj.mp4
    basla: 23.5       # klibin kaçıncı saniyesinden alınacak
    kirp: merkez      # merkez | ust | alt (16:9 → 9:16 kırpması)
    kunye: "Kendi çekimim · 2026"
  - t: 45
    sure: 6
    dosya: videos/kapanis.mp4
    basla: 4.0
    kunye: "Kendi çekimim · 2026"
```

Listede olmayan her an 3B sahneden gelir. `scripts/kurgu.py` bunu
tek bir kaynak videoda birleştirir, `make_training_video.sh`
kaplamaları onun üstüne basar.

## Değişmeyen üç kural

1. **Ses her zaman 3B sahneden gelir.** Klibin kendi sesi
   kullanılmaz: kesme anında motor sesi kesilirdi ve stok klibin
   ses pistinin lisansı ayrı bir mesele.
2. **Her gerçek klibin künyesi ekrana basılır** (`kunye:`), 3B
   sahnenin rozetiyle aynı banda. Bu seri kaynağını gösterir;
   görüntünün kaynağı da kaynaktır.
3. **Gerçek klibe de sinema katmanı uygulanır** (grain, vinyet,
   hafif renk sıcaklığı), yoksa kesme yerinde iki ayrı film
   izleniyormuş gibi oluyor.

## Ölçüm

```
python3 scripts/olcum/kurgu_olc.py <karma.mp4> <sahne.mp4>
```

Dört şeyi ölçer: çekim anlarında kare 3B'den farklı mı, sahne
anlarında aynı mı (kesmeler zaman çizgisini kaydırmamış), ses 3B
sahneden mi geliyor, ölçüler doğru mu. Her kontrolün yanında
"bu kontrol bozuk girdide ötüyor mu" sınaması var.

## Biçim

Ne olursa olsun çalışır — kurgu.py 1080x1920 / 30 fps'e kendisi
çevirir. Ama kırpma kaybı için: dikey (9:16) çekim en iyisi,
yatay (16:9) çekimde kenarlar gider. Kask kamerası ve gidon
kamerası iyi sonuç veriyor.
