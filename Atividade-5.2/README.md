# Atividade 5.2: provisionamento horizontal e vertical no Kubernetes

Grupo 09 (`daniel-ranya`). Alunos: Daniel Anderson de Souza Silva; Ranya Duran Greco.
Matrículas: 0126015852-52M; [VERIFICAR: matrícula de Ranya, ausente no modelo de entrega].

O modelo de entrega adota a grafia "Rany Duran Grego". Este documento usa a grafia
das atividades anteriores. [VERIFICAR: grafia adotada no documento final]

## Objetivo

Instalar, configurar e avaliar o provisionamento automático de recursos no
cluster Minikube da Atividade 5.1, com o Horizontal Pod Autoscaler (HPA) e o
Vertical Pod Autoscaler (VPA). A avaliação compara as duas abordagens nas três
aplicações do grupo, sob níveis diferentes de demanda, e produz dados, gráficos e
análise a partir das métricas coletadas.

## Questões de pesquisa

Quatro perguntas orientam o experimento e a análise. Cada conclusão precisa
responder a pelo menos uma delas.

| ID | Questão |
| --- | --- |
| QP1 | Como cada configuração de HPA altera latência, vazão e número de réplicas quando a demanda cresce? |
| QP2 | Como cada configuração de VPA altera a alocação de recursos e o desempenho das aplicações? |
| QP3 | Em quais condições o HPA e o VPA produzem resultados diferentes para as três aplicações? |
| QP4 | Quais limites operacionais aparecem em um cluster de nó único durante a escala? |

## Hipóteses

As hipóteses são declaradas antes da execução e serão confirmadas ou refutadas
pelos dados. Registrar a hipótese evita interpretar o resultado depois de vê-lo.

| ID | Hipótese |
| --- | --- |
| H1 | O HPA reduz a latência sob carga alta aumentando réplicas, com ganho limitado pelo teto de CPU do container. |
| H2 | O VPA aproxima os requests do uso real, mas não responde a picos rápidos e pode reiniciar pods durante a carga. |
| H3 | O HPA por CPU é um sinal fraco para os perfis de memória e de I/O, e o VPA se ajusta melhor a esses perfis. |

## Requisitos da atividade

Cada item precisa aparecer no repositório ou no documento de entrega.

- [x] Instalar e configurar os serviços necessários ao HPA e ao VPA.
- [x] Configurar duas políticas diferentes de HPA para cada uma das três aplicações.
- [x] Configurar duas políticas diferentes de VPA para cada uma das três aplicações.
- [x] Documentar a instalação e a configuração dos serviços e das políticas.
- [x] Realizar testes de carga com níveis diferentes de demanda.
- [x] Coletar tempo de resposta, vazão, uso de CPU, consumo de memória e réplicas.
- [x] Comparar as configurações de HPA e VPA e identificar os efeitos de cada mecanismo.
- [x] Apresentar gráficos e análises do comportamento sob carga.
- [x] Documentar a metodologia, os cenários, os resultados e as conclusões.
- [ ] Adicionar ao GitHub todos os manifestos, scripts e configurações utilizados.

O último item fecha com o commit de Daniel. A árvore já está em `Atividade-5.2/`;
o `git add` e o `git push` ficam com ele, conforme V9.1.

## Matriz de rastreabilidade

Cada requisito aponta para o artefato que o comprova. A matriz é conferida contra
a árvore final do repositório antes da entrega (V8.8 e V9.5).

| Requisito | Artefato principal | Evidência |
| --- | --- | --- |
| Serviços instalados | `manifests/vpa/instalacao/`, `scripts/` | `docs/evidencias-5.2/V1.*` |
| Políticas de HPA | `manifests/hpa/` | `docs/evidencias-5.2/V2.*` |
| Políticas de VPA | `manifests/vpa/politicas/` | `docs/evidencias-5.2/V3.*` |
| Documentação da instalação | seção 1 de `docs/atividade-5.2/relatorio-5.2.md` | `docs/atividade-5.2/V1.*` |
| Testes de carga | `scripts/` e `dados/` | `dados/perfis.csv`, `docs/evidencias-5.2/V4.*` |
| Métricas coletadas | `dados/` | `dados/consolidado.csv`, `dados/integridade.txt` |
| Comparação HPA e VPA | seção 3 de `docs/atividade-5.2/relatorio-5.2.md` | `dados/analise.csv`, `dados/analise.txt` |
| Gráficos | `figuras/` | `figuras/fig-1` a `fig-3`, `dados/pontos-figuras.csv` |
| Metodologia e conclusões | seção 3 de `docs/atividade-5.2/relatorio-5.2.md` | `docs/atividade-5.2/V7.6-ameacas-validade.md` |
| Arquivos no GitHub | repositório `k8s-workload-platform` | histórico de commits |

