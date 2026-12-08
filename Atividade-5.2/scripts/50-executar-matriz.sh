#!/usr/bin/env bash
#
# 50-executar-matriz.sh — V5: executa a matriz de 45 janelas.
#
# Configuracoes: base, hpaa, hpab, vpaa, vpab.
# Aplicacoes: cpu-workload, memory-workload, io-workload.
# Niveis: medio, alto.
#
# Cada janela tem aquecimento, regime e recuperacao definidos em
# perfis-carga.sh (180 s, 360 s e 300 s por padrao). A carga roda durante
# aquecimento e regime; a recuperacao observa a escala sem carga.
#
# Saidas em $BASE_DADOS/<run_id>/:
#   requisicoes.csv, top.csv, replicas.csv, gerador.txt,
#   politicas-inicio.yaml, politicas-fim.yaml, eventos.txt,
#   meta.json, fim.json
#
# Uso: ./50-executar-matriz.sh
# Variaveis uteis: BASE_DADOS, CONFIGS, APPS, NIVEIS, REPETIR_ALTO,
# AQUECIMENTO_S, REGIME_S, RECUPERACAO_S.

set -uo pipefail

AQUI=$(cd "$(dirname "$0")" && pwd)
RAIZ=$(cd "$AQUI/.." && pwd)
NS=workloads
BASE_DADOS="${BASE_DADOS:-$HOME/a52/dados}"

# shellcheck source=perfis-carga.sh
source "$AQUI/perfis-carga.sh"

CONFIGS="${CONFIGS:-base hpaa hpab vpaa vpab}"
APPS="${APPS:-cpu-workload memory-workload io-workload}"
NIVEIS="${NIVEIS:-medio alto}"
REPETIR_ALTO="${REPETIR_ALTO:-1}"

TOP_S="${TOP_S:-15}"
REPLICAS_S="${REPLICAS_S:-5}"

mkdir -p "$BASE_DADOS"

log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

rotulo_app() {
  case "$1" in
    cpu-workload) echo cpu ;;
    memory-workload) echo memory ;;
    io-workload) echo io ;;
    *) echo "$1" ;;
  esac
}

remover_politicas() {
  kubectl -n "$NS" delete hpa --all --ignore-not-found >/dev/null 2>&1 || true
  kubectl -n "$NS" delete vpa --all --ignore-not-found >/dev/null 2>&1 || true
}

preparar_app() {
  local app="$1" i prontas
  kubectl -n "$NS" scale deploy "$app" --replicas=2 >/dev/null 2>&1 || true
  kubectl -n "$NS" rollout restart deploy "$app" >/dev/null 2>&1 || true
  kubectl -n "$NS" rollout status deploy "$app" --timeout=240s >/dev/null 2>&1 || true
  for i in $(seq 1 60); do
    prontas=$(kubectl -n "$NS" get deploy "$app" -o jsonpath='{.status.readyReplicas}' 2>/dev/null)
    [ "${prontas:-0}" -ge 2 ] && break
    sleep 5
  done
  sleep 10
}

aplicar_politica() {
  local config="$1" app="$2"
  case "$config" in
    base) return 0 ;;
    hpaa) kubectl apply -f "$RAIZ/manifests/hpa/$app-hpa-a.yaml" ;;
    hpab) kubectl apply -f "$RAIZ/manifests/hpa/$app-hpa-b.yaml" ;;
    vpaa) kubectl apply -f "$RAIZ/manifests/vpa/politicas/$app-vpa-a.yaml" ;;
    vpab) kubectl apply -f "$RAIZ/manifests/vpa/politicas/$app-vpa-b.yaml" ;;
    *) log "configuracao desconhecida: $config"; return 1 ;;
  esac
}

snapshot() {
  local arq="$1"
  if kubectl -n "$NS" get hpa,vpa -o yaml > "$arq" 2>/dev/null; then
    return 0
  fi
  echo "nenhuma politica aplicada" > "$arq"
}

