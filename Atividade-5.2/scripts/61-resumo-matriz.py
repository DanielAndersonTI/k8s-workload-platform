#!/usr/bin/env python3
"""Resume a execucao da matriz V5 para o relatorio da etapa.

Uso:
    python3 61-resumo-matriz.py --dir dados --log matriz-v5.log

Le as pastas de --dir e as linhas de inicio e fim do log. Grava
dados/resumo-matriz.txt e imprime o mesmo conteudo. O resumo cobre cobertura,
duracao por janela, intervalos entre janelas, codigos de saida e tamanho dos
dados. Nao recalcula latencia nem vazao; isso fica no consolidado da V6.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

CONFIGS = ["base", "hpaa", "hpab", "vpaa", "vpab"]
APPS = ["cpu-workload", "memory-workload", "io-workload"]
NIVEIS = ["medio", "alto"]
REPS = ["r1", "r2"]

LINHA_INICIO = re.compile(
    r"^(\S+) inicio (\S+) rate=(\d+) workers=(\d+) size=(\d+) total=(\d+)s")
LINHA_FIM = re.compile(r"^(\S+) fim (\S+) rc=(\d+)")


def ler_json(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def instante(texto):
    try:
        return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def ler_log(caminho):
    inicios, fins = {}, {}
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            for linha in f:
                m = LINHA_INICIO.match(linha)
                if m:
                    inicios[m.group(2)] = {
                        "ts": instante(m.group(1)),
                        "rate": int(m.group(3)),
                        "workers": int(m.group(4)),
                        "size": int(m.group(5)),
                        "total": int(m.group(6)),
                    }
                    continue
                m = LINHA_FIM.match(linha)
                if m:
                    fins[m.group(2)] = {
                        "ts": instante(m.group(1)),
                        "rc": int(m.group(3)),
                    }
    except OSError:
        return {}, {}
    return inicios, fins


def tamanho_mb(pasta):
    total = 0
    for raiz, _dirs, arquivos in os.walk(pasta):
        for nome in arquivos:
            try:
                total += os.path.getsize(os.path.join(raiz, nome))
            except OSError:
                pass
    return total / (1024.0 * 1024.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="dados")
    ap.add_argument("--log", default="matriz-v5.log")
    ap.add_argument("--saida", default=None)
    args = ap.parse_args()

    if not os.path.isdir(args.dir):
        sys.exit("diretorio inexistente: %s" % args.dir)

    inicios, fins = ler_log(args.log)
    janelas = []
    for nome in sorted(os.listdir(args.dir)):
        pasta = os.path.join(args.dir, nome)
        if not os.path.isdir(pasta):
            continue
        meta = ler_json(os.path.join(pasta, "meta.json"))
        if not meta:
            continue
        fim = ler_json(os.path.join(pasta, "fim.json"))
        inicio = (inicios.get(nome) or {}).get("ts")
        if inicio is None:
            texto = meta.get("start_utc", "")
            if len(texto) == 13:
                try:
                    inicio = datetime.strptime(texto, "%Y%m%dT%H%M").replace(
                        tzinfo=timezone.utc)
                except ValueError:
                    inicio = None
        termino = fim.get("end_utc") if fim else None
        termino = instante(termino) if termino else None
        if termino is None and inicio is not None and fim:
            segundos = fim.get("elapsed_s")
            if isinstance(segundos, (int, float)):
                termino = inicio.timestamp() + segundos
                termino = datetime.fromtimestamp(termino, tz=timezone.utc)
        janelas.append({
            "run_id": nome,
            "config": meta.get("config", ""),
            "app": meta.get("app", ""),
            "level": meta.get("level", ""),
            "repetition": meta.get("repetition", ""),
            "inicio": inicio,
            "fim": termino,
            "rc": (fim or {}).get("generator_rc"),
            "completa": fim is not None,
            "tamanho_mb": tamanho_mb(pasta),
        })

    janelas.sort(key=lambda j: (j["inicio"] or datetime.min.replace(
        tzinfo=timezone.utc), j["run_id"]))
    completas = [j for j in janelas if j["completa"]]
    duracoes = [(j["fim"] - j["inicio"]).total_seconds() for j in completas
                if j["inicio"] and j["fim"]]
    intervalos = []
    for anterior, seguinte in zip(completas, completas[1:]):
        if anterior["fim"] and seguinte["inicio"]:
            intervalos.append((seguinte["inicio"] - anterior["fim"]).total_seconds())

    def contagem(campo):
        out = {}
        for j in janelas:
            out[j[campo]] = out.get(j[campo], 0) + 1
        return out

    rc_ruim = [j for j in completas if str(j["rc"]) not in ("0", "None", "")]
    abertas = [j for j in janelas if not j["completa"]]
    primeiro = next((j["inicio"] for j in janelas if j["inicio"]), None)
    ultimo = max((j["fim"] for j in completas if j["fim"]), default=None)
    total_h = ((ultimo - primeiro).total_seconds() / 3600.0
               if primeiro and ultimo else 0.0)
    soma_h = sum(duracoes) / 3600.0

    linhas = []
    linhas.append("Resumo da matriz V5")
    linhas.append("janelas=%d completas=%d em_andamento=%d" %
                  (len(janelas), len(completas), len(abertas)))
    linhas.append("primeiro_inicio=%s ultimo_fim=%s" % (
        primeiro.strftime("%Y-%m-%dT%H:%M:%SZ") if primeiro else "",
        ultimo.strftime("%Y-%m-%dT%H:%M:%SZ") if ultimo else ""))
    linhas.append("duracao_total_h=%.2f soma_das_janelas_h=%.2f" %
                  (total_h, soma_h))
    if duracoes:
        linhas.append("duracao_janela_s min=%.0f media=%.0f max=%.0f" % (
            min(duracoes), sum(duracoes) / len(duracoes), max(duracoes)))
    if intervalos:
        linhas.append("intervalo_entre_janelas_s min=%.0f media=%.0f max=%.0f" % (
            min(intervalos), sum(intervalos) / len(intervalos),
            max(intervalos)))
    linhas.append("por_config " + " ".join(
        "%s=%d" % (c, contagem("config").get(c, 0)) for c in CONFIGS))
    linhas.append("por_app " + " ".join(
        "%s=%d" % (a, contagem("app").get(a, 0)) for a in APPS))
    linhas.append("por_nivel " + " ".join(
        "%s=%d" % (n, contagem("level").get(n, 0)) for n in NIVEIS))
    linhas.append("por_rep " + " ".join(
        "%s=%d" % (r, contagem("repetition").get(r, 0)) for r in REPS))
    linhas.append("rc_nao_zero=%d" % len(rc_ruim))
    linhas.append("tamanho_dados_mb=%.1f" % sum(j["tamanho_mb"] for j in janelas))
    if abertas:
        linhas.append("em_andamento: " + ", ".join(j["run_id"] for j in abertas))
    if rc_ruim:
        linhas.append("rc_nao_zero: " + ", ".join(
            "%s(rc=%s)" % (j["run_id"], j["rc"]) for j in rc_ruim))
    linhas.append("")
    linhas.append("%-34s %-5s %-16s %-5s %-3s %-20s %-20s %6s %4s" %
                  ("run_id", "conf", "app", "nivel", "rep", "inicio_utc",
                   "fim_utc", "dur_s", "rc"))
    for j in janelas:
        dur = ((j["fim"] - j["inicio"]).total_seconds()
               if j["inicio"] and j["fim"] else None)
        linhas.append("%-34s %-5s %-16s %-5s %-3s %-20s %-20s %6s %4s" % (
            j["run_id"], j["config"], j["app"], j["level"], j["repetition"],
            j["inicio"].strftime("%Y-%m-%dT%H:%M:%SZ") if j["inicio"] else "",
            j["fim"].strftime("%Y-%m-%dT%H:%M:%SZ") if j["fim"] else "",
            ("%.0f" % dur) if dur is not None else "em curso",
            j["rc"] if j["completa"] else ""))

    texto = "\n".join(linhas) + "\n"
    destino = args.saida or os.path.join(args.dir, "resumo-matriz.txt")
    with open(destino, "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto, end="")


if __name__ == "__main__":
    main()
