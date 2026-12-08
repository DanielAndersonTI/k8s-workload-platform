# V10: roteiro da demonstração em sala

Roteiro de dez minutos para demonstrar o HPA, a recomendação do VPA, os cenários
e a comparação. A demonstração ao vivo usa apenas o perfil de CPU, porque é o
único com resposta rápida o bastante para caber na sessão. Os outros perfis
entram pelas figuras e pela tabela consolidada.

## Antes de começar

| Verificação | Comando | Estado esperado |
| --- | --- | --- |
| Cluster | `kubectl get nodes` | nó `Ready` |
| Aplicações | `kubectl -n workloads get deploy,pods` | seis pods `Running`, duas réplicas por Deployment |
| Políticas | `kubectl -n workloads get hpa,vpa` | nenhum objeto |
| Métricas | `kubectl -n workloads top pods` | números nas três aplicações |
| URLs | `curl -fsS http://127.0.0.1:8000/health` | `ok` |
| Figuras | `figuras/fig-1-replicas.png`, `fig-2-desempenho.png`, `fig-3-recursos.png` | abertas em outra janela |
| Reserva | PDF do documento e `docs/evidencias-5.2/` | abertos e prontos |

A sessão precisa de dois terminais: um para os comandos e outro para o gerador
de carga. O terminal da demonstração usa fonte grande e histórico curto, para
que a saída recente fique visível. Um cronômetro no canto da tela marca os dez
minutos e evita que a escala ao vivo consuma o tempo da comparação.

## Roteiro

| Tempo | Ação | Comando | O que mostrar |
| --- | --- | --- | --- |
| 0:00 | Estado inicial | `kubectl -n workloads get deploy,pods` | duas réplicas por aplicação e nenhum HPA |
| 0:40 | Aplicar HPA-A de CPU | `kubectl apply -f manifests/hpa/cpu-workload-hpa-a.yaml` | política com alvo de 60% e máximo de quatro réplicas |
| 0:55 | Iniciar carga alta | `python3 scripts/gerador.py --url "http://127.0.0.1:8000/work?size=10" --rate 40 --workers 8 --duration 180 --out /tmp/demo.csv` | taxa de 40 req/s por 3 minutos |
| 1:10 | Observar o HPA | `kubectl -n workloads get hpa cpu-workload -w` | coluna `TARGETS` saindo de `unknown` para um valor acima de 60% |
| 2:00 | Observar as réplicas | `kubectl -n workloads get pods -w` | novos pods de CPU em `ContainerCreating` e depois `Running` |
| 3:30 | Encerrar a observação | `Ctrl+C` nos dois `-w` | réplicas estabilizadas e latência do gerador no resumo |
| 3:50 | Remover o HPA | `kubectl -n workloads delete hpa cpu-workload` | réplicas voltam a duas |
| 4:10 | Aplicar VPA-B de CPU | `kubectl apply -f manifests/vpa/politicas/cpu-workload-vpa-b.yaml` | modo `Off`, sem reinício de pod |
| 4:30 | Ler a recomendação | `kubectl -n workloads describe vpa cpu-workload-vpa-b` | `target` de CPU e de memória e a diferença para o request |
| 6:00 | Mostrar a escala horizontal | `fig-1-replicas.png` | linhas de HPA sobem; linhas de VPA ficam em duas réplicas |
| 6:50 | Mostrar o desempenho | `fig-2-desempenho.png` | p95 e vazão por configuração e nível |
| 7:40 | Mostrar a alocação | `fig-3-recursos.png` | uso médio contra a reserva de cada configuração |
| 8:30 | Responder às questões | documento, seção de conclusão | uma frase por QP, com a figura ou a tabela que sustenta |
| 9:30 | Encerrar e limpar | `kubectl -n workloads delete hpa --all` e `kubectl -n workloads delete vpa --all` e `kubectl -n workloads scale deploy --all --replicas=2` | estado da 5.1 restaurado |

## Falas de apoio

Na abertura, dizer que o experimento compara cinco configurações nas mesmas três
aplicações e que apenas um mecanismo fica ativo por janela. A comparação usa a
mesma carga, o mesmo tamanho de `/work` e o mesmo caminho de rede.

Ao mostrar o HPA, apontar a defasagem entre a carga e a mudança de réplicas. O
`metrics-server` publica a métrica com atraso, e o HPA espera a janela de
estabilização antes de subir. A linha de réplicas deve ser lida com esse atraso,
não como resposta instantânea.

Ao mostrar o VPA, separar recomendação de aplicação. No modo `Off`, o alvo é
calculado e exibido, mas o pod não reinicia; no modo `Auto`, o updater remove o
pod para que a admissão aplique o alvo. A demonstração ao vivo usa `Off` para não
perder tempo com reinício.

Ao mostrar as figuras, comparar dentro de cada aplicação, não entre aplicações.
Os perfis têm escalas diferentes de latência e de vazão. A pergunta é qual
configuração reduz latência ou aumenta vazão dentro do mesmo perfil.

## Reserva sem cluster

Se o cluster não responder, a demonstração continua com as evidências gravadas.
A ordem é a mesma, e cada item tem um arquivo de apoio. Nenhum comando ao vivo é
executado, e a limpeza não se aplica, porque o ambiente não foi alterado.

| Item | Arquivo |
| --- | --- |
| Escala do HPA | `docs/evidencias-5.2/V2.1-hpa-medio.txt` e `fig-1-replicas.png` |
| Recomendação do VPA | `docs/evidencias-5.2/V1.3-teste-off.txt` e `V3.1-validacao-vpa.txt` |
| Cenários e perfis | tabela da matriz em `README.md` e `fig-2-desempenho.png` |
| Comparação | `fig-2-desempenho.png`, `fig-3-recursos.png` e `dados/consolidado.csv` |
| Conclusão | seção de conclusão do documento |

Nesse modo, o tempo é menor: 2 minutos para o HPA, 2 para o VPA, 3 para as
figuras e 2 para a conclusão. A limpeza não se aplica, e o encerramento registra
que a demonstração usou dados gravados.

## Erros previstos

| Sinal | Ação |
| --- | --- |
| `TARGETS` permanece `unknown` por mais de 60 s | interromper a espera e passar para a reserva |
| Réplicas não sobem em 90 s | mostrar `kubectl describe hpa` e passar para a reserva |
| Pod em `Pending` | mostrar o evento de capacidade e explicar o limite do nó |
| Gerador com erro de conexão | conferir a URL direta e reiniciar uma vez; se falhar, usar a reserva |
| VPA sem recomendação em 2 min | mostrar a recomendação gravada em V1.3 |

A demonstração não tenta corrigir o cluster ao vivo. Um diagnóstico curto cabe
na fala, mas o tempo restante é usado com as evidências gravadas. A prioridade é
cobrir os quatro itens da avaliação, mesmo que a escala ao vivo não aconteça.

## Encerramento

A última frase retoma a decisão prática: o HPA responde à demanda mudando o
número de pods, e o VPA ajusta a reserva de recursos por pod. Os dois resolvem
problemas diferentes, e a escolha depende do perfil da aplicação e do tempo de
resposta aceitável. O documento fecha com a resposta a cada questão de pesquisa.
