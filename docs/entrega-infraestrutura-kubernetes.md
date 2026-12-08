# Infraestrutura Kubernetes

Grupo: daniel-ranya (grupo 9)

Alunos: Daniel Anderson de Souza Silva; Ranya Duran Greco

Matrículas: 0126015852-52M; 0126015844-44M

## Configuração da VM e ambiente da Cloud

A instância `vm-atividade5-k8s` foi criada no projeto `Provisionamento`, com a imagem `ubuntu-24.04` e o sabor `general.large`, que oferece 4 vCPU, 8192 MB e 20 GB. O identificador da instância é `8c77dbe6-dd33-43ba-9d96-939ddfd5effa`, na zona `nova`, com endereço `10.5.11.226` na rede `provider`.

A criação seguiu o script `scripts/00-openstack.sh` em três etapas. A primeira gerou o par de chaves `atividade5`. A segunda criou o grupo de segurança `sg-atividade5`, que libera SSH, as portas 8000 a 8002 e ICMP apenas a partir de `10.5.8.0/22`. A terceira criou a instância, e a conferência aguardou o estado `ACTIVE` e o fim do `cloud-init` antes de instalar qualquer componente.

Depois do `cloud-init`, a VM reporta 4 vCPU, 7941 MB e 19 GB em `/`. A diferença em relação ao sabor vem de firmware, kernel e sistema de arquivos. Não foi anexado volume adicional, porque o disco atendeu ao sistema, às imagens e ao nó do cluster.

O acesso não usa IP flutuante. A entrada administrativa é o listener TCP `ssh-atividade5`, na porta 2223 do balanceador compartilhado, que encaminha para a porta 22 da VM. As portas 8000 a 8002 não atendem clientes externos: elas recebem o tráfego dos membros do pool do balanceador.

A Atividade 4 permaneceu intacta. A VM `vm-daniel-ranya`, os três containers e os listeners 8100 a 8102 e 2222 continuaram ligados, e a instância `ERROR` do balanceador `poi-atividades` não foi tocada. Nenhum recurso de outro grupo foi criado, alterado ou removido.

## Deploy e configuração do cluster Kubernetes

O cluster usa o driver Docker do Minikube, escolhido porque o Docker já fazia parte do ambiente e não exige módulo de kernel adicional. O script `scripts/10-bootstrap.sh` instalou Docker 29.1.3, `kubectl` v1.37.2 e Minikube v1.39.0, desligou o swap e comentou a linha correspondente no `fstab`.

O script `scripts/20-cluster.sh` iniciou o nó, publicou as portas e aplicou a cota de CPU. O cluster ficou com Kubernetes v1.37.0 e containerd 2.3.4. As portas 8000 a 8002 da VM foram mapeadas para as NodePorts 30080 a 30082 do cluster, e o `metrics-server` foi habilitado para permitir a leitura por `kubectl top`.

O nó foi iniciado com 3 vCPU e 6144 MB, mas o limite efetivo depende do cgroup do container. O Minikube v1.39.0 não criou cota de CPU a partir de `--cpus`, e o script passou a aplicar `docker update --cpus=3`, encerrando com erro se a cota continuasse ausente. Depois do ajuste, `cpu.max` mostra `300000 100000` e `memory.max`, 6442450944 bytes.

O manifesto do cluster reúne onze objetos em nove arquivos no diretório `k8s/`, aplicados com `kubectl apply -k`. São um namespace, três Deployments, três Services, um `LimitRange` e três `PodDisruptionBudget`. As escolhas de configuração seguem a lista abaixo.

- Carga de trabalho em `Deployment`, porque as aplicações não guardam estado.
- Duas réplicas por aplicação, para que uma atenda enquanto a outra é recriada.
- `RollingUpdate` com `maxUnavailable: 0`, para que nenhum pod antigo saia antes de um novo ficar pronto.
- Serviços do tipo `NodePort` nas portas 30080 a 30082, porque o Minikube não oferece controlador de nuvem.
- Sondas `startup`, `readiness` e `liveness` em `/health`, que separam início, entrada no Service e reinício por falha.
- `requests` e `limits` por perfil, com UID 10001, raiz somente leitura, sem privilégios e `seccomp` em `RuntimeDefault`.
- Pod Security Admission `restricted` no namespace e `LimitRange` como padrão para containers sem recursos declarados.
- `PodDisruptionBudget` com `minAvailable: 1`, que preserva uma réplica em interrupção voluntária.