## Documento de entrega

O documento segue o modelo com três seções.

1. Instalação e configuração dos serviços de provisionamento.
2. Configuração das políticas de provisionamento horizontal e vertical.
3. Testes de carga e análise de resultados.

A seção 3 contém metodologia, cenários, resultados, análise comparativa, ameaças
à validade e conclusão. As figuras são numeradas e citadas no texto, e as tabelas
indicam a unidade e o escopo de cada número.

O texto-base está em `docs/atividade-5.2/relatorio-5.2.md`, em Markdown, com 19
tabelas, três figuras, referências, glossário e apêndice de comandos. A montagem
no Word parte desse arquivo; o PDF e o link público são etapas manuais (V8.8 e
V8.9).

## Formulário

Campos do formulário da atividade 5.2. Os valores de identificação são os mesmos
da 5.1. O percentual de participação é preenchido diretamente no formulário e não
é registrado neste repositório.

| Campo | Valor |
| --- | --- |
| E-mail | danielanderson.silva@copin.ufcg.edu.br; ranya.greco@copin.ufcg.edu.br |
| Identificador do grupo | `daniel-ranya` (grupo 09) |
| Nome completo | Daniel Anderson de Souza Silva; Ranya Duran Greco |
| Matrícula | 0126015852-52M; [VERIFICAR: matrícula de Ranya] |
| Link para o documento | endereço público do documento com configurações, resultados e análises |
| URL do GitHub | endereço público do repositório do grupo |

## Demonstração em sala

A demonstração cobre quatro itens: o funcionamento do HPA, o funcionamento do VPA,
os cenários de teste e a análise comparativa. Ela precisa caber em poucos minutos
e não pode depender de um experimento completo. O plano é uma sessão curta de
carga com o `kubectl get hpa -w` aberto, a recomendação exibida por
`kubectl describe vpa` e um gráfico de resultado. Um roteiro de reserva usa as
evidências gravadas, caso o cluster não responda.

## Base herdada da 5.1

| Item | Estado |
| --- | --- |
| VM | `vm-atividade5-k8s`, Ubuntu 24.04, 4 vCPU, 8 GB, `8c77dbe6-dd33-43ba-9d96-939ddfd5effa` |
| Cluster | Minikube v1.39.0, driver Docker, Kubernetes v1.37.0, nó único |
| Cota do container | `cpu.max 300000 100000` (3 vCPU) e `memory.max 6442450944` (6 GiB) |
| Namespace | `workloads`, com Pod Security Admission `restricted` |
| Deployments | `cpu-workload`, `memory-workload`, `io-workload`, duas réplicas cada |
| Serviços | NodePort 30080 a 30082, mapeadas para as portas 8000 a 8002 da VM |
| Exposição | Octavia, listeners 8600 a 8602 na VIP `150.165.85.77`, SSH em 2223 |
| Métricas | `metrics-server` habilitado e `kubectl top` funcional |
| Políticas | PDB `minAvailable: 1`, `LimitRange workload-defaults`, recursos por perfil |

Recursos declarados por pod, que limitam qualquer escala.

| Aplicação | requests | limits |
| --- | --- | --- |
| CPU | 250m, 128Mi | 1 vCPU, 512Mi |
| Memória | 250m, 512Mi | 1 vCPU, 1536Mi |
| I/O | 100m, 128Mi | 500m, 512Mi |

## Metodologia experimental

O experimento compara cinco configurações nas três aplicações, em dois níveis de
demanda. A configuração de referência não tem autoscaling e mantém duas réplicas.

| Configuração | Mecanismo | Descrição |
| --- | --- | --- |
| BASE | nenhum | duas réplicas fixas, referência de comparação |
| HPA-A | HPA | meta de CPU com comportamento de escala padrão |
| HPA-B | HPA | meta e janelas diferentes da política A |
| VPA-A | VPA | modo de aplicação automática, faixa restrita |
| VPA-B | VPA | modo de recomendação apenas, faixa ampla |

### Variáveis

As variáveis independentes são a configuração de provisionamento e o nível de
demanda. As dependentes são latência p50 e p95, vazão, réplicas máxima e média,
CPU usada e requisitada, memória usada e requisitada, reinícios e eventos de
escala. As controladas são o tamanho do `/work`, o perfil de carga, a duração de
cada fase, o caminho de rede e o estado do cluster.

