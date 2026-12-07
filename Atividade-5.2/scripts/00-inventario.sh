#!/usr/bin/env bash
#
# V0: inventario do ambiente herdado da Atividade 5.1.
#
# Roda na VM do cluster. Nao altera nada: apenas le e imprime o estado que a
# etapa seguinte vai usar como referencia.
#
set -uo pipefail

NS="${NS:-workloads}"
VIP="${VIP:-150.165.85.77}"
LB_PORTS="${LB_PORTS:-8600 8601 8602}"
LOCAL_PORTS="${LOCAL_PORTS:-8000 8001 8002}"

titulo() { printf '\n===== %s =====\n' "$1"; }

titulo "data UTC"
date -u +"%Y-%m-%dT%H:%M:%SZ"

titulo "sistema"
hostname
grep PRETTY_NAME /etc/os-release
uname -r

titulo "versoes"
minikube version --short
kubectl version --client | head -n 2
docker version --format 'docker {{.Server.Version}}'
docker exec minikube containerd --version 2>/dev/null || true
kubectl -n kube-system get deploy metrics-server \
  -o jsonpath='metrics-server: {.spec.template.spec.containers[0].image}{"\n"}' 2>/dev/null || true

titulo "no"
kubectl get nodes -o wide

titulo "cota do container do minikube"
docker inspect minikube \
  --format 'CpuPeriod={{.HostConfig.CpuPeriod}} CpuQuota={{.HostConfig.CpuQuota}} Memory={{.HostConfig.Memory}}'
docker exec minikube sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/memory.max' 2>/dev/null || true

titulo "capacidade do no"
kubectl describe node minikube | sed -n '/Capacity:/,/Allocatable:/p'
kubectl describe node minikube | sed -n '/Allocatable:/,/System Info:/p'

titulo "recursos alocados no no"
kubectl describe node minikube | sed -n '/Allocated resources:/,$p'

titulo "deployments"
kubectl -n "$NS" get deploy -o custom-columns='NOME:.metadata.name,REPLICAS:.spec.replicas,CPU_REQ:.spec.template.spec.containers[0].resources.requests.cpu,MEM_REQ:.spec.template.spec.containers[0].resources.requests.memory,CPU_LIM:.spec.template.spec.containers[0].resources.limits.cpu,MEM_LIM:.spec.template.spec.containers[0].resources.limits.memory'

titulo "pods"
kubectl -n "$NS" get pods -o wide

titulo "servicos"
kubectl -n "$NS" get svc

titulo "pdb e limitrange"
kubectl -n "$NS" get pdb
kubectl -n "$NS" get limitrange workload-defaults -o yaml

titulo "estado do autoscaling"
kubectl -n "$NS" get hpa 2>&1 || true
kubectl get crd 2>/dev/null | grep -i vertical || echo "sem CRD de VPA"
kubectl api-resources 2>/dev/null | grep -iE 'horizontalpodautoscalers|verticalpodautoscalers' || true

titulo "metrics-server"
kubectl get apiservice v1beta1.metrics.k8s.io 2>&1 || true
kubectl top nodes
kubectl top pods -n "$NS" --containers

titulo "endpoints locais (portas mapeadas no docker)"
for p in $LOCAL_PORTS; do
  curl -sS -o /dev/null -w "local ${p} %{http_code} %{time_total}s\n" --max-time 5 \
    "http://127.0.0.1:${p}/health" || echo "local ${p} inalcancavel"
done

titulo "endpoints pelo balanceador"
for p in $LB_PORTS; do
  curl -sS -o /dev/null -w "vip ${p} %{http_code} %{time_total}s\n" --max-time 5 \
    "http://${VIP}:${p}/health" || echo "vip ${p} inalcancavel"
done

titulo "contadores internos de um pod"
curl -sS --max-time 5 "http://127.0.0.1:8000/metrics" || true
echo

titulo "fim"
date -u +"%Y-%m-%dT%H:%M:%SZ"
