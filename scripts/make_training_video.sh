#!/usr/bin/env bash
#
# make_training_video.sh
# -------------------------------------------------------------------
# Bir ders dosyasindan (content/dersler/*.yml) AAE egitim videosu render eder.
# Cikti: 1080x1920 dikey, acilis karti + ust/alt bant + zamanli adimlar +
# kapanis karti. Kurallar: KURALLAR.md
#
# Kullanim:
#   ./scripts/make_training_video.sh                       # ilk dersi render et
#   ./scripts/make_training_video.sh content/dersler/01-acil-fren.yml
#   ./scripts/make_training_video.sh <ders.yml> <cikti.mp4>
#
# Ortam degiskenleri:
#   FONT       .ttf font yolu (otomatik bulunur)
#   INTRO      acilis karti suresi sn (varsayilan 2.6)
#   OUTRO      kapanis karti suresi sn (varsayilan 3)
#   KAYNAK     ders dosyasindaki kaynagi gecersiz kilar
# -------------------------------------------------------------------
set -euo pipefail

TURUNCU="0xFF5A1F"
KREM="0xF5F0E8"
ZEMIN="0x07090E"
INTRO="${INTRO:-2.6}"
OUTRO="${OUTRO:-3}"
# Platformlar sesi ~-14 LUFS'a normalize eder ve YUKARI CIKARMAZLAR: daha
# sessiz teslim edersen oyle calar. Bu videolarda konusma yok, ses tamamen
# muzik; AAE 16.11'de "biraz daha kis" dedi, hedef -18'e cekildi (4 dB).
#
# DIKKAT - muzik_ses TEK BASINA ISE YARAMAZ:
# zincir [1:a]volume=${MUZIK_SES},...,loudnorm=I=${HEDEF_LUFS} seklinde.
# Loudnorm miksi hedefe GERI CIKARIR. Olculdu: muzik_ses 0,36 / 0,18 / 0,05
# ucu de -14,1 LUFS veriyor, yani 17 dB'lik kisma hic duyulmuyor.
# muzik_ses yalnizca MOTOR/MUZIK ORANINI kurar; toplam seviye buradan.
HEDEF_LUFS="${HEDEF_LUFS:--18}"
# LRA = izin verilen yuksek-alcak farki. 11 ile baslamistik; AAE 13 Aralik'ta
# "rahatsiz etmesin" deyince olctuk (scripts/olcum/olcmuzik.py): muzigin kendi
# nefes bolumu final mikste 3 dB geri geliyordu, cunku LRA=11 onu yukari
# cekiyordu. Ayni parca LRA=11 ile RMS std 3,7 dB, LRA=16 ile 4,2 dB.
# Burada kisilan sey konusma degil (bu videolarda konusma yok), bilerek
# yazilmis sessizlik.
#
# DUZELTME: ilk yazdigimda "kaynak: '' oldugu icin motor sesi yok" demistim,
# YANLIS. YAML'deki kaynak bos ama sahne3b.py videoyu motor sesiyle birlikte
# uretiyor (sahne_uret.motor_sesi), yani SES_VAR=1 ve amix dali calisiyor.
# Motor sesi olculdu: %88'i 20-120 Hz, RMS std 1,5 dB - sabit bir sub-bass
# ugultusu. kaynak_ses 0,035'te muzigin nefes bolumunu dolduruyor ve final
# mikste dinamigi 4,1'den 3,6'ya dusuruyor. Olcum (ders 30, ayni zincir):
#   motor 0,035 -> 3,6 · 0,020 -> 3,9 · 0,012 -> 4,1 · 0,000 -> 4,1
LRA="${LRA:-16}"
LOUDNORM="loudnorm=I=${HEDEF_LUFS}:TP=-1.5:LRA=${LRA}"

