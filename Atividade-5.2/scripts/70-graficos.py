#!/usr/bin/env python3
"""Gera as figuras da V7 a partir do consolidado da V6.

Uso:
    python3 70-graficos.py --dir dados --saida figuras

Entradas:
    dados/consolidado.csv            uma linha por execucao (V6)
    dados/<run_id>/replicas.csv      serie temporal de replicas (V5)

Saidas em --saida:
    fig-1-replicas.png|pdf           replicas prontas ao longo do tempo, carga alta
    fig-2-desempenho.png|pdf         p95 e vazao por configuracao e nivel
    fig-3-recursos.png|pdf           uso medio e reserva por configuracao
    pontos-figuras.csv              os valores plotados, para conferencia

Cores: paleta categorica validada (azul, laranja, agua, amarelo, magenta) para
as cinco configuracoes; dois passos de azul para os niveis; azul e laranja para
uso e reserva. Barras de erro mostram metade da amplitude entre r1 e r2 quando
a celula de carga alta tem as duas repeticoes.
"""
import argparse
import csv
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

CONFIGS = ["base", "hpaa", "hpab", "vpaa", "vpab"]
APPS = ["cpu-workload", "memory-workload", "io-workload"]
NIVEIS = ["medio", "alto"]
REPS = ["r1", "r2"]

ROTULO_CONFIG = {
    "base": "BASE", "hpaa": "HPA-A", "hpab": "HPA-B",
    "vpaa": "VPA-A", "vpab": "VPA-B",
}
ROTULO_APP = {
    "cpu-workload": "CPU", "memory-workload": "Memória", "io-workload": "I/O",
}
COLUNA_PRONTAS = {
    "cpu-workload": "cpu_prontas", "memory-workload": "mem_prontas",
    "io-workload": "io_prontas",
}
REQ_PADRAO = {
    "cpu-workload": {"cpu": 250.0, "mem": 128.0},
    "memory-workload": {"cpu": 250.0, "mem": 512.0},
    "io-workload": {"cpu": 100.0, "mem": 128.0},
}

CORES = {
    "base": "#257de0", "hpaa": "#f47230", "hpab": "#00b894",
    "vpaa": "#f2a600", "vpab": "#ee7fac",
}
COR_MEDIO = "#7fb2ee"
COR_ALTO = "#1b5fae"
COR_USADO = "#257de0"
COR_RESERVA = "#f47230"
TINTA = "#191919"
TINTA_2 = "#666666"
GRADE = "#e7e7e7"
EIXO = "#c2c2c2"
FUNDO_FASE = "#f4f4f4"

NUMERICAS = [
    "warmup_s", "steady_s", "recovery_s", "rate_rps", "workers", "work_size",
    "n_total", "n_steady", "rps", "p50_ms", "p95_ms", "p99_ms", "media_ms",
    "max_ms", "erros", "erros_503", "replicas_inicio",
    "replicas_regime_inicio", "replicas_regime_media", "replicas_regime_max",
    "replicas_regime_fim", "primeira_escala_s", "replicas_recuperacao_min",
    "replicas_recuperacao_fim", "primeira_reducao_s", "hpa_cpu_pct_media",
    "hpa_cpu_pct_max", "hpa_desejadas_max", "cpu_mcpu_media", "cpu_mcpu_max",
    "cpu_mcpu_pod_max", "mem_mib_media", "mem_mib_max", "mem_mib_pod_max",
]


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


def carregar_consolidado(caminho):
    linhas = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for campo in NUMERICAS:
                r[campo] = numero(r.get(campo))
            linhas.append(r)
    return linhas


def filtrar(linhas, app=None, config=None, nivel=None, reps=None):
    out = []
    for l in linhas:
        if app is not None and l["app"] != app:
            continue
        if config is not None and l["config"] != config:
            continue
        if nivel is not None and l["level"] != nivel:
            continue
        if reps is not None and l["repetition"] not in reps:
            continue
        out.append(l)
    return out


