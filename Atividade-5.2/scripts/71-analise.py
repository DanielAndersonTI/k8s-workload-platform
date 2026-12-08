#!/usr/bin/env python3
"""Calcula as comparacoes da V7 a partir do consolidado da V6.

Uso:
    python3 71-analise.py --dir dados

Le dados/consolidado.csv e grava dados/analise.csv e dados/analise.txt. Cada
linha agrega as repeticoes de uma celula (app, nivel, config) pela media e
mostra a variacao em relacao a BASE do mesmo app e nivel. A reserva de CPU e de
memoria usa o request por pod vezes as replicas medias; na VPA-A, usa o ultimo
alvo do VPA dentro do regime.

Nao emite veredito sobre as hipoteses. Fornece os numeros que a secao 3 usa.
"""
import argparse
import csv
import math
import os
import sys

CONFIGS = ["base", "hpaa", "hpab", "vpaa", "vpab"]
APPS = ["cpu-workload", "memory-workload", "io-workload"]
NIVEIS = ["medio", "alto"]
REPS = ["r1", "r2"]
ROTULO = {"base": "BASE", "hpaa": "HPA-A", "hpab": "HPA-B",
          "vpaa": "VPA-A", "vpab": "VPA-B"}
REQ_PADRAO = {
    "cpu-workload": {"cpu": 250.0, "mem": 128.0},
    "memory-workload": {"cpu": 250.0, "mem": 512.0},
    "io-workload": {"cpu": 100.0, "mem": 128.0},
}


def numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def cpu_milicores(valor):
    if valor is None:
        return None
    v = str(valor).strip()
    if not v:
        return None
    try:
        if v.endswith("n"):
            return float(v[:-1]) / 1e6
        if v.endswith("u"):
            return float(v[:-1]) / 1e3
        if v.endswith("m"):
            return float(v[:-1])
        return float(v) * 1000.0
    except ValueError:
        return None


def memoria_mib(valor):
    if valor is None:
        return None
    v = str(valor).strip()
    if not v:
        return None
    for sufixo, fator in (("Ki", 1 / 1024.0), ("Mi", 1.0), ("Gi", 1024.0),
                          ("K", 1 / 1024.0), ("M", 1.0), ("G", 1024.0)):
        if v.endswith(sufixo):
            try:
                return float(v[:-len(sufixo)]) * fator
            except ValueError:
                return None
    try:
        return float(v) / (1024.0 * 1024.0)
    except ValueError:
        return None


def ler(caminho):
    linhas = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for campo in ("p95_ms", "rps", "cpu_mcpu_media", "mem_mib_media",
                          "replicas_regime_media", "erros_503", "eviccoes_vpa"):
                r[campo] = numero(r.get(campo))
            linhas.append(r)
    return linhas


def media(valores):
    vals = [v for v in valores if v is not None and not math.isnan(v)]
    return (sum(vals) / len(vals)) if vals else None


def agregar(linhas, app, nivel, config):
    sel = [l for l in linhas if l["app"] == app and l["level"] == nivel
           and l["config"] == config
           and l["repetition"] in (REPS if nivel == "alto" else ["r1"])]
    if not sel:
        return None
    p95 = [l["p95_ms"] for l in sel if l["p95_ms"] is not None]
    rps = [l["rps"] for l in sel if l["rps"] is not None]
    replicas = media([l["replicas_regime_media"] for l in sel])
    cpu_uso = media([l["cpu_mcpu_media"] for l in sel])
    mem_uso = media([l["mem_mib_media"] for l in sel])
    erros = sum(l["erros_503"] or 0 for l in sel)
    eviccoes = sum(l["eviccoes_vpa"] or 0 for l in sel)

    reservas_cpu, reservas_mem = [], []
    for l in sel:
        rep = l["replicas_regime_media"]
        if rep is None:
            rep = 2.0
        cpu_pod = REQ_PADRAO[app]["cpu"]
        mem_pod = REQ_PADRAO[app]["mem"]
        if config == "vpaa":
            alvo_cpu = cpu_milicores(l.get("vpa_cpu_reg"))
            alvo_mem = memoria_mib(l.get("vpa_mem_reg"))
            if alvo_cpu and alvo_cpu > 0:
                cpu_pod = alvo_cpu
            if alvo_mem and alvo_mem > 0:
                mem_pod = alvo_mem
        reservas_cpu.append(cpu_pod * rep)
        reservas_mem.append(mem_pod * rep)

    return {
        "app": app, "level": nivel, "config": config, "n": len(sel),
        "p95": media(p95), "p95_min": min(p95) if p95 else None,
        "p95_max": max(p95) if p95 else None,
        "rps": media(rps), "rps_min": min(rps) if rps else None,
        "rps_max": max(rps) if rps else None,
        "replicas": replicas, "cpu_uso": cpu_uso, "mem_uso": mem_uso,
        "cpu_reserva": media(reservas_cpu), "mem_reserva": media(reservas_mem),
        "erros_503": erros,
        "eviccoes": eviccoes,
    }


