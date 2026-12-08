# Tarefas da Atividade 5.2

Lista de execução do provisionamento horizontal e vertical. O prefixo `V` distingue
estas tarefas das tarefas `T` da Atividade 5.1.

Como usar: marque o status ao começar e ao terminar. Cada tarefa concluída ganha
um registro em `docs/atividade-5.2/Vx.y.md`, com comandos, saída, decisões e
problemas, e uma evidência em `docs/evidencias-5.2/`. A tarefa só fecha quando a
evidência existir.

Status possíveis: `pendente`, `em andamento`, `concluída`, `bloqueada`.

## V0: preparação e linha de base

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V0.1 | Confirmar o cluster da 5.1: nó `Ready`, seis pods `Running`, três URLs em 200 | nenhuma | três 200 e o `kubectl get pods` registrados | concluída |
| V0.2 | Registrar requests, limits, `allocatable` do nó e cota do container | V0.1 | `kubectl describe node` e o cgroup conferidos | concluída |
| V0.3 | Confirmar `metrics-server` e `kubectl top` | V0.1 | `kubectl top pods` devolve números | concluída |
| V0.4 | Medir a linha de base sem HPA nem VPA | V0.2, V0.3 | latência e vazão do cenário fixo registradas | concluída |
| V0.5 | Registrar as questões de pesquisa e as hipóteses | V0.1 | tabelas QP1 a QP4 e H1 a H3 no registro | concluída |
| V0.6 | Definir a matriz de experimentos e a estrutura de cada execução | V0.4 | matriz com 5 configurações, 2 níveis e 30 células | concluída |
| V0.7 | Calibrar o tamanho do `/work` e a capacidade por pod | V0.4 | níveis produzem efeitos distintos e mensuráveis | concluída |
| V0.8 | Calcular o teto de réplicas de cada aplicação | V0.2 | conta com requests e cota registrada | concluída |
| V0.9 | Definir o formato de registro por execução | V0.6 | campos e nomes de pasta definidos | concluída |
| V0.10 | Registrar versões e digests do ambiente | V0.1 | Minikube, Kubernetes, kubectl, metrics-server e imagens anotados | concluída |

## V1: instalação dos serviços de provisionamento

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V1.1 | Fixar a versão do VPA e registrar a origem e os digests | V0.10 | versão, URL e digests registrados | concluída |
| V1.2 | Instalar os CRDs do VPA | V1.1 | `kubectl get crd` lista os dois CRDs | concluída |
| V1.3 | Instalar recommender, updater e admission controller | V1.2 | três componentes `Running` em `kube-system` | concluída |
| V1.4 | Validar com um VPA de teste em `updateMode: Off` | V1.3 | recomendação aparece em `kubectl describe vpa` | concluída |
| V1.5 | Conferir estabilidade das métricas antes das janelas | V1.4 | `kubectl top` e `kubectl get hpa` sem `unknown` por 5 min | concluída |
| V1.6 | Registrar as evidências da instalação | V1.5 | saídas sanitizadas e cópia dos YAML aplicados | concluída |

## V2: políticas de HPA

Duas políticas por aplicação. A política A usa meta de CPU com comportamento
padrão. A política B usa outra meta e outras janelas de subida e descida, de modo
que a diferença seja declarada antes do experimento.

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V2.1 | HPA-A do perfil de CPU | V0.8 | manifesto com meta, réplicas e comportamento justificados | concluída |
| V2.2 | HPA-B do perfil de CPU | V2.1 | segunda política com diferença explícita | concluída |
| V2.3 | HPA-A do perfil de memória | V0.8 | manifesto justificado | concluída |
| V2.4 | HPA-B do perfil de memória | V2.3 | segunda política com diferença explícita | concluída |
| V2.5 | HPA-A do perfil de I/O | V0.8 | manifesto justificado | concluída |
| V2.6 | HPA-B do perfil de I/O | V2.5 | segunda política com diferença explícita | concluída |
| V2.7 | Aplicar e validar as políticas | V2.1 a V2.6 | `TARGETS` preenchido e eventos de escala sem erro | concluída |
| V2.8 | Conferir que A e B produzem comportamento distinto | V2.7 | diferença observada em teste curto de carga | concluída |
| V2.9 | Registrar as evidências das políticas | V2.8 | YAML, `describe` e eventos registrados | concluída |

## V3: políticas de VPA

