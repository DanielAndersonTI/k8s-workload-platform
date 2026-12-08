#!/usr/bin/env bash
#
# V4.4 e V4.5: serie de controle direto nas portas da VM contra o caminho
# externo pela VIP. A mesma carga roda pelos dois caminhos, nos dois niveis,
# com duas replicas fixas e sem HPA nem VPA. A ordem alterna para reduzir vies
# de aquecimento.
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

estado() {
  date -u +"estado %Y-%m-%dT%H:%M:%SZ"
  echo "--- autoscaling"
  kubectl -n "$NS" get hpa,vpa --no-headers 2>/dev/null || echo "nenhum"
  echo "--- deployments"
  kubectl -n "$NS" get deploy -o custom-columns='NOME:.metadata.name,DESEJADAS:.spec.replicas,PRONTAS:.status.readyReplicas' --no-headers
}

# rodar APP NIVEL VIA URL
rodar() {
  local app="$1" nivel="$2" via="$3" url="$4"
  local arq="/tmp/v44-${app}-${nivel}-${via}.csv"
  titulo "V4.4 ${app} nivel=${nivel} via=${via} taxa=${RATE}rps conexoes=${WORKERS} size=${SIZE} duracao=${DUR}s"
  date -u +"inicio %Y-%m-%dT%H:%M:%SZ"
  echo "python3 gerador.py --url ${url} --rate ${RATE} --workers ${WORKERS} --duration ${DUR} --out ${arq}"
  python3 "$GERADOR" --url "$url" --rate "$RATE" \
    --workers "$WORKERS" --duration "$DUR" --out "$arq"
  echo "--- resumo com corte de ${CORTE}s"
  python3 "$RESUMO" "$arq" --skip "$CORTE"
  date -u +"fim %Y-%m-%dT%H:%M:%SZ"
  sleep 10
}

titulo "estado fixo antes da serie"
kubectl -n "$NS" delete hpa --all --ignore-not-found
kubectl -n "$NS" delete vpa --all --ignore-not-found 2>/dev/null || true
for d in cpu-workload memory-workload io-workload; do
  kubectl -n "$NS" scale deploy "$d" --replicas=2 >/dev/null
done
kubectl -n "$NS" wait --for=condition=Available deploy --all --timeout=120s >/dev/null 2>&1 || true
sleep 10
estado

ordem=0
for app in cpu-workload memory-workload io-workload; do
  porta="$(porta_app "$app")"
  externa="$(porta_externa "$app")"
  for nivel in medio alto; do
    perfil "$app" "$nivel" || exit 1
    urld="http://127.0.0.1:${porta}/work?size=${SIZE}"
    urle="http://150.165.85.77:${externa}/work?size=${SIZE}"
    ordem=$((ordem + 1))
    if [ $((ordem % 2)) -eq 1 ]; then
      rodar "$app" "$nivel" direto "$urld"
      rodar "$app" "$nivel" externo "$urle"
    else
      rodar "$app" "$nivel" externo "$urle"
      rodar "$app" "$nivel" direto "$urld"
    fi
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
