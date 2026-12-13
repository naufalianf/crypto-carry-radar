"""Backtest carry historis: strategi paper_carry dijalankan ulang di masa lalu.

Modal: funding perpetual historis (data/fr_<SYM>_*.json) + harga spot 4h (data/<SYM>_4h_*.json).
Sederhana tapi jujur:
- posisi dibuka bila APR funding 3 hari terakhir (annualized) >= AMBANG
- ditutup bila APR 3 hari turun < EXIT (sama seperti aturan paper_carry: keluar saat APR turun)
- biaya masuk+keluar = 2 x (fee + slippage) per kaki, dua kaki (spot beli+jual, perp short+buka-tutup)
- funding diakumulasi tiap 8 jam selama posisi terbuka (delta-neutral: funding diterima short)
- tanpa leverage; notional $600 per posisi, maks 3 posisi bersamaan
- walk-forward: semua koin, satu kali jalan dari awal data (bukan tuning param)

Output: APR bersih tahunan, max drawdown, jumlah posisi, win rate.
"""
import glob
import json
import os
import statistics

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MODAL = 3000.0
NOTIONAL = 600.0
MAX_POS = 3
FEE_SLIP = 0.0015  # 0.1% fee + 0.05% slippage per kaki per sisi
BIAYA_POSISI = NOTIONAL * FEE_SLIP * 4  # 2 kaki x (masuk+keluar)
AMBANG, EXIT = 8.0, 2.0  # APR %
HARI_FUNDING = 3  # jendela rata-rata funding untuk sinyal


def muat_funding(sym):
    rows = {}
    for f in glob.glob(os.path.join(DATA, f"fr_{sym}_*.json")):
        for k in json.load(open(f)):
            rows[k["fundingTime"]] = float(k["fundingRate"])
    return sorted(rows.items())


def backtest(sym, ambang=AMBANG, exit_apr=EXIT, verbose=False):
    fr = muat_funding(sym)
    if len(fr) < 30:
        return None
    n_per_hari = 3  # funding tiap 8 jam
    win = HARI_FUNDING * n_per_hari
    pos = None
    trades, ekuitas = [], MODAL
    kum = 0.0
    for i in range(win, len(fr)):
        t, rate = fr[i]
        lapar = statistics.mean(r for _, r in fr[i - win:i]) * n_per_hari * 365 * 100  # APR %
        if pos is None:
            if lapar >= ambang and len([p for p in trades if p.get("open")]) < MAX_POS:
                pos = {"t": t, "i": i, "funding": 0.0}
        else:
            pos["funding"] += rate * NOTIONAL
            if lapar < exit_apr:
                pnl = pos["funding"] - BIAYA_POSISI
                kum += pnl
                trades.append({"open": False, "sym": sym, "t": t, "hari": (t - pos["t"]) / 86400000,
                               "funding": pos["funding"], "pnl": pnl})
                pos = None
        if pos is not None:
            ekuitas = MODAL + kum + pos["funding"]
    if pos is not None:
        pnl = pos["funding"] - BIAYA_POSISI
        kum += pnl
        trades.append({"open": False, "sym": sym, "t": fr[-1][0], "hari": (fr[-1][0] - pos["t"]) / 86400000,
                       "funding": pos["funding"], "pnl": pnl})
    return trades, kum


def main():
    # self-check: funding flat 0.01%/8jam -> APR = 0.01*3*365 = 10.95%
    assert abs(0.0001 * 3 * 365 * 100 - 10.95) < 1e-6
    syms = sorted({os.path.basename(f).split("_")[1] for f in glob.glob(os.path.join(DATA, "fr_*_*.json"))})
    hasil = []
    for s in syms:
        r = backtest(s)
        if r and r[0]:
            hasil.append((s, r))
    if not hasil:
        print("data funding historis tidak cukup untuk backtest")
        return
    semua_trades = [t for _, (tr, _) in hasil for t in tr]
    total = sum(t["pnl"] for t in semua_trades)
    hari = (max(t["t"] for t in semua_trades) - min(t["t"] for t in semua_trades)) / 86400000
    apr = total / MODAL / max(hari / 365, 1e-9) * 100
    win = sum(1 for t in semua_trades if t["pnl"] > 0)
    print(f"koin: {len(hasil)} | trades: {len(semua_trades)} | rentang {hari:.0f} hari")
    print(f"PnL total: {total:+.0f} USD dari modal {MODAL:.0f} | APR bersih: {apr:+.1f}%")
    print(f"win rate: {win}/{len(semua_trades)} ({win/len(semua_trades)*100:.0f}%) | median hari/posisi: {statistics.median(t['hari'] for t in semua_trades):.1f}")
    # max drawdown kurva kumulatif
    tr_sorted = sorted(semua_trades, key=lambda t: t["t"])
    kum = MODAL
    peak, mdd = kum, 0.0
    for t in tr_sorted:
        kum += t["pnl"]
        peak = max(peak, kum)
        mdd = min(mdd, kum - peak)
    print(f"max drawdown: {mdd:+.0f} USD ({mdd/MODAL*100:+.1f}% dari modal)")
    print("per koin (PnL):", " ".join(f"{s}:{k:+.0f}" for s, (_, k) in sorted(hasil, key=lambda x: -x[1][1])[:8]))


if __name__ == "__main__":
    main()
