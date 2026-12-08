# Provisionamento horizontal e vertical no Kubernetes: um experimento com HPA e VPA

| Campo | Valor |
| --- | --- |
| Disciplina | PO, UFCG, 2026.2 |
| Alunos | Daniel Anderson de Souza Silva; Ranya Duran Greco |
| Matrículas | 0126015852-52M; 0126015844-44M |
| Grupo | 09, identificador `daniel-ranya` |
| Atividade | 5.2, sobre o cluster da Atividade 5.1 |
| Repositório | https://github.com/DanielAndersonTI/k8s-workload-platform |
| Data | 8 de dezembro de 2026 |

## Introdução

Este relatório avalia o provisionamento automático de recursos nas três aplicações da Atividade 5.1, sobre um cluster Minikube de nó único. O experimento compara o Horizontal Pod Autoscaler, que ajusta o número de réplicas, e o Vertical Pod Autoscaler, que ajusta os requests de cada pod.

As duas abordagens foram medidas sob demanda média e alta, com as mesmas aplicações e o mesmo gerador de carga. Quatro questões orientam o trabalho, da latência e da vazão ao limite operacional do nó.

A primeira questão mede como cada política de HPA altera latência, vazão e réplicas; a segunda, como cada política de VPA altera a alocação e o desempenho. A terceira compara os dois mecanismos, e a quarta reúne os limites operacionais do nó único.

Três hipóteses foram declaradas antes da execução, para que o resultado não fosse interpretado depois de conhecido. A H1 prevê redução de latência sob carga alta pelo aumento de réplicas, com ganho limitado pelo teto de CPU do contêiner.

A H2 prevê que o VPA aproxima requests do uso, sem responder a picos rápidos e com risco de reinício durante a carga. A H3 prevê que o HPA por CPU é um sinal fraco para memória e I/O, e que o VPA se ajusta melhor a esses perfis.

O documento tem três seções. A primeira descreve a preparação, a instalação e a configuração dos serviços. A segunda apresenta as doze políticas e a validação de cada uma. A terceira reúne a metodologia, os resultados, a comparação e as ameaças à validade.

## 1. Instalação e configuração dos serviços de provisionamento

A Atividade 5.1 deixou o cluster com três Deployments de duas réplicas, seis pods em execução e as três URLs em 200. Nenhum objeto de autoscaling existia no namespace. A instalação da 5.2 acrescentou os componentes verticais e não alterou os Deployments, os limites ou o balanceador.

### 1.1 Preparação e linha de base

A etapa de preparação não alterou o cluster. Ela conferiu o estado herdado, mediu o custo de cada perfil de trabalho e fixou os parâmetros das execuções seguintes. Os comandos partiram do notebook Windows e chegaram à VM por SSH na porta 2223 da VIP.

O inventário confirmou seis pods prontos e as três URLs em 200. O nó anuncia 4 vCPU e 7,75 GiB, mas o cgroup do contêiner limita a execução a 3 vCPU e 6 GiB. A alocação existente somava 2150m e 1956Mi, dos quais 1200m e 1536Mi pertenciam às três aplicações.

A calibração fixou o nível médio em 8 requisições por segundo para CPU e memória e em 20 para I/O. O nível alto ficou em 40 e 150. Uma oferta de 45 por segundo no perfil de CPU entregou 25,1 e levou cada pod a cerca de 680m, ou 270% do request de 250m.

A primeira tentativa revelou dois problemas. A saída da sonda era capturada inteira em uma variável, e a taxa saía vazia; a correção devolveu apenas o p50. O metrics-server demorava cerca de um minuto para refletir carga nova, e a amostra no meio da janela mostrava 1m de CPU com os pods já carregados.

A verificação dos níveis altos manteve cada perfil por dois minutos e amostrou no fim, com o metrics-server já atualizado. Os níveis adotados deixam o perfil médio perto de 60% do request por pod, e o alto fica acima da capacidade de duas réplicas.

O teto de réplicas partiu do que sobra no nó depois do kube-system e das outras aplicações. O limite de agendamento permitiria 9 réplicas para CPU e memória e 20 para I/O, mas a cota de 3 vCPU torna esses valores enganosos. Os tetos adotados ficaram em 4, 4 e 6 réplicas.

Os digests das três imagens foram lidos do status dos pods em execução e entraram no registro de reprodutibilidade. A conferência externa respondeu 200 nas três portas da VIP em cerca de 25 ms, sem passar pela VM. As evidências ficaram em `docs/evidencias-5.2/`.

Tabela 1 – Linha de base e parâmetros fixados na preparação

| Item | Resultado |
| --- | --- |
| Nó e pods | `Ready`, seis pods `Running`, três URLs em 200 |
| Cota | 3 vCPU e 6 GiB no cgroup; nó anuncia 4 vCPU e 7,75 GiB |
| Alocação | 2150m e 1956Mi já alocados; workloads somam 1200m e 1536Mi |
| Tetos adotados | 4 réplicas para CPU, 4 para memória, 6 para I/O |
| Níveis | CPU e memória 8 e 40 req/s; I/O 20 e 150 req/s |
| Matriz | 5 configurações, 3 aplicações, 2 níveis, 30 células e 15 repetições |
| Execução | 3 min de aquecimento, 6 min de regime, 5 min de recuperação |
| Estimativa | 45 execuções, cerca de 10,5 h de janela |

### 1.2 Fonte de métricas

O `metrics-server` v0.9.0 já estava habilitado na entrega anterior, com digest `sha256:d9862115e7c7881280d3d75ca26bda8ffc0fc213315979575bf23ce9826205c0`. A API `v1beta1.metrics.k8s.io` respondeu às consultas e o `kubectl top` devolveu números para os seis pods. Em 20 amostras de 15 s, ao longo de 5 min, o nó ficou entre 388m e 410m de CPU, sem resposta `unknown`.

O atraso entre o início de uma carga e a primeira leitura estável ficou entre 30 s e 60 s nas janelas de validação. Esse atraso define o aquecimento de 3 min e o regime de 6 min da V5. A medição começa depois que o `metrics-server` reflete a demanda e cobre ao menos duas janelas de coleta.

### 1.3 Componentes verticais

A versão adotada é a `vertical-pod-autoscaler-1.8.1`, obtida da tag do repositório oficial, e os checksums dos nove arquivos foram registrados antes da aplicação. O script `hack/vpa-process-yamls.sh apply` substituiu registro e tag das imagens e gerou os certificados do webhook, sem depender de um checkout do repositório.

A tabela 2 reúne os três componentes, a função de cada um e o request declarado. Os dois CRDs registram o objeto e o histórico do recommender; o webhook `vpa-webhook-config` é do tipo mutating e usa o segredo `vpa-tls-certs`, com quatro chaves cujo conteúdo não foi registrado.

Tabela 2 – Componentes do VPA e requests declarados

| Componente | Função | Imagem | requests |
| --- | --- | --- | --- |
| `vpa-recommender` | calcula a recomendação | `vpa-recommender:1.8.1` | 50m, 500Mi |
| `vpa-updater` | aplica a recomendação reiniciando pods | `vpa-updater:1.8.1` | 50m, 500Mi |
| `vpa-admission-controller` | ajusta novos pods na criação | `vpa-admission-controller:1.8.1` | 50m, 200Mi |

Com os componentes, a alocação do nó passou de 2150m para 2300m de CPU e de 1956Mi para 3156Mi de memória. Os limites de memória somam 7840Mi, ou 98% do que o nó anuncia. A folga de CPU sustenta a escala horizontal prevista, mas a margem de memória limita o número de réplicas simultâneas.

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

### 1.4 Validação em modo Off

O alvo de teste foi um Deployment de uma réplica com a imagem `poi-cpu:1.1.0`, os mesmos requests, limites e contexto de segurança do perfil de CPU. A política foi aplicada em `updateMode: Off`, em que a recomendação é calculada e não aplicada.

