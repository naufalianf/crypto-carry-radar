# Pindah Bot ke VPS 4 GB — Panduan Mandiri

Tanggal: 2026-12-07
Status: VPS **belum** disentuh. Panduan ini belum dijalankan di mana pun.

---

## 0. Jawaban singkat

**Bisa mandiri?** Ya, asalkan VPS Linux (Ubuntu 22.04 / 24.04), ada akses `sudo`, dan bot hanya butuh file repo + beberapa file kecil.

Estimasi: **60–90 menit**, sebagian besar menunggu.

Bot ini ringan. Empat daemon Python stdlib murni di bawah **100 MB RAM** (diukur: `paper_carry` 27 MB, `scan_and_push` 34 MB). VPS 4 GB lebih lega daripada mesin sekarang (1,9 GB, 873 MB tersedia).

---

## 1. `nohup` vs `systemd`

Mesin sekarang container tanpa systemd. Bot dijalankan `start_all.sh` + `nohup`. Di VPS itu salah — kalau VPS reboot, bot **tidak** bangun sendiri.

Di VPS pakai **systemd**: jalan saat boot, restart saat crash, log ke `journalctl`.

`start_all.sh` tetap untuk container ini saja.

---

## 2. Yang dibawa, yang tidak

**DIBAWA — penting:**

- `paper_carry_state.json` — 3 posisi paper + timer uji 30 hari (mulai 23 Nov, 20:56 WIB). Tanpa ini uji 30 hari **reset ke nol**.
- `paper_carry_trades.csv`, `execution_fills.csv`, `paper_trades.csv` — jejak trade.
- `risk_profile.json` — sudah di git, ikut otomatis.
- `.testnet.env`, `.alertbot.env` — kunci. Mode 600, jangan lewat chat.

**TIDAK dibawa — dibuat ulang:**

- `*.log`, `watchdog_state.json`, `supervisor.json`
- `__pycache__/`, `data/`

---

## 3. Hentikan bot lama dulu

Dua bot tidak boleh jalan bersamaan — dua mesin akan kirim order ke akun bursa yang sama.

Di mesin lama:

```bash
cd /opt/data/projects/crypto-bot && bash start_all.sh stop
```

Pastikan kosong (tanpa output = aman):

```bash
pgrep -fa "paper_carry|scan_and_push|watchdog|supervisor" | grep -v pgrep
```

---

## 4. Siapkan VPS

```bash
ssh root@IP_VPS
adduser --disabled-password --gecos "" bot
usermod -aG sudo bot
apt update && apt install -y python3 git
python3 -V          # butuh >= 3.9
```

Tanpa password saat login sebagai bot (jalankan di PowerShell laptop):

```powershell
ssh-copy-id bot@IP_VPS
```

---

## 5. Ambil kode + kunci push GitHub

VPS butuh kunci sendiri: `scan_and_push.py` mendorong `web/radar.json` ke GitHub tiap siklus, dan dashboard Vercel hidup dari push itu.

```bash
sudo -iu bot
ssh-keygen -t ed25519 -C "crypto-bot-vps" -N "" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Salin keluaran → GitHub → repo `crypto-carry-radar` → **Settings → Deploy keys → Add deploy key** → tempel → centang **Allow write access**.

```bash
mkdir -p ~/projects && cd ~/projects
GIT_SSH_COMMAND="ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=accept-new" \
  git clone git@github.com:naufalianf/crypto-carry-radar.git crypto-bot
cd crypto-bot
GIT_SSH_COMMAND="ssh -i ~/.ssh/id_ed25519" git ls-remote --heads origin
```

Baris terakhir harus menampilkan `main` tanpa error.

---

## 6. Pindahkan file state

Dari mesin lama, ganti `IP_VPS`:

```bash
cd /opt/data/projects/crypto-bot
scp paper_carry_state.json paper_carry_trades.csv execution_fills.csv paper_trades.csv \
    bot@IP_VPS:~/projects/crypto-bot/
scp /opt/data/profiles/techbro-bot/home/.testnet.env \
    /opt/data/profiles/techbro-bot/home/.alertbot.env \
    bot@IP_VPS:~/
```

Di VPS:

```bash
ssh bot@IP_VPS
chmod 600 ~/.testnet.env ~/.alertbot.env
```

Kunci jangan pernah ada di dalam folder repo.

---

## 7. Ubah 2 hardcode path

Dua file menunjuk ke mesin lama. Edit di VPS:

**a. `radar.py` baris 252** — ganti:

```python
ENV_FILE = os.path.join(os.path.expanduser("~"), ".alertbot.env")
```

**b. `binance_testnet.py` baris 465** — cari baris fallback `/opt/data/profiles/techbro-bot/home/.testnet.env`, hapus (yang tersisa `~/.testnet.env` sudah benar).

Commit dua perubahan ini supaya tidak hilang saat deploy ulang:

```bash
cd ~/projects/crypto-bot
git add radar.py binance_testnet.py
git commit -m "path: baca env dari home user bot, bukan profil hermes"
git push origin main
```

---

## 8. Kunci testnet: revoke lalu buat baru

Kunci testnet yang sekarang **pernah lewat chat**. Sebelum bot nyala:

1. Buka `demo-fapi.binance.com` → API Management
2. Hapus kunci lama
3. Buat kunci baru: **Enable Futures** saja, withdraw **OFF**
4. Tulis ke `~/.testnet.env` di VPS (4 baris, format sama seperti sebelumnya) — jangan lewat chat
5. IP whitelist testnet: isi **IP VPS**

---

## 9. systemd: empat service

Buat satu file per daemon. Cara termudah: salin blok di bawah, jalankan sekali per service.

**paper_carry** (satunya yang pakai `--testnet` + `MAX_EXEC_POS`):

```bash
sudo tee /etc/systemd/system/crypto-paper.service > /dev/null <<'EOF'
[Unit]
Description=crypto-bot paper_carry
After=network-online.target
Wants=network-online.target

