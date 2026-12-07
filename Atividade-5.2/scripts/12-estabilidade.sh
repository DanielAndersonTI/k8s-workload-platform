#!/usr/bin/env bash
#
# V1.5: estabilidade das metricas antes das janelas de experimento.
#
# Roda na VM e amostra o metrics-server por cinco minutos. O criterio e que
# todas as amostras tragam numeros, sem unknown e sem erro na API de metricas.
#
set -uo pipefail

NS="${NS:-workloads}"
AMOSTRAS="${AMOSTRAS:-20}"
INTERVALO="${INTERVALO:-15}"

titulo() { printf '\n===== %s =====\n' "$1"; }

titulo "API de metricas"
kubectl get apiservice v1beta1.metrics.k8s.io -o wide

titulo "amostras"
falhas=0
for i in $(seq 1 "$AMOSTRAS"); do
  ts="$(date -u +%H:%M:%SZ)"
  linha="$(kubectl -n "$NS" top pods --no-headers 2>/dev/null | wc -l)"
  no="$(kubectl top node --no-headers 2>/dev/null | awk '{print $2}')"
  if [ "$linha" -ge 6 ] && [ -n "$no" ]; then
    echo "${ts} pods=${linha} cpu_no=${no} ok"
  else
    echo "${ts} pods=${linha} cpu_no=${no} falha"
    falhas=$((falhas + 1))
  fi
  sleep "$INTERVALO"
done

titulo "resultado"
echo "amostras=${AMOSTRAS} falhas=${falhas}"
kubectl top pods -n "$NS" --no-headers
