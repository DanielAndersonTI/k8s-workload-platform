# Rascunho das seções 1 e 2 do documento de entrega

Este arquivo guarda o texto das seções 1 e 2, que não dependem dos dados da V5.
A seção 3 será escrita depois da consolidação e dos gráficos. As chaves de
citação estão definidas ao final e serão mantidas na montagem do documento.

## 1. Instalação e configuração dos serviços de provisionamento

O provisionamento horizontal já existe no plano de controle do Kubernetes e
depende apenas de uma fonte de métricas. O vertical exige três componentes no
cluster, além dos CRDs que definem o objeto. A instalação foi feita sobre o
cluster da Atividade 5.1, sem alterar os Deployments, os limites ou o
balanceador.

### 1.1 Fonte de métricas

O `metrics-server` v0.9.0 já estava habilitado na entrega anterior, com digest
`sha256:d9862115e7c7881280d3d75ca26bda8ffc0fc213315979575bf23ce9826205c0`. A API
`v1beta1.metrics.k8s.io` respondeu às consultas e o `kubectl top` devolveu
números para os seis pods. Em 20 amostras de 15 s, ao longo de 5 min, o nó ficou
entre 388m e 410m de CPU, sem resposta `unknown` (KUBERNETES SIGS, 2026).

O atraso entre o início de uma carga e a primeira leitura estável ficou entre
30 s e 60 s nas janelas de validação. Esse atraso define o aquecimento de 3 min
e o regime de 6 min da V5. A medição começa depois que o `metrics-server` já
reflete a demanda e cobre ao menos duas janelas de coleta.

### 1.2 Componentes verticais

A versão adotada é a `vertical-pod-autoscaler-1.8.1`, obtida da tag do
repositório oficial. Os checksums dos nove arquivos foram registrados antes da
aplicação. O script `hack/vpa-process-yamls.sh apply` substituiu registro e tag
das imagens e gerou os certificados do webhook, sem depender de um checkout do
repositório (KUBERNETES AUTOSCALER, 2026).

A tabela 1 reúne os três componentes, a função de cada um e o request declarado.

Tabela 1 – Componentes do VPA e requests declarados

| Componente | Função | Imagem | requests |
| --- | --- | --- | --- |
| `vpa-recommender` | calcula a recomendação | `vpa-recommender:1.8.1` | 50m, 500Mi |
| `vpa-updater` | aplica a recomendação reiniciando pods | `vpa-updater:1.8.1` | 50m, 500Mi |
| `vpa-admission-controller` | ajusta novos pods na criação | `vpa-admission-controller:1.8.1` | 50m, 200Mi |

Os dois CRDs `verticalpodautoscalers` e `verticalpodautoscalercheckpoints`
registram o objeto e o histórico do recommender. O webhook `vpa-webhook-config`
é do tipo mutating e usa o segredo `vpa-tls-certs`, com quatro chaves cujo
conteúdo não foi registrado. A soma dos requests dos três componentes é de 150m
e 1200Mi.

```bash
# VM, em ~/a52, com os nove arquivos baixados e os checksums conferidos
kubectl apply -f vpa-1.8.1/deploy/vpa-v1-crd-gen.yaml
kubectl wait --for=condition=Established --timeout=120s \
  crd/verticalpodautoscalers.autoscaling.k8s.io
bash vpa-1.8.1/hack/vpa-process-yamls.sh apply
for d in $(kubectl -n kube-system get deploy -o name | grep -i vpa); do
  kubectl -n kube-system rollout status "$d" --timeout=240s
done
```

Com os componentes, a alocação do nó passou de 2150m para 2300m de CPU e de
1956Mi para 3156Mi de memória. Os limites de memória somam 7840Mi, ou 98% do que
o nó anuncia. A folga de CPU sustenta a escala horizontal prevista, mas a margem
de memória limita o número de réplicas simultâneas.

### 1.3 Validação em modo Off

O alvo de teste foi um Deployment de uma réplica com a imagem `poi-cpu:1.1.0`,
os mesmos requests, limites e contexto de segurança do perfil de CPU. A política
foi aplicada em `updateMode: Off`, em que a recomendação é calculada e não
aplicada.