O tamanho do `/work` fica fixo por aplicação dentro da série, e o perfil de carga
é o mesmo para todas as configurações. Só um mecanismo fica ativo por janela,
porque HPA e VPA não devem disputar o mesmo recurso no mesmo alvo.

### Estrutura de cada execução

Cada execução tem aquecimento, regime e recuperação. O aquecimento estabiliza
cache e conexões. O regime é a janela de medição. A recuperação observa a queda
de réplicas, que depende da janela de estabilização do HPA.

| Fase | Duração | O que é registrado |
| --- | --- | --- |
| Aquecimento | 3 minutos | apenas verificação, sem medição |
| Regime | 6 minutos | latência, vazão, réplicas, CPU e memória |
| Recuperação | 5 minutos | réplicas ao longo do tempo e eventos de escala |

As execuções de carga alta são repetidas duas vezes, para estimar a variabilidade.
As demais são executadas uma vez, e essa limitação é declarada na análise.

### Coleta

A latência e a vazão vêm do gerador de carga, que registra uma linha por
requisição. As réplicas e os eventos vêm de `kubectl get hpa` e
`kubectl describe hpa`. O consumo vem de `kubectl top` e do `/metrics` de cada
pod. As recomendações vêm de `kubectl describe vpa`. Todos os horários são
registrados em UTC.

### Registro por execução

Cada execução gera uma pasta com identificador próprio e os campos abaixo.

| Campo | Conteúdo |
| --- | --- |
| `run_id` | data, hora UTC, aplicação, configuração e nível |
| `config` | BASE, HPA-A, HPA-B, VPA-A ou VPA-B |
| `load` | taxa alvo, duração e tamanho do `/work` |
| `metricas` | p50, p95, vazão, réplicas, CPU, memória e reinícios |
| `estado` | cópia YAML das políticas ativas no início e no fim |
| `eventos` | linhas de `describe hpa` e `describe vpa` |
| `observacoes` | anomalias, reinícios e horários de mudança |

## Resumo cronológico

| Fase | O que acontece | Resultado |
| --- | --- | --- |
| V0 | Conferir o cluster, medir a linha de base, definir questões, hipóteses e matriz | cenários e referência definidos |
| V1 | Confirmar o `metrics-server` e instalar o VPA com versão fixada | serviços prontos e validados |
| V2 | Escrever e aplicar duas políticas de HPA por aplicação | seis manifestos validados |
| V3 | Escrever e aplicar duas políticas de VPA por aplicação, sem HPA no alvo | seis manifestos validados |
| V4 | Instalar o gerador de carga e calibrar os níveis | ferramenta validada e níveis medidos |
| V5 | Executar a matriz em janelas, uma configuração por vez | dados brutos por execução |
| V6 | Consolidar os dados e calcular dispersão | base de análise |
| V7 | Gerar gráficos e escrever a comparação | resultados e análise |
| V8 | Escrever as três seções, revisar e exportar o PDF | documento de entrega |
| V9 | Publicar no repositório, responder ao formulário e conferir os links | entrega concluída |
| V10 | Demonstrar em sala com roteiro e reserva | apresentação |

A linha de base vem antes de qualquer política, porque é a referência. Os
serviços vêm antes das políticas, porque o HPA depende do `metrics-server` e o
VPA depende dos CRDs e do admission controller.

## Estrutura de pastas prevista

O trabalho continua no repositório `k8s-workload-platform`, que contém a 5.1. A
pasta local `Atividade-5.2` concentra o rascunho até a publicação.

```text
Atividade-5.2/
  manifests/hpa/              seis políticas, dois arquivos por aplicação
  manifests/vpa/instalacao/   seis arquivos de instalação do VPA
  manifests/vpa/politicas/    seis políticas, dois arquivos por aplicação
  manifests/vpa-teste/        manifesto de validação em modo Off
  scripts/                    carga, coleta, consolidação e gráficos
  dados/                      saída bruta por execução e a tabela consolidada
  figuras/                    gráficos usados no documento
  docs/atividade-5.2/         registros por tarefa e relatório
  docs/evidencias-5.2/        saídas reais e sanitizadas
```

## Capacidade e decisões de projeto

O nó anuncia 4 vCPU ao kubelet, mas o container tem cota de 3 vCPU. O escalonador
enxerga a capacidade do nó e o tempo de execução é limitado pelo cgroup, o que
permite sobrecarga e produz limitação de CPU. Todo `maxReplicas` é calculado com
`kubectl describe node` e conferido contra a cota.

