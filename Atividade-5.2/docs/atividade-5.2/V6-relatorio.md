# V6: consolidação dos dados

Este registro descreve o que a consolidação produz e como os números entram na
V7. As duas etapas rodaram no fim da matriz e foram repetidas na máquina local,
sobre a mesma cópia dos dados. A conferência final do texto fica na V8.6.

## Execução

A consolidação roda na VM, depois da última janela, e lê uma pasta por execução.
Cada linha do CSV corresponde a uma janela inteira; a medição usa apenas o regime
de 6 min, e o aquecimento e a recuperação ficam fora dos cálculos.

```bash
# VM, em ~/a52
python3 scripts/60-consolidar.py --dir dados
python3 scripts/71-analise.py --dir dados

# máquina local: cópia e conferência
scp -r -P 2223 ubuntu@150.165.85.77:~/a52/dados/* dados/
cd dados && find . -mindepth 2 -type f | sort | xargs sha256sum > SHA256SUMS
```

O primeiro comando escreve quatro arquivos: `consolidado.csv`,
`consolidado.txt`, `consolidado-dicionario.md` e `integridade.txt`. O segundo
agrega as repetições por aplicação, nível e configuração e grava `analise.csv` e
`analise.txt`. A ordem importa, porque o segundo lê o CSV do primeiro.

A cópia local foi conferida por contagem de pastas e de arquivos e por um
manifesto SHA-256 dos dados brutos. A consolidação foi refeita na máquina local,
sobre essa cópia, e o resultado repetiu o da VM.

## Saídas

| Arquivo | Conteúdo |
| --- | --- |
| `consolidado.csv` | uma linha por execução, com 52 colunas |
| `consolidado.txt` | a mesma tabela em texto alinhado, para leitura |
| `consolidado-dicionario.md` | definição e escopo de cada coluna |
| `integridade.txt` | células ausentes, duplicadas, inesperadas e incompletas |
| `analise.csv` | média por célula, com Δ contra a BASE e razões de uso |
| `analise.txt` | a mesma análise em tabelas legíveis |
| `SHA256SUMS` | impressão digital dos 405 arquivos brutos |

A consolidação aplica a mesma fórmula em todas as janelas. O instante t0 é o da
primeira requisição, e a janela de regime começa em t0 mais o aquecimento. A
vazão é o número de requisições menos um, dividido pelo intervalo.

## Integridade

O relatório de integridade confere a cobertura das 30 células e das 15
repetições. Uma célula ausente, uma pasta duplicada ou um gerador com código
diferente de zero aparecem nomeados no arquivo, e o número entra na análise.

| Verificação | Resultado |
| --- | --- |
| Execuções lidas | 45 |
| Células cobertas | 30 de 30 |
| Duplicatas | 0 |
| Ausentes | 0 |
| Incompletas | 0 |
| Gerador com rc diferente de zero | 0 |

A verificação automática não encontrou inconsistência: 45 execuções esperadas,
45 encontradas, nenhuma ausente, duplicada ou inesperada, nenhuma incompleta e
nenhum gerador com código de retorno diferente de zero. Cada janela tem os nove
arquivos previstos, e as 45 pastas somam 405 arquivos brutos.

## Amostras e dispersão

Cada janela de regime tem milhares de requisições, e os percentis descrevem a
distribuição dentro da execução. A dispersão entre execuções aparece só nas
células de carga alta, que têm duas janelas. As demais células não têm medida de
variabilidade.

| Métrica | Escopo |
| --- | --- |
| p50, p95, p99 | requisições dentro do regime de uma execução |
| Vazão | requisições por segundo no regime, não a taxa pedida |
| Réplicas | média e máximo das amostras de 5 s no regime |
| CPU e memória | média das amostras de 15 s do `kubectl top` no regime |
| Erros | respostas 503 dentro do regime |
| Evicções | pods removidos pelo updater do VPA na janela |

O regime reúne 836.068 requisições, com 2.880 no menor conjunto e 53.898 no
maior; a mediana é de 12.245. Os percentis ficaram ordenados em 45 de 45 janelas,
e o `kubectl top` rendeu 24 amostras por janela.

