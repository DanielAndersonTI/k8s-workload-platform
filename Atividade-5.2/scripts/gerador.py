#!/usr/bin/env python3
"""Gerador de carga da Atividade 5.2.

Faz requisicoes HTTP em ritmo constante, com um conjunto fixo de conexoes, e
grava uma linha por requisicao em CSV. Nao usa bibliotecas externas.

Uso:
    python3 gerador.py --url URL --rate 10 --workers 4 --duration 60 --out saida.csv

Resumo impresso em uma linha, com o prefixo "resumo", para ser lido por script.
"""
import argparse
import csv
import http.client
import sys
import threading
import time
from urllib.parse import urlsplit


def percentil(valores, p):
    if not valores:
        return float("nan")
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(ordenados) - 1)
    return ordenados[f] + (ordenados[c] - ordenados[f]) * (k - f)


def trabalhador(url, period, deadline, resultados, lock):
    partes = urlsplit(url)
    caminho = partes.path or "/"
    if partes.query:
        caminho += "?" + partes.query

    def nova_conexao():
        return http.client.HTTPConnection(partes.hostname, partes.port, timeout=30)

    conn = nova_conexao()
    while time.time() < deadline:
        agora = time.time()
        inicio = time.perf_counter()
        codigo = 0
        tamanho = 0
        try:
            conn.request("GET", caminho)
            resposta = conn.getresponse()
            corpo = resposta.read()
            codigo = resposta.status
            tamanho = len(corpo)
        except Exception:
            codigo = 0
            try:
                conn.close()
            except Exception:
                pass
            conn = nova_conexao()
        fim = time.perf_counter()
        with lock:
            resultados.append((agora, (fim - inicio) * 1000.0, codigo, tamanho))
        restante = period - (fim - inicio)
        if restante > 0:
            time.sleep(restante)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--rate", type=float, required=True, help="requisicoes por segundo no total")
    ap.add_argument("--workers", type=int, required=True)
    ap.add_argument("--duration", type=float, required=True, help="segundos")
    ap.add_argument("--out", required=True, help="arquivo CSV por requisicao")
    args = ap.parse_args()

    if args.rate <= 0 or args.workers <= 0 or args.duration <= 0:
        sys.exit("rate, workers e duration precisam ser positivos")

    period = args.workers / args.rate
    inicio = time.time()
    deadline = inicio + args.duration
    resultados = []
    lock = threading.Lock()

    threads = [
        threading.Thread(target=trabalhador, args=(args.url, period, deadline, resultados, lock))
        for _ in range(args.workers)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    latencias = [r[1] for r in resultados]
    total = len(resultados)
    erros = sum(1 for r in resultados if r[2] != 200)
    rejeitados = sum(1 for r in resultados if r[2] == 503)
    decorrido = time.time() - inicio

    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_unix", "latencia_ms", "status", "bytes"])
        for ts, lat, cod, tam in resultados:
            w.writerow([f"{ts:.3f}", f"{lat:.3f}", cod, tam])

    print(
        "resumo url=%s rate=%.2f workers=%d duracao_s=%.1f requisicoes=%d erros=%d "
        "rejeitados_503=%d rps=%.2f p50_ms=%.2f p95_ms=%.2f p99_ms=%.2f max_ms=%.2f"
        % (
            args.url,
            args.rate,
            args.workers,
            args.duration,
            total,
            erros,
            rejeitados,
            total / decorrido if decorrido else 0.0,
            percentil(latencias, 50),
            percentil(latencias, 95),
            percentil(latencias, 99),
            max(latencias) if latencias else float("nan"),
        )
    )


if __name__ == "__main__":
    main()
