#!/usr/bin/env bash
#
# V3: validacao das duas politicas de VPA por aplicacao.
#
# Para cada aplicacao, aplica a politica A (updateMode Auto, faixa restrita)
# sob carga alta e amostra a recomendacao, as requisicoes dos pods e os
# reinicios, o que expoe a atuacao do updater diante do PDB. Depois aplica a
# politica B (updateMode Off, faixa ampla) sob a mesma carga, em que so a
# recomendacao deve mudar. Remove a politica, reinicia o rollout para os pods
# voltarem as requisicoes do template e fixa 2 replicas.
#
# Roda na VM do cluster. Saida em stdout; executar com nohup e redirecionar.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
MANIF="${MANIF:-$DIR/../manifests/vpa/politicas}"

titulo() { printf '\n===== %s =====\n' "$1"; }

recomendacao() {
  kubectl -n "$NS" get vpa "$1" -o jsonpath='{range .status.recommendation.containerRecommendations[*]}{.containerName}{" lower="}{.lowerBound.cpu}{"/"}{.lowerBound.memory}{" target="}{.target.cpu}{"/"}{.target.memory}{" upper="}{.upperBound.cpu}{"/"}{.upperBound.memory}{"\n"}{end}' 2>/dev/null || true
}

pods() {
  kubectl -n "$NS" get pods -l "app.kubernetes.io/name=$1" \
    -o custom-columns='NOME:.metadata.name,CPU_REQ:.spec.containers[0].resources.requests.cpu,MEM_REQ:.spec.containers[0].resources.requests.memory,REINICIOS:.status.containerStatuses[0].restartCount' \
    --no-headers 2>/dev/null || true
}

amostrar() {
  local app="$1" vpa="$2" pid="$3"
  local i=1
  while kill -0 "$pid" 2>/dev/null; do
    sleep 15
    printf '\n-- t=%03ds\n' $((i * 15))
    echo "vpa: $(recomendacao "$vpa")"
    echo "pdb: $(kubectl -n "$NS" get pdb --no-headers 2>/dev/null | tr -s ' ' | tr '\n' ' ')"
    pods "$app"
    i=$((i + 1))
  done
}

# janela APP POLITICA PORTA SIZE RATE DURACAO
janela() {
  local app="$1" pol="$2" porta="$3" size="$4" rate="$5" dur="$6"
  titulo "${app} vpa=${pol} taxa=${rate}rps duracao=${dur}s size=${size}"
  kubectl apply -f "$MANIF/${app}-vpa-${pol}.yaml"
  sleep 15
  python3 "$GERADOR" --url "http://127.0.0.1:${porta}/work?size=${size}" \
    --rate "$rate" --workers 8 --duration "$dur" \
    --out "/tmp/vpa-${app}-${pol}.csv" &
  local pid=$!
  amostrar "$app" "${app}-vpa-${pol}" "$pid"
  wait "$pid"
  kubectl -n "$NS" describe vpa "${app}-vpa-${pol}" | sed -n '1,120p'
  echo "--- eventos recentes"
  kubectl -n "$NS" get events --sort-by=.lastTimestamp 2>/dev/null | tail -n 25
  echo "--- log do updater"
  kubectl -n kube-system logs deployment/vpa-updater --tail=60 2>/dev/null | grep -iE 'evict|eviction|pod|error' | tail -n 20 || true
  echo "--- pdb"
  kubectl -n "$NS" get pdb --no-headers 2>/dev/null || true
  kubectl -n "$NS" delete vpa "${app}-vpa-${pol}"
  kubectl -n "$NS" rollout restart "deploy/${app}"
  kubectl -n "$NS" rollout status "deploy/${app}" --timeout=150s || true
  kubectl -n "$NS" scale deploy "$app" --replicas=2
  sleep 20
}

titulo "estado inicial"
kubectl -n "$NS" get vpa 2>/dev/null || echo "sem vpa"
for d in cpu-workload memory-workload io-workload; do
  kubectl -n "$NS" scale deploy "$d" --replicas=2 >/dev/null
  kubectl -n "$NS" rollout status "deploy/$d" --timeout=120s >/dev/null || true
done
echo "--- requests iniciais"
pods cpu-workload
pods memory-workload
pods io-workload

janela cpu-workload    a 8000 10   40  240
janela cpu-workload    b 8000 10   40  180
janela memory-workload a 8001 32   40  240
janela memory-workload b 8001 32   40  180
janela io-workload     a 8002 1024 150 240
janela io-workload     b 8002 1024 150 180

titulo "estado final"
kubectl -n "$NS" get vpa 2>/dev/null || echo "sem vpa"
pods cpu-workload
pods memory-workload
pods io-workload