def pct(base, valor):
    if base is None or valor is None or base == 0:
        return None
    return (valor - base) / base * 100.0


def fmt(valor, casas=1):
    if valor is None:
        return ""
    return ("%." + str(casas) + "f") % valor


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="dados")
    args = ap.parse_args()
    caminho = os.path.join(args.dir, "consolidado.csv")
    if not os.path.exists(caminho):
        sys.exit("consolidado inexistente: %s" % caminho)

    linhas = ler(caminho)
    celulas = []
    for app in APPS:
        for nivel in NIVEIS:
            base = agregar(linhas, app, nivel, "base")
            base_p95 = base["p95"] if base else None
            base_rps = base["rps"] if base else None
            for config in CONFIGS:
                c = agregar(linhas, app, nivel, config)
                if not c:
                    continue
                c["delta_p95"] = pct(base_p95, c["p95"])
                c["delta_rps"] = pct(base_rps, c["rps"])
                c["razao_cpu"] = (c["cpu_uso"] / c["cpu_reserva"]
                                  if c["cpu_uso"] is not None
                                  and c["cpu_reserva"] else None)
                c["razao_mem"] = (c["mem_uso"] / c["mem_reserva"]
                                  if c["mem_uso"] is not None
                                  and c["mem_reserva"] else None)
                celulas.append(c)

    ordem = {c: i for i, c in enumerate(CONFIGS)}
    celulas.sort(key=lambda c: (APPS.index(c["app"]), NIVEIS.index(c["level"]),
                                ordem[c["config"]]))

    colunas = ["app", "level", "config", "n", "p95", "p95_min", "p95_max",
               "delta_p95", "rps", "rps_min", "rps_max", "delta_rps",
               "replicas", "cpu_uso", "cpu_reserva", "razao_cpu", "mem_uso",
               "mem_reserva", "razao_mem", "erros_503", "eviccoes"]
    with open(os.path.join(args.dir, "analise.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(colunas)
        for c in celulas:
            w.writerow([fmt(c[k], 3) if isinstance(c.get(k), float) else c.get(k, "")
                        for k in colunas])

    saida = ["Analise V7 por celula. p95 em ms, vazao em req/s, CPU em "
             "milicores, memoria em MiB.",
             "delta_p95 e delta_rps comparam com a BASE do mesmo app e nivel; "
             "valor negativo em p95 indica queda.",
             "Reserva = request por pod vezes replicas medias; na VPA-A, ultimo "
             "alvo do VPA no regime.",
             ""]
    for app in APPS:
        for nivel in NIVEIS:
            sel = [c for c in celulas if c["app"] == app and c["level"] == nivel]
            if not sel:
                continue
            saida.append("## %s / %s" % (app, nivel))
            saida.append("%-6s %4s %8s %8s %8s %8s %6s %7s %7s %5s %4s" % (
                "config", "n", "p95", "dP95%", "rps", "dRPS%", "repMed",
                "cpuUso", "cpuRes", "503", "evic"))
            for c in sel:
                saida.append("%-6s %4d %8s %8s %8s %8s %6s %7s %7s %5d %4d" % (
                    ROTULO[c["config"]], c["n"], fmt(c["p95"]),
                    fmt(c["delta_p95"]), fmt(c["rps"], 2),
                    fmt(c["delta_rps"]), fmt(c["replicas"], 1),
                    fmt(c["cpu_uso"], 0), fmt(c["cpu_reserva"], 0),
                    c["erros_503"], c["eviccoes"]))
            saida.append("")
    texto = "\n".join(saida) + "\n"
    with open(os.path.join(args.dir, "analise.txt"), "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto, end="")


if __name__ == "__main__":
    main()
