# V7: gráficos e análise

Este registro reúne as três figuras, a leitura de cada uma e a resposta às
hipóteses H1, H2 e H3. Os números vêm de `dados/consolidado.csv` e de
`dados/analise.csv`, com a mesma unidade de repetição da V6: a janela. A revisão
final do texto fica na V8.6.

## Figuras

| Arquivo | Conteúdo | Escopo |
| --- | --- | --- |
| `fig-1-replicas.png` | réplicas prontas ao longo de 14 min | carga alta, r1, 5 configurações × 3 aplicações |
| `fig-2-desempenho.png` | p95 e vazão por configuração e nível | alto com n=2, médio com n=1 |
| `fig-3-recursos.png` | CPU e memória usadas e reservadas | carga alta, n=2 |
| `pontos-figuras.csv` | todos os valores plotados | 120 pontos |

As figuras são geradas na máquina local, porque a VM não tem matplotlib. O
comando lê o consolidado e as séries de réplicas e grava PNG em 300 dpi e PDF
vetorial. A tabela de pontos serve à conferência de cada barra e de cada linha.

```bash
python scripts/70-graficos.py --dir dados --saida figuras
```

## Leitura das figuras

### Réplicas ao longo do tempo

A BASE mantém duas réplicas nos três painéis durante toda a janela. O HPA-A sobe
para quatro em CPU e memória e para seis em I/O, e o HPA-B segue o mesmo teto,
com redução para duas perto dos 12 min. O HPA-B de I/O desce em dois passos, de
seis para quatro e de quatro para duas.

VPA-A e VPA-B ficam em duas réplicas na maior parte do tempo. A VPA-A mostra uma
queda curta de prontidão no primeiro minuto, compatível com as duas evicções
contadas em cada célula de CPU e de I/O. A recuperação do HPA-B de I/O começa
antes do fim da carga, porque a política reage à queda de utilização.

### Latência e vazão

Na carga alta, o HPA reduz o p95 em 67,6% no CPU, 50,9% na memória e 86,0% no
I/O. As duas políticas verticais ficam próximas da BASE: VPA-A varia de -2,5% a
+0,1%, e VPA-B de -5,6% a +0,6%. A vazão acompanha o mesmo padrão, com o HPA perto
do teto pedido nas três aplicações.

Na carga média, só o CPU muda com clareza: o HPA-A usa quatro réplicas e corta o
p95 em 49,1%, enquanto o HPA-B fica em duas e corta 7,6%. Memória e I/O ficam
entre -11,2% e +11,4% e entre -2,0% e +10,1%, sem separação entre configurações.
Os asteriscos marcam as células com pelo menos uma resposta 503.

### Uso e reserva

O uso de CPU supera a reserva em todas as configurações de carga alta, com razão
entre 1,26 e 3,98. O HPA reduz a razão porque dobra a reserva, e a VPA-A reduz
pouco, porque o alvo sobe menos que o uso. A memória segue o sentido oposto: o uso
fica entre 11% e 52% do reservado.

Os painéis mostram o desequilíbrio por recurso. A reserva de CPU é pequena para a
carga aplicada, e a de memória é grande para o que as aplicações tocam. O HPA
corrige a primeira às custas da segunda, porque cada réplica carrega o request
inteiro de memória.

## Comparação com as hipóteses

As hipóteses foram registradas antes da execução e são avaliadas com as células
de carga alta, que têm duas janelas. O nível médio entra como observação
secundária, porque tem uma execução e não permite estimar dispersão.

A H1 previa que o HPA reduziria a latência sob carga alta ao aumentar réplicas. A
previsão se confirma nas três aplicações. O p95 cai de 574,0 para 185,9 e 186,7
ms no CPU e de 354,8 para 174,1 e 177,9 ms na memória. No I/O, cai de 130,0 para
18,2 e 19,6 ms.

As réplicas sobem de duas para quatro, quatro e seis. A vazão chega a 39,4, 39,7
e 149,7 req/s, perto do teto de 40, 40 e 150, e nenhuma célula de HPA cria erro
novo. No nível médio, o efeito aparece só no CPU, onde o HPA-A usa quatro
réplicas e corta 49,1% do p95.

A H2 previa que o VPA aproximaria requests do uso, sem responder a picos e com
risco de reiniciar pods. A recomendação de CPU do `cpu-workload` se move de 250m
para 296m e 476m na carga alta. O updater aplica o alvo e produz 12 evicções em
seis execuções de VPA-A, duas por execução.

As réplicas ficam em duas, e o p95 não se separa da BASE: 574,4 contra 574,0 ms
no CPU e 354,7 contra 354,8 ms na memória. No I/O, a diferença é 126,8 contra
130,0 ms.

