#!/usr/bin/env bash
#
# Perfis de carga da Atividade 5.2 (V4).
#
# Uso: source perfis-carga.sh, chame perfil APP NIVEL e leia RATE, WORKERS e
# SIZE. porta_app e porta_externa devolvem as portas da VM e da VIP. As fases
# seguem a matriz definida em V0.
#
# Aplicacoes: cpu-workload, memory-workload, io-workload.
# Niveis: medio, alto.

AQUECIMENTO_S="${AQUECIMENTO_S:-180}"
REGIME_S="${REGIME_S:-360}"
RECUPERACAO_S="${RECUPERACAO_S:-300}"

# perfil APP NIVEL -> RATE, WORKERS, SIZE
perfil() {
  local app="$1" nivel="$2"
  case "${app}/${nivel}" in
    cpu-workload/medio)    RATE=8;   WORKERS=8;  SIZE=10 ;;
    cpu-workload/alto)     RATE=40;  WORKERS=8;  SIZE=10 ;;
    memory-workload/medio) RATE=8;   WORKERS=8;  SIZE=32 ;;
    memory-workload/alto)  RATE=40;  WORKERS=8;  SIZE=32 ;;
    io-workload/medio)     RATE=20;  WORKERS=8;  SIZE=1024 ;;
    io-workload/alto)      RATE=150; WORKERS=18; SIZE=1024 ;;
    *)
      echo "perfil desconhecido: ${app}/${nivel}" >&2
      return 1
      ;;
  esac
}

# porta_app APP -> porta publicada na VM, que encaminha para o NodePort
porta_app() {
  case "$1" in
    cpu-workload)    echo 8000 ;;
    memory-workload) echo 8001 ;;
    io-workload)     echo 8002 ;;
    *) return 1 ;;
  esac
}

# porta_externa APP -> porta do listener na VIP
porta_externa() {
  case "$1" in
    cpu-workload)    echo 8600 ;;
    memory-workload) echo 8601 ;;
    io-workload)     echo 8602 ;;
    *) return 1 ;;
  esac
}

tabela_perfis() {
  printf '%-16s %-6s %8s %9s %9s\n' aplicacao nivel taxa_rps conexoes work_size
  local app nivel
  for app in cpu-workload memory-workload io-workload; do
    for nivel in medio alto; do
      perfil "$app" "$nivel" || return 1
      printf '%-16s %-6s %8s %9s %9s\n' "$app" "$nivel" "$RATE" "$WORKERS" "$SIZE"
    done
  done
  printf 'fases: aquecimento %ss, regime %ss, recuperacao %ss\n' \
    "$AQUECIMENTO_S" "$REGIME_S" "$RECUPERACAO_S"
}
