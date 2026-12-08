#!/usr/bin/env bash
#
# V4.5: repeticao da comparacao de caminho no perfil de I/O, onde a diferenca
# entre direto e externo foi maior. A ordem inverte a da serie principal:
# direto primeiro nos dois niveis. Serve para separar efeito de caminho de
# ruido entre execucoes.
#
# Roda na VM do cluster. Saida em stdout; executar com nohup e redirecionar.
#
set -uo pipefail

NS="${NS:-workloads}"
DIR="$(cd "$(dirname "$0")" && pwd)"
GERADOR="${GERADOR:-$DIR/gerador.py}"
RESUMO="${RESUMO:-$DIR/resumo.py}"
PERFIS="${PERFIS:-$DIR/perfis-carga.sh}"
DUR="${DUR:-45}"
CORTE="${CORTE:-5}"

# shellcheck source=perfis-carga.sh
source "$PERFIS"

titulo() { printf '\n===== %s =====\n' "$1"; }

# rodar NIVEL VIA URL
rodar() {
  local nivel="$1" via="$2" url="$3"
  local arq="/tmp/v45-io-${nivel}-${via}.csv"
  titulo "V4.5 io-workload nivel=${nivel} via=${via} taxa=${RATE}rps conexoes=${WORKERS} size=${SIZE} duracao=${DUR}s"
  date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
  echo "python3 gerador.py --url ${url} --rate ${RATE} --workers ${WORKERS} --duration ${DUR} --out ${arq}"
  python3 "$GERADOR" --url "$url" --rate "$RATE" \
    --workers "$WORKERS" --duration "$DUR" --out "$arq"
  echo "--- resumo com corte de ${CORTE}s"
  python3 "$RESUMO" "$arq" --skip "$CORTE"
  date -u +"fim %Y-%m-%dT%H:%M:%SZ"
  sleep 10
}

titulo "estado fixo antes da repeticao"
kubectl -n "$NS" delete hpa --all --ignore-not-found
kubectl -n "$NS" delete vpa --all --ignore-not-found 2>/dev/null || true
kubectl -n "$NS" scale deploy io-workload --replicas=2 >/dev/null
kubectl -n "$NS" wait --for=condition=Available deploy/io-workload --timeout=120s >/dev/null 2>&1 || true
sleep 10
kubectl -n "$NS" get deploy io-workload

for nivel in medio alto; do
  perfil io-workload "$nivel" || exit 1
  urld="http://127.0.0.1:8002/work?size=${SIZE}"
  urle="http://150.165.85.77:8602/work?size=${SIZE}"
  rodar "$nivel" direto "$urld"
  rodar "$nivel" externo "$urle"
  sleep 15
done

titulo "estado final"
kubectl -n "$NS" get deploy io-workload
kubectl -n "$NS" top pods -l app.kubernetes.io/name=io-workload --no-headers || true
for porta in 8600 8601 8602; do
  curl -s -o /dev/null -w "VIP ${porta} %{http_code} %{time_total}s\n" \
    --max-time 5 "http://150.165.85.77:${porta}/health"
done