A carga foi de 10 requisições por segundo, com quatro conexões, durante 120 s, por `port-forward`. O pod terminou com zero reinícios, e a recomendação ficou disponível durante toda a janela, sem alteração de requests.

A tabela 3 registra os campos da recomendação ao fim da carga. O alvo de CPU, 977m, é coerente com a carga aplicada. Com 10 requisições por segundo a 73 ms por requisição, o pedido fica em cerca de 730m de um núcleo, e o recommender acrescenta margem.

Tabela 3 – Recomendação do VPA no teste em modo Off

| Campo | CPU | Memória |
| --- | --- | --- |
| `lowerBound` | 390m | 250Mi |
| `target` | 977m | 250Mi |
| `uncappedTarget` | 977m | 250Mi |
| `upperBound` | 346931m | 12873646482 |

O limite superior de 346 núcleos é um artefato de poucas amostras, e o alvo é o campo que as políticas usam. A recomendação de memória, 250Mi, ficou acima do request de 128Mi e distante dos 16Mi observados em repouso.

O pico durante a carga alimenta o estimador, e não o valor ocioso. Por isso as políticas verticais declaram `minAllowed` e `maxAllowed`, que delimitam a faixa aceita em cada aplicação. A faixa também impede um request acima do limite do contêiner, que seria recusado na criação do pod.

### 1.5 Decisões de configuração

Os manifestos instalados foram copiados para `manifests/vpa/instalacao/`, e o script de instalação ficou em `scripts/10-instalar-vpa.sh`. O segredo existe apenas no cluster, e a evidência registra os nomes das quatro chaves. Nenhum objeto da Atividade 5.1 foi modificado.

As políticas verticais usam `controlledValues: RequestsOnly`, e os limites da 5.1 permanecem como estão. O `maxAllowed` é igual ao limite na política B e fica abaixo dele na política A. Um request acima do limite seria recusado na criação do pod, e o `minReplicas: 2` da política automática evita que uma evicção deixe a aplicação com uma única réplica.

A instalação teve três problemas. O pacote completo do repositório chegou truncado duas vezes, e a solução foi baixar arquivo por arquivo na tag. A sessão SSH caiu durante a janela de carga, e os processos sobreviveram porque rodavam no servidor; a partir daí, as tarefas longas passaram a ser iniciadas com `nohup`.

O terceiro problema foi um laço de espera preso, porque o `pgrep -f` do próprio script encontrava o comando de espera. A chave TLS também apareceu na saída por engano, e a evidência foi regravada antes de qualquer commit.

## 2. Configuração das políticas de provisionamento

Doze políticas foram definidas, duas horizontais e duas verticais por aplicação. Os pares diferem em uma direção declarada antes do experimento, para que a diferença observada possa ser atribuída à política e não à aplicação. Apenas um mecanismo fica ativo por janela, porque HPA e VPA não devem disputar o mesmo alvo.

### 2.1 Políticas horizontais

As seis políticas de HPA usam a CPU como métrica, inclusive nas aplicações de memória e de I/O. A meta é um percentual do request, e o controlador calcula a réplica desejada pelo teto da razão entre uso atual e meta, vezes as réplicas atuais. Uma tolerância de 10% em torno da meta evita oscilação.

A tabela 4 resume as seis políticas horizontais. A política A não declara `behavior` e herda o comportamento padrão, com subida imediata e descida após 300 s de estabilização. A política B tolera maior utilização antes de agir, limita a subida a um pod a cada 30 s e declara janelas explícitas de estabilização.

Tabela 4 – Políticas de HPA por aplicação

| Aplicação | Política | Meta | Mínimo | Máximo | Comportamento |
| --- | --- | --- | --- | --- | --- |
| `cpu-workload` | A | 60% | 2 | 4 | padrão |
| `cpu-workload` | B | 120% | 2 | 4 | subida 60 s, 1 pod/30 s; descida 120 s, 50%/60% |
| `memory-workload` | A | 60% | 2 | 4 | padrão |
| `memory-workload` | B | 120% | 2 | 4 | subida 60 s, 1 pod/30 s; descida 120 s, 50%/60% |
| `io-workload` | A | 60% | 2 | 6 | padrão |
| `io-workload` | B | 120% | 2 | 6 | subida 60 s, 1 pod/30 s; descida 120 s, 50%/60% |

A diferença é intencional: A antecipa a escala e B a retarda. O teto segue o cálculo da preparação, com 4 réplicas para CPU e memória e 6 para I/O. Os valores mantêm os requests dentro da cota e deixam faixa visível sem exaustão do nó.

A escolha de CPU como métrica para as três aplicações é uma limitação, porque memória e I/O dependem de um sinal indireto. A H3 testa justamente essa escolha, e o resultado aparece na seção 3.

### 2.2 Políticas verticais

As seis políticas de VPA diferem no modo de atualização e na amplitude da faixa. A política A aplica a recomendação, tem faixa restrita e exige ao menos duas réplicas. A política B apenas recomenda, com faixa ampla, e não reinicia pods.

A tabela 5 resume as seis políticas verticais. As duas usam `controlledValues: RequestsOnly`, e o maior valor de `maxAllowed`, o da política B, é igual ao limite de cada contêiner. A faixa restrita da política A mantém a recomendação próxima do request atual.

Tabela 5 – Políticas de VPA por aplicação

| Aplicação | Política | Modo | Faixa de CPU | Faixa de memória |
| --- | --- | --- | --- | --- |
| `cpu-workload` | A | `Auto` | 250m a 900m | 128Mi a 500Mi |
| `cpu-workload` | B | `Off` | 50m a 1000m | 32Mi a 512Mi |
| `memory-workload` | A | `Auto` | 250m a 900m | 512Mi a 1500Mi |
| `memory-workload` | B | `Off` | 50m a 1000m | 32Mi a 1536Mi |
| `io-workload` | A | `Auto` | 100m a 450m | 128Mi a 500Mi |
| `io-workload` | B | `Off` | 50m a 500m | 32Mi a 512Mi |

A faixa ampla da política B permite observar o que o recommender pediria sem aplicar a mudança. O modo `Off` não reinicia pods, e o modo `Auto` reinicia quando aplica a recomendação. O instante do reinício fica anotado em `eventos.txt`, para separar a carga do efeito da admissão.

### 2.3 Diferença declarada entre os pares

No HPA, a política A antecipa a escala com meta de 60% e comportamento padrão, e a política B a retarda com meta de 120% e passos limitados. No VPA, a política A aplica a recomendação e a B apenas a publica. Essa direção foi fixada antes da execução e sustenta as hipóteses H1, H2 e H3.

### 2.4 Validação das políticas

As seis políticas horizontais rodaram em janelas de 180 s. A tabela 6 registra o nível médio. A política A escalou CPU de 2 para 4 e memória de 2 para 3. A política B manteve duas réplicas nas três aplicações, porque a utilização ficou dentro da tolerância de 10% da meta de 120%.

Tabela 6 – Resultados da validação de HPA no nível médio

| Aplicação | Política | Meta | Utilização máxima | Réplicas | Evento | Requisições | Erros | p50 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CPU | A | 60% | 112% | 2 para 4 | New size: 4 | 1440 | 0 | 143,2 ms |
| CPU | B | 120% | 119% | 2 | nenhum | 1440 | 0 | 236,1 ms |
| Memória | A | 60% | 84% | 2 para 3 | New size: 3 | 1440 | 0 | 148,5 ms |
| Memória | B | 120% | 94% | 2 | nenhum | 1440 | 1 (503) | 164,1 ms |
| I/O | A | 60% | 66% | 2 | nenhum | 3600 | 0 | 15,4 ms |
| I/O | B | 120% | 63% | 2 | nenhum | 3600 | 0 | 15,2 ms |

No I/O, a política A parou em 66%, exatamente o limite da tolerância sobre a meta de 60%, e não escalou. A janela complementar usou 150 requisições por segundo durante 150 s; a política A subiu para 4 réplicas aos 50 s, 5 aos 60 s e 6 aos 110 s.