Os limites acompanham o perfil de cada aplicação. CPU recebe requests de 250m e 128Mi, com limites de 1 vCPU e 512Mi. Memória recebe 250m e 512Mi, com limites de 1 vCPU e 1536Mi. I/O recebe 100m e 128Mi, com limites de 500m e 512Mi. A soma dos requests, 1,2 vCPU e 1,5 GiB, cabe na cota aplicada.

## Deploy das Aplicações

As três aplicações retomam os perfis da Atividade 4, com o mesmo contrato (`/health`, `/work?size=N` e `/metrics`) e a mesma porta interna 8000. As imagens foram construídas para `linux/amd64` e publicadas no Docker Hub com a tag `1.1.0`, cada uma com cerca de 44,3 MB comprimidos. O `docker pull` na VM devolveu os mesmos digests publicados, o que liga o manifesto à imagem baixada.

| Aplicação | Imagem | Porta interna | Porta do nó | Porta externa |
| --- | --- | --- | --- | --- |
| CPU | `danielandersonss/poi-cpu:1.1.0` | 8000 | 30080 | 8600 |
| Memória | `danielandersonss/poi-memory:1.1.0` | 8000 | 30081 | 8601 |
| I/O | `danielandersonss/poi-io:1.1.0` | 8000 | 30082 | 8602 |

O deploy é feito pelo script `scripts/30-deploy.sh`, que aplica o diretório com `kubectl apply -k k8s/` e aguarda o rollout de cada Deployment antes de seguir. Ao final, os seis pods ficaram `Running`, com dois endereços por EndpointSlice, o que confirma que o Service enxerga as réplicas prontas.

Os tetos de `size` consideram os limites de cada pod. Memória admite 256 MiB por requisição, I/O admite 32 MiB e 16 execuções, e CPU usa 300 iterações como teto de duração.

A exposição externa fica no balanceador compartilhado. O script `scripts/50-loadbalancer.sh` cria os listeners 8600 a 8602 e o listener SSH na porta 2223, cada um com o seu pool e o seu membro na VM. O monitor HTTP consulta `/health` a cada 5 s, com timeout de 4 s e três tentativas.

As URLs de acesso são `http://150.165.85.77:8600/health` para CPU, `http://150.165.85.77:8601/health` para memória e `http://150.165.85.77:8602/health` para I/O. As mesmas portas respondem a `/work` e a `/metrics`. Faixa inválida recebe 400, e saturação recebe 503.

A verificação de latência usou 30 amostras por porta, em 23/11, com média de 25,8 ms em CPU, 21,9 ms em memória e 23,1 ms em I/O, e p95 entre 26,0 ms e 32,8 ms. As 90 requisições das três portas da A5 retornaram 200.

Os testes de falha confirmaram o comportamento esperado. A exclusão de um pod não interrompeu o serviço nos três perfis. Em 26/11, foram 67 requisições em memória e 66 em I/O, todas com 200, e o teste equivalente em CPU, em 23/11, somou 232 requisições sem falha.

Com todas as réplicas fora, o balanceador devolveu 503 e voltou ao 200 em 68 s e 71 s nas portas de memória e I/O, intervalo que inclui os 45 s de espera do teste com zero réplicas. O `rollout restart` sob carga completou 35 requisições, todas com 200, e a sonda de liveness reiniciou o container aos 57 s sem retirar o pod do Service.

A reprodução usa dois comandos: `bash scripts/40-verify.sh`, que confere pods, endpoints e as portas locais, e `kubectl -n workloads get deploy,pods,svc`, que mostra o estado do namespace. As evidências de cada etapa estão em `docs/evidencias/` e os registros por tarefa em `docs/execucao-atividade5/`.
