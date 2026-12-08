# V5: execução do experimento

Este registro reúne o que a matriz de 45 janelas produziu, na ordem em que os
números serão usados na V6 e na V7. Os valores vêm de `dados/resumo-matriz.txt`,
de `dados/consolidado.csv` e de `dados/integridade.txt`, gerados depois que a
última janela fechou.

## Protocolo executado

A matriz rodou na VM `vm-atividade5-k8s`, em `~/a52`, com o cluster no estado da
5.1. A execução foi iniciada em segundo plano e sobreviveu à desconexão do SSH.
Cada janela prepara duas réplicas, aplica uma única política e remove o objeto ao
terminar.

```bash
# máquina local: inicia a matriz na VM
ssh -i "$CHAVE" -p 2223 ubuntu@150.165.85.77 \
  'cd ~/a52 && nohup bash scripts/50-executar-matriz.sh > matriz-v5.log 2>&1 &'

# VM: acompanhamento
tail -f ~/a52/matriz-v5.log
cat ~/a52/dados/progresso.txt

# VM: resumo da matriz após o término
python3 scripts/61-resumo-matriz.py --dir dados --log matriz-v5.log

# VM: consolidação das execuções
python3 scripts/60-consolidar.py --dir dados
```

A cópia dos dados para a máquina de análise e a geração das figuras acontecem
depois, porque a VM não tem matplotlib. A consolidação roda na VM e produz o CSV
que as duas etapas seguintes consomem. Ela foi reprocessada uma vez, após a
correção de alinhamento descrita adiante, sem nova execução da matriz.

```bash
# máquina local: cópia dos dados consolidados
scp -r -P 2223 ubuntu@150.165.85.77:~/a52/dados .

# máquina local: figuras e análise
python3 scripts/70-graficos.py --dir dados --saida figuras
python3 scripts/71-analise.py --dir dados
```

## Linha do tempo

| Marco | Horário UTC | Observação |
| --- | --- | --- |
| Início da matriz | 2026-12-08T01:50:12Z | primeira janela, BASE CPU médio |
| Primeira janela fechada | 2026-12-08T02:04:22Z | fim da janela BASE CPU médio |
| Última janela fechada | 2026-12-08T12:52:32Z | repetição VPA-B I/O alto |
| Término da matriz | 2026-12-08T12:52:32Z | estado final gravado às 12:52:56Z |

A duração prevista é de 840 s por janela, com 45 janelas, o que soma 10h30. O
intervalo entre janelas inclui a preparação de duas réplicas e a espera de 15 s,
e ficou entre 32 s e 45 s. A duração de parede chegou a 11,04 h.

## Janelas concluídas

A tabela abaixo reproduz a saída de `61-resumo-matriz.py`. Uma linha por
execução, na ordem do log, com configuração, aplicação, nível, repetição, início,
duração e código de retorno. As linhas ficam fora do documento de entrega e
servem à conferência de V5.11.

