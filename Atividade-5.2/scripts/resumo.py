#!/usr/bin/env python3
"""Resumo de uma saida do gerador, com corte opcional do inicio da janela.

Uso:
    python3 resumo.py saida.csv [--skip 5]

Imprime uma linha com o corte, o numero de amostras, a vazao, os percentis, a
media, os erros e a distribuicao de codigos. O corte descarta os primeiros
segundos, que incluem conexao e aquecimento.
"""
import argparse
import csv


def percentil(valores, p):
    if not valores:
        return float("nan")
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(ordenados) - 1)
    return ordenados[f] + (ordenados[c] - ordenados[f]) * (k - f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--skip", type=float, default=0.0)
    args = ap.parse_args()

    with open(args.csv, newline="") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        print("corte_s=%.1f amostras=0" % args.skip)
        return

    inicio = float(linhas[0]["ts_unix"]) + args.skip
    sel = [r for r in linhas if float(r["ts_unix"]) >= inicio]
    if not sel:
        print("corte_s=%.1f amostras=0" % args.skip)
        return

    lat = [float(r["latencia_ms"]) for r in sel]
    ts = [float(r["ts_unix"]) for r in sel]
    span = ts[-1] - ts[0]
    rps = (len(sel) - 1) / span if span > 0 else float("nan")
    status = {}
    for r in sel:
        status[r["status"]] = status.get(r["status"], 0) + 1
    erros = sum(v for k, v in status.items() if k != "200")
    codigos = " ".join("%s=%d" % (k, v) for k, v in sorted(status.items()))

    print(
        "corte_s=%.1f amostras=%d rps=%.2f p50_ms=%.2f p95_ms=%.2f p99_ms=%.2f "
        "max_ms=%.2f media_ms=%.2f erros=%d %s"
        % (
            args.skip,
            len(sel),
            rps,
            percentil(lat, 50),
            percentil(lat, 95),
            percentil(lat, 99),
            max(lat),
            sum(lat) / len(lat),
            erros,
            codigos,
        )
    )


if __name__ == "__main__":
    main()
