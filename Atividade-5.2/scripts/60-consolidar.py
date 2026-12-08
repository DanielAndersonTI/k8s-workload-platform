#!/usr/bin/env python3
"""Consolida as janelas da V5 em uma tabela por execucao (V6.1 a V6.4).

Uso:
    python3 60-consolidar.py --dir dados

Le cada pasta com meta.json em --dir e grava, no mesmo diretorio:
    consolidado.csv          uma linha por execucao
    consolidado.txt          tabelas legiveis por aplicacao
    consolidado-dicionario.md  o que cada coluna mede
    integridade.txt          execucoes esperadas, ausentes e duplicadas

A janela de regime comeca em t0 + aquecimento e termina em
t0 + aquecimento + regime, em que t0 e o primeiro instante de requisicao da
execucao. A recuperacao vai ate t0 + aquecimento + regime + recuperacao.
Percentis usam a mesma interpolacao de resumo.py, para manter a serie da V4.
"""
import argparse
import csv
import json
import math
import os
import re
import sys
from collections import defaultdict

CONFIGS = ["base", "hpaa", "hpab", "vpaa", "vpab"]
APPS = ["cpu-workload", "memory-workload", "io-workload"]
NIVEIS = ["medio", "alto"]
REPS = ["r1", "r2"]

COLUNAS_APP = {
    "cpu-workload": ("cpu_des", "cpu_prontas"),
    "memory-workload": ("mem_des", "mem_prontas"),
    "io-workload": ("io_des", "io_prontas"),
}

CABECALHO = [
    "run_id", "config", "app", "level", "repetition", "incompleta",
    "start_utc", "warmup_s", "steady_s", "recovery_s",
    "rate_rps", "workers", "work_size",
    "n_total", "n_steady", "rps", "p50_ms", "p95_ms", "p99_ms",
    "media_ms", "desvio_ms", "max_ms", "erros", "erros_503",
    "replicas_inicio", "replicas_regime_inicio", "replicas_regime_media",
    "replicas_regime_max", "replicas_regime_fim", "primeira_escala_s",
    "replicas_recuperacao_min", "replicas_recuperacao_fim", "primeira_reducao_s",
    "hpa_cpu_pct_media", "hpa_cpu_pct_max", "hpa_desejadas_max",
    "vpa_cpu_fim", "vpa_mem_fim", "vpa_cpu_reg", "vpa_mem_reg", "eviccoes_vpa",
    "cpu_mcpu_media", "cpu_mcpu_max", "cpu_mcpu_pod_max",
    "mem_mib_media", "mem_mib_max", "mem_mib_pod_max",
    "n_top_steady", "n_replicas_steady", "n_replicas_recovery",
    "arquivos_ok", "gerador_rc",
]


def percentil(valores, p):
    if not valores:
        return float("nan")
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(ordenados) - 1)
    return ordenados[f] + (ordenados[c] - ordenados[f]) * (k - f)


def desvio(valores):
    if len(valores) < 2:
        return float("nan")
    media = sum(valores) / len(valores)
    var = sum((v - media) ** 2 for v in valores) / (len(valores) - 1)
    return math.sqrt(var)


def numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def cpu_milicores(valor):
    if valor is None:
        return None
    v = valor.strip()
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
    v = valor.strip()
    if not v:
        return None
    multi = {
        "Ki": 1.0 / 1024.0, "Mi": 1.0, "Gi": 1024.0,
        "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0,
    }
    for sufixo, fator in multi.items():
        if v.endswith(sufixo):
            try:
                return float(v[:-len(sufixo)]) * fator
            except ValueError:
                return None
    try:
        return float(v) / (1024.0 * 1024.0)
    except ValueError:
        return None


