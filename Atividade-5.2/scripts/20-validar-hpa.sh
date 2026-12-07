#!/usr/bin/env bash
#
# V2: validacao das duas politicas de HPA por aplicacao.
#
# Para cada aplicacao, aplica a politica A (alvo 60%, comportamento padrao),
# roda carga media por DUR segundos amostrando o estado do HPA e o numero de
# pods, remove a politica e volta o Deployment a 2 replicas. Repete com a
# politica B (alvo 120%, janelas explicitas de estabilizacao).
#
# Roda na VM do cluster. Saida em stdout; executar com nohup e redirecionar.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
MANIF="${MANIF:-$DIR/../manifests/hpa}"
DUR="${DUR:-180}"

titulo() { printf '\n===== %s =====\n' "$1"; }

estado() {
  date -u +"estado %Y-%m-%dT%H:%M:%SZ"
  echo "--- hpa"
  kubectl -n "$NS" get hpa --no-headers 2>/dev/null | tr -s ' ' || echo "sem hpa"
  echo "--- deployments"
  kubectl -n "$NS" get deploy -o custom-columns='NOME:.metadata.name,DESEJADAS:.spec.replicas,PRONTAS:.status.readyReplicas' --no-headers
}

# rodar APP POLITICA PORTa LABEL SIZE RATE
rodar() {
  local app="$1" pol="$2" porta="$3" label="$4" size="$5" rate="$6"
  titulo "${app} politica=${pol} taxa=${rate}rps duracao=${DUR}s size=${size}"
  kubectl apply -f "$MANIF/${app}-hpa-${pol}.yaml"
  sleep 15
  python3 "$GERADOR" --url "http://127.0.0.1:${porta}/work?size=${size}" \
    --rate "$rate" --workers 8 --duration "$DUR" \
    --out "/tmp/hpa-${app}-${pol}.csv" &
  local pid=$!
  local i=1
  while kill -0 "$pid" 2>/dev/null; do
    sleep 15
    printf 't=%03ds hpa: ' $((i * 15))
    kubectl -n "$NS" get hpa "${app}-hpa-${pol}" --no-headers 2>/dev/null | tr -s ' ' || echo "ausente"
    printf '        pods: '
    kubectl -n "$NS" get pods -l "app.kubernetes.io/name=${label}" --no-headers 2>/dev/null | wc -l
    i=$((i + 1))
  done
  wait "$pid"
  kubectl -n "$NS" describe hpa "${app}-hpa-${pol}" | sed -n '1,90p'
  kubectl -n "$NS" delete hpa "${app}-hpa-${pol}" --ignore-not-found
  kubectl -n "$NS" scale deploy "$app" --replicas=2
  sleep 20
  estado
}

titulo "estado inicial"
kubectl -n "$NS" delete hpa --all --ignore-not-found 2>/dev/null
for d in cpu-workload memory-workload io-workload; do
  kubectl -n "$NS" scale deploy "$d" --replicas=2 >/dev/null
done
sleep 10
estado

rodar cpu-workload    a 8000 cpu-workload    10   8
rodar cpu-workload    b 8000 cpu-workload    10   8
rodar memory-workload a 8001 memory-workload 32   8
rodar memory-workload b 8001 memory-workload 32   8
rodar io-workload     a 8002 io-workload     1024 20
rodar io-workload     b 8002 io-workload     1024 20

titulo "estado final"
estado