A carga foi de 10 requisições por segundo, com quatro conexões, durante 120 s,
por `port-forward`. O pod terminou com zero reinícios, e a recomendação ficou
disponível durante toda a janela, sem alteração de requests.

A tabela 2 registra os campos da recomendação ao fim da carga.

Tabela 2 – Recomendação do VPA no teste em modo Off

| Campo | CPU | Memória |
| --- | --- | --- |
| `lowerBound` | 390m | 250Mi |
| `target` | 977m | 250Mi |
| `uncappedTarget` | 977m | 250Mi |
| `upperBound` | 346931m | 12873646482 |

O alvo de CPU, 977m, é coerente com a carga aplicada. Com 10 requisições por
segundo a 73 ms por requisição, o pedido fica em cerca de 730m de um núcleo, e o
recommender acrescenta margem. O limite superior de 346 núcleos é um artefato de poucas
amostras, e o alvo é o campo que as políticas usam.

A recomendação de memória, 250Mi, ficou acima do request de 128Mi e distante dos
16Mi observados em repouso. O pico durante a carga alimenta o estimador, e
não o valor ocioso. Por isso as políticas verticais declaram `minAllowed` e
`maxAllowed`, que delimitam a faixa aceita em cada aplicação.

### 1.4 Decisões de configuração

Os manifestos instalados foram copiados para `manifests/vpa/instalacao/`, e o
script de instalação ficou em `scripts/10-instalar-vpa.sh`. O segredo existe
apenas no cluster, e a evidência registra os nomes das quatro chaves, nunca o
conteúdo. Nenhum objeto da Atividade 5.1 foi modificado.

As políticas verticais usam `controlledValues: RequestsOnly`, de modo que os
limites da 5.1 permanecem como estão. O `maxAllowed` de cada política é igual ao
limite do contêiner, porque um request acima do limite seria recusado na criação
do pod. O `minReplicas: 2` da política automática evita que uma evicção deixe a
aplicação com uma única réplica.

Uma limitação de medição se confirmou na instalação. O `metrics-server` demora
cerca de um minuto para refletir uma carga nova, e janelas curtas produzem
amostras do período ocioso. As janelas da V5 atravessam esse atraso, mas o
primeiro minuto de cada execução não entra na medição.

## 2. Configuração das políticas de provisionamento

Doze políticas foram definidas, duas horizontais e duas verticais por aplicação.
Os pares diferem em uma direção declarada antes do experimento, para que a
diferença observada possa ser atribuída à política e não à aplicação. Apenas um
mecanismo fica ativo por janela, porque HPA e VPA não devem disputar o mesmo
alvo.

### 2.1 Políticas horizontais

As seis políticas de HPA usam a CPU como métrica, inclusive nas aplicações de
memória e de I/O. A meta é um percentual do request, e o controlador calcula a
réplica desejada pelo teto da razão entre uso atual e meta, vezes as réplicas
atuais. Uma tolerância de 10% em torno da meta evita oscilação (KUBERNETES,
2026h).

A tabela 3 resume as seis políticas horizontais.

Tabela 3 – Políticas de HPA por aplicação

| Aplicação | Política | Meta | Mínimo | Máximo | Comportamento |
| --- | --- | --- | --- | --- | --- |
| `cpu-workload` | A | 60% | 2 | 4 | padrão |
| `cpu-workload` | B | 120% | 2 | 4 | subida 60 s, 1 pod/30 s; descida 120 s, 50%/60% |
| `memory-workload` | A | 60% | 2 | 4 | padrão |
| `memory-workload` | B | 120% | 2 | 4 | subida 60 s, 1 pod/30 s; descida 120 s, 50%/60% |
| `io-workload` | A | 60% | 2 | 6 | padrão |
| `io-workload` | B | 120% | 2 | 6 | subida 60 s, 1 pod/30 s; descida 120 s, 50%/60% |

A política A não declara `behavior` e herda o comportamento padrão, com subida
imediata e descida após 300 s de estabilização. A política B tolera maior
utilização antes de agir, limita a subida a um pod a cada 30 s e declara janelas
explícitas de estabilização. A diferença é intencional: A antecipa a escala e B a
retarda.