A política B ficou em 2 réplicas até 130 s e chegou a 3 aos 140 s. A vazão medida foi de 146,5 e 136,6 requisições por segundo, sem erro nas duas janelas. A trajetória confirma a diferença declarada: A antecipa a escala e B a retarda pela estabilização de 60 s e pelo passo de 30 s.

As seis políticas verticais foram aplicadas sem HPA, por 240 s em A e 180 s em B, com amostragem a cada 15 s. A amostra registrou a recomendação, o PDB e as requisições e reinícios dos pods. Depois de cada janela, a política foi removida, o Deployment recebeu `rollout restart` e voltou a duas réplicas.

O alvo de CPU ficou no piso de `minAllowed` nas três aplicações, porque o estimador usa todo o histórico do objeto e o objeto tinha poucos minutos de vida. A memória, por ser um nível e não uma taxa, subiu rápido para 250Mi nas aplicações de CPU e I/O. A tabela 7 registra as recomendações.

Tabela 7 – Recomendações do VPA na validação

| Aplicação | Política | lower | target | upper de CPU | Efeito |
| --- | --- | --- | --- | --- | --- |
| CPU | A | 250m/250Mi | 250m/250Mi | 250m | memória de 128Mi para 250Mi; duas evicções |
| CPU | B | 50m/250Mi | 50m/250Mi | 306m | nenhum |
| Memória | A | 250m/512Mi | 250m/512Mi | 250m | nenhum |
| Memória | B | 50m/250Mi | 50m/250Mi | 298m | nenhum |
| I/O | A | 100m/250Mi | 100m/250Mi | 450m | memória de 128Mi para 250Mi; duas evicções |
| I/O | B | 50m/250Mi | 50m/250Mi | 465m | nenhum |

O PDB de cada aplicação tem `minAvailable: 1` e duas réplicas, o que deixa uma disrupção permitida. As evicções ocorreram com um minuto de intervalo, uma por pod, e a tabela 8 registra os quatro casos. A janela de CPU fechou 6149 requisições sem erro, e a de I/O, 33477.

Tabela 8 – Evicções observadas na validação do VPA

| Aplicação | Pod evictado | Horário UTC | Substituição |
| --- | --- | --- | --- |
| CPU | `cpu-workload-76bb8bf7c6-j8rnc` | 20:19:00 | 250m/250Mi |
| CPU | `cpu-workload-76bb8bf7c6-58drm` | 20:20:00 | 250m/250Mi |
| I/O | `io-workload-86b5954796-fsbjj` | 20:37:00 | 100m/250Mi |
| I/O | `io-workload-86b5954796-t2h4r` | 20:38:00 | 100m/250Mi |

A janela de memória A não teve evicção, porque a recomendação ficou igual ao request. As cinco rejeições 503 dessa janela e as duas da memória B vêm do limite de concorrência da aplicação, não do VPA, e nenhuma política B produz evicção.

O `metrics-server` levou de 30 a 45 s para refletir a carga nova, e as primeiras amostras de cada janela mostraram 0% ou 1%. A tolerância do HPA absorveu o nível médio de I/O e exigiu a janela complementar em nível alto. A taxa de 40 requisições por segundo não foi alcançada no perfil de CPU, que operou a 25,6.

Em duas amostras, o limite superior de memória apareceu como número bruto em bytes, 478861071 e 476242052, equivalentes a 456,7Mi e 454,2Mi. O valor não entra na análise, porque o campo comparado é o alvo.

Nenhum objeto de HPA ou VPA permaneceu no namespace ao fim da fase. As três aplicações voltaram a duas réplicas, os requests retornaram a 250m e 128Mi, 250m e 512Mi, 100m e 128Mi, os seis pods ficaram `Running` com zero reinícios e as três URLs responderam 200.

## 3. Testes de carga e análise de resultados

O experimento compara cinco configurações nas três aplicações, em dois níveis de demanda. A BASE não tem autoscaling e mantém duas réplicas fixas; HPA-A e HPA-B usam o ajuste horizontal; VPA-A e VPA-B usam o ajuste vertical. Cada combinação de configuração, aplicação e nível forma uma célula, e as células de carga alta são repetidas duas vezes.

### 3.1 Ferramenta de carga e perfis

A ferramenta já estava na VM desde a preparação, com 3904 bytes e digest `61e7fa00...`. A validação confirmou o Python 3.12.3 e três chamadas de 10 requisições cada, a 2 req/s, todas em 200, com p50 entre 5,4 e 6,9 ms.

A carga é gerada por um cliente fechado, que espera a resposta antes de enviar a próxima requisição de cada conexão. A taxa pedida é uma oferta, e a vazão alcançada é medida. Quando a oferta supera a capacidade, a diferença entre as duas é o próprio sinal de saturação, e não uma falha do gerador.

A tabela 9 apresenta os perfis. O tamanho do `/work` é fixo por aplicação, e a taxa e o número de conexões definem o nível. O nível médio fica próximo de 60% do request por pod, e o alto fica acima da capacidade de duas réplicas para os perfis de CPU e memória.

Tabela 9 – Perfis de carga por aplicação e nível

| Aplicação | Nível | Taxa pedida | Conexões | `size` |
| --- | --- | --- | --- | --- |
| CPU | médio | 8 req/s | 8 | 10 |
| CPU | alto | 40 req/s | 8 | 10 |
| Memória | médio | 8 req/s | 8 | 32 |
| Memória | alto | 40 req/s | 8 | 32 |
| I/O | médio | 20 req/s | 8 | 1024 |
| I/O | alto | 150 req/s | 18 | 1024 |

A validação dos níveis mediu seis janelas de 60 s, uma por aplicação e nível, com duas réplicas fixas. O nível médio entregou a taxa pedida nas três aplicações. O nível alto saturou CPU e memória, com 25,76 e 34,46 req/s para uma oferta de 40, e quase alcançou a oferta no I/O, com 148,49 req/s para 150.

Tabela 10 – Validação dos níveis de carga

| Aplicação | Nível | Oferta (req/s) | Vazão (req/s) | p50 (ms) | p95 (ms) | Amostras | Erros |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CPU | médio | 8 | 8,09 | 182,53 | 450,33 | 438 | 0 |
| CPU | alto | 40 | 25,76 | 222,75 | 599,09 | 1406 | 0 |
| Memória | médio | 8 | 8,12 | 175,75 | 304,95 | 440 | 0 |
| Memória | alto | 40 | 34,46 | 159,40 | 370,70 | 1893 | 1 (503) |
| I/O | médio | 20 | 20,11 | 19,31 | 40,14 | 1096 | 0 |
| I/O | alto | 150 | 148,49 | 13,94 | 60,77 | 8162 | 0 |

A tabela 10 registra as seis janelas. A vazão separa os níveis; o p50 não cresceu de forma monotônica, o que limita o nível como medida de latência. O nível alto serve para saturar a capacidade, e a latência sob saturação é lida em conjunto com a vazão, não isoladamente.

O controle direto e o caminho externo rodaram a mesma carga por duas vias, em 12 janelas de 45 s. Em CPU e memória, a diferença ficou dentro da variação entre execuções, que chega a 34 ms na mesma célula.

No I/O, o custo apareceu nas duas rodadas: o p50 subiu de 15,05 para 23,14 ms no médio e de 22,77 para 49,56 ms no alto, com perda de 6% a 7% na vazão. A repetição, com a ordem invertida, confirmou o padrão, com 23,64 ms no médio e 48,21 ms no alto.

Tabela 11 – Carga direta e carga externa na validação