A recomendação de memória na aplicação de memória fica em 512Mi, igual ao request
inicial. O veredito é parcial: o alvo se move e há evicção, mas não há ganho de
latência nem efeito visível da evicção.

A H3 previa que o HPA por CPU seria um sinal fraco para memória e I/O, com
vantagem do VPA. Os dados refutam a previsão: o HPA corta 50,9% do p95 na memória
e 86,0% no I/O, eleva a vazão em 14,9% e 4,6% e não cria erro novo.

O VPA não reduz a latência e deixa a razão entre uso e reserva de CPU mais
distante de 1 que o HPA. Na memória, a razão é 2,21 contra 1,86; no I/O, 3,21
contra 1,26 e 1,41. A CPU foi um sinal indireto que funcionou nestes perfis,
porque o uso de CPU acompanha a carga nas três aplicações.

| Hipótese | Veredito | Evidência principal |
| --- | --- | --- |
| H1 | confirmada | p95 cai 67,6%, 50,9% e 86,0%; réplicas sobem de 2 para 4, 4 e 6; vazão perto do teto |
| H2 | parcial | alvo de CPU sobe de 250m para 296m e 476m; 12 evicções; p95 igual à BASE e réplicas em 2 |
| H3 | refutada | HPA corta p95 e eleva vazão em memória e I/O; VPA não melhora a latência nem a razão |

## Eficiência da alocação

A razão é o uso médio dividido pela reserva, na carga alta, e a reserva é o
request por pod vezes as réplicas médias. Na VPA-A, o request é o último alvo do
VPA no regime. Valor acima de 1 indica uso maior que a reserva; abaixo de 1,
reserva ociosa.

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

A CPU é subdimensionada em todas as configurações: a razão vai de 1,26 no HPA-A
de I/O a 3,98 na VPA-B de I/O. A memória é superdimensionada: a razão vai de 0,11
no HPA-A de memória a 0,52 na VPA-B de CPU.

O HPA melhora a razão de CPU ao custo de dobrar a reserva de memória, e o VPA-A
mexe pouco nas duas. O saldo entre os recursos não muda em nenhuma das cinco
configurações observadas.

A configuração que mais se aproxima de 1 nos dois recursos é o HPA-A de I/O, com
1,26 de CPU e 0,32 de memória. A pior combinação é o HPA-A de memória, com 1,86
de CPU e 0,11 de memória, porque cada réplica carrega 512Mi de request para um uso
menor.

## Qualidade das figuras

A paleta categórica foi validada para daltonismo: o pior par adjacente tem ΔE
11,8 em protanopia. Quatro cores ficam abaixo de 3:1 de contraste com o fundo
branco. A identidade não depende só da cor: cada barra tem rótulo no eixo, e os
valores plotados estão em `pontos-figuras.csv`.

Os eixos têm unidade, as notas declaram n e o tipo de média, e as figuras saem em
PNG de 300 dpi e PDF vetorial. A inspeção visual não achou rótulo sobreposto nem
corte de barra.

## Problemas e limites

- O percentual de CPU do HPA não existe em `autoscaling/v2`, e a análise
  horizontal usa réplicas e vazão.
- A célula VPA-A de I/O alto tem p95 de 43,9 ms em r1 e 209,7 ms em r2. A leitura
  dessa célula usa a média, com a dispersão declarada.
- O nível médio tem uma execução por célula, e as diferenças pequenas ficam sem
  medida de variabilidade.
- O host físico da VM não é exposto ao projeto, e o repositório não informa se ele
  é compartilhado. A vizinhança entra como limitação declarada, não como variável
  medida.

## Conferência das tarefas

| Tarefa | Critério | Status |
| --- | --- | --- |
| V7.1 | figura de réplicas por configuração e aplicação | concluída: 15 painéis |
| V7.2 | figura de latência e vazão | concluída: p95 e vazão por nível |
| V7.3 | figura de uso e reserva | concluída: CPU e memória na carga alta |
| V7.4 | hipóteses confirmadas ou refutadas com dado | concluída: H1 confirmada, H2 parcial, H3 refutada |
| V7.5 | eficiência da alocação | concluída: razões por aplicação e configuração |
| V7.6 | ameaças à validade | concluída: limitação do host declarada |
| V7.7 | qualidade dos gráficos | concluída: paleta validada, unidades, n e PDF |

## Evidências

- `figuras/fig-1-replicas.png` e `.pdf`.
- `figuras/fig-2-desempenho.png` e `.pdf`.
- `figuras/fig-3-recursos.png` e `.pdf`.
- `figuras/pontos-figuras.csv`.
- `dados/consolidado.csv` e `dados/analise.csv`.
- `docs/atividade-5.2/V7.6-ameacas-validade.md`.
