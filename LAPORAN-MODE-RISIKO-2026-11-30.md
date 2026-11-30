# Laporan: Mode Risiko (Aman / Sedang / Agresif)

Tanggal: 2026-11-30
Commit: `625722a`
Live: https://crypto-carry-radar-webvercel.vercel.app/

---

## 1. Permintaan

> "jadi web crypto trading saya ada 2 opsi... kan saran anda sedari awal buat spot aja biar aman...
> bisa ga bikin opsi dimana saya take risk untuk main futures dan bot trading... jadi saya bisa
> tentukan mungkin selain pake tombol on off/opsi tapi ada juga opsi skala risiko berapa persen"
>
> "sederhananya di dashboard itu saya bisa pilih mau pake mode aman atau mode risiko
> nanti tampilan dashboardnya (mungkin) ikut berubah?"

## 2. Keputusan: dashboard MENAMPILKAN, file MENENTUKAN

Godaan pertama adalah membuat slider di web. Itu ditolak dengan alasan teknis:

Dashboard mengambil data dari `raw.githubusercontent.com`. **Tidak ada jalur tulis.** Kalau slider dibuat benar-benar mengubah bot, web harus punya token tulis di browser. Siapa pun yang membuka devtools bisa mengambil token itu lalu menyuruh bot membeli. Satu bug = saldo hilang — alasan yang sama persis dengan kenapa withdraw dimatikan.

Jadi:

```
risk_profile.json  (di server)  ->  menentukan mode, dibaca bot tiap tick
dashboard          (di browser) ->  menampilkan 3 level, menandai yang aktif
```

Dashboard tetap memberi yang diminta: bisa melihat dan membandingkan mode, dan tampilannya berubah mengikuti mode aktif.

## 3. Isi `risk_profile.json`

```json
{ "aktif": "aman" }
```

Hanya satu nilai yang dibaca. Nama yang boleh: `aman`, `sedang`, `agresif`. Bot membaca ulang file ini **tiap tick** — jadi ganti mode tidak perlu restart daemon.

Fail closed: file hilang, rusak, atau berisi nama asing → bot jatuh ke `aman`. Bukan error, tapi juga tidak boleh ikut agresif karena file rusak.

## 4. Apa yang sebenarnya diubah leverage

Ini bagian yang paling mudah salah paham, jadi ditulis di kode:

> Carry delta-neutral = long spot + short perp, nominal sama. **Tidak ada eksposur arah.** Naik atau turun, dua kaki saling menutup. Leverage di sini bukan bertaruh arah — dia **menghemat margin**.

Satu posisi butuh: spot penuh + margin perp (`notional / leverage`).

```
aman     1x : 600 + 600 = 1200 modal/posisi  ->  3000/1200 = 2 posisi
sedang   2x : 600 + 300 =  900 modal/posisi  ->  3000/900  = 3 posisi
agresif  3x : 600 + 200 =  800 modal/posisi  ->  3000/800  = 3 posisi
```

Notional maks per mode:

```
aman    : 2 x 600 = 1200
sedang  : 3 x 600 = 1800
agresif : 3 x 600 = 1800
```

APR tidak berubah. Yang bertambah adalah porsi modal yang bekerja. Pada APR 5%, hasil tahunan naik dari ~60 ke ~90 dolar — dari modal yang sama.

## 5. Risiko yang ikut naik (dan tidak boleh disembunyikan)

```
leverage   jarak harga naik sampai short perp dilikuidasi
1x         +99.0%
2x         +49.3%
3x         +32.7%
```

Margin perp mode `ISOLATED`. Artinya kalau harga naik sampai margin perp habis, Binance **menutup paksa short perp tanpa melihat spot sedang untung**. Setelah itu spot jadi posisi terbuka tanpa lindung. Kerugiannya bukan "rugi margin 200", tapi eksposur penuh di spot.

Karena itu `cek_margin_profil()` memakai ambang **relatif**, bukan absolut. `risk.cek_margin` yang lama memakai 40/20/10% — di 3x jarak saat entry sudah 33%, jadi level "waspada" menyala sejak detik pertama dan alarmnya jadi tidak berguna.

Sekarang yang diukur adalah sisa jarak sebagai persen dari jarak awal:

```
3x, harga +1%   -> ~97% jarak tersisa   -> aman
3x, harga +12%  -> ~63% jarak tersisa   -> aman (waspada di bawah 60%)
3x, harga +20%  -> ~32% jarak tersisa   -> bahaya
3x, harga +27%  -> ~11% jarak tersisa   -> darurat
```

