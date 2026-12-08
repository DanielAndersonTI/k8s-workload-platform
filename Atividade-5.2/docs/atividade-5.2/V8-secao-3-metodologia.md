# Seção 3: testes de carga e análise de resultados

Este arquivo guarda a seção 3 do documento de entrega, com a metodologia, os
cenários, os resultados e a conclusão. Os números vêm de `dados/consolidado.csv`
e de `dados/analise.csv`, e as figuras desta etapa vêm da pasta `figuras/`.

## 3. Testes de carga e análise de resultados

### 3.1 Metodologia

O experimento compara cinco configurações nas três aplicações, em dois níveis de
demanda. A BASE não tem autoscaling e mantém duas réplicas fixas; HPA-A e HPA-B
usam o ajuste horizontal; VPA-A e VPA-B usam o ajuste vertical. Cada combinação
de configuração, aplicação e nível forma uma célula, e as células de carga alta
são repetidas duas vezes.

Cada execução tem três fases. O aquecimento de 3 min estabiliza cache, conexões
e a leitura do `metrics-server`. O regime de 6 min é a janela de medição. A
recuperação de 5 min observa a queda de réplicas depois que a carga termina. Ela
cobre a janela de estabilização de 300 s da descida do HPA no comportamento
padrão.

A carga é gerada por um cliente fechado, que espera a resposta antes de enviar a
próxima requisição de cada conexão. A taxa pedida é uma oferta, e a vazão
alcançada é medida. Quando a oferta supera a capacidade, a diferença entre as
duas é o próprio sinal de saturação, e não uma falha do gerador.

O caminho de rede é o direto, em `http://127.0.0.1:8000` a `8002`, em todas as
células. A V4 mediu o caminho externo pelo balanceador. No I/O médio, ele
acrescentou 5 ms a 6 ms; no I/O alto, cerca de 27 ms, com perda de 6% a 7% na
vazão.

Nos perfis de CPU e memória, a diferença entre os dois caminhos ficou dentro da
variação de 34 ms entre execuções. O caminho direto preserva a comparação entre
políticas, mas os números não representam a latência de um cliente externo.

### 3.2 Cenários e variáveis

A tabela 5 reúne as cinco configurações. A BASE é a referência de comparação. As
políticas A e B de cada mecanismo diferem na direção declarada na seção 2, e a
V5 mede o efeito dessa diferença sob carga sustentada.

Tabela 5 – Configurações do experimento

| Configuração | Mecanismo | Réplicas iniciais | Descrição |
| --- | --- | --- | --- |
| BASE | nenhum | 2 | duas réplicas fixas |
| HPA-A | horizontal | 2 | meta de 60%, comportamento padrão |
| HPA-B | horizontal | 2 | meta de 120%, subida e descida declaradas |
| VPA-A | vertical | 2 | modo `Auto`, faixa restrita, mínimo de 2 réplicas |
| VPA-B | vertical | 2 | modo `Off`, faixa ampla |

A tabela 6 apresenta os perfis de carga. O tamanho do `/work` é fixo por
aplicação, e a taxa e o número de conexões definem o nível. O nível médio fica
próximo de 60% do request por pod, e o alto fica acima da capacidade de duas
réplicas para os perfis de CPU e memória.

Tabela 6 – Perfis de carga por aplicação e nível

| Aplicação | Nível | Taxa pedida | Conexões | `size` |
| --- | --- | --- | --- | --- |
| CPU | médio | 8 req/s | 8 | 10 |
| CPU | alto | 40 req/s | 8 | 10 |
| Memória | médio | 8 req/s | 8 | 32 |
| Memória | alto | 40 req/s | 8 | 32 |
| I/O | médio | 20 req/s | 8 | 1024 |
| I/O | alto | 150 req/s | 18 | 1024 |

As variáveis independentes são a configuração e o nível de demanda. As
dependentes são latência p50, p95 e p99, vazão, réplicas máxima e média, CPU e
memória usadas, CPU e memória requisitadas e erros. As controladas são o tamanho
do `/work`, o perfil de carga, a duração das fases, o caminho de rede e o estado
inicial do cluster.

Cada janela começa com duas réplicas e sem política ativa. A política da célula
é aplicada, o gerador começa depois de 15 s e o estado é conferido no início e no
fim. Entre janelas, a política é removida, o Deployment volta a duas réplicas e
recebe `rollout restart` para restaurar os requests do template.

### 3.3 Coleta e registro

A latência e a vazão vêm do gerador, que grava uma linha por requisição com
instante, latência, status e tamanho da resposta. As réplicas e o estado do HPA
ou do VPA são amostrados a cada 5 s. O consumo de CPU e memória vem do
`kubectl top`, amostrado a cada 15 s. Todos os horários são registrados em UTC.