| Aplicação | Nível | Via | Vazão (req/s) | p50 (ms) | Amostras | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| CPU | médio | direto | 8,12 | 216,10 | 318 | 0 |
| CPU | médio | externo | 8,07 | 230,15 | 316 | 0 |
| CPU | alto | externo | 25,49 | 223,03 | 1020 | 0 |
| CPU | alto | direto | 24,99 | 238,92 | 999 | 0 |
| Memória | médio | direto | 8,03 | 163,83 | 316 | 0 |
| Memória | médio | externo | 8,13 | 179,59 | 318 | 0 |
| Memória | alto | externo | 34,75 | 164,66 | 1380 | 0 |
| Memória | alto | direto | 33,39 | 173,34 | 1330 | 1 (503) |
| I/O | médio | direto | 20,15 | 15,05 | 800 | 0 |
| I/O | médio | externo | 20,15 | 23,14 | 800 | 0 |
| I/O | alto | externo | 126,13 | 49,56 | 5041 | 0 |
| I/O | alto | direto | 134,16 | 22,77 | 5367 | 1 (503) |

A tabela 11 registra as janelas. O balanceador não é o gargalo dominante, porque o caminho direto também fica abaixo da oferta no I/O alto. O custo do caminho externo é mensurável quando o tempo de serviço é curto, e a V5 usa o caminho direto em todas as células, para isolar o autoscaling.

### 3.2 Metodologia

Cada execução tem três fases. O aquecimento de 3 min estabiliza cache, conexões e a leitura do `metrics-server`. O regime de 6 min é a janela de medição. A recuperação de 5 min observa a queda de réplicas depois que a carga termina e cobre a janela de estabilização de 300 s da descida do HPA no comportamento padrão.

O caminho de rede é o direto, em `http://127.0.0.1:8000` a `8002`, em todas as células. A V4 mediu o caminho externo pelo balanceador. No I/O médio, ele acrescentou 5 ms a 6 ms; no I/O alto, cerca de 27 ms, com perda de 6% a 7% na vazão.

Nos perfis de CPU e memória, a diferença entre os dois caminhos ficou dentro da variação de 34 ms entre execuções. O caminho direto preserva a comparação entre políticas, mas os números não representam a latência de um cliente externo.

### 3.3 Cenários e variáveis

A tabela 12 reúne as cinco configurações. A BASE é a referência de comparação, e as políticas A e B de cada mecanismo diferem na direção declarada na seção 2. A V5 mede o efeito dessa diferença sob carga sustentada.

Tabela 12 – Configurações do experimento

| Configuração | Mecanismo | Réplicas iniciais | Descrição |
| --- | --- | --- | --- |
| BASE | nenhum | 2 | duas réplicas fixas |
| HPA-A | horizontal | 2 | meta de 60%, comportamento padrão |
| HPA-B | horizontal | 2 | meta de 120%, subida e descida declaradas |
| VPA-A | vertical | 2 | modo `Auto`, faixa restrita, mínimo de 2 réplicas |
| VPA-B | vertical | 2 | modo `Off`, faixa ampla |

As variáveis independentes são a configuração e o nível de demanda. As dependentes são latência p50, p95 e p99, vazão, réplicas máxima e média, CPU e memória usadas, CPU e memória requisitadas e erros. As controladas são o tamanho do `/work`, o perfil de carga, a duração das fases, o caminho de rede e o estado inicial do cluster.

Cada janela começa com duas réplicas e sem política ativa. A política da célula é aplicada, o gerador começa depois de 15 s e o estado é conferido no início e no fim. Entre janelas, a política é removida, o Deployment volta a duas réplicas e recebe `rollout restart` para restaurar os requests do template.

### 3.4 Coleta e registro

A latência e a vazão vêm do gerador, que grava uma linha por requisição com instante, latência, status e tamanho da resposta. As réplicas e o estado do HPA ou do VPA são amostrados a cada 5 s. O consumo de CPU e memória vem do `kubectl top`, amostrado a cada 15 s, e os horários ficam em UTC.

Cada execução grava uma pasta com nove arquivos: `requisicoes.csv`, `top.csv`, `replicas.csv`, as cópias YAML das políticas no início e no fim, `eventos.txt`, `meta.json`, `fim.json` e `gerador.txt`. O identificador segue o formato `AAAAMMDDTHHMM-aplicação-configuração-nível-sequência`, e a sequência distingue a execução principal da repetição.

A medição usa apenas o regime. O aquecimento fica fora dos cálculos, porque inclui o atraso do `metrics-server` e a criação de pods. A recuperação não entra na latência nem na vazão, porque não tem carga; ela serve para observar a redução de réplicas e o tempo de estabilização.

As respostas 503 são contadas como erro e separadas das demais. Nos perfis de memória e de I/O, o limite de concorrência da aplicação produz 503 sob taxa alta, e esse comportamento já apareceu na V3. A análise distingue a rejeição da aplicação da falha de infraestrutura.

### 3.5 Resultados

O experimento completou 45 janelas, que produziram 30 células e 836.068 requisições no regime. A tabela 16 reúne a carga alta e a tabela 17, a carga média. Cada célula de carga alta tem duas execuções, e cada célula de nível médio tem uma.

As 45 pastas somam 405 arquivos brutos, e a integridade não encontrou execução ausente, duplicada ou incompleta. O regime reúne 836.068 requisições, com 2.880 no menor conjunto e 53.898 no maior; a mediana é 12.245. Os percentis ficaram ordenados em 45 de 45 janelas. A tabela 13 registra a cobertura da matriz e a tabela 14, a integridade da consolidação.

Tabela 13 – Cobertura da matriz

| Métrica | Valor |
| --- | --- |
| Janelas completas | 45 de 45 |
| Células do plano | 30 de 30 |
| Repetições de carga alta | 15 de 15 |
| Por configuração | base, hpaa, hpab, vpaa, vpab: 9 cada |
| Por aplicação | 15 cada |
| Por nível | médio 15, alto 30 |
| Duração de parede | 11,04 h (janelas somam 10,63 h) |
| Janela | 850 s em média (849 a 851) |
| Intervalo entre janelas | 34 s em média (32 a 45) |
| Códigos de retorno diferentes de zero | 0 |
| Dados brutos | 40,2 MB |

Tabela 14 – Integridade da consolidação

| Verificação | Resultado |
| --- | --- |
| Execuções lidas | 45 |
| Células cobertas | 30 de 30 |
| Duplicatas | 0 |
| Ausentes | 0 |
| Incompletas | 0 |
| Gerador com rc diferente de zero | 0 |

Só as células de carga alta têm duas janelas; a amplitude é a diferença entre r1 e r2 sobre a média. A vazão e as réplicas são estáveis entre repetições, e a tabela 15 registra a dispersão. A exceção é a VPA-A no I/O alto, onde o p95 quase quintuplica de r1 para r2, e o caso entra como variabilidade.

Tabela 15 – Dispersão entre repetições da carga alta

| Métrica | Mediana | Maior | Célula |
| --- | --- | --- | --- |
| p95 | 8,1% | 130,8% | VPA-A I/O alto (43,9 a 209,7 ms) |
| Vazão | 1,1% | 10,0% | VPA-A I/O alto (134,4 a 148,6 req/s) |
| Réplicas médias | 0% | 3,9% | HPA-B I/O alto (5,6 a 5,8) |
| CPU | 1,1% | 13,1% | VPA-A I/O alto (729 a 831 mCPU) |
| Memória | 4,5% | 22,1% | BASE memória alto (149,9 a 187,2 MiB) |

Tabela 16 – Resultados da carga alta, por aplicação e configuração (n=2)