Duas políticas por aplicação, com `updateMode` e faixas diferentes. Nenhuma
política de HPA fica aplicada no mesmo alvo durante esta fase.

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V3.1 | VPA-A do perfil de CPU | V1.4 | manifesto com modo, faixa e justificativa | concluída |
| V3.2 | VPA-B do perfil de CPU | V3.1 | segunda política com diferença explícita | concluída |
| V3.3 | VPA-A do perfil de memória | V1.4 | manifesto justificado | concluída |
| V3.4 | VPA-B do perfil de memória | V3.3 | segunda política com diferença explícita | concluída |
| V3.5 | VPA-A do perfil de I/O | V1.4 | manifesto justificado | concluída |
| V3.6 | VPA-B do perfil de I/O | V3.5 | segunda política com diferença explícita | concluída |
| V3.7 | Aplicar e validar as recomendações | V3.1 a V3.6 | recomendação em `kubectl describe vpa` e pods estáveis | concluída |
| V3.8 | Verificar a interação do updater com o PDB | V3.7 | comportamento documentado para a versão instalada | concluída |
| V3.9 | Registrar as evidências das políticas | V3.8 | YAML, `describe` e recomendações registrados | concluída |

## V4: ferramenta de carga

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V4.1 | Instalar o gerador de carga na máquina auxiliar | V0.1 | ferramenta responde contra as três URLs | concluída |
| V4.2 | Definir os perfis de carga por aplicação e por nível | V0.7 | perfis escritos, com taxa, duração e `/work` | concluída |
| V4.3 | Validar que os níveis geram demanda distinta | V4.2 | vazão e latência medidos nos dois níveis | concluída |
| V4.4 | Criar a série de controle direto nas NodePorts | V4.3 | mesma carga executada sem o balanceador | concluída |
| V4.5 | Conferir que o caminho externo não é o gargalo | V4.4 | latência do controle comparada à do caminho externo | concluída |
| V4.6 | Registrar as evidências da ferramenta | V4.5 | versão, comandos e saídas registrados | concluída |

## V5: experimentos

Uma janela por configuração. Antes de cada janela, o estado ativo é conferido e
copiado. Entre janelas, o cluster volta às duas réplicas e ao estado da 5.1.

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V5.1 | Janela de linha de base, dois níveis | V4.6 | dados das três aplicações nos dois níveis | concluída |
| V5.2 | Janela HPA-A, dois níveis | V2.9, V5.1 | dados com réplicas, latência e vazão | concluída |
| V5.3 | Janela HPA-B, dois níveis | V5.2 | dados com réplicas, latência e vazão | concluída |
| V5.4 | Janela VPA-A, dois níveis | V3.9, V5.3 | dados com recomendação, reinícios e pods | concluída |
| V5.5 | Janela VPA-B, dois níveis | V5.4 | dados com recomendação e pods | concluída |
| V5.6 | Repetir as células de carga alta | V5.1 a V5.5 | 15 execuções repetidas com identificador próprio | concluída |
| V5.7 | Restaurar o estado entre as janelas | V5.1 a V5.6 | duas réplicas, sem HPA nem VPA ativos | concluída |
| V5.8 | Guardar o snapshot YAML das políticas por janela | V5.1 a V5.6 | cópia no início e no fim de cada janela | concluída |
| V5.9 | Registrar a linha do tempo em UTC | V5.1 a V5.6 | início, fim e reinícios anotados | concluída |
| V5.10 | Conferir o estado final e limpar objetos de teste | V5.9 | cluster igual ao da 5.1 | concluída |
| V5.11 | Registrar as evidências de cada janela | V5.10 | saídas sanitizadas por janela | concluída |

## V6: consolidação dos dados

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V6.1 | Consolidar uma tabela por execução | V5.11 | tabela com configuração, nível, réplicas, latência, vazão, CPU e memória | concluída |
| V6.2 | Calcular dispersão, percentis e número de amostras | V6.1 | p50, p95, média e desvio por célula | concluída |
| V6.3 | Conferir o escopo de cada número | V6.2 | cada coluna diz o que mede e de qual execução vem | concluída |
| V6.4 | Verificar integridade: somas, duplicatas e faltas | V6.2 | nenhuma execução ausente ou repetida sem marca | concluída |
| V6.5 | Preservar os dados brutos | V6.1 | saídas originais versionadas | concluída |