| # | run_id | Configuração | Aplicação | Nível | Rep. | Início UTC | Duração (s) | rc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 20261208T0150-cpu-base-medio-r1 | base | cpu-workload | médio | r1 | 01:50:12 | 850 | 0 |
| 2 | 20261208T0204-cpu-base-alto-r1 | base | cpu-workload | alto | r1 | 02:04:54 | 850 | 0 |
| 3 | 20261208T0219-memory-base-medio-r1 | base | memory-workload | médio | r1 | 02:19:36 | 850 | 0 |
| 4 | 20261208T0234-memory-base-alto-r1 | base | memory-workload | alto | r1 | 02:34:18 | 850 | 0 |
| 5 | 20261208T0249-io-base-medio-r1 | base | io-workload | médio | r1 | 02:49:03 | 851 | 0 |
| 6 | 20261208T0303-io-base-alto-r1 | base | io-workload | alto | r1 | 03:03:49 | 850 | 0 |
| 7 | 20261208T0318-cpu-hpaa-medio-r1 | hpaa | cpu-workload | médio | r1 | 03:18:31 | 850 | 0 |
| 8 | 20261208T0333-cpu-hpaa-alto-r1 | hpaa | cpu-workload | alto | r1 | 03:33:13 | 850 | 0 |
| 9 | 20261208T0347-memory-hpaa-medio-r1 | hpaa | memory-workload | médio | r1 | 03:47:55 | 851 | 0 |
| 10 | 20261208T0402-memory-hpaa-alto-r1 | hpaa | memory-workload | alto | r1 | 04:02:38 | 850 | 0 |
| 11 | 20261208T0417-io-hpaa-medio-r1 | hpaa | io-workload | médio | r1 | 04:17:24 | 850 | 0 |
| 12 | 20261208T0432-io-hpaa-alto-r1 | hpaa | io-workload | alto | r1 | 04:32:10 | 850 | 0 |
| 13 | 20261208T0447-cpu-hpab-medio-r1 | hpab | cpu-workload | médio | r1 | 04:47:05 | 850 | 0 |
| 14 | 20261208T0501-cpu-hpab-alto-r1 | hpab | cpu-workload | alto | r1 | 05:01:47 | 850 | 0 |
| 15 | 20261208T0516-memory-hpab-medio-r1 | hpab | memory-workload | médio | r1 | 05:16:29 | 851 | 0 |
| 16 | 20261208T0531-memory-hpab-alto-r1 | hpab | memory-workload | alto | r1 | 05:31:12 | 849 | 0 |
| 17 | 20261208T0545-io-hpab-medio-r1 | hpab | io-workload | médio | r1 | 05:45:57 | 850 | 0 |
| 18 | 20261208T0600-io-hpab-alto-r1 | hpab | io-workload | alto | r1 | 06:00:43 | 850 | 0 |
| 19 | 20261208T0615-cpu-vpaa-medio-r1 | vpaa | cpu-workload | médio | r1 | 06:15:26 | 850 | 0 |
| 20 | 20261208T0630-cpu-vpaa-alto-r1 | vpaa | cpu-workload | alto | r1 | 06:30:09 | 850 | 0 |
| 21 | 20261208T0644-memory-vpaa-medio-r1 | vpaa | memory-workload | médio | r1 | 06:44:52 | 850 | 0 |
| 22 | 20261208T0659-memory-vpaa-alto-r1 | vpaa | memory-workload | alto | r1 | 06:59:34 | 850 | 0 |
| 23 | 20261208T0714-io-vpaa-medio-r1 | vpaa | io-workload | médio | r1 | 07:14:19 | 851 | 0 |
| 24 | 20261208T0729-io-vpaa-alto-r1 | vpaa | io-workload | alto | r1 | 07:29:05 | 851 | 0 |
| 25 | 20261208T0743-cpu-vpab-medio-r1 | vpab | cpu-workload | médio | r1 | 07:43:48 | 851 | 0 |
| 26 | 20261208T0758-cpu-vpab-alto-r1 | vpab | cpu-workload | alto | r1 | 07:58:32 | 850 | 0 |
| 27 | 20261208T0813-memory-vpab-medio-r1 | vpab | memory-workload | médio | r1 | 08:13:15 | 850 | 0 |
| 28 | 20261208T0827-memory-vpab-alto-r1 | vpab | memory-workload | alto | r1 | 08:27:57 | 849 | 0 |
| 29 | 20261208T0842-io-vpab-medio-r1 | vpab | io-workload | médio | r1 | 08:42:42 | 850 | 0 |
| 30 | 20261208T0857-io-vpab-alto-r1 | vpab | io-workload | alto | r1 | 08:57:28 | 850 | 0 |
| 31 | 20261208T0912-cpu-base-alto-r2 | base | cpu-workload | alto | r2 | 09:12:10 | 850 | 0 |
| 32 | 20261208T0926-memory-base-alto-r2 | base | memory-workload | alto | r2 | 09:26:52 | 850 | 0 |
| 33 | 20261208T0941-io-base-alto-r2 | base | io-workload | alto | r2 | 09:41:37 | 850 | 0 |
| 34 | 20261208T0956-cpu-hpaa-alto-r2 | hpaa | cpu-workload | alto | r2 | 09:56:19 | 850 | 0 |
| 35 | 20261208T1011-memory-hpaa-alto-r2 | hpaa | memory-workload | alto | r2 | 10:11:02 | 849 | 0 |
| 36 | 20261208T1025-io-hpaa-alto-r2 | hpaa | io-workload | alto | r2 | 10:25:45 | 850 | 0 |
| 37 | 20261208T1040-cpu-hpab-alto-r2 | hpab | cpu-workload | alto | r2 | 10:40:39 | 850 | 0 |
| 38 | 20261208T1055-memory-hpab-alto-r2 | hpab | memory-workload | alto | r2 | 10:55:22 | 850 | 0 |
| 39 | 20261208T1110-io-hpab-alto-r2 | hpab | io-workload | alto | r2 | 11:10:07 | 850 | 0 |
| 40 | 20261208T1124-cpu-vpaa-alto-r2 | vpaa | cpu-workload | alto | r2 | 11:24:50 | 849 | 0 |
| 41 | 20261208T1139-memory-vpaa-alto-r2 | vpaa | memory-workload | alto | r2 | 11:39:31 | 850 | 0 |
| 42 | 20261208T1154-io-vpaa-alto-r2 | vpaa | io-workload | alto | r2 | 11:54:15 | 850 | 0 |
| 43 | 20261208T1208-cpu-vpab-alto-r2 | vpab | cpu-workload | alto | r2 | 12:08:57 | 850 | 0 |
| 44 | 20261208T1223-memory-vpab-alto-r2 | vpab | memory-workload | alto | r2 | 12:23:39 | 850 | 0 |
| 45 | 20261208T1238-io-vpab-alto-r2 | vpab | io-workload | alto | r2 | 12:38:22 | 850 | 0 |