| Aplicação | Configuração | p95 (ms) | Δp95 (%) | Vazão (req/s) | Δvazão (%) | Réplicas médias | 503 | Evicções |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CPU | BASE | 574,0 | 0,0 | 27,58 | 0,0 | 2,0 | 0 | 0 |
| CPU | HPA-A | 185,9 | -67,6 | 39,42 | +43,0 | 4,0 | 0 | 0 |
| CPU | HPA-B | 186,7 | -67,5 | 39,44 | +43,0 | 4,0 | 0 | 0 |
| CPU | VPA-A | 574,4 | +0,1 | 27,38 | -0,7 | 2,0 | 0 | 4 |
| CPU | VPA-B | 573,3 | -0,1 | 27,33 | -0,9 | 2,0 | 0 | 0 |
| Memória | BASE | 354,8 | 0,0 | 34,58 | 0,0 | 2,0 | 12 | 0 |
| Memória | HPA-A | 174,1 | -50,9 | 39,72 | +14,9 | 4,0 | 2 | 0 |
| Memória | HPA-B | 177,9 | -49,8 | 39,73 | +14,9 | 4,0 | 0 | 0 |
| Memória | VPA-A | 354,7 | 0,0 | 34,66 | +0,2 | 2,0 | 11 | 0 |
| Memória | VPA-B | 357,1 | +0,6 | 34,55 | -0,1 | 2,0 | 15 | 0 |
| I/O | BASE | 130,0 | 0,0 | 143,09 | 0,0 | 2,0 | 1 | 0 |
| I/O | HPA-A | 18,2 | -86,0 | 149,70 | +4,6 | 6,0 | 0 | 0 |
| I/O | HPA-B | 19,6 | -84,9 | 149,70 | +4,6 | 5,7 | 0 | 0 |
| I/O | VPA-A | 126,8 | -2,5 | 141,48 | -1,1 | 2,0 | 2 | 4 |
| I/O | VPA-B | 122,8 | -5,6 | 142,92 | -0,1 | 2,0 | 0 | 0 |

A carga alta separa as configurações em dois grupos. O HPA reduz o p95 em 67,6% no CPU, 50,9% na memória e 86,0% no I/O. As políticas A e B ficam a no máximo 3,8 ms uma da outra. As verticais variam entre -5,6% e +0,6% sobre a BASE.

A vazão acompanha a latência. O HPA chega a 39,4, 39,7 e 149,7 req/s, perto da oferta de 40, 40 e 150 req/s. O ganho sobre a BASE é de 43,0%, 14,9% e 4,6%. As verticais ficam entre -1,1% e +0,2%.

O p99 acompanha o p95. Na carga alta, cai de 694,7 para 288,2 e 289,1 ms no CPU e de 438,5 para 241,2 e 240,2 ms na memória. No I/O, cai de 231,4 para 22,6 e 26,4 ms. As verticais ficam entre 694,6 e 695,2 ms, entre 438,4 e 448,0 ms e entre 211,3 e 229,0 ms.

As réplicas explicam a diferença, e a figura 1 mostra a evolução na carga alta. O HPA sobe para quatro réplicas no CPU e na memória e para seis no I/O, o máximo do regime. A média de 5,7 do HPA-B de I/O vem da subida gradual, com passo de 30 s; as verticais mantêm duas réplicas.

![Figura 1 – Réplicas prontas ao longo da janela de carga alta, por configuração e aplicação (r1, n=1)](../../figuras/fig-1-replicas.png)

*Figura 1 – Réplicas prontas ao longo da janela de carga alta, por configuração e aplicação (r1, n=1).*

Fonte: `dados/consolidado.csv` e `replicas.csv` da V5.

Os erros se concentram na memória. Das 43 respostas 503, 40 ocorrem na memória alta e três no I/O alto. Na memória alta, a BASE tem 12, a VPA-B tem 15, a VPA-A tem 11 e a HPA-A tem duas. A VPA-A registra 12 evicções em seis execuções, duas em cada uma, e nenhuma outra configuração reinicia pods.

![Figura 2 – Latência p95 e vazão por configuração e nível de carga (alto com n=2, médio com n=1)](../../figuras/fig-2-desempenho.png)

*Figura 2 – Latência p95 e vazão por configuração e nível de carga (alto com n=2, médio com n=1).*

Fonte: `dados/consolidado.csv` e `dados/analise.csv` da V6 e da V7.

A figura 2 compara o p95 e a vazão das duas cargas, e a tabela 17 registra o nível médio. A oferta de 8 req/s no CPU e na memória e de 20 req/s no I/O foi alcançada em todas as configurações. Na carga média, só o CPU separa as configurações.

Tabela 17 – Resultados da carga média, por aplicação e configuração (n=1)

| Aplicação | Configuração | p95 (ms) | Δp95 (%) | Vazão (req/s) | Δvazão (%) | Réplicas médias | 503 | Evicções |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CPU | BASE | 365,1 | 0,0 | 8,01 | 0,0 | 2,0 | 0 | 0 |
| CPU | HPA-A | 185,9 | -49,1 | 8,01 | 0,0 | 4,0 | 0 | 0 |
| CPU | HPA-B | 337,4 | -7,6 | 8,01 | 0,0 | 2,0 | 0 | 0 |
| CPU | VPA-A | 320,7 | -12,2 | 8,01 | 0,0 | 2,0 | 0 | 2 |
| CPU | VPA-B | 339,6 | -7,0 | 8,02 | 0,0 | 2,0 | 0 | 0 |
| Memória | BASE | 247,3 | 0,0 | 8,01 | 0,0 | 2,0 | 0 | 0 |
| Memória | HPA-A | 219,6 | -11,2 | 8,01 | 0,0 | 3,0 | 0 | 0 |
| Memória | HPA-B | 275,5 | +11,4 | 8,01 | 0,0 | 2,0 | 0 | 0 |
| Memória | VPA-A | 261,6 | +5,8 | 8,01 | 0,0 | 2,0 | 0 | 0 |
| Memória | VPA-B | 266,3 | +7,7 | 8,01 | 0,0 | 2,0 | 0 | 0 |
| I/O | BASE | 18,2 | 0,0 | 20,00 | 0,0 | 2,0 | 0 | 0 |
| I/O | HPA-A | 17,9 | -2,0 | 20,00 | 0,0 | 2,0 | 0 | 0 |
| I/O | HPA-B | 18,5 | +1,3 | 20,00 | 0,0 | 2,0 | 0 | 0 |
| I/O | VPA-A | 18,2 | -0,1 | 20,00 | 0,0 | 2,0 | 0 | 2 |
| I/O | VPA-B | 20,1 | +10,1 | 20,00 | 0,0 | 2,0 | 0 | 0 |

O HPA-A usa quatro réplicas e corta o p95 em 49,1%, enquanto o HPA-B fica em duas e corta 7,6%. Memória e I/O variam entre -11,2% e +11,4%, sem ordem que acompanhe o mecanismo. A VPA-A ainda reinicia dois pods no CPU e dois no I/O, sem efeito visível na latência.

O uso de CPU supera a reserva em todas as células de carga alta, com razão entre 1,26 e 3,98. A memória fica entre 11% e 52% do reservado. O desequilíbrio tem sentidos opostos: falta CPU e sobra memória.

![Figura 3 – CPU e memória usadas e reservadas na carga alta, por aplicação e configuração (n=2)](../../figuras/fig-3-recursos.png)

*Figura 3 – CPU e memória usadas e reservadas na carga alta, por aplicação e configuração (n=2).*

Fonte: `dados/consolidado.csv` e `dados/analise.csv` da V6 e da V7.

A figura 3 mostra o uso e a reserva. O HPA reduz a razão de CPU ao dobrar a reserva. A VPA-A reduz menos, de 3,38 para 2,16 no CPU e de 3,95 para 3,21 no I/O, porque o alvo sobe pouco. A reserva de memória cresce com cada réplica e afasta a razão de 1.

### 3.6 Comparação entre configurações

Na carga alta, as políticas A e B produzem o mesmo resultado. O p95 difere em 0,8 ms no CPU, 3,8 ms na memória e 1,4 ms no I/O, e a vazão difere menos de 0,1 req/s. A diferença aparece no nível médio e na recuperação, e as primeiras subidas ocorrem no aquecimento, entre 44 s e 154 s.

No CPU médio, A usa quatro réplicas e B usa duas. Na recuperação, B reduz réplicas entre 142 s e 213 s depois do regime e volta a duas. A não reduz e termina a janela com quatro, quatro e seis réplicas. A média do regime no I/O é 6,0 na A e 5,7 na B, sem mudança na latência.

