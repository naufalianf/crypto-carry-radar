# Laporan: Tombol Grafik Jadi Ikon

Tanggal: 2026-11-28
Commit: `f8c4200`
Live: https://crypto-carry-radar-webvercel.vercel.app/

---

## 1. Koreksi dari pengguna

> "kenapa ga pake simbol 'perbesar' pada umumnya aja di pojok kanan atas container bukan pake tulisan 'perbesar' karena takutnya salah persepsi karena sebelahnya keterangan waktu"

Diagnosis pengguna benar. Header grafik punya urutan: `ZECUSDT` · `4 jam · 120 candle · terakhir …` · `1 jam` `4 jam` `1 hari` · `perbesar` `tutup`. Tombol teks duduk persis setelah tombol selang, jadi mata membacanya sebagai lanjutan keterangan waktu — bukan aksi.

## 2. Perbaikan

### Sebelum

```html
<button id="c-max" aria-label="perbesar grafik">perbesar</button>
<button id="c-close" aria-label="tutup grafik">tutup</button>
```

### Sesudah

```html
<span class="cicon">
  <button id="c-max" aria-label="perbesar grafik" title="perbesar">
    <svg viewBox="0 0 24 24" width="15" height="15" fill="none"
         stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M4 9V4h5M20 15v5h-5M20 9V4h-5M4 15v5h5"/>
    </svg>
  </button>
  <button id="c-close" aria-label="tutup grafik" title="tutup">
    <svg viewBox="0 0 24 24" width="15" height="15" fill="none"
         stroke="currentColor" stroke-width="2" stroke-linecap="round">
      <path d="M6 6l12 12M18 6L6 18"/>
    </svg>
  </button>
</span>
```

Ikon perbesar = empat panah keluar dari sudut (pola umum: video player, peta, lightbox). Ikon tutup = silang. Saat modal terbuka, ikon perbesar bertukar jadi empat panah **ke dalam**.

### Kenapa `tutup` juga dijadikan ikon

Kalau `perbesar` jadi ikon tapi `tutup` tetap teks, ukuran dan gaya dua tombol bersebelahan jadi tidak konsisten. Keduanya jadi ikon 30×30.

Konsekuensi: label satu-satunya untuk pembaca layar adalah `aria-label`. Sudah diisi: `perbesar grafik` / `perkecil grafik` / `tutup grafik`. Tooltip `title` juga diisi, jadi pengguna tetikus tetap dapat nama saat hover.

## 3. CSS

```css
.chart .cicon{display:flex;gap:6px;flex:0 0 auto}
.chart .cicon button{width:30px;height:30px;padding:0;display:grid;place-items:center;
  border-radius:8px;color:var(--mut)}
.chart .cicon button:hover{color:var(--txt);border-color:#33404f}
.chart .cicon svg{pointer-events:none}
```

`30px` dipilih karena masih di atas ambang target sentuh yang nyaman (±24px minimum, 30px aman). `pointer-events:none` pada SVG supaya klik selalu mendarat di `<button>`, bukan di `<path>` — kalau tidak, `ev.target` bisa jadi elemen SVG.

## 4. Hasil ukur (live)

### Desktop

```
ikon perbesar   30x30px
ikon tutup      30x30px
tepi kanan ikon 1196   = tepi kanan header 1232 - padding
jarak ke deret selang   10px  (pemisah visual dari keterangan waktu)
teks "perbesar" di DOM  false  (hilang total)
aria-label            "perbesar grafik"
```

### Modal terbuka

```
dialog open  true
svg tinggi   575px   (dock 370px)
aria-label   "perkecil grafik"
backdrop     blur(7px)
```

### Modal ditutup

```
aria-label   kembali "perbesar grafik"
path SVG     kembali ke panah keluar
svg tinggi   370px
```

### HP 390×844

```
vw 390, ikon 30x30, docW 390   <- tidak meluber
satu baris dengan deret selang (top 41 vs 44)
```

## 5. Yang dijaga agar tidak rusak

- `aria-label` dan `title` selalu ikut berubah saat ikon bertukar — bukan cuma gambar.
- `pointer-events:none` pada SVG supaya handler klik tidak perlu menelusuri `closest("button")`.
- Ukuran tombol tetap 30px di HP, tidak mengecil.

## 6. Status

```
UI candle : dock kanan + lompat instan HP + modal perbesar + ikon    SELESAI
Gate      : tidak tersentuh
MVP       : tidak berubah
```

Nol perubahan pada logika trading. Grafik tetap murni visual.