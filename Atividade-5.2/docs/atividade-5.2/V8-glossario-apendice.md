# V8.5: glossário e apêndice de comandos

Glossário dos termos usados nas três seções e apêndice com os comandos que
produziram os dados. O apêndice segue a ordem de execução, para que a sequência
possa ser repetida sem consultar os registros V0 a V7. Nenhum comando contém
credencial; chaves e endereços aparecem como marcadores.

## Glossário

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

## Apêndice: comandos na ordem de execução

Os comandos rodam na VM do cluster, dentro de `~/a52`, exceto a cópia indicada.
`<chave>` é o caminho local da chave SSH, `<ip-vm>` é o endereço da VM,
`<app>` é uma das três aplicações e `<run_id>` é a pasta de uma janela.

### Acesso e inventário (V0)

```bash
ssh -i <chave> -p 2223 ubuntu@<ip-vm>
kubectl get nodes -o wide
kubectl -n workloads get deploy,pods,svc -o wide
kubectl -n workloads top pods
kubectl describe node minikube | sed -n '/Allocatable/,/System Info/p'
```

### Métricas e instalação do VPA (V1)

```bash
kubectl -n kube-system get deploy metrics-server
kubectl top nodes
TAG=1.8.1 bash scripts/10-instalar-vpa.sh
kubectl get crd | grep autoscaling.k8s.io
kubectl -n kube-system get deploy,pods | grep vpa
```

O script baixa os nove arquivos da tag, confere os checksums, aplica os CRDs e
espera os três componentes. A validação em `Off` usa um Deployment de teste e a
recomendação é lida com `kubectl describe vpa`.

### Políticas de HPA (V2)

```bash
kubectl apply -f manifests/hpa/<app>-hpa-a.yaml
kubectl apply -f manifests/hpa/<app>-hpa-b.yaml
kubectl -n workloads get hpa
kubectl -n workloads describe hpa <app>-hpa-a
kubectl -n workloads get events --sort-by=.lastTimestamp
```

Uma política fica aplicada por vez no alvo. A política é removida com
`kubectl -n workloads delete hpa <nome>` antes da janela seguinte. HPA e VPA não
devem disputar o mesmo recurso, e o snapshot de início precisa refletir apenas o
mecanismo em teste.

### Políticas de VPA (V3)

```bash
kubectl apply -f manifests/vpa/politicas/<app>-vpa-a.yaml
kubectl apply -f manifests/vpa/politicas/<app>-vpa-b.yaml
kubectl -n workloads get vpa
kubectl -n workloads describe vpa <app>-vpa-a
kubectl -n workloads get pods -w
```

O `describe` mostra `lowerBound`, `target`, `uncappedTarget` e `upperBound`. O
modo `Off` não reinicia pods; o modo `Auto` reinicia quando aplica a
recomendação, e o instante é anotado em `eventos.txt` para separar a carga do
efeito da admissão. O alvo é o campo comparado entre as políticas A e B.

### Carga e calibração (V4)

```bash
python3 scripts/gerador.py --url "http://127.0.0.1:8000/work?size=10" \
  --rate 8 --workers 8 --duration 60 --out /tmp/teste.csv
python3 scripts/resumo.py /tmp/teste.csv --corte 5
```

As três portas diretas são 8000, 8001 e 8002, na própria VM. A série de controle
externo usa as portas 8600 a 8602 da VIP, com o mesmo gerador e o mesmo perfil,
para medir o custo do balanceador sem alterar a demanda oferecida às aplicações.

### Matriz de janelas (V5)

```bash
CONFIGS="base hpaa hpab vpaa vpab" \
APPS="cpu-workload memory-workload io-workload" \
NIVEIS="medio alto" REPETIR_ALTO=1 \
nohup bash scripts/50-executar-matriz.sh > matriz-v5.log 2>&1 &
```

Cada janela grava `requisicoes.csv`, `top.csv`, `replicas.csv`,
`politicas-inicio.yaml`, `politicas-fim.yaml`, `eventos.txt`, `meta.json`,
`fim.json` e `gerador.txt`. O snapshot de início e o de fim permitem conferir
qual política estava ativa, e o script restaura duas réplicas e remove HPA e VPA
entre as janelas.

### Progresso da matriz (V5)

```bash
python3 scripts/61-resumo-matriz.py --dir dados --log matriz-v5.log
```

O resumo lê o log e os metadados e escreve `dados/resumo-matriz.txt`, com janelas
completas, duração de cada uma, lacunas, cobertura por célula e códigos de retorno
diferentes de zero. A conferência de V5.11 usa esse arquivo como linha do tempo.

### Consolidação (V6)

```bash
python3 scripts/60-consolidar.py --dir dados
```

A saída são `consolidado.csv`, `consolidado.txt`, `consolidado-dicionario.md` e
`integridade.txt`. A integridade confere as 30 células principais, as 15
repetições de carga alta, duplicatas, janelas incompletas e código de saída do
gerador. Os quatro arquivos ficam em `dados/` e acompanham o consolidado na cópia
para a máquina de análise.

### Figuras (V7)

```bash
python3 scripts/70-graficos.py --dir dados --saida figuras
```

As três figuras usam o consolidado e as séries de `replicas.csv`. A pasta
`figuras/` recebe PNG em 300 dpi, PDF vetorial e `pontos-figuras.csv`, com os
valores plotados, para que cada barra e cada linha possam ser conferidas contra
a tabela consolidada.

### Análise agregada (V7)

```bash
python3 scripts/71-analise.py --dir dados
```

O script agrega as repetições por aplicação, nível e configuração e escreve
`dados/analise.csv` e `dados/analise.txt`, com a diferença percentual contra a
BASE e as razões entre uso e reserva. A saída alimenta a comparação da seção 3.

### Estado final (V9.4)

```bash
kubectl -n workloads delete hpa --all --ignore-not-found
kubectl -n workloads delete vpa --all --ignore-not-found
kubectl -n workloads scale deploy --all --replicas=2
kubectl -n workloads rollout status deploy/cpu-workload --timeout=240s
kubectl -n workloads get deploy,pods
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8001/health
curl -fsS http://127.0.0.1:8002/health
```

O estado esperado é o da 5.1: seis pods em `Running`, duas réplicas por
Deployment, nenhum objeto de HPA ou VPA no namespace e as três URLs em 200. A
conferência é feita depois da última janela e antes da cópia dos dados, para que
o ambiente não fique dependente do experimento.

A mesma sequência está em `scripts/80-estado-final.sh`, que devolve código 0 só
com seis pods prontos e as três portas em 200. O script substitui a conferência
manual quando o estado é restaurado sem inspeção. A saída confirma o retorno ao
estado da 5.1.

### Cópia dos dados para análise local

```bash
scp -i <chave> -P 2223 -r ubuntu@<ip-vm>:~/a52/dados .
scp -i <chave> -P 2223 -r ubuntu@<ip-vm>:~/a52/figuras .
```

O `consolidado.csv` acompanha os dados brutos, porque as figuras dependem das
duas fontes. O dicionário de colunas é copiado junto e não é editado à mão, para
que o significado de cada número permaneça o mesmo entre a consolidação e a
análise.
