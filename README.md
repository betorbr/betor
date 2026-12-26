# BeTor

BeTor é o buscador de filmes e séries com o jeitinho mais brasileiro da internet.

## Provedores:

- [BLUDV](https://bludv4.com/)
- [Comando Torrents](https://comando1.com/)
- [HDR Torrents](https://hdrtorrents.net/)
- [Torrent Dos Filmes](https://torrentdosfilmes-v2.xyz/)
- [Starck Filmes](https://starckfilmes-v37.com/)
- [Rede Torrent](https://redestorrents.com/)
- [Sem Torrent](https://semtorrent.com/)

O estado de cada provedor (URL final, paginação, busca, campos extraídos e pendências) fica em
[`PROVIDERS.md`](PROVIDERS.md).

### Solicitação de provedor

- Abra uma issue para avaliação dos mantenedores.

## Documentação

### RestFul API

A API do Betor foi desenvolvida utilizando FastAPI, e a documentação dos endpoints pode ser acessada em `http://localhost:8000/docs`.

### Componentes

| Componente       | Tipo / Tecnologia | Função Principal                                                                                 | Comunicação / Observações                                                          |
|------------------|-------------------|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------|
| **Betor API**    | Python + FastAPI  | Orquestra raspagens, consulta items e acompanha status de tarefas                                | MongoDB, Redis Cache, ScrapyD, Celery (fila `items`)                               |
| **Betor ScrapyD** | ScrapyD          | Executa e gerencia spiders remotamente                                                           | FlareSolverr (HTTP), MongoDB, Redis Cache, Redis Lock, Celery (fila `items`)       |
| **Betor Worker** | Celery Worker     | Processa raw items, sincroniza os dados de torrent via torrent-stats e consulta APIs externas     | Consome a fila `items`, atualiza MongoDB, chama o torrent-stats, determina IMDb/TMDB |

## Executando com Docker

A stack completa está no [`docker-compose.yml`](docker-compose.yml) deste repositório: as
variáveis de ambiente ficam no `.docker.env` e a stack sobe com `docker compose up -d`. As imagens
oficiais do BeTor são publicadas no GitHub Container Registry (`ghcr.io/dougppaz/betor`).

Um único worker Celery atende todas as tarefas (fila `items`) - não é preciso subir um worker por fila.

### Serviços Externos (Infraestrutura)

#### Obrigatórios:
- **MongoDB**: Banco de dados principal para armazenamento de itens, metadados e provedores.
- **Redis**: Broker de mensagens para o Celery, cache e controle de locks.
- **FlareSolverr**: Utilizado pelos scrapers para contornar proteções Cloudflare dos sites dos provedores.

#### Opcionais:
- **InfluxDB e Grafana**: Para coleta e visualização de métricas de monitoramento.
- **Mongo Express**: Interface web para gerenciamento do MongoDB.
- **Nginx**: Servidor web estático para disponibilizar os `.torrent` legados (itens antigos, gravados antes da v2) e os dumps de itens baixados.

## Integração com o torrent-stats

Os metadados do torrent (nome, árvore de arquivos, tamanho), a `download_url` e o par seeds/peers
vêm do [torrent-stats](https://github.com/dougppaz/torrent-stats) - projeto aberto, sob licença MIT,
que resolve o info hash no DHT e nos trackers e publica o `.torrent`, a lista de arquivos e as stats
por tracker via HTTP.

O BeTor usa a **instância pública do projeto**, em
[torrent-stats.dgls.me](https://torrent-stats.dgls.me/docs). Outra instância (self-host, ou uma
segunda pública) entra apenas trocando `TORRENT_STATS_BASE_URL`.

| Variável | Default | Descrição |
|---|---|---|
| `TORRENT_STATS_BASE_URL` | `https://torrent-stats.dgls.me` | URL base da instância consultada |
| `TORRENT_STATS_TIMEOUT` | `30` | timeout HTTP em segundos |
| `TORRENT_STATS_RECORD_HIT` | `true` | envia `record_hit` nas chamadas |
| `TORRENT_STATS_SEND_MAGNET_TRACKERS` | `true` | envia os trackers do magnet (`udp`, `http`, `https`) |
| `TORRENT_STATS_MAX_TRACKERS` | vazio | limita quantos trackers do magnet são enviados |
| `TORRENT_STATS_SYNC_MAX_ATTEMPTS` | `10` | execuções da task de sync antes de desistir |
| `TORRENT_STATS_SYNC_RETRY_DELAY_SECONDS` | `30` | espera entre as execuções do sync |

`STORE_TORRENT_FILE_PUBLIC_DOWNLOAD_BASE_URL` continua necessária na API: ela monta a
`download_url` dos itens antigos, que só têm `download_path`. O volume `torrents` e o mount no
Nginx também continuam, apenas para servir esses `.torrent` legados - o BeTor não gera mais
arquivos `.torrent`.
