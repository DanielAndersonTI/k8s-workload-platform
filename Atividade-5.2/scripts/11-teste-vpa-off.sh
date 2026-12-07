#!/usr/bin/env bash
#
# V1.4: validacao do VPA instalado com um alvo de teste em updateMode Off.
#
# Roda na VM. Aplica um Deployment de teste com o mesmo perfil de CPU, gera
# carga por dois minutos com port-forward, espera a recomendacao do recommender
# e remove o alvo de teste ao final. Em updateMode Off nenhum pod e reiniciado.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
MANIFESTO="${MANIFESTO:-$DIR/smoke.yaml}"

titulo() { printf '\n===== %s =====\n' "$1"; }

titulo "aplicando o alvo de teste"
kubectl apply -f "$MANIFESTO"
kubectl -n "$NS" rollout status deploy/vpa-smoke --timeout=180s
kubectl -n "$NS" get vpa vpa-smoke -o wide

titulo "carga no alvo de teste"
kubectl -n "$NS" port-forward deploy/vpa-smoke 18000:8000 >/tmp/port-forward.log 2>&1 &
PF=$!
sleep 5
python3 "$GERADOR" --url "http://127.0.0.1:18000/work?size=10" \
  --rate 10 --workers 4 --duration 120 --out /tmp/vpa-smoke.csv
kill "$PF" 2>/dev/null || true
wait "$PF" 2>/dev/null || true

titulo "espera da recomendacao"
rec=""
for i in $(seq 1 10); do
  rec="$(kubectl -n "$NS" get vpa vpa-smoke \
    -o jsonpath='{.status.recommendation.containerRecommendations[0].target.cpu}' 2>/dev/null || true)"
  if [ -n "$rec" ]; then
    echo "recomendacao disponivel na verificacao ${i}: cpu=${rec}"
    break
  fi
  echo "sem recomendacao na verificacao ${i}, aguardando 30s"
  sleep 30
done

titulo "estado do VPA"
kubectl -n "$NS" describe vpa vpa-smoke
kubectl -n "$NS" get vpa vpa-smoke -o yaml

titulo "estado do alvo"
kubectl -n "$NS" get pods -l app.kubernetes.io/name=vpa-smoke -o wide
kubectl -n "$NS" top pods -l app.kubernetes.io/name=vpa-smoke --no-headers || true

titulo "remocao do alvo de teste"
kubectl -n "$NS" delete vpa vpa-smoke --ignore-not-found
kubectl -n "$NS" delete deploy vpa-smoke --ignore-not-found
kubectl -n "$NS" get vpa