[Service]
User=bot
WorkingDirectory=/home/bot/projects/crypto-bot
Environment="PYTHONUNBUFFERED=1"
Environment="BINANCE_MODE=testnet"
Environment="MAX_EXEC_POS=1"
Environment="GIT_SSH_KEY=/home/bot/.ssh/id_ed25519"
ExecStart=/usr/bin/python3 paper_carry.py --loop --testnet
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

**scan_and_push** (mendorong radar.json ke GitHub):

```bash
sudo tee /etc/systemd/system/crypto-scan.service > /dev/null <<'EOF'
[Unit]
Description=crypto-bot scan_and_push
After=network-online.target
Wants=network-online.target

[Service]
User=bot
WorkingDirectory=/home/bot/projects/crypto-bot
Environment="PYTHONUNBUFFERED=1"
Environment="GIT_SSH_KEY=/home/bot/.ssh/id_ed25519"
ExecStart=/usr/bin/python3 scan_and_push.py --loop
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

**watchdog**:

```bash
sudo tee /etc/systemd/system/crypto-watchdog.service > /dev/null <<'EOF'
[Unit]
Description=crypto-bot watchdog
After=network-online.target
Wants=network-online.target

[Service]
User=bot
WorkingDirectory=/home/bot/projects/crypto-bot
Environment="PYTHONUNBUFFERED=1"
ExecStart=/usr/bin/python3 watchdog.py --loop
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

**supervisor**:

```bash
sudo tee /etc/systemd/system/crypto-supervisor.service > /dev/null <<'EOF'
[Unit]
Description=crypto-bot supervisor
After=network-online.target
Wants=network-online.target

[Service]
User=bot
WorkingDirectory=/home/bot/projects/crypto-bot
Environment="PYTHONUNBUFFERED=1"
ExecStart=/usr/bin/python3 supervisor.py --loop
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

Nyalakan semua:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now crypto-paper crypto-scan crypto-watchdog crypto-supervisor
```

`enable` = jalan saat boot. `--now` = nyalakan sekarang.

---

## 10. Verifikasi

```bash
# semua harus active
systemctl is-active crypto-paper crypto-scan crypto-watchdog crypto-supervisor

# jalan saat boot?
systemctl is-enabled crypto-paper crypto-scan crypto-watchdog crypto-supervisor

# log 30 baris terakhir paper_carry
journalctl -u crypto-paper -n 30 --no-pager
```

Hasil yang benar:
- empat service `active`
- log `paper_carry` menampilkan tick dengan status `TAHAN` / posisi paper, tanpa traceback
- `execution_halt.json` tidak muncul

Cek RAM:

```bash
ps -eo rss,args | grep python3 | grep -v grep | awk '{printf "%s: %d MB\n", $2, $1/1024}'
```

Total harus di bawah 150 MB.

---

## 11. Cara update kode setelahnya

Setelah bot jalan di VPS, update kode cukup dari laptop Bro (PowerShell). Push ke GitHub, lalu di VPS:

```bash
ssh bot@IP_VPS
cd ~/projects/crypto-bot
git pull
sudo systemctl restart crypto-paper crypto-scan crypto-watchdog crypto-supervisor
```

Atau satu baris:

```bash
ssh bot@IP_VPS 'cd ~/projects/crypto-bot && git pull && sudo systemctl restart crypto-paper crypto-scan crypto-watchdog crypto-supervisor'
```

---

## 12. Daftar periksa akhir

- [ ] Bot lama berhenti (`start_all.sh stop`)
- [ ] VPS: user `bot` + `sudo`, Python 3, git
- [ ] Kunci SSH deploy GitHub ditambah (Allow write)
- [ ] Repo ter-clone, `git ls-remote` berhasil
- [ ] `paper_carry_state.json` + 3 CSV terkopi ke VPS
- [ ] `.testnet.env` + `.alertbot.env` mode 600 di `~/` (bukan di repo)
- [ ] 2 hardcode path diubah + commit + push
- [ ] Kunci testnet lama di-revoke, kunci baru dibuat (IP whitelist = IP VPS)
- [ ] 4 service systemd `active` + `enabled`
- [ ] Log paper_carry menampilkan tick tanpa error
- [ ] RAM total di bawah 150 MB
- [ ] Dashboard Vercel ter-update (push dari VPS berhasil)

---

## Catatan

- **Kunci live belum ada.** Saat siap uang asli: kunci izin trade saja, withdraw OFF, IP whitelist = IP VPS. Jangan lewat chat.
- **`start_all.sh` tidak dipakai di VPS.** systemd menggantikan fungsinya.
- **Jangan hapus `execution_halt.json`** kalau muncul. Itu saklar darurat bot.
- **Migrasi belum dijalankan.** Panduan ini rencana, bukan eksekusi.