command -v ffmpeg >/dev/null 2>&1 || { echo "HATA: ffmpeg yok (sudo apt install ffmpeg)." >&2; exit 1; }
command -v jq     >/dev/null 2>&1 || { echo "HATA: jq yok (sudo apt install jq)." >&2; exit 1; }

DERS="${1:-}"
if [[ -z "${DERS}" ]]; then
  DERS="$(python3 scripts/lesson.py --ilk)"
fi
[[ -f "${DERS}" ]] || { echo "HATA: ders dosyasi yok: ${DERS}" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "${TMP}"' EXIT

# Ders dosyasi dogrulanir, drawtext metinleri yazilir, punto plani alinir.
python3 scripts/lesson.py "${DERS}" --metinler "${TMP}/m" > "${TMP}/plan.json"
j() { jq -r "$1" "${TMP}/plan.json"; }

KAYNAK="${KAYNAK:-$(j '.ders.kaynak')}"
CIKTI="${2:-$(j '.ders.cikti')}"
SURE="$(j '.ders.sure')"
MUZIK="$(j '.ders.muzik')"
MUZIK_SES="$(j '.ders.muzik_ses')"
BASLANGIC="$(j '.ders.baslangic')"
KAYNAK_SES="$(j '.ders.kaynak_ses')"
M="${TMP}/m"

SAHNE="$(j '.ders.sahne')"
if [[ -z "${KAYNAK}" && -n "${SAHNE}" ]]; then
  # Ham cekim verilmediyse ders dosyasindaki sahne cizimle uretilir.
  # Gercek cekim koymak icin ders dosyasina 'kaynak:' yazmak yeterli.
  KAYNAK="${TMP}/sahne_${SAHNE}.mp4"
  BOYUT="$(j '.ders.boyut')"
  URETICI="scripts/sahne_uret.py"
  [[ "${BOYUT}" == "3" ]] && URETICI="scripts/sahne3b.py"
  echo ">> Sahne uretiliyor: ${SAHNE} (${BOYUT} boyutlu)"
  EK_SECENEK=()
  if [[ "${BOYUT}" == "3" ]]; then
    EK_SECENEK=(--kamera "$(j '.ders.kamera')" --gunduz "$(j '.ders.gunduz')")
  fi
  python3 "${URETICI}" --sahne "${SAHNE}" \
          --sure "$(python3 -c "print(${SURE} + ${BASLANGIC} + 2)")" \
          --fazlar "$(j '.ders.sahne_fazlari')" \
          "${EK_SECENEK[@]}" \
          --cikti "${KAYNAK}" >/dev/null

  # KARMA KURGU: ders dosyasinda 'cekimler' varsa gercek klipler
  # 3B sahnenin arasina giriyor ve kaynak o birlesik video oluyor.
  # Liste yoksa kurgu.py dosyayi oldugu gibi kopyaliyor, yani bu
  # satir cekimsiz derslerde davranisi DEGISTIRMIYOR.
  if python3 -c "import sys,yaml,io; d=yaml.safe_load(io.open(sys.argv[1],encoding='utf-8')); sys.exit(0 if d.get('cekimler') else 1)" "${DERS}"; then
    KARMA="${TMP}/karma_${SAHNE}.mp4"
    python3 scripts/kurgu.py "${DERS}" \
            --sahne-video "${KAYNAK}" --cikti "${KARMA}"
    KAYNAK="${KARMA}"
  fi
fi
if [[ -z "${KAYNAK}" || ! -f "${KAYNAK}" ]]; then
  echo "HATA: kaynak video bulunamadi: '${KAYNAK}'" >&2
  echo "      Ham cekimi videos/ icine koyun, ders dosyasinda 'kaynak:' verin" >&2
  echo "      ya da 'sahne: fren|viraj' yazip cizimle uretilmesini saglayin." >&2
  exit 1
fi

# --- Turkce karakterli bir font bul ---------------------------------------
if [[ -z "${FONT:-}" ]]; then
  for f in \
    /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf \
    /usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf \
    /System/Library/Fonts/Supplemental/Arial\ Bold.ttf \
    /usr/share/fonts/TTF/DejaVuSans-Bold.ttf ; do
    [[ -f "$f" ]] && { FONT="$f"; break; }
  done
fi
[[ -n "${FONT:-}" && -f "${FONT}" ]] || { echo "HATA: Turkce destekli font bulunamadi (fonts-dejavu-core kurun)." >&2; exit 1; }

# --- Sure: kaynak ile ders siniri hangisi kucukse ---------------------------
KAYNAK_SURE="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "${KAYNAK}" | cut -d. -f1)"
[[ -z "${KAYNAK_SURE}" || "${KAYNAK_SURE}" == "N/A" ]] && KAYNAK_SURE=0
# 'baslangic' verildiyse klibin o anindan itibaren kullanilir (uzun surus
# cekiminden konuya uyan parcayi secmek icin).
KALAN="$(python3 -c "print(max(0, int(${KAYNAK_SURE} - ${BASLANGIC})))")"
if (( KALAN == 0 )); then
  echo "HATA: 'baslangic' (${BASLANGIC}s) kaynagin suresinden (${KAYNAK_SURE}s) buyuk." >&2
  exit 1
fi
KAYNAK_SURE="${KALAN}"
SS_ARG=()
if python3 -c "import sys; sys.exit(0 if ${BASLANGIC} > 0 else 1)"; then
  SS_ARG=(-ss "${BASLANGIC}")
  echo ">> Baslangic: ${BASLANGIC}s"
fi
if (( KAYNAK_SURE > 0 && KAYNAK_SURE < SURE )); then SON="${KAYNAK_SURE}"; else SON="${SURE}"; fi
(( SON < 2 )) && { echo "HATA: kaynak video cok kisa (${KAYNAK_SURE}s)." >&2; exit 1; }
FADE_OUT=$(( SON - 1 ))
if [[ "$(j '.plan.kapanis_var')" == "true" ]]; then
  OUTRO_BAS="$(python3 -c "print(max(0, ${SON} - ${OUTRO}))")"
else
  OUTRO_BAS="${SON}"
fi
# Govde katmani (bantlar + adimlar) yalnizca acilis ve kapanis kartlari
# ARASINDA gorunur; yoksa kartlarin altindan sizip okunakligi bozuyor.
GOVDE="enable='between(t,${INTRO},${OUTRO_BAS})'"

# --- Yerlesim ---------------------------------------------------------------
P_SERI="$(j '.plan.punto_seri')"
P_UST="$(j '.plan.punto_ustbant')"
P_HANDLE="$(j '.plan.punto_handle')"
UST_SATIR="$(j '.plan.ustbant_satir')"
UST_H="$(python3 -c "print(int(104 + ${UST_SATIR} * ${P_UST} * 1.28 + 20))")"
ALT_H=140

dt() { # dt <dosya> <renk> <punto> <x> <y> [ek]
  printf "drawtext=fontfile='%s':textfile='%s/%s':fontcolor=%s:fontsize=%s:x=%s:y=%s:line_spacing=12:expansion=none%s" \
    "${FONT}" "${M}" "$1" "$2" "$3" "$4" "$5" "${6:-}"
}

VF="scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"

# ust bant
VF+=",drawbox=x=0:y=0:w=iw:h=${UST_H}:color=${ZEMIN}@0.62:t=fill:${GOVDE}"
VF+=",$(dt seri.txt    "${TURUNCU}" "${P_SERI}" 56 46  ":${GOVDE}")"
VF+=",$(dt ustbant.txt "${KREM}"    "${P_UST}"  56 104 ":${GOVDE}")"

# alt bant
VF+=",drawbox=x=0:y=ih-${ALT_H}:w=iw:h=${ALT_H}:color=${ZEMIN}@0.62:t=fill:${GOVDE}"
VF+=",$(dt handle.txt "${KREM}" "${P_HANDLE}" '(w-text_w)/2' "h-96" ":${GOVDE}")"

# zamanli adimlar
while read -r satir; do
  [[ -z "${satir}" ]] && continue
  A_DOSYA="$(jq -r '.dosya' <<<"${satir}")"
  A_T="$(jq -r '.t'      <<<"${satir}")"
  A_BIT="$(jq -r '.bitis' <<<"${satir}")"
  A_PUNTO="$(jq -r '.punto' <<<"${satir}")"
  A_SATIR="$(jq -r '.satir' <<<"${satir}")"
  # Instagram Reels altta basligi ve butonlariyla kareyi ortuyor. Kaynaklar
  # rezervi 280-672 px arasi veriyor, organik icerik icin en cok tekrar eden
  # deger ~420 px. Bosluk 320'de kutunun alti 1482'de bitiyor, yani 1500
  # cizgisinin uzerinde kaliyor. (150'de 1652'ydi ve altta kalip okunmuyordu.)
  A_Y="$(python3 -c "print(int(1920 - ${ALT_H} - 320 - ${A_SATIR} * ${A_PUNTO} * 1.3))")"
  # Adim penceresi acilis/kapanis kartlarinin disina tasmasin
  A_T="$(python3 -c "print(round(max(${A_T}, ${INTRO}), 2))")"
  A_BIT="$(python3 -c "print(round(min(${A_BIT}, ${OUTRO_BAS}), 2))")"
  if ! python3 -c "import sys; sys.exit(0 if ${A_BIT} - ${A_T} >= 0.5 else 1)"; then
    echo "   (atlandi: '${A_DOSYA}' penceresi kart disinda kalmiyor)" >&2
    continue
  fi
  VF+=",$(dt "${A_DOSYA}" "${KREM}" "${A_PUNTO}" 56 "${A_Y}" \
        ":box=1:boxcolor=${ZEMIN}@0.80:boxborderw=22:enable='between(t,${A_T},${A_BIT})'")"
done < <(jq -c '.plan.adimlar[]' "${TMP}/plan.json")

# acilis karti
VF+=",drawbox=x=0:y=0:w=iw:h=ih:color=${ZEMIN}@0.88:t=fill:enable='lt(t,${INTRO})'"
VF+=",$(dt seri.txt         "${TURUNCU}" "${P_SERI}"                    '(w-text_w)/2' 560 ":enable='lt(t,${INTRO})'")"
VF+=",$(dt intro_ders.txt   "${TURUNCU}" "$(j '.plan.punto_intro_ders')"   '(w-text_w)/2' 650 ":enable='lt(t,${INTRO})'")"
VF+=",$(dt intro_baslik.txt "${KREM}"    "$(j '.plan.punto_intro_baslik')" '(w-text_w)/2' 790 ":enable='lt(t,${INTRO})'")"
if [[ "$(j '.plan.intro_alt_var')" == "true" ]]; then
  INTRO_ALT_Y="$(python3 -c "print(int(790 + $(j '.plan.intro_baslik_satir') * $(j '.plan.punto_intro_baslik') * 1.3 + 50))")"
  VF+=",$(dt intro_alt.txt "${TURUNCU}" "$(j '.plan.punto_intro_alt')" '(w-text_w)/2' "${INTRO_ALT_Y}" ":enable='lt(t,${INTRO})'")"
fi

# kapanis karti
if [[ "$(j '.plan.kapanis_var')" == "true" ]]; then
  VF+=",drawbox=x=0:y=0:w=iw:h=ih:color=${ZEMIN}@0.82:t=fill:enable='gt(t,${OUTRO_BAS})'"
  VF+=",$(dt kapanis.txt "${KREM}"    "$(j '.plan.punto_kapanis')" '(w-text_w)/2' '(h-text_h)/2-60' ":enable='gt(t,${OUTRO_BAS})'")"
  VF+=",$(dt handle.txt  "${TURUNCU}" "$(j '.plan.punto_handle')"  '(w-text_w)/2' '(h-text_h)/2+180' ":enable='gt(t,${OUTRO_BAS})'")"
fi

VF+=",fade=t=in:st=0:d=0.8,fade=t=out:st=${FADE_OUT}:d=1,format=yuv420p"

# --- Ses: kaynakta ses var mi, muzik var mi --------------------------------
SES_VAR=0
if ffprobe -v error -select_streams a:0 -show_entries stream=codec_type -of csv=p=0 "${KAYNAK}" 2>/dev/null | grep -q audio; then
  SES_VAR=1
fi
MUZIK_VAR=0
[[ -n "${MUZIK}" && -f "${MUZIK}" ]] && MUZIK_VAR=1

mkdir -p "$(dirname "${CIKTI}")"
echo ">> Ders   : $(j '.ders.no') · $(j '.ders.baslik')"
echo ">> Kaynak : ${KAYNAK} (${KAYNAK_SURE}s)"
echo ">> Cikti  : ${CIKTI}"
echo ">> Sure   : ${SON}s · $(jq -r '.plan.adimlar | length' "${TMP}/plan.json") adim"
echo ">> Ses    : motor=${KAYNAK_SES} (var=${SES_VAR}) · muzik=${MUZIK_SES} (var=${MUZIK_VAR})"

VIDEO_KODEK=(-c:v libx264 -profile:v high -preset medium -crf 20 -pix_fmt yuv420p
             -c:a aac -b:a 160k -ar 44100 -ac 2 -movflags +faststart)

if (( SES_VAR && MUZIK_VAR )); then
  ffmpeg -y -v warning -stats "${SS_ARG[@]}" -i "${KAYNAK}" -stream_loop -1 -i "${MUZIK}" \
    -filter_complex "[0:v]${VF}[v];[0:a]volume=${KAYNAK_SES}[k];[1:a]volume=${MUZIK_SES},afade=t=out:st=${FADE_OUT}:d=1[m];[k][m]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,${LOUDNORM}[a]" \
    -map "[v]" -map "[a]" -t "${SON}" "${VIDEO_KODEK[@]}" "${CIKTI}"
elif (( MUZIK_VAR )); then
  ffmpeg -y -v warning -stats "${SS_ARG[@]}" -i "${KAYNAK}" -stream_loop -1 -i "${MUZIK}" \
    -filter_complex "[0:v]${VF}[v];[1:a]volume=${MUZIK_SES},afade=t=out:st=${FADE_OUT}:d=1,${LOUDNORM}[a]" \
    -map "[v]" -map "[a]" -t "${SON}" "${VIDEO_KODEK[@]}" "${CIKTI}"
elif (( SES_VAR )); then
  ffmpeg -y -v warning -stats "${SS_ARG[@]}" -i "${KAYNAK}" \
    -filter_complex "[0:v]${VF}[v];[0:a]volume=${KAYNAK_SES},afade=t=out:st=${FADE_OUT}:d=1,${LOUDNORM}[a]" \
    -map "[v]" -map "[a]" -t "${SON}" "${VIDEO_KODEK[@]}" "${CIKTI}"
else
  # Sessiz kaynak: platformlar ses kanali bekler, sessiz pist ekle
  echo "   (kaynakta ses yok — sessiz ses kanali eklendi)"
  ffmpeg -y -v warning -stats "${SS_ARG[@]}" -i "${KAYNAK}" -f lavfi -i anullsrc=r=44100:cl=stereo \
    -filter_complex "[0:v]${VF}[v]" \
    -map "[v]" -map 1:a -t "${SON}" "${VIDEO_KODEK[@]}" "${CIKTI}"
fi

echo ""
echo "TAMAM ✓  ${CIKTI}"
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate \
        -show_entries format=duration,size -of default=nw=1 "${CIKTI}"
