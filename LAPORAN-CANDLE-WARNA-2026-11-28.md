# Laporan: Nama Simbol Hitam di Dalam Modal Candle

Tanggal: 2026-11-28
Commit: `946df8b`
Live: https://crypto-carry-radar-webvercel.vercel.app/

---

## 1. Gejala

> "kenapa tulisan coinnya pas diperbesar candlenya jadi berubah warna hitam"

Di dock, nama simbol (`ZECUSDT`) putih. Setelah ditekan ikon perbesar, nama simbol berubah **hitam** di atas latar panel gelap — praktis tidak terbaca.

Terukur:

| Kondisi | `color` elemen `#c-sym` |
|---|---|
| dock | `rgb(232, 238, 245)` |
| dalam `<dialog>` | `rgb(0, 0, 0)` |

Yang menarik: `#c-meta` (keterangan "4 jam · 120 candle · …") **tetap** abu-abu normal. Jadi bukan seluruh header jadi hitam — hanya elemen yang **tidak punya deklarasi `color` sendiri**.

## 2. Penyebab

`<dialog>` adalah elemen yang punya **UA stylesheet** khusus. Browser menetapkan:

```
dialog { color: canvastext; background-color: canvas; }
```

`canvastext` = hitam di skema terang.

Yang penting: deklarasi UA langsung pada elemen **mengalahkan** pewarisan (`inherit`) dari `body`. Jadi meskipun `body{color:var(--txt)}`, begitu elemen pindah ke dalam `<dialog>`, warnanya bukan lagi mewarisi `body` — dia pakai `canvastext`.

Mengapa `#c-sym` kena tapi `#c-meta` tidak:

```css
.chart .chead b{font:600 14px/1.3 var(--mono)}          /* tidak set color -> kena */
.chart .chead .meta2{color:var(--mut);font-size:12px}   /* set color -> aman */
.chart .cint button{...}  /* button punya UA color: buttontext, juga kena */
```

Ini murni karena `<dialog>` dibuka lewat `showModal()` dan kartu **dipindah DOM-nya** ke dalam dialog. Kalau kartu tidak pernah dipindah, bug ini tidak akan muncul.

## 3. Perbaikan (2 baris)

```css
:root{
  color-scheme:dark;   /* (1) beri tahu browser halaman ini gelap */
  ...
}
#cm{...; color:var(--txt)}   /* (2) set warna eksplisit di dialog */
```

- **(1) `color-scheme:dark`** membuat browser memakai palet gelap untuk semua kontrol dan nilai sistem — `canvastext` jadi putih, `canvas` jadi gelap. Ini perbaikan akar: semua elemen bawaan (termasuk yang belum ditulis) ikut benar.
- **(2) `color:var(--txt)` pada `#cm`** adalah sabuk pengaman. Kalau nanti ada browser yang tidak menghormati `color-scheme` di dalam dialog, warna tetap eksplisit.

## 4. Verifikasi

### Sebelum / sesudah (diukur dari `getComputedStyle`)

```
                    sebelum                    sesudah
dialog color        rgb(0, 0, 0)               rgb(232, 238, 245)
#c-sym              rgb(0, 0, 0)               rgb(232, 238, 245)
html color-scheme   normal                    dark
```

`rgb(232,238,245)` = persis `--txt`, sama dengan nilai di dock. Warna dock dan modal sekarang identik.

### Pindai seluruh isi modal

Semua 279 elemen di dalam `#cm` diperiksa: hitung luminansi `color` vs `background-color`, tandai yang selisihnya < 40 dan gelap.

```
elemen diperiksa : 279
teks kontras rendah : 0
```

Nol. Tidak ada elemen lain yang tersisa gelap — termasuk tombol selang (`1 jam / 4 jam / 1 hari`) yang punya `color: buttontext` bawaan.

### Pindai seluruh halaman (regresi `color-scheme`)

`color-scheme:dark` mengubah palet bawaan browser, jadi harus dipastikan tidak merusak tampilan yang sudah ada.

```
elemen dengan kontras rendah : 0
body background              : rgb(10, 13, 18)   (tidak berubah)
```

### Live

```
desktop  dock  rgb(232,238,245)
         modal rgb(232,238,245), dialog color sama, svg 575px
HP 390   modal rgb(232,238,245), docW 390 (tidak meluber)
```

## 5. Catatan untuk pengawasan

- Bug ini **hanya muncul karena kartu dipindah ke `<dialog>`**. Panel dock biasa tidak terpengaruh. Kalau nanti panel candle dibuat sebagai komponen yang bisa dirender di mana saja, properti `color` harus selalu eksplisit — jangan bergantung pada pewarisan dari `body`.
- `color-scheme:dark` sebaiknya dipertahankan meski bug ini sudah diperbaiki, karena memberi scrollbar dan kontrol form versi gelap yang konsisten dengan tema.
- Pola yang sama berlaku untuk `<dialog>` di mana pun di proyek ini nanti.

## 6. Status

```
UI candle : dock + modal + ikon + warna              SELESAI
Gate      : tidak tersentuh
MVP       : tidak berubah
```

Nol perubahan logika trading.