def agregar(linhas, campo):
    """Media, metade da amplitude e n das repeticoes com valor valido."""
    vals = [l[campo] for l in linhas if l.get(campo) is not None
            and not math.isnan(l[campo])]
    if not vals:
        return None, 0.0, 0
    media = sum(vals) / len(vals)
    erro = (max(vals) - min(vals)) / 2.0 if len(vals) > 1 else 0.0
    return media, erro, len(vals)


def preparar_estilo():
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": EIXO,
        "axes.linewidth": 0.8,
        "axes.labelcolor": TINTA,
        "axes.titlecolor": TINTA,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.5,
        "text.color": TINTA,
        "xtick.color": TINTA_2,
        "ytick.color": TINTA_2,
        "xtick.labelcolor": TINTA_2,
        "ytick.labelcolor": TINTA_2,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "grid.color": GRADE,
        "grid.linewidth": 0.6,
        "font.family": "DejaVu Sans",
        "font.size": 8.5,
        "legend.frameon": False,
        "legend.fontsize": 8,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })


def limpar_eixos(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(EIXO)
    ax.spines["bottom"].set_color(EIXO)
    ax.tick_params(length=2.5, width=0.6)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRADE, linewidth=0.6)
    ax.grid(axis="x", visible=False)


def nota(fig, texto):
    fig.text(0.01, -0.015, texto, fontsize=6.8, color=TINTA_2, ha="left",
             va="top")


def salvar(fig, saida, nome):
    os.makedirs(saida, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(saida, "%s.%s" % (nome, ext)))
    plt.close(fig)


def figura_replicas(linhas, dir_dados, saida):
    fig, eixos = plt.subplots(len(CONFIGS), len(APPS),
                              figsize=(6.6, 6.9), sharex=True, sharey=True)
    algum = False
    for linha, config in enumerate(CONFIGS):
        for coluna, app in enumerate(APPS):
            ax = eixos[linha][coluna]
            sel = filtrar(linhas, app=app, config=config, nivel="alto",
                          reps=["r1"])
            if sel:
                caminho = os.path.join(dir_dados, sel[0]["run_id"],
                                       "replicas.csv")
                if os.path.exists(caminho):
                    col = COLUNA_PRONTAS[app]
                    ts, vals = [], []
                    with open(caminho, newline="", encoding="utf-8") as f:
                        for r in csv.DictReader(f):
                            t = numero(r.get("ts_unix"))
                            v = numero(r.get(col))
                            if t is None or v is None:
                                continue
                            ts.append(t)
                            vals.append(v)
                    if len(ts) >= 2:
                        t0 = ts[0]
                        ax.plot([t - t0 for t in ts], vals, color=CORES[config],
                                linewidth=1.5, solid_capstyle="round",
                                zorder=3, drawstyle="steps-post")
                        algum = True
            ax.axvspan(0, 180, color=FUNDO_FASE, zorder=0)
            ax.axvspan(540, 840, color=FUNDO_FASE, zorder=0)
            for marca in (180, 540):
                ax.axvline(marca, color=EIXO, linewidth=0.7,
                           linestyle=(0, (2, 2)), zorder=1)
            ax.set_xlim(0, 840)
            ax.set_ylim(0, 6.4)
            ax.set_yticks([0, 2, 4, 6])
            ax.set_xticks([0, 180, 360, 540, 720, 840])
            if linha == len(CONFIGS) - 1:
                ax.set_xticklabels(["0", "3", "6", "9", "12", "14"])
            else:
                ax.set_xticklabels([])
            if coluna == 0:
                ax.set_ylabel(ROTULO_CONFIG[config], rotation=0, ha="right",
                              va="center", labelpad=14, fontsize=8.5,
                              color=TINTA)
            if linha == 0:
                ax.set_title(ROTULO_APP[app], pad=4)
            limpar_eixos(ax)
    fig.supxlabel("tempo (min)", y=0.035, fontsize=8.5, color=TINTA)
    fig.supylabel("réplicas prontas", x=0.015, fontsize=8.5, color=TINTA)
    fig.subplots_adjust(wspace=0.10, hspace=0.12, left=0.16, bottom=0.095,
                        top=0.94)
    nota(fig, "Carga alta, repetição r1 (n=1). Faixas cinza: aquecimento "
              "(0–3 min) e recuperação (9–14 min). Linha: réplicas prontas.")
    salvar(fig, saida, "fig-1-replicas")
    return algum