As políticas verticais diferem no que aplicam, não no desempenho. A VPA-A aplica o alvo e reinicia pods, e a VPA-B apenas publica a recomendação. O alvo de CPU do `cpu-workload` sobe de 250m para 296m e 476m nas duas janelas da VPA-A e para 323m e 587m na VPA-B. O p95 das duas não se separa da BASE.

Na aplicação de memória, a VPA-A mantém o alvo em 512Mi, igual ao request, porque o piso da faixa coincide com ele. A VPA-B recomenda 250Mi, abaixo do request, e não aplica. O piso de 512Mi da política A limita o ajuste que o recommender pediria.

O HPA-A troca memória por CPU: reduz a razão de 3,38 para 2,10 no CPU e de 3,95 para 1,26 no I/O. Em troca, dobra a reserva de memória e leva a razão a 0,11 na memória. A VPA-A amplia a reserva de memória sem alterar a latência. A tabela 18 registra a razão em todas as células.

Tabela 18 – Razão entre uso e reserva na carga alta, por aplicação e configuração

| Aplicação | Configuração | CPU (uso/reserva) | Memória (uso/reserva) |
| --- | --- | --- | --- |
| CPU | BASE | 3,38 | 0,51 |
| CPU | HPA-A | 2,10 | 0,31 |
| CPU | HPA-B | 2,12 | 0,49 |
| CPU | VPA-A | 2,16 | 0,25 |
| CPU | VPA-B | 3,35 | 0,52 |
| Memória | BASE | 3,35 | 0,16 |
| Memória | HPA-A | 1,86 | 0,11 |
| Memória | HPA-B | 1,86 | 0,12 |
| Memória | VPA-A | 2,21 | 0,17 |
| Memória | VPA-B | 3,34 | 0,16 |
| I/O | BASE | 3,95 | 0,48 |
| I/O | HPA-A | 1,26 | 0,32 |
| I/O | HPA-B | 1,41 | 0,23 |
| I/O | VPA-A | 3,21 | 0,25 |
| I/O | VPA-B | 3,98 | 0,48 |

A reserva é o request por pod vezes as réplicas médias, e na VPA-A o request é o último alvo do regime. Valores acima de 1 indicam uso maior que a reserva; abaixo de 1, reserva ociosa.

### 3.7 Resposta às hipóteses

A H1 previa redução de latência sob carga alta pelo aumento de réplicas. A previsão se confirma nas três aplicações. O p95 cai 67,6%, 50,9% e 86,0%, as réplicas sobem de duas para quatro, quatro e seis, e a vazão chega perto da oferta sem erro novo. O nível médio só mostra o efeito no CPU.

O fator limitante, porém, não foi o teto do contêiner. Os picos por pod ficaram abaixo do limite: 921m de 1000m no CPU, 872m na memória e 427m de 500m no I/O. As células do HPA fecharam no máximo de réplicas com a razão acima de 1, e o ganho medido é um piso sob esse teto (tabela 18).

A H2 previa que o VPA aproximaria requests do uso, sem responder a picos e com risco de reinício. O veredito é parcial. O alvo de CPU do `cpu-workload` se afasta do request inicial, e a VPA-A reinicia pods 12 vezes.

A latência das verticais não se separa da BASE em nenhuma das três aplicações. Na aplicação de memória, o alvo fica em 512Mi, preso ao piso da faixa, e a política B recomenda 250Mi sem aplicar.

A H3 previa que o HPA por CPU seria um sinal fraco para memória e I/O. Os dados refutam a previsão. O HPA corta 50,9% do p95 na memória e 86,0% no I/O, eleva a vazão em 14,9% e 4,6% e não cria erro novo. A CPU, embora indireta, acompanhou a carga nas três aplicações.

A tabela 19 resume os vereditos. A H1 fecha com o ganho horizontal, a H2 fica limitada ao ajuste de reserva e a H3 cai pela evidência dos dois perfis. Nenhuma delas depende de significância estatística, e a leitura é descritiva.

Tabela 19 – Veredito das hipóteses

| Hipótese | Veredito | Evidência |
| --- | --- | --- |
| H1 | confirmada | p95 cai 67,6%, 50,9% e 86,0%; réplicas de 2 para 4, 4 e 6; vazão perto da oferta; picos por pod abaixo do limite e teto no `maxReplicas` |
| H2 | parcial | alvo de CPU de 250m para 296m e 476m; 12 evicções; p95 e réplicas iguais à BASE |
| H3 | refutada | HPA corta 50,9% e 86,0% e eleva a vazão em 14,9% e 4,6%; VPA não reduz a latência |

### 3.8 Conclusão

QP1. As duas políticas de HPA reduzem a latência e elevam a vazão quando a demanda cresce. Na carga alta, o p95 cai 67,6%, 50,9% e 86,0%, e as réplicas sobem de duas para quatro, quatro e seis. No nível médio, só o CPU mostra efeito, com quatro réplicas na política A.

QP2. O VPA move a reserva e não move o desempenho. O alvo de CPU sobe de 250m para 296m e 476m na VPA-A, e a política reinicia pods 12 vezes sem alterar o p95. Na aplicação de memória, o alvo fica em 512Mi no modo `Auto`, porque o piso da faixa coincide com o request.

QP3. As configurações diferem sobretudo na carga alta. O HPA muda o número de réplicas e a vazão, e o VPA muda a reserva sem mudar a latência. A CPU, embora indireta, acompanhou a carga nas três aplicações e sustentou a escala horizontal.

QP4. O nó único impõe os limites operacionais. A cota de 3 vCPU fica abaixo dos 4 vCPU anunciados, e os limites de memória ocupam 98% do que o nó anuncia. O `metrics-server` atrasa de 30 s a 60 s.

As evicções da VPA-A e os 503 da memória mostram que os dois mecanismos disputam a mesma capacidade. Para este ambiente, o HPA é o mecanismo que altera o desempenho, porque responde à demanda em minutos.

O VPA ajusta a reserva e tem efeito operacional, mas não produz ganho de latência sob carga sustentada. A escolha entre os dois depende do objetivo do experimento: responder à demanda ou corrigir o dimensionamento.

### 3.9 Ameaças à validade

O cluster tem um nó e uma cota de 3 vCPU e 6 GiB no contêiner do Minikube. O kubelet anuncia 4 vCPU, e os percentuais do `kubectl top` usam essa capacidade, não a cota. A saturação pode aparecer antes do que o número anunciado sugere, e o teto de réplicas foi calculado para caber na cota.

O `metrics-server` demora entre 30 s e 60 s para refletir uma carga nova. O aquecimento de 3 min reduz o efeito, mas as primeiras amostras do regime ainda podem carregar atraso. As réplicas e a utilização publicada pelo HPA são lidas como o controlador as publica, sem correção.

O HPA em `autoscaling/v2` não publica `currentCPUUtilizationPercentage`, e a análise horizontal usa réplicas desejadas, réplicas prontas e vazão. A ausência do campo não impede a comparação, mas retira a leitura direta da utilização que o controlador calculou.

A VM roda sobre OpenStack, no sabor `general.large` e na zona `nova`, e o host físico não é exposto ao projeto. O repositório não informa se ele é compartilhado. A vizinhança pode introduzir ruído não controlado, e a repetição das células altas mede parte desse efeito.

A recomendação de CPU do VPA usa uma distribuição com decaimento sobre todo o histórico do objeto. Um objeto novo começa com amostras ociosas, e o alvo pode ficar no piso de `minAllowed` mesmo sob carga. A V3 observou esse efeito em janelas de 240 s, e a V5 o repete em janelas maiores.

As células de nível médio têm uma execução, e as de nível alto têm duas. A variabilidade não é estimada para o nível médio, e a comparação nesse nível é mais sensível a ruído. A ordem das configurações não foi sorteada, e cada bloco rodou em sequência, o que pode confundir efeito de política com deriva do ambiente.