A amplitude relativa é a diferença entre r1 e r2 dividida pela média da célula. A
tabela seguinte resume as 15 células de carga alta, com a mediana e o maior valor
observado. As células de carga média ficam fora, porque têm uma execução só.

| Métrica | Amplitude mediana | Maior amplitude | Célula da maior amplitude |
| --- | --- | --- | --- |
| p95 | 8,1% | 130,8% | VPA-A I/O alto (43,9 a 209,7 ms) |
| Vazão | 1,1% | 10,0% | VPA-A I/O alto (134,4 a 148,6 req/s) |
| Réplicas médias | 0% | 3,9% | HPA-B I/O alto (5,6 a 5,8) |
| CPU | 1,1% | 13,1% | VPA-A I/O alto (729 a 831 mCPU) |
| Memória | 4,5% | 22,1% | BASE memória alto (149,9 a 187,2 MiB) |

A vazão e as réplicas variam pouco entre repetições. A exceção é a célula VPA-A
de I/O alto, em que o p95 salta de 43,9 ms para 209,7 ms e a vazão cai de 148,6
para 134,4 req/s. Essa diferença entra na V7 como dispersão observada, não como
efeito da política.

## Erros 503

Os 43 erros 503 se concentram em duas células: 40 na memória em carga alta e 3 no
I/O em carga alta. CPU e todas as células de carga média não tiveram 503. O
número conta respostas com status 503 dentro do regime, não falhas do gerador.

## Problemas e decisões

Os problemas abaixo afetam a leitura do consolidado e ficam registrados na seção
3 do documento. Cada item aponta o arquivo ou a etapa que o comprova. A lista
separa falha de coleta, correção aplicada e resultado medido.

- O CSV de réplicas das janelas de VPA perdeu duas colunas no runner, e a
  correção ficou em `normalizar_replicas`, no `60-consolidar.py`. Depois dela, as
  18 janelas de VPA trazem recomendação de CPU e de memória no regime.
- O campo `currentCPUUtilizationPercentage` do HPA veio vazio nas 18 janelas de
  HPA, porque o objeto é `autoscaling/v2` e o status dessa versão não carrega o
  campo. A leitura horizontal usa réplicas desejadas, réplicas prontas e o
  instante da primeira escala.
- A conferência passou a exigir nove arquivos por janela. A lista anterior
  omitia `gerador.txt`, presente nas 45 pastas; nenhuma janela ficou incompleta
  por causa da omissão.
- O `eventos.txt` reúne eventos do namespace no momento da coleta e inclui
  eventos de janelas anteriores. Ele serve de contexto, não de série temporal.
- A célula VPA-A de I/O alto tem a maior dispersão do conjunto, com p95 de 43,9
  ms em r1 e 209,7 ms em r2. A V7 trata essa diferença como variabilidade entre
  execuções.
- Os 503 de memória e de I/O em carga alta são resultado medido, não falha de
  integridade; o gerador terminou com código zero nas 45 janelas.

## Conferência das tarefas

| Tarefa | Critério | Status |
| --- | --- | --- |
| V6.1 | tabela por execução com configuração, nível, réplicas, latência, vazão, CPU e memória | concluída: 45 linhas e 52 colunas |
| V6.2 | p50, p95, média e desvio por célula | concluída: percentis por janela e amplitude nas 15 células altas |
| V6.3 | escopo de cada número | concluída: dicionário e tabela de escopo |
| V6.4 | integridade de somas, duplicatas e faltas | concluída: nenhuma ausência ou repetição |
| V6.5 | dados brutos preservados | concluída: 405 arquivos e manifesto SHA-256 |

## Evidências

- `dados/consolidado.csv` e `dados/consolidado.txt`.
- `dados/consolidado-dicionario.md`.
- `dados/integridade.txt`.
- `dados/analise.csv` e `dados/analise.txt`, produzidos por `71-analise.py`.
- `dados/SHA256SUMS`, com os 405 arquivos brutos.
- `dados/<run_id>/`, com nove arquivos por execução.
