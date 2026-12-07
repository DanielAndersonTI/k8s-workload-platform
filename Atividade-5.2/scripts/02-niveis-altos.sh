#!/usr/bin/env bash
#
# V0.7: verificacao dos niveis altos de demanda.
#
# A calibracao curta mostrou que o metrics-server demora a refletir a carga, e
# uma amostra no meio da execucao pode vir do periodo ocioso. Este script roda
# cada nivel alto por dois minutos e amostra tres vezes no fim.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
DURACAO="${DURACAO:-120}"

titulo() { printf '\n===== %s =====\n' "$1"; }

# nivel APP PORTA LABEL SIZE RATE
nivel() {
  local app="$1" porta="$2" label="$3" size="$4" rate="$5"
  local workers
  workers="$(awk -v r="$rate" 'BEGIN{w=int(r/10); if (w<8) w=8; print w}')"
  titulo "${app} size=${size} rate=${rate}rps workers=${workers} duracao=${DURACAO}s"
  date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
  python3 "$GERADOR" --url "http://127.0.0.1:${porta}/work?size=${size}" \
    --rate "$rate" --workers "$workers" --duration "$DURACAO" \
    --out "/tmp/alta-${app}.csv" &
  local pid=$!
  for t in 60 90 115; do
    sleep 30
    if [ "$t" -le "$DURACAO" ]; then
      echo "--- top em ${t}s"
      kubectl -n "$NS" top pods -l "app.kubernetes.io/name=${label}" --no-headers || true
    fi
  done
  wait "$pid"
  date -u +"fim %Y-%m-%dT%H:%M:%SZ"
}

nivel cpu     8000 cpu-workload     10   45
nivel memoria 8001 memory-workload  32   45
nivel io      8002 io-workload    1024  180

titulo "estado final"
kubectl -n "$NS" top pods --no-headers || true