A recuperação de 300 s é igual à janela de estabilização da descida padrão do HPA. A redução da HPA-A, se ocorresse, cairia no fim ou depois da janela, e a ausência de redução é lida como censura à direita, não como estabilização definitiva.

O caminho externo pelo balanceador não é medido em cada célula. A V4 mostrou que ele acrescenta latência ao I/O. A escolha do caminho direto preserva a comparação entre políticas, mas os números não representam a latência que um cliente externo veria. A diferença é registrada como limite de generalização.

A concorrência das aplicações de memória e de I/O produz 503 sob carga alta, como já ocorria na V3. Essas respostas são contadas e separadas, mas reduzem a vazão observada e podem mascarar parte do efeito da escala. A análise compara as configurações com o mesmo perfil, e a taxa obtida é reportada ao lado da pedida.

## Referências

KUBERNETES. *Horizontal Pod Autoscaling*. [S. l.]: Kubernetes Authors, 2026h. Disponível em: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/. Acesso em: 7 dez. 2026.

KUBERNETES AUTOSCALER. *Vertical Pod Autoscaler*. [S. l.]: Kubernetes Autoscaler Project, 2026. Disponível em: https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler. Acesso em: 7 dez. 2026.

KUBERNETES SIGS. *Metrics Server*. [S. l.]: Kubernetes SIGs, 2026. Disponível em: https://github.com/kubernetes-sigs/metrics-server. Acesso em: 7 dez. 2026.

## Apêndice A: glossário

O glossário define os termos usados nas três seções. A definição vale para este experimento e indica o campo ou o componente a que o termo se refere. Termos do Kubernetes aparecem com o nome em inglês, como nos manifestos.

| Termo | Definição neste experimento |
| --- | --- |
| admissão (admission controller) | componente do VPA que ajusta requests de um pod no momento da criação, antes de o pod ser agendado |
| alvo | valor que o controlador tenta manter; no HPA, o percentual de utilização; no VPA, o request recomendado |
| aquecimento | primeira fase da janela, de 3 minutos, em que a carga roda sem medição para estabilizar cache e conexões |
| behavior | bloco do HPA que define janelas de estabilização e limites de variação de réplicas por período |
| cgroup | grupo de controle do contêiner da VM que impõe a cota de 3 vCPU e 6 GiB, menor que a capacidade anunciada pelo nó |
| escala horizontal | mudança no número de pods de um Deployment, feita pelo HPA |
| escala vertical | mudança nos requests e limits de cada pod, feita pelo VPA |
| estabilização (stabilizationWindow) | intervalo em que o HPA considera recomendações anteriores antes de mudar a contagem de réplicas |
| evicção | remoção de um pod pelo updater do VPA para que a admissão aplique a recomendação vigente; o pod é recriado em seguida |
| HPA | Horizontal Pod Autoscaler, controlador que ajusta o número de réplicas a partir de uma métrica e de um alvo |
| latência | tempo entre o envio de uma requisição e a resposta completa; a análise usa p50, p95 e p99 |
| limit | teto de CPU ou memória que um contêiner pode consumir; acima do teto de CPU há limitação, acima do de memória há término do processo |
| metrics-server | componente que publica uso de CPU e memória por pod e por nó, fonte do HPA e do VPA |
| minReplicas | menor número de réplicas que o HPA ou o VPA mantém para o alvo |
| PDB | PodDisruptionBudget, política que limita quantos pods podem ser removidos por uma interrupção voluntária |
| percentil | valor abaixo do qual uma fração das observações se encontra; p95 é o valor que deixa 95% das latências abaixo dele |
| pod | menor unidade executável do Kubernetes, com um ou mais contêineres que compartilham rede e volumes |
| regime | segunda fase da janela, de 6 minutos, que é a janela de medição da latência, da vazão e do consumo |
| recuperação | terceira fase da janela, de 5 minutos, sem carga, em que a queda de réplicas e os eventos são observados |
| recommender | componente do VPA que calcula a recomendação de CPU e memória a partir do histórico de uso |
| réplica pronta | pod que passou na sonda de prontidão e recebe tráfego do Service |
| request | quantidade de CPU ou memória reservada para um contêiner no agendamento e usada como denominador da utilização |
| RequestsOnly | modo do VPA que ajusta requests e mantém os limits declarados no manifesto |
| saturação | condição em que a oferta de carga supera a capacidade e a vazão para de crescer com a taxa pedida |
| target | valor de referência do HPA, expresso como percentual do request ou como valor absoluto da métrica |
| tolerância | margem em torno do alvo dentro da qual o HPA não altera o número de réplicas; neste experimento, 10% |
| updateMode | campo do VPA que define se a recomendação é apenas calculada (`Off`), aplicada a novos pods (`Initial`) ou aplicada com reinício (`Auto`) |
| updater | componente do VPA que remove pods para que a admissão aplique a recomendação vigente |
| utilização | razão entre o uso médio e o request do pod, no caso da CPU, ou entre uso e request de memória, no caso do alvo de memória |
| vazão | número de respostas concluídas por segundo durante o regime |
| VPA | Vertical Pod Autoscaler, controlador que calcula e aplica requests e limits de CPU e memória |
| 503 | resposta devolvida pelo servidor quando a fila interna de trabalho está cheia; no experimento, indica saturação da aplicação |

## Apêndice B: comandos na ordem de execução

Os comandos rodam na VM do cluster, dentro de `~/a52`, exceto as cópias indicadas. `<chave>` é o caminho local da chave SSH, `<ip-vm>` é o endereço da VM e `<app>` é uma das três aplicações. Nenhum comando contém credencial, e as saídas citadas ficam em `docs/evidencias-5.2/`.

### B.1 Preparação e linha de base

A preparação abriu a pasta de trabalho, enviou o inventário e rodou a calibração. As tarefas longas foram iniciadas com `nohup` e consultadas em chamadas curtas, depois que uma sessão SSH caiu no meio de uma janela.

```bash
CHAVE=<chave>
ssh -i "$CHAVE" -p 2223 ubuntu@<ip-vm> "mkdir -p ~/a52 && echo ok"
scp -i "$CHAVE" -P 2223 scripts/00-inventario.sh ubuntu@<ip-vm>:~/a52/
ssh -i "$CHAVE" -p 2223 ubuntu@<ip-vm> "bash ~/a52/00-inventario.sh" \
  > docs/evidencias-5.2/V0.1-inventario.txt 2>&1
```

Dentro do script, as consultas foram:

```bash
minikube version --short
kubectl version --client
docker version --format 'docker {{.Server.Version}}'
docker exec minikube sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/memory.max'
kubectl get nodes -o wide
kubectl describe node minikube
kubectl -n workloads get deploy,pods,svc,pdb,hpa
kubectl get crd | grep -i vertical
kubectl top nodes
kubectl top pods -n workloads --containers
curl -sS http://127.0.0.1:8000/health
curl -sS http://<ip-vm>:8600/health
```

A calibração e a verificação dos níveis altos usaram o gerador:

```bash
python3 gerador.py --url "http://127.0.0.1:8000/work?size=10" \
  --rate 1 --workers 1 --duration 10 --out /tmp/sonda-cpu.csv
python3 gerador.py --url "http://127.0.0.1:8000/work?size=10" \
  --rate 8.21 --workers 4 --duration 40 --out /tmp/carga-cpu-medio.csv
kubectl -n workloads top pods -l app.kubernetes.io/name=cpu-workload
python3 gerador.py --url "http://127.0.0.1:8000/work?size=10" \
  --rate 45 --workers 8 --duration 120 --out /tmp/alta-cpu.csv
```

Os digests e a conferência externa fecharam a etapa:

