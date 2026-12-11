#!/usr/bin/env python3
"""Metrik jujur dari kurva PnL paper carry (web/paper.json).

  python3 web/metrik.py            # cetak + selftest
  python3 web/metrik.py --json     # JSON untuk /api/metrik

Max drawdown dihitung dari kurva equity (modal + pnl kumulatif), bukan dari
PnL yang selalu negatif. Sharpe memakai bar yang ada apa adanya, termasuk bar
flat, dan di-annualize dengan jumlah bar riil per tahun.
"""
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER = os.path.join(HERE, "paper.json")


def metrik(curve, modal):
    """curve = [[ts_detik, pnl_kumulatif], ...]; modal = modal buku awal."""
    if len(curve) < 3:
        return None
    eq = [modal + p for _, p in curve]
    ts = [t for t, _ in curve]
    peak, mdd_abs, mdd_pct = eq[0], 0.0, 0.0
    for v in eq:
        peak = max(peak, v)
        dd = v - peak
        if dd < mdd_abs:
            mdd_abs, mdd_pct = dd, dd / peak * 100
    rets = [eq[i] / eq[i - 1] - 1 for i in range(1, len(eq)) if eq[i - 1]]
    sd = statistics.pstdev(rets) if len(rets) > 1 else 0.0
    span_thn = (ts[-1] - ts[0]) / (365 * 86400) if ts[-1] > ts[0] else 0
    n_per_thn = len(rets) / span_thn if span_thn > 0 else 0
    sharpe = statistics.mean(rets) / sd * math.sqrt(n_per_thn) if sd and n_per_thn else 0.0
    total = eq[-1] - modal
    mdd_usd = -mdd_abs
    return {
        "n_bar": len(eq),
        "hari": round(span_thn * 365, 1),
        "modal": modal,
        "equity": round(eq[-1], 2),
        "pnl_total": round(total, 2),
        "return_pct": round(total / modal * 100, 2),
        "mdd_usd": round(mdd_usd, 2),
        "mdd_pct": round(abs(mdd_pct), 2),
        "sharpe": round(sharpe, 2),
        "recovery_factor": round(total / mdd_usd, 2) if mdd_usd else None,
    }


def muat(path=PAPER):
    if not os.path.exists(path):
        return None
    d = json.load(open(path))
    return metrik(d.get("curve") or [], d.get("modal_buku") or 0)


def selfcheck():
    mod = 1000
    # naik 10%, turun 20% dari puncak -> mdd 20% dari 1100 = 200
    c = [[0, 0], [1, 100], [2, -100], [3, -120]]
    m = metrik(c, mod)
    assert m["mdd_usd"] == 220.0, m  # puncak 1100, palung 880 -> 220
    assert m["mdd_pct"] == 20.0, m
    assert m["pnl_total"] == -120.0, m
    # kurva datar -> sharpe 0, mdd 0
    f = metrik([[0, 0], [1, 0], [2, 0]], mod)
    assert f["sharpe"] == 0.0 and f["mdd_pct"] == 0.0, f
    # drawdown dihitung dari equity, bukan dari pnl negatif: pnl -50 setelah +100 bukan mdd terbesar
    g = metrik([[0, 0], [1, 100], [2, 50], [3, -50]], mod)
    assert g["mdd_usd"] == 150.0, g  # puncak 1100 -> palung 950
    assert metrik([[0, 0]], mod) is None
    print("metrik selfcheck OK")


if __name__ == "__main__":
    selfcheck()
    if "--json" in sys.argv:
        print(json.dumps(muat() or {}, indent=1))
    else:
        m = muat()
        if not m:
            print("belum ada data paper")
        else:
            for k, v in m.items():
                print(f"{k:16s} {v}")
