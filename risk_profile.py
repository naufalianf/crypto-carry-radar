#!/usr/bin/env python3
"""Profil risiko: satu saklar untuk leverage + jumlah posisi yang muat.

Kenapa di FILE, bukan slider di web: dashboard cuma membaca raw.githubusercontent.com,
tidak ada jalur tulis. Slider yang benar-benar mengubah bot berarti token tulis hidup
di browser — siapa pun yang buka devtools bisa menyuruh bot beli. Jadi web MENAMPILKAN,
file MENENTUKAN.

Kenapa leverage tidak menaikkan risiko per posisi: carry delta-neutral tidak punya
eksposur arah (long spot + short perp, nominal sama). Leverage di sini menghemat
MARGIN, bukan bertaruh arah. Yang benar-benar naik adalah risiko likuidasi kaki perp:
margin ISOLATED, jadi kalau harga naik sampai margin perp habis, Binance menutup paksa
short perp TANPA melihat spot sedang untung — spot lalu jadi posisi terbuka tanpa lindung.

Karena itu tiap level menuntut jarak likuidasi minimum yang berbeda, dan skala ini
TIDAK menaikkan batas rugi: kill switch 1%/2%/3% sama di semua level.
"""

import json
import os

import risk

HERE = os.path.dirname(os.path.abspath(__file__))
BERKAS = os.environ.get("RISK_PROFILE_FILE", os.path.join(HERE, "risk_profile.json"))

# File hilang / rusak / level tak dikenal -> profil paling konservatif.
# Bukan error: bot tetap boleh jalan, tapi tidak boleh jalan lebih agresif karena file rusak.
BAWAAN = "aman"
SEMUA = ("aman", "sedang", "agresif")

# max_pos sengaja sama: yang membedakan level adalah leverage (efisiensi modal),
# bukan izin menumpuk lebih banyak posisi berisiko.
PROFIL = {
    "aman":    {"leverage": 1, "max_pos": 3, "label": "Aman",    "liq_min_pct": 60.0},
    "sedang":  {"leverage": 2, "max_pos": 3, "label": "Sedang",  "liq_min_pct": 38.0},
    "agresif": {"leverage": 3, "max_pos": 3, "label": "Agresif", "liq_min_pct": 26.0},
}


def _bersih(nama):
    p = PROFIL.get(nama)
    if p is None:
        return None
    lev = int(p["leverage"])
    if lev < 1 or lev > 3:
        return None
    return dict(p)


def muat(berkas=None):
    """(nama_aktif, profil_efektif, catatan). Tidak pernah melempar: fail closed ke BAWAAN."""
    berkas = berkas or BERKAS
    catatan = ""
    nama = BAWAAN
    try:
        with open(berkas, encoding="utf-8") as f:
            data = json.load(f)
        kandidat = str(data.get("aktif", BAWAAN)).strip().lower()
        if _bersih(kandidat) is None:
            catatan = f"profil {kandidat!r} tidak dikenal — pakai {BAWAAN}"
        else:
            nama = kandidat
    except FileNotFoundError:
        catatan = f"{os.path.basename(berkas)} tidak ada — pakai {BAWAAN}"
    except (json.JSONDecodeError, OSError, AttributeError, TypeError) as e:
        catatan = f"{os.path.basename(berkas)} tidak terbaca ({type(e).__name__}) — pakai {BAWAAN}"
    return nama, _bersih(nama) or dict(PROFIL[BAWAAN]), catatan


