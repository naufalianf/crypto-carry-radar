#!/usr/bin/env bash
# Nyalakan semua daemon crypto-bot. Aman dijalankan berulang: yang sudah hidup dilewati.
# Pakai: bash start_all.sh          (hentikan semua: bash start_all.sh stop)
#
# Pola proses di-anchor ke path python (^...) supaya pkill tidak ikut membunuh
# shell pemanggil yang command line-nya memuat teks yang sama.
set -u
cd "$(dirname "$0")" || exit 1
PY=/opt/hermes/.venv/bin/python3
# ponytail: sebelumnya /tmp/vlog/bin/python — venv /tmp terhapus tiap reboot VPS.
# Semua modul (kirim.py, surat.py, bot crypto) ternyata stdlib murni / tercakup di venv hermes.
# Kalau nanti butuh openpyxl/dll, buat venv permanen di /opt/data/tools/venv lalu update baris ini.
NAMES=(paper_carry scan_and_push watchdog supervisor)
LOGS=(paper_carry_daemon.log radar_cron.log watchdog_daemon.log supervisor.log)
# TESTNET=1 (default) menyalakan paper_carry dengan --testnet: order demo nyata 600/posisi, maks 3.
# Default 1 supaya posisi testnet yang sudah terbuka bisa dikelola/ditutup daemon sendiri;
# uang asli tetap terkunci di balik BINANCE_MODE=live + KUNCI_LIVE_DISETUJUI=1 di bawah.
# TESTNET=0 untuk mode paper murni tanpa order apa pun.
EXTRA_paper_carry=""
[ "${TESTNET:-1}" = "1" ] && EXTRA_paper_carry="--testnet"
# MAX_EXEC_POS = berapa posisi yang benar-benar dikirim ke bursa (sisanya paper).
# Naikkan ke 3 hanya setelah satu siklus buka-tutup nyata bersih.
export MAX_EXEC_POS="${MAX_EXEC_POS:-1}"
export BINANCE_MODE="${BINANCE_MODE:-testnet}"

pola() { echo "^${PY} ${1}\\.py --loop"; }
pola_dash() { echo "^${PY} web/server\\.py"; }

if [ "${1:-}" = "stop" ]; then
  for n in "${NAMES[@]}"; do
    if pkill -f "$(pola "$n")"; then echo "stop  $n"; else echo "mati  $n"; fi
  done
  if pkill -f "$(pola_dash)"; then echo "stop  dashboard"; else echo "mati  dashboard"; fi
  exit 0
fi

# BINANCE_MODE = testnet (default) / live. Live hanya jalan kalau KEDUA syarat ini benar:
#   BINANCE_MODE=live  DAN  KUNCI_LIVE_DISETUJUI=1
# Syarat kedua mencegah variabel BINANCE_MODE yang tertinggal di shell/skrip lain
# menyalakan order uang asli tanpa manusia mengetiknya di perintah start.
# Diletakkan SETELAH cabang 'stop' supaya menghentikan bot tidak pernah butuh konfirmasi.
case "$BINANCE_MODE" in
  testnet) ;;
  live)
    if [ "${KUNCI_LIVE_DISETUJUI:-0}" != "1" ]; then
      echo "BINANCE_MODE=live butuh KUNCI_LIVE_DISETUJUI=1. Berhenti tanpa menyalakan apa pun." >&2
      exit 1
    fi
    echo "!!! MODE LIVE: order akan dikirim ke bursa dengan UANG ASLI. Ctrl-C dalam 10 detik untuk batal."
    sleep 10 ;;
  *) echo "BINANCE_MODE tidak dikenal: $BINANCE_MODE" >&2; exit 1 ;;
esac

for i in "${!NAMES[@]}"; do
  n="${NAMES[$i]}"; log="${LOGS[$i]}"
  extra_var="EXTRA_${n}"; extra="${!extra_var:-}"
  if pgrep -f "$(pola "$n")" >/dev/null; then
    echo "hidup $n (dilewati)"
    continue
  fi
  # shellcheck disable=SC2086
  nohup "$PY" "$n.py" --loop $extra >> "$log" 2>&1 &
  sleep 1
  if pgrep -f "$(pola "$n")" >/dev/null; then
    echo "start $n ${extra:+(--testnet)} -> pid $(pgrep -f "$(pola "$n")" | head -1)"
  else
    echo "GAGAL $n, cek $log"
  fi
done

# Dashboard radar + paper carry (web/server.py, port 8787, hanya 127.0.0.1).
if pgrep -f "$(pola_dash)" >/dev/null; then
  echo "hidup dashboard (dilewati)"
else
  nohup "$PY" web/server.py >> dashboard.log 2>&1 &
  sleep 1
  if pgrep -f "$(pola_dash)" >/dev/null; then
    echo "start dashboard -> pid $(pgrep -f "$(pola_dash)" | head -1) (http://127.0.0.1:8787)"
  else
    echo "GAGAL dashboard, cek dashboard.log"
  fi
fi
