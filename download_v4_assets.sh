#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
DIR="$ROOT/assets/environment/v4"
mkdir -p "$DIR"
cd "$DIR"
fetch() {
  local url="$1" out="$2"
  if [ -s "$out" ]; then echo "KEEP $out"; return; fi
  echo "GET $out"
  curl -fL --retry 2 --connect-timeout 20 "$url" -o "$out"
  file "$out"
}
fetch "https://commons.wikimedia.org/wiki/Special:FilePath/Wavy_clouds_with_sunrise.jpg" "sky.jpg"
fetch "https://commons.wikimedia.org/wiki/Special:FilePath/Water_at_lake_Champlain.JPG" "water.jpg"
fetch "https://commons.wikimedia.org/wiki/Special:FilePath/Ghat_at_Yamuna_river,_Vrindavan.jpg" "distant_bank.jpg"
fetch "https://commons.wikimedia.org/wiki/Special:FilePath/Keshi_Ghat.jpg" "ghat.jpg"
echo
echo "V4_ASSETS_READY dir=$DIR"
du -h "$DIR"/*