Com duas réplicas, os requests somam 1,2 vCPU e 1,5 GiB. Um teto inicial de quatro
réplicas para CPU e para memória, e de seis para I/O, mantém os requests dentro da
cota. Os valores são validados na fase V0 e podem ser reduzidos, nunca aumentados
sem nova conta.

O VPA reinicia pods quando aplica uma recomendação. O `updateMode` de cada
política define quando isso ocorre, e a janela de carga registra o instante do
reinício. O comportamento do updater em relação ao PodDisruptionBudget é
verificado na versão instalada e registrado em V3.9.

O cluster não tem autoscaler. A escala horizontal para quando os requests não
cabem no nó, e o experimento precisa reconhecer esse limite em vez de tratá-lo
como falha do mecanismo.

Os artefatos da 5.1 não são alterados. A 5.2 acrescenta objetos e não modifica os
Deployments, os PDB, os limites ou o balanceador da entrega anterior.

## Riscos e mitigações

| Risco | Efeito | Mitigação |
| --- | --- | --- |
| Métricas ausentes no HPA | alvo fica `unknown` e não há escala | conferir o `metrics-server` antes de cada janela |
| Escala bloqueada por capacidade | pods em `Pending` | teto calculado e monitoramento de `Pending` |
| VPA eleva requests além do nó | pod não agenda | `maxAllowed` por aplicação e poda antes da janela |
| Reinício do VPA no meio da carga | latência distorcida | aquecimento, marca de tempo e exclusão da janela de medição |
| HPA e VPA no mesmo alvo | oscilação e resultado inválido | janelas separadas e snapshot das políticas ativas |
| Ruído de medição | conclusão frágil | repetição das células de carga alta e uso de p95 |
| Balanceador como gargalo | vazão limitada pelo caminho externo | executar uma série de controle direto nas NodePorts |
| Perda de dados | retrabalho | dados brutos versionados e commits por janela |

## Reprodutibilidade

O ambiente é registrado com versões e digests: Minikube, Kubernetes, kubectl,
`metrics-server`, imagens das aplicações e imagens do VPA. Os manifestos são
aplicados com `kubectl apply -k` e as versões ficam fixadas, sem `latest`.

Cada janela guarda uma cópia YAML das políticas ativas. Os scripts recebem os
parâmetros por argumento e registram a linha de comando usada. O apêndice do
documento reúne os comandos de instalação, execução e coleta, na ordem em que
foram usados.

## Critérios de conclusão

- Doze políticas versionadas, seis de HPA e seis de VPA, cada uma com a justificativa e a diferença em relação à outra política da mesma aplicação.
- Matriz executada, com dados brutos preservados por execução e repetição das células de carga alta.
- Gráficos com título, eixos com unidade, legenda, número de amostras e legibilidade em impressão.
- Comparação escrita entre HPA e VPA, com as hipóteses confirmadas ou refutadas e as ameaças à validade.
- Documento publicado, PDF gerado, formulário respondido e links acessíveis sem login.
- Repositório com manifestos, scripts, dados, figuras e evidências, sem credenciais.
- Ambiente restaurado ao estado da 5.1 ao final dos experimentos.

## Glossário

| Termo | Definição |
| --- | --- |
| HPA | controlador que ajusta o número de réplicas a partir de métricas |
| VPA | controlador que ajusta requests e limits dos containers |
| metrics-server | fonte de métricas de uso de CPU e memória do cluster |
| recommender | componente do VPA que calcula a recomendação de recursos |
| updater | componente do VPA que aplica a recomendação reiniciando pods |
| admission controller | componente do VPA que ajusta novos pods na criação |
| updateMode | modo do VPA, que define se a recomendação é aplicada e quando |
| target | valor de referência da métrica usado pelo HPA |
| behavior | regras de subida e descida de réplicas do HPA |
| stabilizationWindow | janela que evita oscilação de réplicas |
| requests e limits | mínimo reservado e máximo permitido por container |
| cgroup | grupo de controle que limita CPU e memória do container |

## Referências

- Kubernetes. Horizontal Pod Autoscaling. https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- Kubernetes. Horizontal Pod Autoscaler Walkthrough. https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/
- Kubernetes Autoscaler. Vertical Pod Autoscaler. https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler
- Kubernetes SIGs. Metrics Server. https://github.com/kubernetes-sigs/metrics-server
