#!/usr/bin/env bash
# Sessiz videoya anlatim + muzik bindirir.
# Kullanim: sesle.sh <sessiz.mp4> <anlatim.wav> <muzik.mp3> <cikti.mp4>
# Anlatim -16 LUFS'a, muzik anlatimin 18 dB altina (-34 LUFS) SABIT kazancla
# cekilir. loudnorm kullanilmaz: anlatim aralarinda muzigi geri yukseltiyor.
set -euo pipefail
lufs() { ffmpeg -nostats -i "$1" -af ebur128 -f null - 2>&1 | grep -A1 "Integrated loudness" | awk '/I:/{print $2}'; }
SURE=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$1")
KA=$(python3 -c "print(-16 - ($(lufs "$2")))")
KM=$(python3 -c "print(-34 - ($(lufs "$3")))")
SON=$(python3 -c "print($SURE - 2.5)")
ffmpeg -y -loglevel error -i "$1" -i "$2" -i "$3" -filter_complex \
 "[1:a]aresample=48000,volume=${KA}dB[a];[2:a]aresample=48000,atrim=0:${SURE},afade=t=in:d=0.8,afade=t=out:st=${SON}:d=2.5,volume=${KM}dB[m];[a][m]amix=inputs=2:normalize=0,alimiter=limit=0.84,aformat=channel_layouts=stereo[s]" \
 -map 0:v -map "[s]" -c:v copy -c:a aac -b:a 192k -t "$SURE" -movflags +faststart "$4"
echo "anlatim kazanci ${KA} dB, muzik kazanci ${KM} dB, sonuc $(lufs "$4") LUFS"