```bash
for d in cpu-workload memory-workload io-workload; do
  kubectl -n workloads get pods -l app.kubernetes.io/name=$d \
    -o jsonpath='{range .items[*]}{.status.containerStatuses[0].imageID}{"\n"}{end}'
done
for p in 8600 8601 8602; do
  curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" "http://<ip-vm>:$p/health"
done
```

### B.2 Instalação do VPA

A instalação fixou a versão antes do download, baixou os nove arquivos da tag e conferiu os checksums. O `vpa-process-yamls.sh` gerou os certificados do webhook e aplicou RBAC, service e os três componentes. A validação em `Off` usou um Deployment de teste e `port-forward`.

```bash
curl -fsSL "https://api.github.com/repos/kubernetes/autoscaler/releases?per_page=50" \
  | grep -o '"tag_name": "[^"]*"' | head -n 20
bash scripts/10-instalar-vpa.sh
```

Dentro do script:

```bash
kubectl apply -f deploy/vpa-v1-crd-gen.yaml
kubectl wait --for=condition=Established --timeout=120s \
  crd/verticalpodautoscalers.autoscaling.k8s.io \
  crd/verticalpodautoscalercheckpoints.autoscaling.k8s.io
bash hack/vpa-process-yamls.sh apply
kubectl -n kube-system rollout status deploy/vpa-recommender --timeout=240s
```

As evidências da instalação e a validação em `Off`:

```bash
kubectl get crd | grep -i vertical
kubectl get mutatingwebhookconfigurations | grep -i vpa
kubectl -n kube-system get svc vpa-webhook
kubectl -n kube-system get pods -l app=vpa-recommender
kubectl -n kube-system get secret vpa-tls-certs \
  -o go-template='{{range $k,$v := .data}}{{$k}}{{"\n"}}{{end}}'
kubectl -n workloads apply -f smoke.yaml
kubectl -n workloads port-forward deploy/vpa-smoke 18000:8000 &
python3 gerador.py --url "http://127.0.0.1:18000/work?size=10" \
  --rate 10 --workers 4 --duration 120 --out /tmp/vpa-smoke.csv
kubectl -n workloads describe vpa vpa-smoke
```

### B.3 Políticas de HPA

Cada política foi aplicada sozinha, validada com carga média e removida antes da seguinte. As três aplicações voltaram a duas réplicas entre as janelas. A carga rodou por 180 s, com amostragem a cada 15 s.

| Onde | Comando | O que fez |
| --- | --- | --- |
| Windows | `scp manifests/hpa/*.yaml ubuntu@<ip-vm>:~/a52/manifests/hpa/` | enviou os seis manifestos à VM |
| Windows | `scp scripts/20-validar-hpa.sh scripts/gerador.py ubuntu@<ip-vm>:~/a52/scripts/` | enviou o script e o gerador de carga |
| VM | `kubectl apply --dry-run=client -f ~/a52/manifests/hpa/*.yaml` | validou os manifestos sem aplicar |
| VM | `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/health` | confirmou 200 nas três portas |
| VM | `nohup bash scripts/20-validar-hpa.sh > /tmp/v2-hpa.log 2>&1 &` | executou as seis janelas em segundo plano |
| VM | `python3 gerador.py --url http://127.0.0.1:8000/work?size=10 --rate 8 --duration 180` | gerou a carga dentro de cada janela |
| VM | `kubectl -n workloads get hpa` e `kubectl -n workloads describe hpa` | amostrou TARGETS, réplicas e eventos |
| VM | `kubectl -n workloads delete hpa <nome>` e `kubectl scale deploy <app> --replicas=2` | removeu a política e restaurou o estado |
| Windows | `scp ubuntu@<ip-vm>:/tmp/v2-hpa.log docs/evidencias-5.2/V2.1-hpa-medio.txt` | trouxe a evidência para o repositório |

### B.4 Políticas de VPA

As políticas verticais rodaram sem HPA, por 240 s em A e 180 s em B. O `describe` mostra `lowerBound`, `target`, `uncappedTarget` e `upperBound`; o instante do reinício fica em `eventos.txt`. Cada política foi removida antes da seguinte.

| Onde | Comando | O que fez |
| --- | --- | --- |
| Windows | `scp manifests/vpa/politicas/*.yaml ubuntu@<ip-vm>:~/a52/manifests/vpa/politicas/` | enviou os seis manifestos à VM |
| Windows | `scp scripts/30-validar-vpa.sh ubuntu@<ip-vm>:~/a52/scripts/` | enviou o script de validação |
| VM | `setsid nohup bash -c "bash scripts/21-contraste-io.sh; bash scripts/30-validar-vpa.sh"` | encadeou o contraste e a validação em segundo plano |
| VM | `kubectl apply -f manifests/vpa/politicas/<app>-vpa-a.yaml` | aplicou a política A de uma aplicação |
| VM | `python3 gerador.py --url http://127.0.0.1:8000/work?size=10 --rate 40 --duration 240` | gerou a carga alta da janela |
| VM | `kubectl get vpa -o jsonpath='{.status.recommendation}'` | amostrou lower, target e upper |
| VM | `kubectl get pods -o custom-columns=...` | leu requests e reinícios de cada pod |
| VM | `kubectl get events` e `kubectl logs deploy/vpa-updater` | registrou evicções e atuação do updater |
| VM | `kubectl delete vpa <nome>` e `kubectl rollout restart deploy <app>` | removeu a política e restaurou os requests |
| Windows | `scp ubuntu@<ip-vm>:/tmp/v3-vpa.log docs/evidencias-5.2/V3.1-validacao-vpa.txt` | trouxe a evidência para o repositório |

### B.5 Ferramenta de carga

A ferramenta de carga foi validada em três scripts: perfis e níveis, controle externo e repetição do I/O. As janelas de 45 e 60 s confirmam a ferramenta e os níveis, não substituem as janelas de 6 min.

```bash
bash ~/a52/scripts/40-validar-perfis.sh
bash ~/a52/scripts/41-controle-externo.sh
bash ~/a52/scripts/42-repeticao-io.sh
```

### B.6 Matriz de janelas

A matriz rodou em segundo plano, uma configuração por vez. Cada janela grava os nove arquivos e o snapshot das políticas no início e no fim. O script restaura duas réplicas e remove HPA e VPA entre janelas.

```bash
CONFIGS="base hpaa hpab vpaa vpab" \
APPS="cpu-workload memory-workload io-workload" \
NIVEIS="medio alto" REPETIR_ALTO=1 \
nohup bash scripts/50-executar-matriz.sh > matriz-v5.log 2>&1 &
python3 scripts/61-resumo-matriz.py --dir dados --log matriz-v5.log
```

### B.7 Consolidação, análise e figuras

A consolidação rodou na VM e foi repetida na máquina local, depois da cópia por `scp`. `consolidado.csv` e `analise.csv` têm o mesmo SHA-256 nos dois lados, e o resultado não depende da VM. Os 405 arquivos brutos entram em `SHA256SUMS`.

```bash
python3 scripts/60-consolidar.py --dir dados
python3 scripts/71-analise.py --dir dados
scp -r -P 2223 ubuntu@<ip-vm>:~/a52/dados/* dados/
cd dados && find . -mindepth 2 -type f | sort | xargs sha256sum > SHA256SUMS
```

As figuras rodam na máquina local, com matplotlib 3.10.9, porque a VM não tem biblioteca de plotagem. A análise agregada roda na VM e escreve `analise.csv` e `analise.txt`, com a diferença contra a BASE e as razões entre uso e reserva.

```bash
python scripts/70-graficos.py --dir dados --saida figuras
```

### B.8 Estado final

A restauração remove os objetos de autoscaling, devolve duas réplicas a cada Deployment e confere as três portas. O script `80-estado-final.sh` devolve código 0 só com seis pods prontos e as três URLs em 200.

```bash
kubectl -n workloads delete hpa --all --ignore-not-found
kubectl -n workloads delete vpa --all --ignore-not-found
kubectl -n workloads scale deploy --all --replicas=2
bash scripts/80-estado-final.sh
```