Cada execução grava uma pasta com nove arquivos: `requisicoes.csv`, `top.csv`,
`replicas.csv`, as cópias YAML das políticas no início e no fim, `eventos.txt`,
`meta.json`, `fim.json` e `gerador.txt`. O identificador segue o formato
`AAAAMMDDTHHMM-aplicação-configuração-nível-sequência`, e a sequência distingue
a execução principal da repetição.

A medição usa apenas o regime. O aquecimento fica fora dos cálculos, porque
inclui o atraso do `metrics-server` e a criação de pods. A recuperação não entra
na latência nem na vazão, porque não tem carga; ela serve para observar a
redução de réplicas e o tempo de estabilização.

As respostas 503 são contadas como erro e separadas das demais. Nos perfis de
memória e de I/O, o limite de concorrência da aplicação produz 503 sob taxa alta,
e esse comportamento já apareceu na V3. A análise distingue a rejeição da
aplicação da falha de infraestrutura.

### 3.4 Análise

A consolidação gera uma linha por execução, com vazão, percentis, réplicas, CPU,
memória e erros. As células de carga alta têm duas execuções, e a dispersão é
calculada sobre o par. As células de nível médio têm uma execução, e essa
limitação é declarada em vez de estimada.

A comparação principal é dentro de cada aplicação e de cada nível. A BASE mostra
o comportamento sem mecanismo; HPA-A e HPA-B mostram o efeito horizontal; VPA-A e
VPA-B mostram o efeito vertical. A diferença entre A e B, em cada mecanismo,
testa a direção declarada na seção 2.

A hipótese H1 prevê que o HPA reduz a latência sob carga alta ao aumentar
réplicas, com ganho limitado pelo teto de CPU do contêiner. Ela é confirmada se
as células HPA tiverem latência menor que a BASE no mesmo nível e aplicação, com
aumento de réplicas e sem erro novo.

A hipótese H2 prevê que o VPA aproxima requests do uso real, mas não responde a
picos rápidos e pode reiniciar pods durante a carga. O veredito é parcial se a
recomendação se afastar do request inicial e houver evicção, sem que a latência
acompanhe a mudança.

A hipótese H3 prevê que o HPA por CPU é um sinal fraco para memória e I/O, e que
o VPA se ajusta melhor a esses perfis. Ela é confirmada se, nessas aplicações, o
HPA não reduzir a latência ou a vazão enquanto o VPA melhora a relação entre
request e uso.

### 3.5 Resultados

O experimento completou 45 janelas, que produziram 30 células e 836.068
requisições no regime. Cada célula de carga alta tem duas execuções, e cada
célula de nível médio tem uma. A tabela 7 reúne a carga alta e a tabela 8, a
carga média.

Tabela 7 – Resultados da carga alta, por aplicação e configuração (n=2)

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

A carga alta separa as configurações em dois grupos. O HPA reduz o p95 em 67,6%
no CPU, 50,9% na memória e 86,0% no I/O. As políticas A e B ficam a no máximo
3,8 ms uma da outra. As verticais variam entre -5,6% e +0,6% sobre a BASE.

A vazão acompanha a latência. O HPA chega a 39,4, 39,7 e 149,7 req/s, perto da
oferta de 40, 40 e 150 req/s. O ganho sobre a BASE é de 43,0%, 14,9% e 4,6%. As
verticais ficam entre -1,1% e +0,2%.

As réplicas explicam a diferença, e a figura 1 mostra a evolução na carga alta. O
HPA sobe de duas para quatro no CPU e na memória e para seis no I/O. A média de
5,7 réplicas do HPA-B de I/O reflete a descida antes do fim da janela. As
verticais mantêm duas réplicas em todas as células.

Figura 1 – Réplicas prontas ao longo da janela de carga alta, por configuração e
aplicação (r1, n=1)

`figuras/fig-1-replicas.png`

Fonte: `dados/consolidado.csv` e `replicas.csv` da V5.

Os erros se concentram na memória. Das 43 respostas 503, 40 ocorrem na memória
alta e três no I/O alto. Na memória alta, a BASE tem 12, a VPA-B tem 15, a VPA-A
tem 11 e a HPA-A tem duas. A VPA-A registra 12 evicções em seis execuções, duas
em cada uma, e nenhuma outra configuração reinicia pods.

A figura 2 compara a latência e a vazão nos dois níveis.

Figura 2 – Latência p95 e vazão por configuração e nível de carga (alto com n=2,
médio com n=1)