def figura_desempenho(linhas, saida):
    fig, eixos = plt.subplots(2, 3, figsize=(6.6, 4.4), sharex="col")
    pontos = []
    for col, app in enumerate(APPS):
        for row, (campo, rotulo) in enumerate(
                (("p95_ms", "p95 (ms)"), ("rps", "vazão (req/s)"))):
            ax = eixos[row][col]
            topo = 0.0
            for i, config in enumerate(CONFIGS):
                for j, nivel in enumerate(NIVEIS):
                    reps = REPS if nivel == "alto" else ["r1"]
                    sel = filtrar(linhas, app=app, config=config,
                                  nivel=nivel, reps=reps)
                    media, erro, n = agregar(sel, campo)
                    if media is None:
                        continue
                    x = i + (j - 0.5) * 0.38
                    cor = COR_ALTO if nivel == "alto" else COR_MEDIO
                    ax.bar(x, media, width=0.34, color=cor, edgecolor="white",
                           linewidth=1.0, zorder=3)
                    if erro > 0:
                        ax.errorbar(x, media, yerr=erro, fmt="none",
                                    ecolor=TINTA_2, elinewidth=0.9, capsize=2,
                                    zorder=4)
                    topo = max(topo, media + erro)
                    pontos.append({
                        "figura": "fig-2", "app": app, "config": config,
                        "nivel": nivel, "metrica": campo, "valor": media,
                        "erro": erro, "n": n,
                    })
                    if any((l.get("erros_503") or 0) > 0 for l in sel):
                        ax.text(x, media + erro + 0.02 * (topo or 1), "*",
                                ha="center", va="bottom", fontsize=8,
                                color=TINTA)
            ax.set_title(ROTULO_APP[app] if row == 0 else "", pad=4)
            if col == 0:
                ax.set_ylabel(rotulo)
            else:
                ax.set_ylabel("")
            ax.set_ylim(0, (topo * 1.18) if topo > 0 else 1)
            ax.set_xticks(range(len(CONFIGS)))
            if row == 1:
                ax.set_xticklabels([ROTULO_CONFIG[c] for c in CONFIGS],
                                   rotation=32, ha="right",
                                   rotation_mode="anchor", fontsize=7.2)
            else:
                ax.set_xticklabels([])
            limpar_eixos(ax)
    handles = [Patch(facecolor=COR_MEDIO, label="médio (r1)"),
               Patch(facecolor=COR_ALTO, label="alto (média de r1 e r2)")]
    fig.legend(handles=handles, loc="upper center", ncol=2,
               bbox_to_anchor=(0.5, 1.03))
    fig.subplots_adjust(wspace=0.28, hspace=0.18, bottom=0.15, top=0.86)
    nota(fig, "Barras de erro: metade da amplitude entre r1 e r2 "
              "(n=2 no alto, n=1 no médio). * pelo menos uma execução da "
              "célula teve resposta 503.")
    salvar(fig, saida, "fig-2-desempenho")
    return pontos