def posisi_efektif(modal, leverage, notional, max_pos):
    """Berapa posisi yang benar-benar muat di modal.

    Satu posisi = spot penuh (notional) + margin perp (notional / leverage).
    Leverage 1x: 3000 / (600 + 600) = 2 posisi. Leverage 3x: 3000 / (600 + 200) = 3 posisi.
    Inilah satu-satunya cara leverage menambah hasil: modal yang sama, posisi lebih banyak.
    """
    if notional <= 0 or leverage <= 0 or modal <= 0:
        return 0
    per_posisi = notional * (1.0 + 1.0 / leverage)
    return max(min(int(modal // per_posisi), int(max_pos)), 0)


def jarak_likuidasi_pct(leverage):
    """Jarak harga naik sampai short perp dilikuidasi, dalam persen dari harga entry.

    Pakai rumus risk.py supaya angka di dashboard dan angka di bot satu sumber.
    """
    liq = risk.harga_likuidasi_short(100.0, leverage)
    return (liq / 100.0 - 1.0) * 100.0


def ringkas(modal, notional):
    """Ringkasan semua level untuk dashboard. Angka dihitung di sini, bukan di JS."""
    out = []
    for nama in SEMUA:
        p = PROFIL[nama]
        lev = p["leverage"]
        out.append({
            "nama": nama,
            "label": p["label"],
            "leverage": lev,
            "max_pos": p["max_pos"],
            "posisi_efektif": posisi_efektif(modal, lev, notional, p["max_pos"]),
            "margin_per_posisi": round(notional / lev, 2),
            "modal_per_posisi": round(notional * (1.0 + 1.0 / lev), 2),
            "notional_maks": round(notional * posisi_efektif(modal, lev, notional, p["max_pos"]), 2),
            "jarak_likuidasi_pct": round(jarak_likuidasi_pct(lev), 1),
            "liq_min_pct": p["liq_min_pct"],
        })
    return out


def cek_margin_profil(entry, mark, leverage, liq_min_pct=None):
    """(level, jarak_pct, liq). Jarak diukur RELATIF terhadap jarak saat entry.

    risk.cek_margin pakai ambang absolut 40/20/10% — di 3x jarak saat entry sudah 33%,
    jadi level 'waspada' menyala sejak detik pertama dan alarm jadi tidak berguna.
    Di sini yang dibaca adalah sisa jarak sebagai persen dari jarak awal: 3x yang baru
    naik 5% masih ~85% jarak tersisa (aman), 3x yang naik 20% tinggal ~32% (bahaya).

    `liq_min_pct` adalah syarat ENTRY, bukan lantai runtime: dipakai muat() untuk
    memastikan level ini memang memberi jarak awal yang dijanjikan.
    """
    try:
        liq = risk.harga_likuidasi_short(entry, leverage)
        awal = (liq / entry - 1.0) * 100.0
        if mark <= 0 or awal <= 0:
            raise ValueError
        jarak = (liq / mark - 1.0) * 100.0
    except (ValueError, TypeError, ZeroDivisionError):
        return "darurat", 0.0, 0.0
    if jarak <= 0:
        return "darurat", jarak, liq
    sisa = jarak / awal * 100.0
    if sisa < 15.0:
        return "darurat", jarak, liq
    if sisa < 35.0:
        return "bahaya", jarak, liq
    if sisa < 60.0:
        return "waspada", jarak, liq
    return None, jarak, liq


def selfcheck():
    nama, p, catatan = muat("/tmp/tidak-ada-profil.json")
    assert nama == BAWAAN and p["leverage"] == 1, "file hilang harus fail closed ke aman"

    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"aktif": "ngawur"}, f)
        jalur = f.name
    nama, p, catatan = muat(jalur)
    assert nama == "aman" and "tidak dikenal" in catatan, "level asing harus fail closed"
    with open(jalur, "w") as f:
        f.write("{rusak")
    nama, p, catatan = muat(jalur)
    assert nama == "aman" and "tidak terbaca" in catatan, "file rusak harus fail closed"
    os.unlink(jalur)

    # leverage menghemat margin, bukan menaikkan notional
    assert posisi_efektif(3000, 1, 600, 3) == 2, posisi_efektif(3000, 1, 600, 3)
    assert posisi_efektif(3000, 2, 600, 3) == 3
    assert posisi_efektif(3000, 3, 600, 3) == 3
    assert posisi_efektif(3000, 3, 600, 2) == 2, "max_pos harus tetap memotong"
    assert posisi_efektif(0, 1, 600, 3) == 0, "modal 0 -> nol posisi"

    # jarak likuidasi turun tajam dengan leverage (ini risiko sebenarnya)
    j1, j2, j3 = (jarak_likuidasi_pct(x) for x in (1, 2, 3))
    assert 98 < j1 < 100 and 48 < j2 < 51 and 32 < j3 < 34, (j1, j2, j3)
    assert j1 > j2 > j3

    # invarian: selama harga naik, level tidak boleh MEMBAIK
    urut = {"darurat": 3, "bahaya": 2, "waspada": 1, None: 0}
    for lev in (1, 2, 3):
        liq = risk.harga_likuidasi_short(100.0, lev)
        sebelumnya = 0
        for mark in [100 + i * (liq * 0.98 - 100) / 20 for i in range(21)]:
            lvl = cek_margin_profil(100, mark, lev)[0]
            assert urut[lvl] >= sebelumnya, (lev, mark, lvl)
            sebelumnya = urut[lvl]
    # titik-titik jelas
    assert cek_margin_profil(100, 101, 3)[0] is None, "baru naik 1% harus aman"
    assert cek_margin_profil(100, 120, 1)[0] is None, "1x naik 20% masih sangat jauh"
    assert cek_margin_profil(100, 190, 1)[0] == "darurat", "1x mendekati likuidasi"
    liq3 = risk.harga_likuidasi_short(100.0, 3)
    assert cek_margin_profil(100, liq3 * 0.98, 3)[0] == "darurat", "hampir likuidasi harus darurat"
    # input tak valid -> darurat (fail closed)
    assert cek_margin_profil(0, 100, 3)[0] == "darurat"
    # syarat entry tiap level memang memberi jarak awal yang dijanjikan
    for nama in SEMUA:
        assert jarak_likuidasi_pct(PROFIL[nama]["leverage"]) >= PROFIL[nama]["liq_min_pct"]

    r = ringkas(3000.0, 600.0)
    assert len(r) == 3 and [x["nama"] for x in r] == list(SEMUA)
    assert r[0]["posisi_efektif"] == 2 and r[1]["posisi_efektif"] == 3
    assert r[0]["notional_maks"] == 1200.0 and r[2]["notional_maks"] == 1800.0
    print(f"selfcheck OK (aman 1x {r[0]['posisi_efektif']} posisi / {r[0]['jarak_likuidasi_pct']}% | "
          f"sedang 2x {r[1]['posisi_efektif']} / {r[1]['jarak_likuidasi_pct']}% | "
          f"agresif 3x {r[2]['posisi_efektif']} / {r[2]['jarak_likuidasi_pct']}%)")


if __name__ == "__main__":
    selfcheck()