def ler_json(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def ler_requisicoes(caminho):
    linhas = []
    try:
        with open(caminho, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                ts = numero(r.get("ts_unix"))
                lat = numero(r.get("latencia_ms"))
                if ts is None or lat is None:
                    continue
                linhas.append((ts, lat, r.get("status", "")))
    except OSError:
        return []
    return linhas


CAMPOS_REPLICAS = [
    "ts_unix", "cpu_des", "cpu_prontas", "mem_des", "mem_prontas",
    "io_des", "io_prontas", "hpa_atual", "hpa_desejadas", "hpa_cpu_pct",
    "vpa_cpu", "vpa_mem",
]


def normalizar_replicas(linha, config):
    linha = list(linha)
    if len(linha) == 10 and config.startswith("vpa"):
        # sem HPA, o jsonpath vazio do HPA desloca as duas colunas do VPA
        linha = linha[:8] + ["", ""] + linha[8:]
    while len(linha) < len(CAMPOS_REPLICAS):
        linha.append("")
    return dict(zip(CAMPOS_REPLICAS, linha[:len(CAMPOS_REPLICAS)]))


def ler_replicas(caminho, config=""):
    linhas = []
    try:
        with open(caminho, newline="", encoding="utf-8") as f:
            leitor = csv.reader(f)
            next(leitor, None)
            for linha in leitor:
                if not linha:
                    continue
                r = normalizar_replicas(linha, config)
                ts = numero(r.get("ts_unix"))
                if ts is None:
                    continue
                linhas.append(r)
    except OSError:
        return []
    return linhas


def ler_top(caminho):
    linhas = []
    try:
        with open(caminho, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                ts = numero(r.get("ts_unix"))
                if ts is None:
                    continue
                linhas.append(r)
    except OSError:
        return []
    return linhas


def idade_segundos(texto):
    partes = re.findall(r"(\d+)([hms])", texto)
    if not partes:
        return None
    fator = {"h": 3600, "m": 60, "s": 1}
    return sum(int(n) * fator[u] for n, u in partes)


def contar_eviccoes(caminho, limite_s=850):
    nomes = set()
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            for linha in f:
                if "VPA Updater evicted Pod" not in linha:
                    continue
                idade = idade_segundos(linha.split()[0]) if linha.split() else None
                if idade is None or idade > limite_s:
                    continue
                m = re.search(r"VPA Updater evicted Pod ([a-z0-9-]+)", linha)
                if m:
                    nomes.add(m.group(1))
    except OSError:
        return 0
    return len(nomes)


def consolidar_execucao(pasta, meta):
    run_id = meta.get("run_id") or os.path.basename(pasta)
    config = meta.get("config", "")
    app = meta.get("app", "")
    nivel = meta.get("level", "")
    rep = meta.get("repetition", "")
    fases = meta.get("phase_seconds", {}) or {}
    warmup = float(fases.get("warmup", 180))
    steady = float(fases.get("steady", 360))
    recovery = float(fases.get("recovery", 300))

    req = ler_requisicoes(os.path.join(pasta, "requisicoes.csv"))
    rep_csv = ler_replicas(os.path.join(pasta, "replicas.csv"), config)
    top = ler_top(os.path.join(pasta, "top.csv"))
    fim = ler_json(os.path.join(pasta, "fim.json"))
    eviccoes = contar_eviccoes(os.path.join(pasta, "eventos.txt"))

    arquivos = ["requisicoes.csv", "top.csv", "replicas.csv",
                "politicas-inicio.yaml", "politicas-fim.yaml",
                "eventos.txt", "meta.json", "fim.json", "gerador.txt"]
    faltando = [a for a in arquivos if not os.path.exists(os.path.join(pasta, a))]
    incompleta = "sim" if (faltando or not fim) else "nao"

    t0 = min((r[0] for r in req), default=None)
    if t0 is None:
        t0 = min((float(r["ts_unix"]) for r in rep_csv if numero(r["ts_unix"]) is not None),
                 default=None)
    steady_ini = t0 + warmup if t0 is not None else None
    steady_fim = t0 + warmup + steady if t0 is not None else None
    rec_fim = t0 + warmup + steady + recovery if t0 is not None else None

    sel = [r for r in req if steady_ini is not None and steady_ini <= r[0] < steady_fim]
    lat = [r[1] for r in sel]
    ts_sel = [r[0] for r in sel]
    if len(sel) >= 2:
        span = ts_sel[-1] - ts_sel[0]
        rps = (len(sel) - 1) / span if span > 0 else float("nan")
    else:
        rps = float("nan")
    erros = sum(1 for r in sel if r[2] != "200")
    erros_503 = sum(1 for r in sel if r[2] == "503")

    col_des, _col_prontas = COLUNAS_APP.get(app, ("", ""))
    amostras_regime = [
        r for r in rep_csv
        if steady_ini is not None and steady_ini <= float(r["ts_unix"]) < steady_fim
    ]
    amostras_rec = [
        r for r in rep_csv
        if rec_fim is not None and steady_fim <= float(r["ts_unix"]) <= rec_fim + 5
    ]
    amostras_ini = [
        r for r in rep_csv
        if t0 is not None and t0 <= float(r["ts_unix"]) < steady_ini
    ]

    def desejadas(amostra):
        return numero(amostra.get(col_des))

    valores_regime = [v for v in (desejadas(r) for r in amostras_regime) if v is not None]
    valores_rec = [v for v in (desejadas(r) for r in amostras_rec) if v is not None]
    valores_ini = [v for v in (desejadas(r) for r in amostras_ini) if v is not None]

    replicas_inicio = valores_ini[0] if valores_ini else None
    rep_regime_inicio = valores_regime[0] if valores_regime else None
    rep_regime_fim = valores_regime[-1] if valores_regime else None
    rep_regime_max = max(valores_regime) if valores_regime else None
    rep_regime_media = (sum(valores_regime) / len(valores_regime)) if valores_regime else None
    rep_rec_min = min(valores_rec) if valores_rec else None
    rep_rec_fim = valores_rec[-1] if valores_rec else None

    primeira_escala = None
    anterior = None
    for r in rep_csv:
        ts = float(r["ts_unix"])
        v = desejadas(r)
        if v is None or t0 is None:
            continue
        if v > 2 and primeira_escala is None and rec_fim is not None and ts <= rec_fim:
            primeira_escala = ts - t0
        anterior = v

    primeira_reducao = None
    anterior = None
    for r in rep_csv:
        ts = float(r["ts_unix"])
        v = desejadas(r)
        if v is None or steady_fim is None or ts < steady_fim:
            continue
        if anterior is not None and v < anterior:
            primeira_reducao = ts - steady_fim
            break
        anterior = v

    def valores_hpa(campo):
        out = []
        for r in amostras_regime:
            v = numero(r.get(campo))
            if v is not None:
                out.append(v)
        return out

    hpa_cpu = valores_hpa("hpa_cpu_pct")
    hpa_des = valores_hpa("hpa_desejadas")

    vpa_cpu = ""
    vpa_mem = ""
    for r in rep_csv:
        if (r.get("vpa_cpu") or "").strip():
            vpa_cpu = r["vpa_cpu"].strip()
        if (r.get("vpa_mem") or "").strip():
            vpa_mem = r["vpa_mem"].strip()

    vpa_cpu_reg = ""
    vpa_mem_reg = ""
    for r in amostras_regime:
        if (r.get("vpa_cpu") or "").strip():
            vpa_cpu_reg = r["vpa_cpu"].strip()
        if (r.get("vpa_mem") or "").strip():
            vpa_mem_reg = r["vpa_mem"].strip()
    vpa_cpu_reg = vpa_cpu_reg or vpa_cpu
    vpa_mem_reg = vpa_mem_reg or vpa_mem

    amostras_top = [
        r for r in top
        if steady_ini is not None and steady_ini <= float(r["ts_unix"]) < steady_fim
    ]
    por_ts = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in amostras_top:
        ts = float(r["ts_unix"])
        cpu = cpu_milicores(r.get("cpu"))
        mem = memoria_mib(r.get("memoria"))
        if cpu is not None:
            por_ts[ts][0] += cpu
            por_ts[ts][2] = max(por_ts[ts][2], cpu)
        if mem is not None:
            por_ts[ts][1] += mem
    cpu_totais = [v[0] for v in por_ts.values()]
    mem_totais = [v[1] for v in por_ts.values()]
    cpu_pod_max = max((v[2] for v in por_ts.values()), default=float("nan"))

    def media(valores):
        return (sum(valores) / len(valores)) if valores else float("nan")

    def maximo(valores):
        return max(valores) if valores else float("nan")

    linha = {
        "run_id": run_id,
        "config": config,
        "app": app,
        "level": nivel,
        "repetition": rep,
        "incompleta": incompleta,
        "start_utc": meta.get("start_utc", ""),
        "warmup_s": warmup,
        "steady_s": steady,
        "recovery_s": recovery,
        "rate_rps": meta.get("rate_rps", ""),
        "workers": meta.get("workers", ""),
        "work_size": meta.get("work_size", ""),
        "n_total": len(req),
        "n_steady": len(sel),
        "rps": rps,
        "p50_ms": percentil(lat, 50),
        "p95_ms": percentil(lat, 95),
        "p99_ms": percentil(lat, 99),
        "media_ms": media(lat),
        "desvio_ms": desvio(lat),
        "max_ms": max(lat) if lat else float("nan"),
        "erros": erros,
        "erros_503": erros_503,
        "replicas_inicio": replicas_inicio,
        "replicas_regime_inicio": rep_regime_inicio,
        "replicas_regime_media": rep_regime_media,
        "replicas_regime_max": rep_regime_max,
        "replicas_regime_fim": rep_regime_fim,
        "primeira_escala_s": primeira_escala,
        "replicas_recuperacao_min": rep_rec_min,
        "replicas_recuperacao_fim": rep_rec_fim,
        "primeira_reducao_s": primeira_reducao,
        "hpa_cpu_pct_media": media(hpa_cpu),
        "hpa_cpu_pct_max": maximo(hpa_cpu),
        "hpa_desejadas_max": maximo(hpa_des),
        "vpa_cpu_fim": vpa_cpu,
        "vpa_mem_fim": vpa_mem,
        "vpa_cpu_reg": vpa_cpu_reg,
        "vpa_mem_reg": vpa_mem_reg,
        "eviccoes_vpa": eviccoes,
        "cpu_mcpu_media": media(cpu_totais),
        "cpu_mcpu_max": maximo(cpu_totais),
        "cpu_mcpu_pod_max": cpu_pod_max,
        "mem_mib_media": media(mem_totais),
        "mem_mib_max": maximo(mem_totais),
        "mem_mib_pod_max": max((v for v in (memoria_mib(r.get("memoria"))
                                            for r in amostras_top) if v is not None),
                               default=float("nan")),
        "n_top_steady": len(por_ts),
        "n_replicas_steady": len(amostras_regime),
        "n_replicas_recovery": len(amostras_rec),
        "arquivos_ok": "sim" if not faltando else "nao:" + ",".join(faltando),
        "gerador_rc": (fim or {}).get("generator_rc", ""),
    }
    return linha


def fmt(valor, casas=2):
    if valor is None:
        return ""
    if isinstance(valor, str):
        return valor
    if isinstance(valor, float):
        if math.isnan(valor):
            return ""
        return ("%." + str(casas) + "f") % valor
    return str(valor)


def escrever_csv(linhas, caminho):
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CABECALHO)
        w.writeheader()
        for linha in linhas:
            w.writerow({k: fmt(linha.get(k), 3) if isinstance(linha.get(k), float)
                        else linha.get(k, "") for k in CABECALHO})


def escrever_txt(linhas, caminho):
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("Consolidado V5. Regime: do fim do aquecimento ao fim da fase de "
                "regime. Recuperacao: do fim do regime ao fim da recuperacao.\n")
        f.write("Latencia em ms, vazao em requisicoes por segundo, CPU em milicores "
                "somados por pod, memoria em MiB somada por pod.\n")
        for app in APPS:
            f.write("\n## %s\n\n" % app)
            f.write("%-6s %-5s %-3s %2s %8s %7s %8s %8s %6s %6s %8s %8s\n" %
                    ("config", "nivel", "rep", "n", "rps", "p50", "p95", "p99",
                     "repMax", "repFim", "cpuMed", "memMed"))
            for config in CONFIGS:
                for nivel in NIVEIS:
                    for rep in REPS:
                        sel = [l for l in linhas
                               if l["config"] == config and l["app"] == app
                               and l["level"] == nivel and l["repetition"] == rep]
                        for l in sel:
                            f.write("%-6s %-5s %-3s %2d %8s %7s %8s %8s %6s %6s %8s %8s\n" % (
                                config, nivel, rep, l["n_steady"],
                                fmt(l["rps"]), fmt(l["p50_ms"], 1), fmt(l["p95_ms"], 1),
                                fmt(l["p99_ms"], 1), fmt(l["replicas_regime_max"], 0),
                                fmt(l["replicas_regime_fim"], 0),
                                fmt(l["cpu_mcpu_media"], 0), fmt(l["mem_mib_media"], 0),
                            ))


def escrever_dicionario(caminho):
    descricoes = [
        ("run_id", "identificador da pasta; data e hora UTC do inicio da carga"),
        ("config", "BASE, HPA-A, HPA-B, VPA-A ou VPA-B"),
        ("app", "aplicacao alvo da janela"),
        ("level", "nivel de demanda: medio ou alto"),
        ("repetition", "r1 para a execucao principal; r2 para a repeticao de carga alta"),
        ("incompleta", "sim quando falta arquivo ou fim.json"),
        ("start_utc", "inicio da carga, em UTC, com resolucao de minuto"),
        ("warmup_s, steady_s, recovery_s", "duracao planejada de cada fase, em segundos"),
        ("rate_rps, workers, work_size", "taxa alvo, conexoes e tamanho de /work do gerador"),
        ("n_total", "requisicoes gravadas na execucao inteira"),
        ("n_steady", "requisicoes dentro da janela de regime"),
        ("rps", "vazao no regime: (n_steady - 1) / intervalo entre a primeira e a ultima"),
        ("p50_ms, p95_ms, p99_ms", "percentis de latencia no regime, por interpolacao linear"),
        ("media_ms, desvio_ms, max_ms", "media, desvio amostral e maximo da latencia no regime"),
        ("erros, erros_503", "respostas com status diferente de 200 e iguais a 503 no regime"),
        ("replicas_inicio", "replicas desejadas na primeira amostra do aquecimento"),
        ("replicas_regime_inicio", "replicas desejadas na primeira amostra do regime"),
        ("replicas_regime_media", "media das replicas desejadas nas amostras do regime"),
        ("replicas_regime_max", "maior numero de replicas desejadas no regime"),
        ("replicas_regime_fim", "replicas desejadas na ultima amostra do regime"),
        ("primeira_escala_s", "segundos entre t0 e a primeira amostra com mais de 2 replicas"),
        ("replicas_recuperacao_min", "menor numero de replicas desejadas na recuperacao"),
        ("replicas_recuperacao_fim", "replicas desejadas na ultima amostra da recuperacao"),
        ("primeira_reducao_s", "segundos entre o fim do regime e a primeira reducao de replicas"),
        ("hpa_cpu_pct_media, hpa_cpu_pct_max", "utilizacao de CPU publicada pelo HPA no regime"),
        ("hpa_desejadas_max", "maior valor de replicas desejadas publicado pelo HPA no regime"),
        ("vpa_cpu_fim, vpa_mem_fim", "ultima recomendacao de CPU e memoria lida do VPA"),
        ("vpa_cpu_reg, vpa_mem_reg", "ultima recomendacao lida dentro do regime; usada como request efetivo da VPA-A"),
        ("eviccoes_vpa", "pods distintos removidos pelo updater do VPA na janela"),
        ("cpu_mcpu_media, cpu_mcpu_max", "CPU somada dos pods, media e maximo das amostras do regime"),
        ("cpu_mcpu_pod_max", "maior CPU de um pod em uma amostra do regime"),
        ("mem_mib_media, mem_mib_max", "memoria somada dos pods, media e maximo no regime"),
        ("mem_mib_pod_max", "maior memoria de um pod em uma amostra do regime"),
        ("n_top_steady", "amostras de kubectl top no regime"),
        ("n_replicas_steady, n_replicas_recovery", "amostras de replicas no regime e na recuperacao"),
        ("arquivos_ok", "sim quando os nove arquivos da janela existem"),
        ("gerador_rc", "codigo de saida do gerador, lido de fim.json"),
    ]
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("# Dicionario do consolidado V5\n\n")
        f.write("Cada linha do CSV corresponde a uma execucao. A janela de regime "
                "comeca no fim do aquecimento e dura o valor de `steady_s`.\n\n")
        f.write("| Coluna | O que mede |\n| --- | --- |\n")
        for nome, desc in descricoes:
            f.write("| `%s` | %s |\n" % (nome, desc))


def chave(config, app, nivel, rep):
    return (config, app, nivel, rep)


def verificar_integridade(linhas, caminho):
    esperadas = []
    for config in CONFIGS:
        for app in APPS:
            for nivel in NIVEIS:
                esperadas.append(chave(config, app, nivel, "r1"))
    for config in CONFIGS:
        for app in APPS:
            esperadas.append(chave(config, app, "alto", "r2"))

    encontradas = defaultdict(list)
    for l in linhas:
        encontradas[chave(l["config"], l["app"], l["level"], l["repetition"])].append(l)

    ausentes = [c for c in esperadas if c not in encontradas]
    duplicadas = {c: v for c, v in encontradas.items() if len(v) > 1}
    inesperadas = [c for c in encontradas if c not in esperadas]
    incompletas = [l["run_id"] for l in linhas if l["incompleta"] == "sim"]
    rc_ruim = [l["run_id"] for l in linhas
               if str(l.get("gerador_rc", "")) not in ("", "0", "None")]

    with open(caminho, "w", encoding="utf-8") as f:
        f.write("Integridade da matriz V5\n\n")
        f.write("esperadas=%d encontradas=%d ausentes=%d duplicadas=%d inesperadas=%d\n" %
                (len(esperadas), sum(len(v) for v in encontradas.values()),
                 len(ausentes), len(duplicadas), len(inesperadas)))
        f.write("janelas_incompletas=%d gerador_rc_nao_zero=%d\n\n" %
                (len(incompletas), len(rc_ruim)))
        if ausentes:
            f.write("Ausentes (config, app, nivel, rep):\n")
            for c in ausentes:
                f.write("  %s %s %s %s\n" % c)
            f.write("\n")
        if duplicadas:
            f.write("Duplicadas:\n")
            for c, v in duplicadas.items():
                f.write("  %s %s %s %s -> %s\n" %
                        (c[0], c[1], c[2], c[3], ", ".join(x["run_id"] for x in v)))
            f.write("\n")
        if inesperadas:
            f.write("Inesperadas:\n")
            for c in inesperadas:
                f.write("  %s %s %s %s\n" % c)
            f.write("\n")
        if incompletas:
            f.write("Incompletas:\n")
            for r in incompletas:
                f.write("  %s\n" % r)
            f.write("\n")
        if rc_ruim:
            f.write("Gerador com codigo diferente de zero:\n")
            for r in rc_ruim:
                f.write("  %s\n" % r)
            f.write("\n")
        if not (ausentes or duplicadas or inesperadas or incompletas or rc_ruim):
            f.write("Nenhuma inconsistencia encontrada.\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="dados")
    args = ap.parse_args()

    if not os.path.isdir(args.dir):
        sys.exit("diretorio inexistente: %s" % args.dir)

    pastas = []
    for nome in sorted(os.listdir(args.dir)):
        pasta = os.path.join(args.dir, nome)
        if not os.path.isdir(pasta):
            continue
        meta = ler_json(os.path.join(pasta, "meta.json"))
        if meta:
            pastas.append((pasta, meta))

    if not pastas:
        sys.exit("nenhuma janela com meta.json em %s" % args.dir)

    linhas = [consolidar_execucao(p, m) for p, m in pastas]
    ordem = {c: i for i, c in enumerate(CONFIGS)}
    ordem_app = {a: i for i, a in enumerate(APPS)}
    ordem_nivel = {n: i for i, n in enumerate(NIVEIS)}
    ordem_rep = {r: i for i, r in enumerate(REPS)}
    linhas.sort(key=lambda l: (ordem.get(l["config"], 99), ordem_app.get(l["app"], 99),
                               ordem_nivel.get(l["level"], 99),
                               ordem_rep.get(l["repetition"], 99), l["run_id"]))

    escrever_csv(linhas, os.path.join(args.dir, "consolidado.csv"))
    escrever_txt(linhas, os.path.join(args.dir, "consolidado.txt"))
    escrever_dicionario(os.path.join(args.dir, "consolidado-dicionario.md"))
    verificar_integridade(linhas, os.path.join(args.dir, "integridade.txt"))

    print("janelas=%d consolidadas em %s" % (len(linhas), args.dir))


if __name__ == "__main__":
    main()