`figuras/fig-2-desempenho.png`

Fonte: `dados/consolidado.csv` e `dados/analise.csv` da V6 e da V7.

A tabela 8 registra o nível médio. A oferta de 8 req/s no CPU e na memória e de
20 req/s no I/O foi alcançada em todas as configurações.

Tabela 8 – Resultados da carga média, por aplicação e configuração (n=1)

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

Na carga média, só o CPU separa as configurações. O HPA-A usa quatro réplicas e
corta o p95 em 49,1%, enquanto o HPA-B fica em duas e corta 7,6%. Memória e I/O
variam entre -11,2% e +11,4%, sem ordem que acompanhe o mecanismo. A VPA-A ainda
reinicia dois pods no CPU e dois no I/O, sem efeito visível na latência.

O uso de CPU supera a reserva em todas as células de carga alta, com razão entre
1,26 e 3,98. A memória fica entre 11% e 52% do reservado. O desequilíbrio tem
sentidos opostos: falta CPU e sobra memória.

A figura 3 mostra o uso e a reserva na carga alta. O HPA reduz a razão de CPU ao
dobrar a reserva, e a VPA-A reduz pouco, porque o alvo sobe menos que o uso. A
reserva de memória cresce com cada réplica e afasta a razão de 1.

Figura 3 – CPU e memória usadas e reservadas na carga alta, por aplicação e
configuração (n=2)

`figuras/fig-3-recursos.png`

Fonte: `dados/consolidado.csv` e `dados/analise.csv` da V6 e da V7.

### 3.6 Comparação entre configurações

Na carga alta, as políticas A e B de HPA produzem o mesmo resultado. O p95 difere
em 0,8 ms no CPU, 3,8 ms na memória e 1,4 ms no I/O, e a vazão difere menos de
0,1 req/s. A diferença aparece no nível médio e na recuperação.

No CPU médio, A usa quatro réplicas e B usa duas. No I/O alto, B desce antes do
fim da carga, e A mantém seis réplicas até a recuperação. O efeito na média de
réplicas é 6,0 contra 5,7, sem mudança na latência.

As políticas verticais diferem no que aplicam, não no desempenho. A VPA-A aplica
o alvo e reinicia pods, e a VPA-B apenas publica a recomendação. O alvo de CPU
do `cpu-workload` sobe de 250m para 296m e 476m nas duas janelas da VPA-A e para
323m e 587m na VPA-B. O p95 das duas não se separa da BASE.

Na aplicação de memória, a VPA-A mantém o alvo em 512Mi, igual ao request,
porque o piso da faixa coincide com ele. A VPA-B recomenda 250Mi, abaixo do
request, e não aplica. O piso de 512Mi da política A limita o ajuste que o
recommender pediria.

O HPA-A troca memória por CPU. Ele reduz a razão de CPU de 3,38 para 2,10 no CPU
e de 3,95 para 1,26 no I/O. Em troca, dobra a reserva de memória e leva a razão a
0,11 na aplicação de memória. A VPA-A também amplia a reserva de memória em CPU e
I/O, sem alterar a latência.

A tabela 9 reúne a razão entre uso e reserva na carga alta.

Tabela 9 – Razão entre uso e reserva na carga alta, por aplicação e configuração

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

A reserva é o request por pod vezes as réplicas médias, e na VPA-A o request é o
último alvo do regime. Valores acima de 1 indicam uso maior que a reserva;
abaixo de 1, reserva ociosa.

### 3.7 Resposta às hipóteses

A H1 previa redução de latência sob carga alta pelo aumento de réplicas. A
previsão se confirma nas três aplicações. O p95 cai 67,6%, 50,9% e 86,0%, as
réplicas sobem de duas para quatro, quatro e seis, e a vazão chega perto da
oferta sem erro novo. O nível médio só mostra o efeito no CPU.

A H2 previa que o VPA aproximaria requests do uso, sem responder a picos e com
risco de reinício. O veredito é parcial. O alvo de CPU do `cpu-workload` se
afasta do request inicial, e a VPA-A reinicia pods 12 vezes.

A latência das verticais não se separa da BASE em nenhuma das três aplicações.
Na aplicação de memória, o alvo fica em 512Mi, preso ao piso da faixa, e a
política B recomenda 250Mi sem aplicar.

A H3 previa que o HPA por CPU seria um sinal fraco para memória e I/O. Os dados
refutam a previsão. O HPA corta 50,9% do p95 na memória e 86,0% no I/O, eleva a
vazão em 14,9% e 4,6% e não cria erro novo. A CPU, embora indireta, acompanhou a
carga nas três aplicações.