coleta_top() {
  local arq="$1" fim="$2" ts
  echo "ts_unix,pod,cpu,memoria" > "$arq"
  while [ "$(date +%s)" -lt "$fim" ]; do
    ts=$(date +%s)
    kubectl -n "$NS" top pods --no-headers 2>/dev/null \
      | awk -v t="$ts" '{print t","$1","$2","$3}' >> "$arq"
    sleep "$TOP_S"
  done
}

coleta_replicas() {
  local arq="$1" fim="$2" ts cpu mem io hpa vpa
  echo "ts_unix,cpu_des,cpu_prontas,mem_des,mem_prontas,io_des,io_prontas,hpa_atual,hpa_desejadas,hpa_cpu_pct,vpa_cpu,vpa_mem" > "$arq"
  while [ "$(date +%s)" -lt "$fim" ]; do
    ts=$(date +%s)
    cpu=$(kubectl -n "$NS" get deploy cpu-workload -o jsonpath='{.spec.replicas},{.status.readyReplicas}' 2>/dev/null)
    mem=$(kubectl -n "$NS" get deploy memory-workload -o jsonpath='{.spec.replicas},{.status.readyReplicas}' 2>/dev/null)
    io=$(kubectl -n "$NS" get deploy io-workload -o jsonpath='{.spec.replicas},{.status.readyReplicas}' 2>/dev/null)
    hpa=$(kubectl -n "$NS" get hpa -o jsonpath='{.items[0].status.currentReplicas},{.items[0].status.desiredReplicas},{.items[0].status.currentCPUUtilizationPercentage}' 2>/dev/null)
    vpa=$(kubectl -n "$NS" get vpa -o jsonpath='{.items[0].status.recommendation.containerRecommendations[0].target.cpu},{.items[0].status.recommendation.containerRecommendations[0].target.memory}' 2>/dev/null)
    echo "$ts,$cpu,$mem,$io,$hpa,$vpa" >> "$arq"
    sleep "$REPLICAS_S"
  done
}

escrever_meta() {
  local arq="$1" run_id="$2" config="$3" app="$4" nivel="$5" rep="$6"
  local ini_utc="$7" imagens
  imagens=$(kubectl -n "$NS" get deploy "$app" -o jsonpath='{range .spec.template.spec.containers[*]}{.image}{" "}{end}' 2>/dev/null)
  cat > "$arq" <<EOF
{
  "run_id": "$run_id",
  "config": "$config",
  "app": "$app",
  "level": "$nivel",
  "repetition": "$rep",
  "rate_rps": $RATE,
  "workers": $WORKERS,
  "work_size": $SIZE,
  "phase_seconds": {
    "warmup": $AQUECIMENTO_S,
    "steady": $REGIME_S,
    "recovery": $RECUPERACAO_S
  },
  "start_utc": "$ini_utc",
  "url": "http://127.0.0.1:$(porta_app "$app")/work?size=$SIZE",
  "image": "$imagens",
  "namespace": "$NS"
}
EOF
}

