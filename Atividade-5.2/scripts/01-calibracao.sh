#!/usr/bin/env bash
#
# V0.4 e V0.7: calibracao da carga e linha de base sem HPA nem VPA.
#
# Roda na VM do cluster. Sonda o custo de uma requisicao de cada perfil, deriva
# as taxas dos dois niveis de demanda a partir desse custo e executa os dois
# niveis, amostrando o consumo de CPU de cada pod.
#
set -uo pipefail

NS="${NS:-workloads}"
DURACAO="${DURACAO:-40}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"

titulo() { printf '\n===== %s =====\n' "$1"; }

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 ausente" >&2
  exit 1
fi

# sonda APP PORTA LABEL SIZE
# Mede o custo de uma requisicao isolada e devolve o p50 em milissegundos.
sonda() {
  local app="$1" porta="$2" label="$3" size="$4"
  titulo "sonda ${app} size=${size}" >&2
  python3 "$GERADOR" --url "http://127.0.0.1:${porta}/work?size=${size}" \
    --rate 1 --workers 1 --duration 10 --out "/tmp/sonda-${app}.csv" \
    | tee "/tmp/sonda-${app}.txt" >&2
  sed -n 's/.*p50_ms=\([0-9.]*\).*/\1/p' "/tmp/sonda-${app}.txt"
}

# nivel APP PORTA LABEL SIZE RATE ROTULO
nivel() {
  local app="$1" porta="$2" label="$3" size="$4" rate="$5" rotulo="$6"
  local workers
  workers="$(awk -v r="$rate" 'BEGIN{w=int(r/10); if (w<4) w=4; print w}')"
  titulo "${app} nivel=${rotulo} rate=${rate}rps workers=${workers} size=${size}"
  date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
  python3 "$GERADOR" --url "http://127.0.0.1:${porta}/work?size=${size}" \
    --rate "$rate" --workers "$workers" --duration "$DURACAO" \
    --out "/tmp/carga-${app}-${rotulo}.csv" &
  local pid=$!
  sleep $((DURACAO / 2))
  echo "--- top no meio da execucao"
  kubectl -n "$NS" top pods -l "app.kubernetes.io/name=${label}" --no-headers || true
  wait "$pid"
  date -u +"fim %Y-%m-%dT%H:%M:%SZ"
}

titulo "linha de base sem carga"
date -u +"%Y-%m-%dT%H:%M:%SZ"
kubectl -n "$NS" top pods --no-headers || true

declare -A P50
P50[cpu]="$(sonda cpu 8000 cpu-workload 10)"
P50[memoria]="$(sonda memoria 8001 memory-workload 32)"
P50[io]="$(sonda io 8002 io-workload 1024)"

# Taxa por pod que consome 30% de um nucleo (nivel medio) e 90% (nivel alto).
taxa() {
  local p50="$1" fracao="$2"
  awk -v p="$p50" -v f="$fracao" 'BEGIN{printf "%.2f", 2 * f / (p / 1000)}'
}

for app in cpu memoria io; do
  case "$app" in
    cpu)     porta=8000; label=cpu-workload;     size=10 ;;
    memoria) porta=8001; label=memory-workload;  size=32 ;;
    io)      porta=8002; label=io-workload;      size=1024 ;;
  esac
  p50="${P50[$app]}"
  if [ -z "$p50" ]; then
    echo "sonda de ${app} sem p50, pulando" >&2
    continue
  fi
  nivel "$app" "$porta" "$label" "$size" "$(taxa "$p50" 0.30)" medio
  nivel "$app" "$porta" "$label" "$size" "$(taxa "$p50" 0.90)" alto
done

titulo "estado depois da calibracao"
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" top pods --no-headers || true
date -u +"fim %Y-%m-%dT%H:%M:%SZ"
