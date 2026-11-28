# Laporan: Panel Candle — Pindah Halaman, Bukan Gulir

Tanggal: 2026-11-28
Commit: `45d7166` (crosshair) → `90bbf1b` (lapisan penuh layar)
Live: https://crypto-carry-radar-webvercel.vercel.app/

---

## 1. Keluhan pengguna

> "lucunya setiap saya klik coinnya, kenapa dia ga langsung direct/transisi ke menu candle ya, harus saya scroll ke bawah dulu"

## 2. Diagnosis — bukan panah salah, tapi jarak

Panel `#chart` sebelumnya **ada** di DOM, di bawah tabel. Saat simbol diklik:

```
sebelum klik : #chart top = 1368px  (tersembunyi)
setelah klik : scrollIntoView({behavior:"smooth"})
  t=0ms    scrollY=0     chart top=1368px
  t=50ms   scrollY=24    chart top=1344px
  t=300ms  scrollY=1164  chart top=204px
  t=1200ms scrollY=1368  chart top=0px     ← selesai
  t=2500ms scrollY=1368  chart top=0px
```

Scroll memang jalan. Masalahnya:

1. Butuh **1,2 detik** gulir halus melewati seluruh tabel.
2. Selama 1,2 detik itu **layar bergerak tanpa umpan balik** — pengguna melihat daftar koin lewat, bukan grafik. Terasa seperti klik tidak direspons.
3. Pengguna mengharapkan **pindah halaman** (seperti membuka detail), bukan gulir dokumen yang sama.

Kesalahan desain: solusi "scroll ke panel" menganggap masalahnya posisi, padahal masalahnya **model navigasi**.

## 3. Perbaikan — `90bbf1b`

Panel diubah jadi lapisan penuh layar (`position:fixed; inset:0`).

```css
#chart:not([hidden]){
  position:fixed;inset:0;z-index:50;margin:0;overflow-y:auto;
  background:var(--bg);padding:12px 12px 24px;
  animation:cmasuk .12s ease-out;
}
@keyframes cmasuk{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
body.chart-open{overflow:hidden}
@media (min-width:900px){
  #chart:not([hidden]){padding:20px max(24px,calc((100vw - 900px)/2)) 40px}
}
```

Hasil pengukuran setelah perbaikan:

```
t=0ms    scrollY=0  pos=fixed  top=8px   bodyLock=true
t=150ms  scrollY=0  pos=fixed  top=0px
t=600ms  scrollY=0  pos=fixed  top=0px
```

Nol gulir. Grafik ada di layar dalam ~120 ms (durasi animasi masuk).

### Riwayat browser

`history.pushState({chart: sym})` saat dibuka, `history.back()` saat ditutup. Tujuannya: tombol **back** di HP menutup grafik, bukan keluar dari situs. Tanpa ini, pengguna HP yang menekan back akan meninggalkan halaman.

`popstate` → `tutupCandle()`, jadi back juga menutup.
`Escape` → sama, lewat `#c-close`.

## 4. Cacat kedua yang ikut ketemu: grafik pipih di HP

Setelah overlay jadi, grafik terukur **123px** di layar 390×844. Penyebab: `viewBox="0 0 720 260"` = rasio 2,77:1, dan CSS `height:auto` mengikuti rasio itu.

Percobaan pertama saya **salah**: menaikkan tinggi CSS (`height:min(52vh,320px)`) tanpa mengubah viewBox. Itu meregangkan gambar — teks dan candle jadi gepeng, karena SVG dengan `preserveAspectRatio` default tidak mengisi tinggi sembarang.

Perbaikan benar: ubah **viewBox** ke `0 0 720 420` (rasio 1,71:1).

```
HP 390×844  : svgH 198px  (sebelumnya 123px)
desktop 1280: svgH 510px  (sebelumnya 316px)
```

## 5. Verifikasi nyata

| Uji | Hasil |
|---|---|
| klik simbol → overlay langsung | `pos=fixed`, `top=0`, nol gulir |
| grafik terlihat tanpa scroll | svgTop 89px, svgBottom 288px, vh 844 |
| tombol `tutup` | `hidden=true`, `bodyLock=false` |
| `Escape` | `hidden=true` |
| tombol back browser | `popstate` → `hidden=true` |
| HP 390px overflow horizontal | `scrollWidth 390 = innerWidth 390` → 0 |
| tooltip HP tidak keluar layar | overflowR 0, overL 0 |
| crosshair desktop | tooltip terisi OHLC + waktu |
| live Vercel | commit baru aktif, diuji ulang di live |

Contoh isi tooltip dari live, ZECUSDT:

```
2026-11-21 20:00 UTC
O 792.06  H 800.15
L 776.85  C 779.96
-1.53%
```

## 6. Ringkasan perubahan kode

| File | Perubahan |
|---|---|
| `web_vercel/index.html` | CSS overlay penuh layar, `body.chart-open`, animasi 120 ms |
| `web_vercel/index.html` | `history.pushState` / `popstate` / `Escape` |
| `web_vercel/index.html` | `tutupCandle()` diekstrak dari handler `#c-close` |
| `web_vercel/index.html` | viewBox `720×260` → `720×420` (dan `H = 420` di `drawCandles`) |

Tidak ada perubahan pada gate, `radar.py`, `paper_carry.py`, atau daemon. Ini murni UI.

## 7. Catatan untuk pengawasan

- Grafik tetap **nol fungsi keputusan**. Gate tidak membaca candle; `radar.json` tidak menyimpan harga. Ini visual.
- Yang menentukan lolos/tidak tetap: `has_spot`, `apr_7d`, `bond_days`, `spread_bps`, `spot_spread_bps`, `volume_musd`, `breakeven_days`, likuiditas spot relatif `ORDER_USD`.
- Belum ada: zoom/pan, volume bar, moving average. Sengaja — setiap fitur grafik menambah kode yang harus dirawat tanpa mengubah keputusan trading.

## 8. Status MVP (tidak berubah oleh commit ini)

```
kode              95%
order nyata (daemon)   30%    ← masih 1 siklus manual
lintas waktu        6%    ← 30 hari = 2026-12-23 21:56 UTC
jalur uang asli      0%    ← kode SELESAI (BINANCE_MODE), sisa kunci asli + host live
```