## 6. Kill switch tidak berubah

```
harian    1%
mingguan  2%
bulanan   3%
```

Sama di ketiga level. Kalau level agresif juga menaikkan batas rugi, itu bukan skala risiko — itu mematikan rem. Yang berubah hanya efisiensi margin.

## 7. Bug lama yang ikut terbuka

Saat memasang batas posisi dari profil, satu test lama gagal:

```
test_rate_limit_dua_per_tick_dan_tanpa_spot_ditolak
  expected ['A','B','C']  ->  dapat ['A','B']
```

Ternyata test itu mengunci asumsi yang **salah secara modal**:

```
MAX_POS 3 x notional 600 = 1800 spot + 1800 margin = 3600
modal buku                                            = 3000
```

Kode lama membuka posisi yang tidak ada dananya. Di 1x, modal hanya muat 2 posisi. Test diperbaiki untuk mengunci perilaku yang benar, dan ditambah test baru: di profil `agresif` (3x) posisi ketiga memang muat (2400 dari 3000).

## 8. Tiga temuan lain di kode lama

**`MAX_LEVERAGE = 1.0` di `risk.py` dekoratif.** Eksekusi nyata meng-hardcode `"leverage": 1` di `binance_testnet.py:201`. Mengubah `risk.py` tidak mengubah apa pun. Belum diperbaiki — lihat bagian 9.

**`sizing_dari_risiko()` sudah ada, tidak pernah dipanggil.** Nol match di seluruh repo. Ukuran posisi masih dari plafon tetap 20% modal.

**`ORDER_USD = 600` disalin** ke `radar.py` untuk menghindari impor siklus. Tidak ada penjaga otomatis kalau plafon notional berubah.

## 9. Tampilan dashboard

Kartu tiga kolom di bawah kurva PnL, di atas tabel posisi:

```
+----------------+  +----------------+  +----------------+
| Aman    AKTIF  |  | Sedang         |  | Agresif        |
| 1x leverage    |  | 2x leverage    |  | 3x leverage    |
| posisi muat 2/3|  | posisi muat 3/3|  | posisi muat 3/3|
| modal/posisi.. |  | modal/posisi.. |  | modal/posisi.. |
| notional maks..|  | notional maks..|  | notional maks..|
| likuidasi +99% |  | likuidasi +49% |  | likuidasi +33% |
+----------------+  +----------------+  +----------------+
```

Kartu aktif bergaris hijau + badge `AKTIF`. Header: "bot jalan di **Aman** (1x, maks 2 posisi terbuka)".

Di bawahnya dua catatan: kill switch tidak berubah, dan cara mengganti mode (ubah satu nilai di file). Ditulis eksplisit bahwa dashboard **tidak bisa** menulis — ini disengaja, bukan keterbatasan.

Angka dihitung di **Python** (`risk_profile.ringkas()`), bukan di JS. Satu sumber angka: kalau rumus berubah, dashboard ikut otomatis.

## 10. Verifikasi

```
risk_profile.py selfcheck          OK  (python3 + /tmp/vlog/bin/python)
unittest discover                  58 test OK
paper_carry --selftest             OK
watchdog / supervisor              OK
binance_testnet / radar            OK
uji_churn --selftest               OK

browser desktop 390x844           3 kartu, docW 1425 <= 1440
browser HP 390                    3 kartu 366px, docW 390
live vercel                       modewrap terdeteksi, paper.json ter-push
live data                         profil aman 1x, max_pos_efektif 2
```

## 11. Yang belum dikerjakan

1. **Leverage belum aktif di eksekusi nyata.** Profil sudah mengatur *perencanaan* posisi (berapa yang muat, berapa jarak likuidasi), tapi `binance_testnet.py` masih mengirim `"leverage": 1` ke bursa. Perlu perubahan terpisah + buffer margin + pemantauan per tick.
2. **`sizing_dari_risiko()` masih tidak dipanggil.**
3. **`MAX_LEVERAGE` di `risk.py` masih dekoratif** — perlu disatukan atau dihapus supaya tidak menyesatkan.
4. **Profil tidak mengubah `MAX_EXEC_POS`** (tetap 1). Sengaja: tahap uji order nyata.
5. **`liq_min_pct` belum dipakai sebagai syarat tolak entry** — baru dipakai di selfcheck.

## 12. Status

```
Mode risiko    : modul + data + tampilan          SELESAI (baca-saja)
Leverage nyata : belum                            MENUNGGU KEPUTUSAN
Gate           : tidak tersentuh
Kill switch    : tidak berubah
MVP            : tidak berubah
```