executar_run() {
  local config="$1" app="$2" nivel="$3" rep="$4"
  perfil "$app" "$nivel" || return 1
  local total=$((AQUECIMENTO_S + REGIME_S + RECUPERACAO_S))

  log "preparando $config $app $nivel $rep"
  remover_politicas
  preparar_app "$app"
  if ! aplicar_politica "$config" "$app"; then
    log "ERRO ao aplicar politica $config em $app"
    return 1
  fi
  sleep 15

  local ini_s ini_utc run_id pasta fim url rc=0 pid_top pid_rep
  ini_s=$(date +%s)
  ini_utc=$(date -u +%Y%m%dT%H%M)
  run_id="${ini_utc}-$(rotulo_app "$app")-${config}-${nivel}-${rep}"
  pasta="$BASE_DADOS/$run_id"
  mkdir -p "$pasta"

  snapshot "$pasta/politicas-inicio.yaml"
  escrever_meta "$pasta/meta.json" "$run_id" "$config" "$app" "$nivel" "$rep" "$ini_utc"

  fim=$((ini_s + total))
  printf 'run=%s inicio_utc=%s fim_previsto_utc=%s\n' \
    "$run_id" "$ini_utc" "$(date -u -d "@$fim" +%Y-%m-%dT%H:%M:%SZ)" \
    > "$BASE_DADOS/estado.txt"

  log "inicio $run_id rate=$RATE workers=$WORKERS size=$SIZE total=${total}s"
  coleta_top "$pasta/top.csv" "$fim" & pid_top=$!
  coleta_replicas "$pasta/replicas.csv" "$fim" & pid_rep=$!

  url="http://127.0.0.1:$(porta_app "$app")/work?size=$SIZE"
  python3 "$RAIZ/scripts/gerador.py" \
    --url "$url" --rate "$RATE" --workers "$WORKERS" \
    --duration $((AQUECIMENTO_S + REGIME_S)) \
    --out "$pasta/requisicoes.csv" > "$pasta/gerador.txt" 2>&1 || rc=$?

  while [ "$(date +%s)" -lt "$fim" ]; do sleep 5; done
  wait "$pid_top" "$pid_rep" 2>/dev/null

  snapshot "$pasta/politicas-fim.yaml"
  kubectl -n "$NS" get events --sort-by=.lastTimestamp -o wide > "$pasta/eventos.txt" 2>&1 || true
  remover_politicas

  printf '{"end_utc":"%s","generator_rc":%d,"elapsed_s":%d}\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$rc" "$(( $(date +%s) - ini_s ))" \
    > "$pasta/fim.json"
  printf '%s,rc=%d\n' "$run_id" "$rc" >> "$BASE_DADOS/progresso.txt"
  log "fim $run_id rc=$rc"
  return 0
}

finalizar() {
  log "restaurando estado final"
  remover_politicas
  local app i prontas
  for app in $APPS; do
    kubectl -n "$NS" scale deploy "$app" --replicas=2 >/dev/null 2>&1 || true
    kubectl -n "$NS" rollout restart deploy "$app" >/dev/null 2>&1 || true
  done
  for app in $APPS; do
    kubectl -n "$NS" rollout status deploy "$app" --timeout=240s >/dev/null 2>&1 || true
  done
  sleep 15

  {
    echo "estado final em $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    kubectl -n "$NS" get deploy,pods,hpa,vpa -o wide 2>&1
  } > "$BASE_DADOS/estado-final.txt"

  local porta cod
  for porta in 8000 8001 8002; do
    cod=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$porta/health" 2>/dev/null)
    echo "porta $porta /health -> ${cod:-erro}" >> "$BASE_DADOS/estado-final.txt"
  done
  log "estado final registrado em $BASE_DADOS/estado-final.txt"
}

principal() {
  local config app nivel inicio
  inicio=$(date +%s)
  log "matriz V5 inicio BASE_DADOS=$BASE_DADOS"
  log "fases aquecimento=${AQUECIMENTO_S}s regime=${REGIME_S}s recuperacao=${RECUPERACAO_S}s"
  printf 'aplicacao,nivel,taxa_rps,conexoes,work_size\n' > "$BASE_DADOS/perfis.csv"
  for app in $APPS; do
    for nivel in $NIVEIS; do
      perfil "$app" "$nivel" || return 1
      printf '%s,%s,%s,%s,%s\n' "$app" "$nivel" "$RATE" "$WORKERS" "$SIZE" >> "$BASE_DADOS/perfis.csv"
    done
  done

  for config in $CONFIGS; do
    for app in $APPS; do
      for nivel in $NIVEIS; do
        executar_run "$config" "$app" "$nivel" r1 || log "ERRO na janela $config/$app/$nivel/r1"
      done
    done
  done

  if [ "$REPETIR_ALTO" = "1" ]; then
    for config in $CONFIGS; do
      for app in $APPS; do
        executar_run "$config" "$app" alto r2 || log "ERRO na repeticao $config/$app/alto/r2"
      done
    done
  fi

  finalizar
  log "matriz V5 concluida em $(( ($(date +%s) - inicio) / 60 )) min"
}

principal "$@"
