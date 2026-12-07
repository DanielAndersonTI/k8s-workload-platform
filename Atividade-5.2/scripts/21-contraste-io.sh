#!/usr/bin/env bash
#
# V2 (complemento): contraste das duas politicas de HPA no io-workload em nivel
# alto de demanda.
#
# No nivel medio a utilizacao do io-workload fica em 61-66%, dentro da
# tolerancia de 10% da politica A, e as duas politicas mantem 2 replicas. Este
# complemento roda 150 rps por 150 s em cada politica e amostra a trajetoria de
# replicas a cada 10 s, que expoe a diferenca de comportamento: A sobe rapido
# (janela de estabilizacao zero) e B sobe no maximo um pod a cada 30 s depois
# de 60 s de janela.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
MANIF="${MANIF:-$DIR/../manifests/hpa}"
DUR="${DUR:-150}"
RATE="${RATE:-150}"

titulo() { printf '\n===== %s =====\n' "$1"; }

rodar() {
  local pol="$1"
  titulo "io-workload politica=${pol} taxa=${RATE}rps duracao=${DUR}s"
  kubectl apply -f "$MANIF/io-workload-hpa-${pol}.yaml"
  sleep 15
  python3 "$GERADOR" --url "http://127.0.0.1:8002/work?size=1024" \
    --rate "$RATE" --workers 18 --duration "$DUR" \
    --out "/tmp/hpa-io-contraste-${pol}.csv" &
  local pid=$!
  local i=1
  while kill -0 "$pid" 2>/dev/null; do
    sleep 10
    printf 't=%03ds hpa: ' $((i * 10))
    kubectl -n "$NS" get hpa "io-workload-hpa-${pol}" --no-headers 2>/dev/null | tr -s ' ' || echo "ausente"
    printf '        pods: '
    kubectl -n "$NS" get pods -l "app.kubernetes.io/name=io-workload" --no-headers 2>/dev/null | wc -l
    i=$((i + 1))
  done
  wait "$pid"
  kubectl -n "$NS" describe hpa "io-workload-hpa-${pol}" | sed -n '1,90p'
  kubectl -n "$NS" delete hpa "io-workload-hpa-${pol}" --ignore-not-found
  kubectl -n "$NS" scale deploy io-workload --replicas=2
  sleep 20
}

titulo "estado inicial"
kubectl -n "$NS" get hpa --no-headers 2>/dev/null || echo "sem hpa"
kubectl -n "$NS" get deploy io-workload

rodar a
rodar b

titulo "estado final"
kubectl -n "$NS" get hpa --no-headers 2>/dev/null || echo "sem hpa"
kubectl -n "$NS" get deploy io-workload