O teto segue V0.8: 4 réplicas para CPU e memória, 6 para I/O. Os valores mantêm
os requests dentro da cota e deixam faixa visível sem exaustão do nó. A escolha
de CPU como métrica para as três aplicações é uma limitação, porque memória e
I/O dependem de um sinal indireto.

### 2.2 Políticas verticais

As seis políticas de VPA diferem no modo de atualização e na amplitude da faixa.
A política A aplica a recomendação, tem faixa restrita e exige ao menos duas
réplicas. A política B apenas recomenda, com faixa ampla, e não reinicia pods.

A tabela 4 resume as seis políticas verticais.

Tabela 4 – Políticas de VPA por aplicação

| Aplicação | Política | Modo | Faixa de CPU | Faixa de memória |
| --- | --- | --- | --- | --- |
| `cpu-workload` | A | `Auto` | 250m a 900m | 128Mi a 500Mi |
| `cpu-workload` | B | `Off` | 50m a 1 | 32Mi a 512Mi |
| `memory-workload` | A | `Auto` | 250m a 900m | 512Mi a 1500Mi |
| `memory-workload` | B | `Off` | 50m a 1 | 32Mi a 1536Mi |
| `io-workload` | A | `Auto` | 100m a 450m | 128Mi a 500Mi |
| `io-workload` | B | `Off` | 50m a 500m | 32Mi a 512Mi |

As duas políticas usam `controlledValues: RequestsOnly`, e o maior valor de
`maxAllowed` é igual ao limite de cada contêiner. A faixa restrita da política A
mantém a recomendação próxima do request atual e reduz o risco de um request que
não agenda. A faixa ampla da política B permite observar o que o recommender
pediria sem aplicar a mudança.

### 2.3 Diferença declarada entre os pares

No HPA, a política A antecipa a escala com meta de 60% e comportamento padrão, e
a política B a retarda com meta de 120% e passos limitados. No VPA, a política A
aplica a recomendação e a B apenas a publica. Essa direção foi fixada antes da
V5 e sustenta as hipóteses H1, H2 e H3 registradas no README.

### 2.4 Validação das políticas

As seis políticas horizontais foram aplicadas em janelas de 180 s. No nível
médio, A levou CPU de 2 para 4 réplicas e memória de 2 para 3; B manteve duas nas
três aplicações. No I/O alto, A atingiu 6 réplicas em 110 s e B chegou a 3 em
140 s.

As seis políticas verticais foram aplicadas sem HPA, por 240 s em A e 180 s em
B. As recomendações de CPU ficaram no piso de `minAllowed`; a memória de CPU e
I/O subiu para 250Mi. O updater fez quatro evicções em A, duas em CPU e duas em
I/O, sob o PDB, e nenhuma em B.

Os detalhes dessas janelas estão nos registros de V2 e V3. A tolerância de 10%
absorveu o I/O médio, e o tempo curto manteve a recomendação de CPU no piso. A
V5 repete as políticas em janelas maiores, com aquecimento e recuperação, para
medir o efeito sob carga sustentada.

### 2.5 Separação e registro

Cada janela da V5 aplica uma única política, grava o YAML ativo no início e no
fim e remove o objeto ao terminar. Entre janelas, o Deployment volta a duas
réplicas e recebe `rollout restart` para restaurar os requests do template. Esse
procedimento impede que uma recomendação da janela anterior contamine a seguinte.

## Referências citadas neste rascunho

KUBERNETES. *Horizontal Pod Autoscaling*. [S. l.]: Kubernetes Authors, 2026h.
Disponível em:
https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/.
Acesso em: 7 dez. 2026.

KUBERNETES AUTOSCALER. *Vertical Pod Autoscaler*. [S. l.]: Kubernetes Autoscaler
Project, 2026. Disponível em:
https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler.
Acesso em: 7 dez. 2026.

KUBERNETES SIGS. *Metrics Server*. [S. l.]: Kubernetes SIGs, 2026. Disponível em:
https://github.com/kubernetes-sigs/metrics-server. Acesso em: 7 dez. 2026.