def figura_recursos(linhas, saida):
    fig, eixos = plt.subplots(2, 3, figsize=(6.6, 4.4), sharex="col")
    pontos = []
    for col, app in enumerate(APPS):
        for row, (campo_uso, campo_req, rotulo, rotulo_uso, rotulo_req) in enumerate((
                ("cpu_mcpu_media", "cpu", "CPU (milicores)", "usado", "reservado"),
                ("mem_mib_media", "mem", "memória (MiB)", "usado", "reservado"))):
            ax = eixos[row][col]
            topo = 0.0
            for i, config in enumerate(CONFIGS):
                sel_alto = filtrar(linhas, app=app, config=config, nivel="alto",
                                   reps=REPS)
                usados = [l[campo_uso] for l in sel_alto
                          if l.get(campo_uso) is not None
                          and not math.isnan(l[campo_uso])]
                if not usados:
                    continue
                uso = sum(usados) / len(usados)
                reservas = []
                for l in sel_alto:
                    replicas = l.get("replicas_regime_media")
                    if replicas is None:
                        replicas = 2.0
                    por_pod = REQ_PADRAO[app][campo_req]
                    if config == "vpaa":
                        alvo = (cpu_milicores(l.get("vpa_cpu_reg"))
                                if campo_req == "cpu"
                                else memoria_mib(l.get("vpa_mem_reg")))
                        if alvo is not None and alvo > 0:
                            por_pod = alvo
                    reservas.append(por_pod * replicas)
                if not reservas:
                    continue
                reserva = sum(reservas) / len(reservas)
                x_uso = i - 0.20
                x_req = i + 0.20
                ax.bar(x_uso, uso, width=0.36, color=COR_USADO,
                       edgecolor="white", linewidth=1.0, zorder=3)
                ax.bar(x_req, reserva, width=0.36, color=COR_RESERVA,
                       edgecolor="white", linewidth=1.0, zorder=3)
                topo = max(topo, uso, reserva)
                pontos.append({
                    "figura": "fig-3", "app": app, "config": config,
                    "nivel": "alto", "metrica": rotulo_uso, "valor": uso,
                    "erro": 0.0, "n": len(usados),
                })
                pontos.append({
                    "figura": "fig-3", "app": app, "config": config,
                    "nivel": "alto", "metrica": rotulo_req, "valor": reserva,
                    "erro": 0.0, "n": len(reservas),
                })
            ax.set_title(ROTULO_APP[app] if row == 0 else "", pad=4)
            if col == 0:
                ax.set_ylabel(rotulo)
            else:
                ax.set_ylabel("")
            ax.set_ylim(0, (topo * 1.18) if topo > 0 else 1)
            ax.set_xticks(range(len(CONFIGS)))
            if row == 1:
                ax.set_xticklabels([ROTULO_CONFIG[c] for c in CONFIGS],
                                   rotation=32, ha="right",
                                   rotation_mode="anchor", fontsize=7.2)
            else:
                ax.set_xticklabels([])
            limpar_eixos(ax)
    handles = [Patch(facecolor=COR_USADO, label="usado (média do regime)"),
               Patch(facecolor=COR_RESERVA,
                     label="reservado (request por pod × réplicas médias)")]
    fig.legend(handles=handles, loc="upper center", ncol=2,
               bbox_to_anchor=(0.5, 1.03))
    fig.subplots_adjust(wspace=0.28, hspace=0.18, bottom=0.15, top=0.86)
    nota(fig, "Carga alta, n=2. Na VPA-A, o reservado usa o último alvo do "
              "VPA no regime; nas demais, o request do manifesto.")
    salvar(fig, saida, "fig-3-recursos")
    return pontos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="dados")
    ap.add_argument("--saida", default="figuras")
    args = ap.parse_args()

    caminho = os.path.join(args.dir, "consolidado.csv")
    if not os.path.exists(caminho):
        sys.exit("consolidado inexistente: %s (rode 60-consolidar.py)" % caminho)

    preparar_estilo()
    linhas = carregar_consolidado(caminho)
    if not linhas:
        sys.exit("consolidado vazio: %s" % caminho)

    algum = figura_replicas(linhas, args.dir, args.saida)
    pontos = figura_desempenho(linhas, args.saida)
    pontos += figura_recursos(linhas, args.saida)

    os.makedirs(args.saida, exist_ok=True)
    with open(os.path.join(args.saida, "pontos-figuras.csv"), "w",
              newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["figura", "app", "config", "nivel",
                                          "metrica", "valor", "erro", "n"])
        w.writeheader()
        for p in pontos:
            w.writerow({k: (("%.3f" % v) if isinstance(v, float) else v)
                        for k, v in p.items()})

    print("figuras=%s janelas=%d replicas=%s pontos=%d" %
          (args.saida, len(linhas), "sim" if algum else "nao", len(pontos)))


if __name__ == "__main__":
    main()