O resumo cobre nove janelas por configuração, quinze por aplicação e trinta no
nível alto, das quais quinze são repetições. As trinta células do plano estão
presentes, sem falta nem duplicata. A distribuição por repetição fecha em trinta
janelas r1 e quinze r2.

## Integridade e tempos

O resumo confere a cobertura das 30 células e das 15 repetições, procura
duplicatas e faltas e soma a duração das janelas. Os números abaixo saem do
mesmo arquivo e entram na seção 3 do documento como escopo da execução.

| Métrica | Valor |
| --- | --- |
| Janelas completas | 45 de 45 |
| Células cobertas | 30 de 30 |
| Repetições de carga alta | 15 de 15 |
| Duração total | 11,04 h (soma das janelas 10,63 h) |
| Duração média por janela | 850 s (mín. 849, máx. 851) |
| Intervalo entre janelas | 34 s em média (mín. 32, máx. 45) |
| Execuções com rc diferente de zero | 0 |
| Tamanho dos dados brutos | 40,2 MB |

A verificação automática não encontrou inconsistência: 45 execuções esperadas,
45 encontradas, nenhuma ausente, duplicada ou inesperada, nenhuma incompleta e
nenhum gerador com código de retorno diferente de zero. Cada execução tem os
nove arquivos previstos, e as cópias de política no início e no fim estão
preenchidas nas 45 pastas.

## Problemas e ocorrências

Os problemas abaixo foram registrados durante a execução ou na conferência dos
dados. Cada item indica a consequência para a leitura do número correspondente.
A lista separa falhas de coleta, correções aplicadas e comportamento esperado do
VPA.

- O CSV de réplicas saiu com duas colunas a menos nas janelas de VPA, porque o
  bloco do HPA era vazio e o `echo` não gerou os campos correspondentes. As duas
  recomendações do VPA caíram nas colunas do HPA. A correção ficou em
  `normalizar_replicas`, no `60-consolidar.py`, que realinha a linha antes da
  leitura. A consolidação foi refeita a partir dos arquivos brutos, e as 18
  janelas de VPA passaram a trazer recomendação no regime.
- O campo `currentCPUUtilizationPercentage` do HPA veio vazio em todas as
  janelas de HPA-A e HPA-B, porque o `kubectl` não o preenche na versão de API
  usada. A série de utilização de CPU do HPA não existe nos dados; a leitura
  horizontal usa as réplicas desejadas, as réplicas prontas e o instante da
  primeira escala.
