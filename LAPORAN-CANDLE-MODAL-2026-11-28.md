# Laporan: Tombol Perbesar Grafik Candle

Tanggal: 2026-11-28
Commit: `f5c5563`
Live: https://crypto-carry-radar-webvercel.vercel.app/

---

## 1. Permintaan

> "hanya saja ada opsi menu candlenya bisa diperbesar juga, semacam ada tombol memperbesar, agar pop up di tengah, tapi belakangnya masih terlihat hanya blur aja"

Dock kanan sudah disetujui. Sekarang tambah tombol **perbesar** yang membuka grafik di tengah layar dengan latar diburamkan.

## 2. Solusi

Tombol `perbesar` di header grafik (sebelah `tutup`). Ditekan sekali -> grafik pindah ke `<dialog>` tengah, tombolnya berubah jadi `perkecil`.

### Kenapa `<dialog>` native

- Esc menutup otomatis, tanpa kode
- Fokus terkunci di dalam dialog (tab tidak lari ke tabel belakang)
- `::backdrop` = satu baris CSS untuk blur
- Nol dependency, nol library

### Kartu grafik DIPINDAH, bukan digandakan

```js
cRumah = card.parentNode;
cm.appendChild(card);   // node yang sama, cuma pindah induk
cm.showModal();
```

Alasan: kalau digandakan, ada dua SVG dengan dua state crosshair dan dua fetch. Dengan dipindah, `#c-svg`, `#c-tip`, `cGeom`, dan `cK` tetap satu. Saat ditutup, kartu dikembalikan ke `cRumah`.

Konsekuensi yang harus diperbaiki: semua selector yang semula `#chart .cint` jadi putus saat kartu keluar dari `#chart`. Diganti ke `.chart .cint` (3 tempat).

### Backdrop

```css
#cm::backdrop{background:#05070bb3;backdrop-filter:blur(7px)}
```

Diuji di live: `backdropFilter = blur(7px)`, `backgroundColor = rgba(5,7,11,0.7)`. Tabel di belakang tetap terlihat, hanya kabur.

## 3. Cacat yang ditemukan dan diperbaiki

### Cacat 1: viewBox tidak pernah ditulis ulang

`drawCandles` punya parameter tinggi `H`, tapi `viewBox` cuma ada di HTML statis (`0 0 720 420`). Akibatnya menghitung tinggi baru **tidak berpengaruh apa pun** ke tinggi di layar — SVG memakai aspect-ratio dari viewBox.

Gejala terukur: modal HP `svgH = 189px`, padahal dock `198px`. Tombol "perbesar" **mengecilkan** grafik.

Perbaikan:
```js
svgEl.setAttribute("viewBox", `0 0 ${W} ${H}`);
```

### Cacat 2: tinggi modal terlalu konservatif

Percobaan pertama membatasi tinggi `0,85 × lebar`. Hasil HP cuma `275px` (+39%). Untuk grafik candle, memanjang ke bawah justru lebih mudah dibaca.

Perbaikan: batas `1,2 × lebar`, tinggi layar `0,82`.

```js
function ukuranModal() {
  const w = Math.min(innerWidth * 0.94, 1300);
  const h = Math.min(innerHeight * 0.82, w * 1.2);
  return { wpx: Math.round(w), H: Math.round(720 * h / w) };
}
```

Lebar dan tinggi dihitung **sekali** lalu dipakai bersama, supaya SVG tidak gepeng dan tidak ada ruang kosong.

### Cacat 3: teks sampah masuk ke file

Saat patch, string `数码CUT` tak sengaja tertulis ke dalam baris JS. Ditemukan di diff, langsung dihapus sebelum commit.

## 4. Hasil ukur (live)

### Desktop 1440×900

```
dock   svg 634x370
modal  dialog 1203x640, top 40, bottom 680   (vh 900)
       svg 1173x575                          -> 1,55x lebih besar
       backdrop blur(7px) rgba(5,7,11,0.7)
       docW 1265 <= 1280                     (tidak ada overflow)
```

### HP 390×844

```
dock   svg 340x198
modal  dialog 354x522, top 161, bottom 683   (vh 844)
       svg 324x389                           -> 1,96x lebih besar
       docW 390 = vw 390                     (tidak ada overflow)
```

### Crosshair di dalam modal

Geometri dihitung ulang karena `H` berubah. Diuji dengan kursor di tengah grafik modal:

```
2026-11-20 16:00 UTC
O 774.86  H 792.57
L 745.88  C 760.79
-1.82%
```

Sama persis dengan nilai sebelum modal dibuka (`45d7166`) — perhitungan harga tidak meleset setelah viewBox berubah.

### Jalur tutup

```
Esc                -> tutup, kartu balik, tombol jadi "perbesar", svg 721 -> 370
klik backdrop      -> tutup
tombol "tutup"     -> tutup panel + dialog sekaligus, tidak ada kartu hilang
tombol "perkecil"  -> tutup
tutup panel saat modal terbuka -> dialog kosong (0 anak), tidak ada kebocoran node
```

## 5. Yang sengaja TIDAK dibuat

- **Zoom/pan** di dalam modal. Itu butuh state transform + hitung ulang jarak antar candle, dan grafik ini nol fungsi keputusan. Bisa ditambah nanti kalau benar-benar dipakai untuk membaca pola.
- **Fullscreen API**. `<dialog>` sudah cukup; fullscreen menghilangkan header dan tombol tutup.
- **Animasi masuk**. Modal muncul langsung. Untuk elemen yang dibuka atas permintaan eksplisit, animasi 150ms hanya menambah delay.

## 6. Status

```
UI candle : dock kanan (desktop) + lompat instan (HP) + modal perbesar   SELESAI
Gate      : tidak tersentuh, tidak ada perubahan logika trading
MVP       : tidak berubah (kode 95%, order nyata 30%, uang asli 0%)
```

Grafik tetap murni visual. Tidak ada satu pun keputusan gate yang membaca candle, `#c-note`, atau `radar.json` dari panel ini.