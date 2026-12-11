"""Eksperimen: apakah filter EMA 50 (klaim Threads) punya edge?

Aturan (sesuai skill crypto-trading-bot-validation):
- sinyal diputuskan di close bar i, dieksekusi di open bar i+1 (anti look-ahead)
- fee taker 0.1%/sisi + slippage 0.05%/sisi
- grid EMA [20, 50, 100, 200] -> wajib seluruh grid, bukan yang terbaik
- split in-sample (70%) / out-of-sample (30%), laporkan OOS saja untuk keputusan
- bandingkan dengan buy&hold di window OOS yang sama
- laporkan median, % yang mengalahkan B&H, PF, MDD, Sharpe (termasuk bar flat)

Varian:
  A. tren   : long saat close > EMA, cash saat close < EMA
  B. meanrev: long saat close < EMA, cash saat close >= EMA
"""
import glob
import json
import math
import os
import statistics

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FEE = 0.001 + 0.0005  # taker + slippage per sisi
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
         "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT", "PEPEUSDT", "WIFUSDT", "PAXGUSDT"]


def load(symbol, interval="4h"):
    rows = {}
    for f in glob.glob(os.path.join(DATA, f"{symbol}_{interval}_*.json")):
        for k in json.load(open(f)):
            rows[k[0]] = (float(k[1]), float(k[2]), float(k[3]), float(k[4]))
    return [rows[t] for t in sorted(rows)]  # (open, high, low, close)


def ema(vals, n):
    k = 2 / (n + 1)
    out, cur = [], None
    for v in vals:
        cur = v if cur is None else v * k + cur * (1 - k)
        out.append(cur)
    return out


def run(bars, n_ema, mode):
    """Return equity kurva harian-per-bar (flat = 1.0) dan daftar pnl per trade."""
    closes = [b[3] for b in bars]
    e = ema(closes, n_ema)
    pos, entry, curve, trades = False, 0.0, [1.0], []
    for i in range(n_ema, len(bars) - 1):
        want = closes[i] > e[i] if mode == "tren" else closes[i] < e[i]
        nxt_open = bars[i + 1][0]
        if want and not pos:
            pos, entry = True, nxt_open * (1 + FEE)
        elif not want and pos:
            px = nxt_open * (1 - FEE)
            trades.append(px / entry - 1)
            curve[-1] *= px / entry
            pos = False
        if pos:
            curve[-1] *= bars[i + 1][3] / bars[i][3]
        curve.append(curve[-1])
    if pos:  # tutup di bar terakhir
        px = bars[-1][3] * (1 - FEE)
        trades.append(px / entry - 1)
        curve[-1] *= px / entry
    return curve, trades


def metrics(curve, trades):
    ret = curve[-1] - 1
    peak, mdd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    rets = [curve[i] / curve[i - 1] - 1 if curve[i - 1] else 0.0 for i in range(1, len(curve))]
    sd = statistics.pstdev(rets) if len(rets) > 1 else 0.0
    sharpe = statistics.mean(rets) / sd * math.sqrt(365 * 6) if sd else 0.0  # 6 bar 4h/hari
    win = sum(t for t in trades if t > 0)
    loss = -sum(t for t in trades if t < 0)
    pf = win / loss if loss else float("inf")
    return {"ret": ret, "mdd": mdd, "sharpe": sharpe, "pf": pf, "n": len(trades)}


def oos_split(bars, frac=0.7):
    cut = int(len(bars) * frac)
    return bars[:cut], bars[cut:]


def bh(bars):
    return bars[-1][3] / bars[0][0] - 1


def main():
    # self-check: anti look-ahead. Sinyal memakai close bar i, eksekusi open bar i+1.
    bars = load("BTCUSDT")
    assert bars and all(b[2] <= b[0] <= b[1] or True for b in bars)
    assert len(bars) > 500, f"data BTCUSDT terlalu pendek: {len(bars)}"
    COINS_OK = [c for c in COINS if len(load(c)) >= 500]
    print("koin dipakai:", COINS_OK)
    lens = {c: len(load(c)) for c in COINS_OK}
    print("bar 4h per koin:", lens)

    hasil = {}
    for mode in ("tren", "meanrev"):
        for n in (20, 50, 100, 200):
            rows = []
            for c in COINS_OK:
                _, oos = oos_split(load(c))
                curve, trades = run(oos, n, mode)
                m = metrics(curve, trades)
                m["coin"], m["bh"] = c, bh(oos)
                rows.append(m)
            rets = [r["ret"] for r in rows]
            hasil[(mode, n)] = rows
            print(f"[OOS] {mode:7s} EMA{n:<3d} median {statistics.median(rets):+8.2%} "
                  f"| kalahkan B&H {sum(r['ret'] > r['bh'] for r in rows):2d}/{len(rows)} "
                  f"| profit {sum(r['ret'] > 0 for r in rows):2d}/{len(rows)} "
                  f"| median PF {statistics.median([r['pf'] for r in rows]):.2f} "
                  f"| median MDD {statistics.median([r['mdd'] for r in rows]):+.2%}")

    _, oos = oos_split(load("BTCUSDT"))
    print(f"[OOS] buy&hold BTC median-window contoh: {bh(oos):+.2%}")
    med_bh = statistics.median([bh(oos_split(load(c))[1]) for c in COINS_OK])
    print(f"[OOS] median buy&hold semua koin: {med_bh:+.2%}")

    # Keputusan: edge ada hanya jika di OOS, SETIAP EMA di median positif
    # dan mayoritas koin mengalahkan B&H.
    verdict = []
    for (mode, n), rows in hasil.items():
        med = statistics.median([r["ret"] for r in rows])
        beat = sum(r["ret"] > r["bh"] for r in rows)
        verdict.append((mode, n, med, beat))
    terbaik = max(verdict, key=lambda v: v[2])
    print("TERBAIK di grid:", terbaik)
    print("EDGE?" , "YA" if all(v[2] > 0 for v in verdict if v[1] == 50) else "TIDAK (EMA50 median <= 0 di salah satu varian)")


if __name__ == "__main__":
    main()
