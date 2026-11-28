# Laporan: Panel Candle — Dock Kanan, Bukan Popup

Tanggal: 2026-11-28
Commit: `aea9279` (mundur dari `90bbf1b` yang salah arah)
Live: https://crypto-carry-radar-webvercel.vercel.app/

---

## 1. Koreksi dari pengguna

> "saya ga minta pindah halaman kok, hanya di redirect ke bagian bawah aja gapapa daripada popup baru"
> "atau bahkan bisa juga muncul sebelah kanan dengan merubah struktur tabel agar dinamis"

Commit sebelumnya (`90bbf1b`) menjadikan panel candle **lapisan penuh layar** (popup). Itu salah arah: masalah aslinya bukan "panel tidak terlihat", tapi "gulir 1,2 detik terasa seperti klik gagal".

Dua arah yang diminta pengguna:
1. lompat ke bagian bawah (bukan popup)
2. atau panel di kanan dengan struktur tabel dinamis

## 2. Solusi: satu markup, dua perilaku

Keduanya dijalankan sekaligus, dipilih oleh lebar layar:

| Layar | Perilaku | Cara |
|---|---|---|
| >= 1180px | panel **dock kanan**, tabel menyempit ke kiri | CSS grid `minmax(0,1fr) 660px` |
| < 1180px | panel ada di bawah tabel, **lompat instan** | `scrollIntoView({behavior:"auto"})` |

Tidak ada popup di kedua jalur. Tidak ada animasi. Tidak ada `position:fixed`.

### Struktur baru

Sebelum:
```html
<div class="tscroll"><table>...</table></div>
<div class="more" id="more"></div>
<section id="chart" hidden>...</section>
```

Sesudah:
```html
<div class="split">
  <div class="tleft">
    <div class="tscroll"><table>...</table></div>
    <div class="more" id="more"></div>
  </div>
  <section id="chart" hidden>...</section>
</div>
```

CSS:
```css
@media (min-width:1180px){
  .wrap{max-width:none}
  body.candle-dock .split{display:grid;grid-template-columns:minmax(0,1fr) 660px;
    gap:16px;align-items:start}
  body.candle-dock #chart{position:sticky;top:12px;margin:0;max-height:calc(100vh - 24px);
    overflow-y:auto}
}
```

JS:
```js
const dock = window.matchMedia("(min-width:1180px)").matches;
document.body.classList.toggle("candle-dock", dock);
if (!dock && baruDibuka) sec.scrollIntoView({block:"start", behavior:"auto"});
```

## 3. Perubahan lain: `history.pushState` dibuang

Commit sebelumnya menambah `pushState({chart:sym})` + `popstate` agar tombol back HP menutup grafik. Semua itu **tidak relevan lagi** setelah popup dibuang: panel sekarang bagian dari dokumen biasa, bukan halaman terpisah. Kode dihapus.

Yang tetap ada: tombol `tutup` dan `Escape`.

## 4. Verifikasi nyata

### Desktop 1440×900 (live)

```
scrollY      0        <- nol lompatan
dock         true
chartLeft    585px    <- panel di kanan
chartW       660px
tleftW       549px    <- tabel menyempit
svgH         370px
docW 1265 = vw 1280   <- tidak ada overflow horizontal
```

Uji sticky saat tabel digulir:

```
scrollY=400  chartTop=12  chartBottom=496   (vh 900)
scrollY=900  chartTop=3   chartBottom=487
```

Panel tetap terlihat di kanan sepanjang tabel digulir.

Uji ganti koin saat sudah di tengah tabel:

```
klik koin ke-3 saat scrollY=600
  -> scrollY tetap 600, sym berubah ke COOKIEUSDT, chartTop=12
```

Tidak melompat sama sekali — ini yang paling penting untuk pemakaian berulang.

### HP 390×844 (live)

```
tag=0ms    t=2ms    scrollY=1464  pos=static  top=0
tag=200ms  t=202ms  scrollY=1464  pos=static  top=0
```

`t=2ms` = lompat **instan**, bukan gulir halus. `pos=static` = bukan popup. `scrollY` sama di 0ms dan 200ms = tidak ada animasi gulir sama sekali.

Uji tutup dan buka ulang:

```
tutup        -> hidden=true, scrollY tetap 1464, baris tabel terlihat lagi
buka ke-2    -> scrollY 1464, chartTop 0, sym BTCUSDT
ganti koin   -> scrollY 1464, chartTop 0, sym HYPEUSDT
```

### Crosshair tetap bekerja setelah layout berubah

Dari live, BTCUSDT:
```
2026-11-19 12:00 UTC
O 954.89  H 955.43
L 918.37  C 922.64
-3.38%
```

## 5. Ringkasan perubahan kode

| Bagian | Perubahan |
|---|---|
| CSS | hapus `#chart:not([hidden]){position:fixed...}`, `body.chart-open`, `@keyframes cmasuk` |
| CSS | tambah media query `min-width:1180px` untuk `.split` grid + `#chart` sticky |
| Markup | bungkus tabel + `#more` dalam `.tleft`, keduanya dalam `.split` |
| JS | `pushState` / `popstate` / `chart-open` dihapus |
| JS | `scrollIntoView` jadi `behavior:"auto"` (instan) |
| JS | `body.candle-dock` di-toggle berdasarkan `matchMedia` |

Tidak ada perubahan pada gate, `radar.py`, `paper_carry.py`, `binance_testnet.py`, atau daemon. Murni UI.

## 6. Catatan untuk pengawasan

- Titik putus layout: `1180px`. Di bawah itu tabel butuh lebar penuh, jadi panel turun ke bawah. Kalau nanti tabel dipangkas kolomnya, ambang ini bisa diturunkan.
- Panel dock dibatasi `max-height:calc(100vh - 24px)` + `overflow-y:auto` — pada layar pendek isi panel bisa bergulir sendiri, tapi grafik tidak terpotong karena sticky.
- Grafik tetap nol fungsi keputusan. Gate tidak membaca candle.

## 7. Status MVP (tidak berubah)

```
kode                    95%
order nyata (daemon)    30%   <- 1 siklus manual lulus, daemon closed: 0
lintas waktu             6%   <- 30 hari = 2026-12-23 21:56 UTC
jalur uang asli          0%   <- kode SELESAI, sisa kunci asli + host live
```