## V7: gráficos e análise

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V7.1 | Gráfico de réplicas ao longo do tempo | V6.5 | figura por configuração e aplicação | concluída |
| V7.2 | Gráfico de latência e vazão sob carga | V6.5 | figura comparando níveis e configurações | concluída |
| V7.3 | Gráfico de CPU e memória usadas e requisitadas | V6.5 | figura com uso e reserva por configuração | concluída |
| V7.4 | Comparar com as hipóteses | V7.1 a V7.3 | cada hipótese confirmada ou refutada com dado | concluída |
| V7.5 | Analisar a eficiência da alocação | V7.3 | relação entre requests e uso por configuração | concluída |
| V7.6 | Escrever as ameaças à validade | V7.4 | limitações do nó único e das janelas registradas | concluída |
| V7.7 | Revisar a qualidade dos gráficos | V7.1 a V7.3 | eixos com unidade, legenda, n e leitura em impressão | concluída |

## V8: documento de entrega

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V8.1 | Seção 1, instalação e configuração dos serviços | V1.6 | texto com versões, comandos e evidências | concluída |
| V8.2 | Seção 2, políticas horizontal e vertical | V2.9, V3.9 | doze políticas descritas e justificadas | concluída |
| V8.3 | Seção 3, testes de carga e análise | V7.6 | metodologia, cenários, resultados e conclusão | concluída |
| V8.4 | Inserir figuras e tabelas no formato | V8.3 | figuras numeradas e citadas no texto | concluída |
| V8.5 | Escrever o glossário e o apêndice de comandos | V8.3 | termos definidos e comandos na ordem de uso | concluída |
| V8.6 | Revisar a escrita | V8.4 | concordância, voz e números com escopo conferidos | concluída |
| V8.7 | Conferir a matriz de rastreabilidade contra a árvore | V8.6 | cada requisito aponta para artefato existente | concluída |
| V8.8 | Exportar o PDF e revisar | V8.7 | PDF compila e o texto confere com os dados | pendente (manual: montar o documento a partir de `relatorio-5.2.md` e exportar o PDF) |
| V8.9 | Conferir o link público do documento | V8.8 | abre sem login e sem pedido de acesso | pendente (manual: após o PDF) |

O texto-base das três seções é `docs/atividade-5.2/relatorio-5.2.md`, em Markdown,
com 19 tabelas, três figuras e o apêndice de comandos. A montagem no Word parte
dele; o PDF e o link público ficam com Daniel.

## V9: repositório e entrega

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V9.1 | Mover manifestos, scripts, dados e figuras para o repositório | V8.8 | conteúdo versionado em `k8s-workload-platform` | concluída (árvore publicada em `Atividade-5.2/`; commit de Daniel) |
| V9.2 | Atualizar o README do repositório | V9.1 | a 5.2 aparece na estrutura e no uso | concluída |
| V9.3 | Conferir que não há credenciais nem dados sensíveis | V9.1 | busca por senha, token e chave sem resultado | concluída |
| V9.4 | Restaurar o ambiente e registrar o estado final | V5.10, V9.1 | seis pods `Running` e três URLs em 200 | concluída |
| V9.5 | Responder ao formulário | V8.9 | todos os campos preenchidos, com links públicos | pendente (manual: Daniel) |
| V9.6 | Ensaiar a demonstração e cronometrar | V9.1 | HPA e VPA demonstrados uma vez | pendente (manual: ensaio em sala) |
| V9.7 | Preparar o roteiro de reserva da demonstração | V9.6 | evidências e gráficos separados para uso sem cluster | pendente (manual: depende do ensaio) |
| V9.8 | Fazer o push final e conferir os links | V9.5 | repositório e documento acessíveis sem login | pendente (manual: push final de Daniel, depois do formulário) |

## V10: demonstração em sala

| ID | Tarefa | Depende de | Concluída quando | Status |
| --- | --- | --- | --- | --- |
| V10.1 | Demonstrar o HPA sob carga | V9.8 | réplicas sobem durante a demonstração | pendente |
| V10.2 | Demonstrar a recomendação do VPA | V9.8 | `kubectl describe vpa` com recomendação | pendente |
| V10.3 | Apresentar os cenários e a comparação | V9.8 | gráficos e conclusões apresentados | pendente |
| V10.4 | Fechar com as respostas às questões de pesquisa | V10.3 | cada QP respondida em uma frase | pendente |
