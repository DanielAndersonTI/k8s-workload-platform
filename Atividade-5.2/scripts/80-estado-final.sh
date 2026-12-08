#!/usr/bin/env bash
#
# 80-estado-final.sh — V9.4: restaura e registra o estado da 5.1.
#
# Roda na VM do cluster, depois da ultima janela da matriz. Remove HPA e VPA do
# namespace workloads, devolve duas replicas a cada Deployment, espera os pods
# ficarem prontos e confere as tres URLs diretas. Nao altera imagens, limites,
# PDB, Services nem o balanceador.
#
# Uso: bash scripts/80-estado-final.sh | tee docs/evidencias-5.2/V9.4-estado-final.txt
#
set -uo pipefail

NS="${NS:-workloads}"
APPS="cpu-workload memory-workload io-workload"
PORTS="8000 8001 8002"

log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

log "inicio da restauracao"
kubectl -n "$NS" delete hpa --all --ignore-not-found
kubectl -n "$NS" delete vpa --all --ignore-not-found

for app in $APPS; do
  kubectl -n "$NS" scale deploy "$app" --replicas=2
done

for app in $APPS; do
  kubectl -n "$NS" rollout status deploy "$app" --timeout=240s
done

prontas=0
for _ in $(seq 1 60); do
  prontas=$(kubectl -n "$NS" get pods --field-selector=status.phase=Running \
    -o jsonpath='{range .items[*]}{.status.containerStatuses[*].ready}{" "}{end}' \
    2>/dev/null | tr ' ' '\n' | grep -c '^true$' || true)
  [ "${prontas:-0}" -ge 6 ] && break
  sleep 5
done

log "pods prontos=${prontas:-0} (esperado 6)"
echo

log "deployments"
kubectl -n "$NS" get deploy -o wide
echo

log "pods"
kubectl -n "$NS" get pods -o wide
echo

log "politicas ativas (esperado nenhuma)"
kubectl -n "$NS" get hpa,vpa 2>&1 || true
echo

log "top pods"
kubectl -n "$NS" top pods 2>&1 || true
echo

falhas=0
for porta in $PORTS; do
  codigo=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 5 \
    "http://127.0.0.1:${porta}/health" 2>/dev/null || echo "000")
  printf 'porta %s /health -> %s\n' "$porta" "$codigo"
  [ "$codigo" = "200" ] || falhas=$((falhas + 1))
done

echo
if [ "${prontas:-0}" -ge 6 ] && [ "$falhas" -eq 0 ]; then
  log "estado final OK"
  exit 0
fi
log "estado final incompleto: pods_prontos=${prontas:-0} urls_com_falha=$falhas"
exit 1
