# Dicionario do consolidado V5

Cada linha do CSV corresponde a uma execucao. A janela de regime comeca no fim do aquecimento e dura o valor de `steady_s`.

| Coluna | O que mede |
| --- | --- |
| `run_id` | identificador da pasta; data e hora UTC do inicio da carga |
| `config` | BASE, HPA-A, HPA-B, VPA-A ou VPA-B |
| `app` | aplicacao alvo da janela |
| `level` | nivel de demanda: medio ou alto |
| `repetition` | r1 para a execucao principal; r2 para a repeticao de carga alta |
| `incompleta` | sim quando falta arquivo ou fim.json |
| `start_utc` | inicio da carga, em UTC, com resolucao de minuto |
| `warmup_s, steady_s, recovery_s` | duracao planejada de cada fase, em segundos |
| `rate_rps, workers, work_size` | taxa alvo, conexoes e tamanho de /work do gerador |
| `n_total` | requisicoes gravadas na execucao inteira |
| `n_steady` | requisicoes dentro da janela de regime |
| `rps` | vazao no regime: (n_steady - 1) / intervalo entre a primeira e a ultima |
| `p50_ms, p95_ms, p99_ms` | percentis de latencia no regime, por interpolacao linear |
| `media_ms, desvio_ms, max_ms` | media, desvio amostral e maximo da latencia no regime |
| `erros, erros_503` | respostas com status diferente de 200 e iguais a 503 no regime |
| `replicas_inicio` | replicas desejadas na primeira amostra do aquecimento |
| `replicas_regime_inicio` | replicas desejadas na primeira amostra do regime |
| `replicas_regime_media` | media das replicas desejadas nas amostras do regime |
| `replicas_regime_max` | maior numero de replicas desejadas no regime |
| `replicas_regime_fim` | replicas desejadas na ultima amostra do regime |
| `primeira_escala_s` | segundos entre t0 e a primeira amostra com mais de 2 replicas |
| `replicas_recuperacao_min` | menor numero de replicas desejadas na recuperacao |
| `replicas_recuperacao_fim` | replicas desejadas na ultima amostra da recuperacao |
| `primeira_reducao_s` | segundos entre o fim do regime e a primeira reducao de replicas |
| `hpa_cpu_pct_media, hpa_cpu_pct_max` | utilizacao de CPU publicada pelo HPA no regime |
| `hpa_desejadas_max` | maior valor de replicas desejadas publicado pelo HPA no regime |
| `vpa_cpu_fim, vpa_mem_fim` | ultima recomendacao de CPU e memoria lida do VPA |
| `vpa_cpu_reg, vpa_mem_reg` | ultima recomendacao lida dentro do regime; usada como request efetivo da VPA-A |
| `eviccoes_vpa` | pods distintos removidos pelo updater do VPA na janela |
| `cpu_mcpu_media, cpu_mcpu_max` | CPU somada dos pods, media e maximo das amostras do regime |
| `cpu_mcpu_pod_max` | maior CPU de um pod em uma amostra do regime |
| `mem_mib_media, mem_mib_max` | memoria somada dos pods, media e maximo no regime |
| `mem_mib_pod_max` | maior memoria de um pod em uma amostra do regime |
| `n_top_steady` | amostras de kubectl top no regime |
| `n_replicas_steady, n_replicas_recovery` | amostras de replicas no regime e na recuperacao |
| `arquivos_ok` | sim quando os nove arquivos da janela existem |
| `gerador_rc` | codigo de saida do gerador, lido de fim.json |