- A primeira leitura de uma janela em andamento devolveu zero requisições. Era
  estado transitório do gerador recém-iniciado, e a janela fechou com os dados
  completos.
- Doze evicções do VPA ocorreram em seis células de VPA-A, duas por célula, nas
  janelas de CPU médio e alto e de I/O médio e alto. O contador considera apenas
  evicções com até 850 s, para não herdar eventos de etapas anteriores.
- O `eventos.txt` reúne eventos do namespace no momento da coleta e inclui
  eventos de janelas anteriores. Ele serve de contexto, não de série temporal.
- O `estado-final.txt` registrou um pod de I/O em `Terminating`, com 15 min de
  idade, logo após o reinício do deployment. A verificação seguinte mostrou seis
  pods `Running` e nenhum objeto de escala, como esperado.

## Estado final

O script `80-estado-final.sh` restaura e confere o estado da 5.1: sem HPA nem
VPA, duas réplicas por aplicação, seis pods prontos e as três portas em 200. A
saída é copiada para o registro de V5.10.

```bash
ssh -i "$CHAVE" -p 2223 ubuntu@150.165.85.77 \
  'cd ~/a52 && bash scripts/80-estado-final.sh'
```

| Verificação | Resultado esperado | Resultado |
| --- | --- | --- |
| HPA e VPA no namespace | nenhum objeto | nenhum objeto |
| Réplicas por aplicação | 2 | 2/2 nos três deployments |
| Pods prontos | 6 | 6 `Running`, 0 `Terminating` |
| Portas 8000 a 8002 | 200 | 200 nas três |

O estado foi gravado às 12:52:56Z e conferido de novo depois da coleta, sem
alteração. Os três deployments estavam com duas réplicas prontas, e os pods
novos não tinham restart. O pod em `Terminating` do registro anterior já havia
saído.

## Conferência das tarefas

| Tarefa | Critério | Status |
| --- | --- | --- |
| V5.1 | dados da BASE nos dois níveis | concluída: 6 janelas r1 e 3 repetições |
| V5.2 | dados de HPA-A nos dois níveis | concluída: 6 janelas r1 e 3 repetições |
| V5.3 | dados de HPA-B nos dois níveis | concluída: 6 janelas r1 e 3 repetições |
| V5.4 | dados de VPA-A, com recomendação e pods | concluída: 9 janelas, recomendação em todas |
| V5.5 | dados de VPA-B, com recomendação e pods | concluída: 9 janelas, recomendação em todas |
| V5.6 | 15 repetições de carga alta | concluída: 15 de 15 |
| V5.7 | duas réplicas e nenhuma política entre janelas | concluída: início com 2 réplicas nas 45 |
| V5.8 | YAML das políticas no início e no fim | concluída: 45 pares preenchidos |
| V5.9 | linha do tempo em UTC | concluída: início e fim no resumo |
| V5.10 | cluster igual ao da 5.1 | concluída: 2/2, 6 pods, portas 200 |
| V5.11 | evidências sanitizadas por janela | concluída: 9 arquivos por janela, sem segredo |

## Evidências

- `matriz-v5.log`: linha de início e fim de cada janela, com taxa, conexões e rc.
- `dados/progresso.txt`: uma linha por execução concluída, com o código de retorno.
- `dados/resumo-matriz.txt`: cobertura, tempos e tabela por execução.
- `dados/integridade.txt`: conferência automática de faltas e duplicatas.
- `dados/consolidado.csv`: uma linha por janela, com as 52 colunas do dicionário.
- `dados/consolidado.txt` e `dados/consolidado-dicionario.md`: leitura e schema.
- `dados/estado-final.txt`: saída do `finalizar` do runner.
- `dados/<run_id>/`: nove arquivos por execução, incluindo as cópias YAML.

A varredura por termos de credencial em `dados/` não encontrou ocorrência. Os
arquivos não contêm chave, senha, token nem caminho de nuvem. A mesma varredura
cobre também os YAML de política copiados em cada janela.
