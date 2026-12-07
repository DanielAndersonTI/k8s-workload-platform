#!/usr/bin/env bash
#
# V1: instalacao do Vertical Pod Autoscaler na versao fixada.
#
# Roda na VM do cluster. Baixa os manifestos oficiais da tag do projeto, confere
# os checksums, instala os CRDs, espera a estabilizacao e aplica os tres
# componentes. Nao usa o script vpa-up.sh porque ele depende de um checkout git.
#
set -euo pipefail

TAG="${TAG:-1.8.1}"
BASE="https://raw.githubusercontent.com/kubernetes/autoscaler/vertical-pod-autoscaler-${TAG}/vertical-pod-autoscaler"
DEST="${DEST:-$HOME/a52/vpa-${TAG}}"

FILES="
deploy/vpa-v1-crd-gen.yaml
deploy/vpa-rbac.yaml
deploy/updater-deployment.yaml
deploy/recommender-deployment.yaml
deploy/admission-controller-deployment.yaml
deploy/admission-controller-service.yaml
hack/vpa-process-yaml.sh
hack/vpa-process-yamls.sh
pkg/admission-controller/gencerts.sh
"

for f in $FILES; do
  mkdir -p "$DEST/$(dirname "$f")"
  curl -fsSL --retry 5 --retry-delay 2 --retry-all-errors -o "$DEST/$f" "$BASE/$f"
done
chmod +x "$DEST"/hack/*.sh "$DEST"/pkg/admission-controller/gencerts.sh

echo "origem: ${BASE}"
echo "destino: ${DEST}"
echo "checksums:"
( cd "$DEST" && sha256sum $FILES )

echo
echo "aplicando os CRDs"
kubectl apply -f "$DEST/deploy/vpa-v1-crd-gen.yaml"
kubectl wait --for=condition=Established --timeout=120s \
  crd/verticalpodautoscalers.autoscaling.k8s.io \
  crd/verticalpodautoscalercheckpoints.autoscaling.k8s.io

echo
echo "aplicando os componentes"
bash "$DEST/hack/vpa-process-yamls.sh" apply

echo
echo "aguardando os deployments"
for d in $(kubectl -n kube-system get deploy -o name | grep -i vpa); do
  kubectl -n kube-system rollout status "$d" --timeout=240s
done

echo
kubectl -n kube-system get deploy,pods -o wide | grep -E 'NAME|vpa'