A tabela 10 resume os vereditos.

Tabela 10 – Veredito das hipóteses

| Hipótese | Veredito | Evidência |
| --- | --- | --- |
| H1 | confirmada | p95 cai 67,6%, 50,9% e 86,0%; réplicas de 2 para 4, 4 e 6; vazão perto da oferta |
| H2 | parcial | alvo de CPU de 250m para 296m e 476m; 12 evicções; p95 e réplicas iguais à BASE |
| H3 | refutada | HPA corta 50,9% e 86,0% e eleva a vazão em 14,9% e 4,6%; VPA não reduz a latência |

### 3.8 Conclusão

QP1. As duas políticas de HPA reduzem a latência e elevam a vazão quando a
demanda cresce. Na carga alta, o p95 cai 67,6%, 50,9% e 86,0%, e as réplicas
sobem de duas para quatro, quatro e seis. No nível médio, só o CPU mostra efeito,
com quatro réplicas na política A.

QP2. O VPA move a reserva e não move o desempenho. O alvo de CPU sobe de 250m
para 296m e 476m na VPA-A, e a política reinicia pods 12 vezes sem alterar o p95. Na
aplicação de memória, o alvo fica em 512Mi no modo `Auto`, porque o piso da faixa
coincide com o request.

QP3. As configurações diferem sobretudo na carga alta. O HPA muda o número de
réplicas e a vazão, e o VPA muda a reserva sem mudar a latência. A CPU, embora
indireta, acompanhou a carga nas três aplicações e sustentou a escala horizontal.

QP4. O nó único impõe os limites operacionais. A cota de 3 vCPU fica abaixo dos
4 vCPU anunciados, e os limites de memória ocupam 98% do que o nó anuncia. O
`metrics-server` atrasa de 30 s a 60 s. As evicções da VPA-A e os 503 da memória
mostram que os dois mecanismos disputam a mesma capacidade.

Para este ambiente, o HPA é o mecanismo que altera o desempenho. O VPA ajusta a
reserva e tem efeito operacional, mas não produz ganho de latência sob carga
sustentada. A escolha entre os dois depende do objetivo: responder à demanda ou
corrigir o dimensionamento.

### 3.9 Ameaças à validade

O cluster tem um nó e uma cota de 3 vCPU e 6 GiB no contêiner do Minikube. O
kubelet anuncia 4 vCPU, e os percentuais do `kubectl top` usam essa capacidade,
não a cota. A saturação pode aparecer antes do que o número anunciado sugere, e
o teto de réplicas foi calculado para caber na cota.

O `metrics-server` demora entre 30 s e 60 s para refletir uma carga nova. O
aquecimento de 3 min reduz o efeito, mas as primeiras amostras do regime ainda
podem carregar atraso. As réplicas e a utilização publicada pelo HPA são lidas
como o controlador as publica, sem correção.

O HPA em `autoscaling/v2` não publica `currentCPUUtilizationPercentage`, e a
análise horizontal usa réplicas desejadas, réplicas prontas e vazão. A ausência
do campo não impede a comparação, mas retira a leitura direta da utilização que
o controlador calculou.

A VM roda sobre OpenStack, no sabor `general.large` e na zona `nova`, e o host
físico não é exposto ao projeto. O repositório não informa se ele é
compartilhado. A vizinhança pode introduzir ruído não controlado, e a repetição
das células altas mede parte desse efeito.

A recomendação de CPU do VPA usa uma distribuição com decaimento sobre todo o
histórico do objeto. Um objeto novo começa com amostras ociosas, e o alvo pode
ficar no piso de `minAllowed` mesmo sob carga. A V3 observou esse efeito em
janelas de 240 s, e a V5 o repete em janelas maiores.

As células de nível médio têm uma execução, e as de nível alto têm duas. A
variabilidade não é estimada para o nível médio, e a comparação nesse nível é
mais sensível a ruído. A ordem das configurações não foi sorteada, e cada bloco
rodou em sequência, o que pode confundir efeito de política com deriva do
ambiente.

O caminho externo pelo balanceador não é medido em cada célula. A V4 mostrou que
ele acrescenta latência ao I/O. A escolha do caminho direto preserva a comparação
entre políticas, mas os números não representam a latência que um cliente externo
veria. A diferença é registrada como limite de generalização.

A concorrência das aplicações de memória e de I/O produz 503 sob carga alta, como
já ocorria na V3. Essas respostas são contadas e separadas, mas reduzem a vazão
observada e podem mascarar parte do efeito da escala. A análise compara as
configurações com o mesmo perfil, e a taxa obtida é reportada ao lado da pedida.
