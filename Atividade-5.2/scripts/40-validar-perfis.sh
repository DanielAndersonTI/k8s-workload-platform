#!/usr/bin/env bash
#
# V4.1 a V4.3: ferramenta de carga, perfis e validacao dos niveis.
#
# V4.1 confere versao, digest e uma chamada curta contra as tres URLs externas.
# V4.2 imprime a tabela de perfis de perfis-carga.sh. V4.3 roda cada aplicacao
# nos dois niveis, com duas replicas fixas e sem HPA nem VPA, e mede vazao e
# latencia com corte dos primeiros segundos.
#
# Roda na VM do cluster. Saida em stdout; executar com nohup e redirecionar.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
RESUMO="${RESUMO:-$DIR/resumo.py}"
PERFIS="${PERFIS:-$DIR/perfis-carga.sh}"
DUR="${DUR:-60}"
CORTE="${CORTE:-5}"

# shellcheck source=perfis-carga.sh
source "$PERFIS"

titulo() { printf '\n===== %s =====\n' "$1"; }

estado() {
  date -u +"estado %Y-%m-%dT%H:%M:%SZ"
  echo "--- autoscaling"
  kubectl -n "$NS" get hpa,vpa --no-headers 2>/dev/null || echo "nenhum"
  echo "--- deployments"
  kubectl -n "$NS" get deploy -o custom-columns='NOME:.metadata.name,DESEJADAS:.spec.replicas,PRONTAS:.status.readyReplicas' --no-headers
}

titulo "V4.1 ferramenta de carga"
date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
python3 --version
echo "gerador: ${GERADOR}"
sha256sum "$GERADOR"
python3 "$GERADOR" --help | sed -n '1,16p'
for porta in 8600 8601 8602; do
  echo "--- chamada curta contra http://150.165.85.77:${porta}/health"
  python3 "$GERADOR" --url "http://150.165.85.77:${porta}/health" \
    --rate 2 --workers 2 --duration 5 --out "/tmp/v41-${porta}.csv"
done

titulo "V4.2 perfis definidos"
tabela_perfis

titulo "estado fixo antes da V4.3"
kubectl -n "$NS" delete hpa --all --ignore-not-found
kubectl -n "$NS" delete vpa --all --ignore-not-found 2>/dev/null || true
for d in cpu-workload memory-workload io-workload; do
  kubectl -n "$NS" scale deploy "$d" --replicas=2 >/dev/null
done
kubectl -n "$NS" wait --for=condition=Available deploy --all --timeout=120s >/dev/null 2>&1 || true
sleep 10
estado
kubectl -n "$NS" top pods --no-headers || true

for app in cpu-workload memory-workload io-workload; do
  porta="$(porta_app "$app")"
  for nivel in medio alto; do
    perfil "$app" "$nivel" || exit 1
    titulo "V4.3 ${app} nivel=${nivel} taxa=${RATE}rps conexoes=${WORKERS} size=${SIZE} duracao=${DUR}s"
    date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
    echo "python3 gerador.py --url http://127.0.0.1:${porta}/work?size=${SIZE} --rate ${RATE} --workers ${WORKERS} --duration ${DUR} --out /tmp/v43-${app}-${nivel}.csv"
    python3 "$GERADOR" \
      --url "http://127.0.0.1:${porta}/work?size=${SIZE}" \
      --rate "$RATE" --workers "$WORKERS" --duration "$DUR" \
      --out "/tmp/v43-${app}-${nivel}.csv"
    echo "--- resumo com corte de ${CORTE}s"
    python3 "$RESUMO" "/tmp/v43-${app}-${nivel}.csv" --skip "$CORTE"
    echo "--- top dos pods ao fim da janela"
    kubectl -n "$NS" top pods -l "app.kubernetes.io/name=${app}" --no-headers || true
    date -u +"fim %Y-%m-%dT%H:%M:%SZ"
    sleep 15
  done
done

titulo "estado final"
estado
kubectl -n "$NS" top pods --no-headers || true
for porta in 8600 8601 8602; do
  curl -s -o /dev/null -w "VIP ${porta} %{http_code} %{time_total}s\n" \
    --max-time 5 "http://150.165.85.77:${porta}/health"
done
