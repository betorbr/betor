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

A stack base (sem monitoramento) está no [`docker-compose.yml`](docker-compose.yml) deste
repositório: as variáveis de ambiente ficam no `.docker.env` e a stack sobe com
`docker compose up -d`. As variantes com monitoramento trocam o arquivo e o env, sem editar o base:

| Arquivo | Env | O que sobe além da stack base |
| --- | --- | --- |
| `docker-compose.yml` | `.docker.env` | nada - mínimo para rodar a API e o Scrapyd |
| `docker-compose.otel.yml` | `.docker.otel.env` | `otel-collector` e `prometheus` |
| `docker-compose.influxdb.yml` | `.docker.influx.env` | `influxdb` e `influxdb3-explorer` |

```bash
docker compose -f docker-compose.otel.yml --env-file .docker.otel.env up -d
docker compose -f docker-compose.influxdb.yml --env-file .docker.influx.env up -d
```

Um único worker Celery atende todas as tarefas (fila `items`) - não é preciso subir um worker por fila.
O `celery-flower` (porta `5555`) é o painel das tarefas Celery e sobe junto de qualquer um dos
arquivos.

### Serviços Externos (Infraestrutura)

#### Obrigatórios:
- **MongoDB**: Banco de dados principal para armazenamento de itens, metadados e provedores.
- **Redis**: Broker de mensagens para o Celery, cache e controle de locks.
- **FlareSolverr**: Utilizado pelos scrapers para contornar proteções Cloudflare dos sites dos provedores.

#### Opcionais:
- **OpenTelemetry Collector e Prometheus**: Coleta das métricas do Scrapy, consultáveis na API do Prometheus (`docker-compose.otel.yml`).
- **InfluxDB 3 e InfluxDB 3 Explorer**: Coleta e visualização das métricas do Scrapy, com o Explorer em `http://localhost:8888` (`docker-compose.influxdb.yml`).
- **Mongo Express**: Interface web para gerenciamento do MongoDB.
- **Nginx**: Servidor web estático para disponibilizar os `.torrent` legados (itens antigos, gravados antes da v2) e os dumps de itens baixados.

## Variáveis de ambiente

Cada seção de `betor/settings.py` é lida de `<prefixo><campo>` em maiúsculas, do `.env` ou do
ambiente do container (o `.docker.env` é o exemplo completo da stack). O default abaixo é o do
código: quando ele é `None`, a variável aparece vazia.

| Variável | Default | Descrição |
|---|---|---|
| `FLARESOLVERR_BASE_URL` | vazio | URL base do FlareSolverr, usado pelos spiders para contornar o Cloudflare |
| `DATABASE_MONGO_DB_CONNECTION_URI` | `mongodb://betor:betor@localhost:27017` | URI de conexão do MongoDB |
| `DATABASE_MONGO_DB_BETOR_DATABASE` | `betor` | nome do banco do BeTor no MongoDB |
| `DATABASE_REDIS_URL` | `redis://localhost:6379/0` | URL do Redis (cache, locks e broker) |
| `BETOR_CELERY_BACKEND_URL` | `redis://localhost:6379/1` | backend de resultado do Celery |
| `BETOR_CELERY_BROKER_URL` | `redis://localhost:6379/1` | broker das tasks do Celery |
| `SCRAPYD_BASE_URL` | `http://localhost:6800` | URL base do Scrapyd, que executa os spiders |
| `FLARESOLVERR_SESSION_PREFIX` | `flaresolverr-extension:` | prefixo do nome das sessões criadas no FlareSolverr |
| `FLARESOLVERR_REDIS_CF_CLEARANCE_KEY` | `flaresolverr:cf_clearance:{domain}` | chave do Redis onde o `cf_clearance` descoberto é guardado |
| `FLARESOLVERR_MAX_SESSIONS` | `3` | sessões simultâneas no FlareSolverr |
| `FLARESOLVERR_SESSION_CREATE_TIMEOUT` | `60` | espera em segundos do `sessions.create` - subir um browser no FlareSolverr passa fácil dos 5 s antigos |
| `FLARESOLVERR_SESSION_LIST_TIMEOUT` | `15` | espera em segundos do `sessions.list`, também usado no `sessions.destroy` |
| `FLARESOLVERR_SESSION_CREATE_ATTEMPTS` | `3` | tentativas de `sessions.create` antes de desistir da sessão |
| `FLARESOLVERR_SESSION_CREATE_RETRY_DELAY` | `2` | espera base entre as tentativas, dobrando a cada uma (2 s, 4 s, 8 s) |
| `SEARCH_JOB_MONITOR_TTL` | `1800` | validade em segundos do monitor de jobs de busca |
| `IT_MDB_API_URL` | `https://it-mdb-api.dgls.me` | URL base da it-mdb-api (determinação de IMDb/TMDB) |
| `IT_MDB_API_TIMEOUT` | `30` | timeout HTTP em segundos da it-mdb-api |
| `STORE_TORRENT_FILE_PUBLIC_DOWNLOAD_BASE_URL` | vazio | base pública que monta a `download_url` dos itens antigos, que só têm `download_path` |
| `TORRENT_STATS_BASE_URL` | `https://torrent-stats.dgls.me` | URL base da instância do torrent-stats consultada |
| `TORRENT_STATS_TIMEOUT` | `30` | timeout HTTP em segundos do torrent-stats |
| `TORRENT_STATS_RECORD_HIT` | `true` | envia `record_hit` nas chamadas ao torrent-stats |
| `TORRENT_STATS_SEND_MAGNET_TRACKERS` | `true` | envia os trackers do magnet (`udp`, `http`, `https`) |
| `TORRENT_STATS_MAX_TRACKERS` | vazio | limita quantos trackers do magnet são enviados (vazio = sem limite) |
| `TORRENT_STATS_SYNC_MAX_ATTEMPTS` | `10` | execuções da task de sync antes de desistir |
| `TORRENT_STATS_SYNC_RETRY_DELAY_SECONDS` | `30` | espera entre as execuções do sync |
| `DOWNLOAD_ITEMS_STORE_SAVE_URL` | vazio | destino do dump de itens: `local://<dir>` ou `s3://<bucket>/<prefixo>`; sem valor (variável ausente) a rota responde 400 |
| `DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL` | vazio | base pública que monta o `download_url` devolvido no dump |
| `DOWNLOAD_ITEMS_CACHE_CACHE_KEY` | `admin:download_items:cache` | chave do Redis onde o dump é cacheado |
| `DOWNLOAD_ITEMS_CACHE_TTL_SECONDS` | `3600` | validade em segundos do cache do dump |
| `INFLUXDB_STATS_COLLECTOR_HOST` | vazio | host do InfluxDB para as métricas do Scrapy; preenchido, ele liga o coletor InfluxDB (usado quando o OTel não está configurado) |
| `INFLUXDB_STATS_COLLECTOR_ORG` | vazio | organização do InfluxDB |
| `INFLUXDB_STATS_COLLECTOR_DATABASE` | `betor_stats` | database do InfluxDB |
| `INFLUXDB_STATS_COLLECTOR_TOKEN` | vazio | token de escrita no InfluxDB |
| `INFLUXDB_STATS_COLLECTOR_MEASUREMENT_NAME` | `scrapy_stats` | measurement das métricas do Scrapy |
| `OTEL_STATS_COLLECTOR_METRICS_ENDPOINT` | vazio | URL completa do receptor OTLP/HTTP, path incluso (`http://otel-collector:4318/v1/metrics` no compose `otel`); preenchida, ela liga o coletor OTel |
| `OTEL_STATS_COLLECTOR_HEADERS` | vazio | headers do export, no formato `chave=valor,chave=valor` |
| `OTEL_STATS_COLLECTOR_SERVICE_NAME` | `betor-scrapy` | `service.name` do resource das métricas |
| `OTEL_STATS_COLLECTOR_TIMEOUT` | `30` | timeout em segundos de cada export |
| `OTEL_STATS_COLLECTOR_FLUSH_TIMEOUT_MILLIS` | `3000` | espera do flush das métricas antes do `close_spider` retornar |

### Dump de itens no S3

O dump é escrito pelo `fsspec`: apontando `DOWNLOAD_ITEMS_STORE_SAVE_URL` para um bucket, cada
chamada de `GET /v1/admin/download-items/` grava um `items_<timestamp>_<uuid>.json` no prefixo
configurado. As credenciais não ficam nas settings do BeTor - o `s3fs` monta o cliente pela cadeia
padrão do botocore, e o `fsspec` não recebe `storage_options`:

```dotenv
DOWNLOAD_ITEMS_STORE_SAVE_URL=s3://betor-items/dumps
DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL=https://betor-items.s3.amazonaws.com/dumps
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=sa-east-1
AWS_ENDPOINT_URL=https://garage.exemplo.com:3900
```

| Variável | Obrigatória | Descrição |
|---|---|---|
| `AWS_ACCESS_KEY_ID` | sim | access key da credencial que escreve no bucket |
| `AWS_SECRET_ACCESS_KEY` | sim | secret da mesma credencial |
| `AWS_DEFAULT_REGION` | sim | região usada na assinatura SigV4 (ex.: `sa-east-1`); sem ela a assinatura usa `us-east-1` |
| `AWS_SESSION_TOKEN` | não | só para credenciais temporárias (STS); entra na assinatura como `X-Amz-Security-Token` |
| `AWS_ENDPOINT_URL` | não | endpoint do servidor S3; ausente usa `https://s3.<region>.amazonaws.com` |
| `AWS_ENDPOINT_URL_S3` | não | endpoint específico do serviço `s3`; tem precedência sobre `AWS_ENDPOINT_URL` |

A resposta da rota traz `download_url` como `DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL` mais o
nome do arquivo gravado, então a base precisa apontar para o mesmo bucket/prefixo do `save_url`.
O objeto só é reescrito quando o cache expira: a resposta fica em `DOWNLOAD_ITEMS_CACHE_TTL_SECONDS`
(3600 s por default) no Redis.

#### Servidor S3 compatível (Garage)

Qualquer servidor S3-compatível serve: basta `AWS_ENDPOINT_URL` apontando para ele e um valor fixo em
`AWS_DEFAULT_REGION`, que só entra na assinatura. No [Garage](https://garagehq.deuxfleurs.fr/) a API
S3 escuta em `http://<host>:3900`, então o bloco fica:

```dotenv
DOWNLOAD_ITEMS_STORE_SAVE_URL=s3://betor-items/dumps
DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL=https://garage.exemplo.com:3900/betor-items/dumps
AWS_ACCESS_KEY_ID=GK...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=garage
AWS_ENDPOINT_URL=http://garage.exemplo.com:3900
```

Com endpoint customizado as requisições saem em path-style -
`http://garage.exemplo.com:3900/betor-items/items_<timestamp>_<uuid>.json` - então não é preciso DNS
wildcard por bucket, e a `PUBLIC_DOWNLOAD_BASE_URL` replica esse mesmo caminho
(`<endpoint>/<bucket>/<prefixo>`), já que é ela mais o nome do arquivo que vira o `download_url` da
resposta.

## Coleta de métricas

O Scrapy exporta as métricas de cada raspagem por um coletor de stats escolhido em
`betor_scrapy/settings.py`, na ordem: **OpenTelemetry** quando
`OTEL_STATS_COLLECTOR_METRICS_ENDPOINT` está definido, **InfluxDB** quando
`INFLUXDB_STATS_COLLECTOR_HOST` está definido, e `MemoryStatsCollector` (nada é exportado) quando
nenhum dos dois está. Cada arquivo de settings expõe um `enabled` calculado a partir disso.

No caminho OTel o exporter é OTLP/HTTP: o coletor manda o snapshot do fim de cada raspagem para a
URL configurada em `OTEL_STATS_COLLECTOR_METRICS_ENDPOINT` (path incluso - o BeTor não completa nem
valida `/v1/metrics`) e faz flush antes de fechar o spider. O `docker-compose.otel.yml` sobe o
`otel-collector` (receptor OTLP/HTTP em `4318` e exporter Prometheus em `8889/metrics`) e o
Prometheus (scrape de `otel-collector:8889` em `30s`, consulta em `http://localhost:9090`).
No caminho InfluxDB tudo continua como antes, com o [InfluxDB 3 Explorer](https://docs.influxdata.com/influxdb3/explorer/)
no `docker-compose.influxdb.yml` (`http://localhost:8888`, já apontando para o `influxdb` local).

| Métrica | Tipo | Labels |
| --- | --- | --- |
| `scrapy_stats_downloader_request_count` | counter | `spider_name` |
| `scrapy_stats_downloader_request_method_count` | counter | `spider_name`, `method` |
| `scrapy_stats_downloader_response_count` | counter | `spider_name` |
| `scrapy_stats_downloader_response_status_count` | counter | `spider_name`, `status` |
| `scrapy_stats_elapsed_time_seconds` | histogram (`s`) | `spider_name` |
| `scrapy_stats_finish_reason` | gauge (valor `1`) | `spider_name`, `finish_reason` |
| `scrapy_stats_httpcache_firsthand` | counter | `spider_name` |
| `scrapy_stats_httpcache_hit` | counter | `spider_name` |
| `scrapy_stats_httpcache_miss` | counter | `spider_name` |
| `scrapy_stats_httpcache_store` | counter | `spider_name` |
| `scrapy_stats_item_scraped_count` | counter | `spider_name` |
| `scrapy_stats_flaresolverr_session_create_count` | counter | `spider_name` |
| `scrapy_stats_flaresolverr_session_create_failed_count` | counter | `spider_name` |
| `scrapy_stats_flaresolverr_session_create_timeout_count` | counter | `spider_name` |
| `scrapy_stats_flaresolverr_session_available` | gauge | `spider_name` |
| `scrapy_stats_flaresolverr_session_create_time_seconds` | gauge (`s`) | `spider_name` |

Um contador vira sufixo `_total` no exporter Prometheus do coletor
(`scrapy_stats_downloader_request_count_total`).

## Integração com o torrent-stats

Os metadados do torrent (nome, árvore de arquivos, tamanho), a `download_url` e o par seeds/peers
vêm do [torrent-stats](https://github.com/dougppaz/torrent-stats) - projeto aberto, sob licença MIT,
que resolve o info hash no DHT e nos trackers e publica o `.torrent`, a lista de arquivos e as stats
por tracker via HTTP.

O BeTor usa a **instância pública do projeto**, em
[torrent-stats.dgls.me](https://torrent-stats.dgls.me/docs). Outra instância (self-host, ou uma
segunda pública) entra apenas trocando `TORRENT_STATS_BASE_URL`; as variáveis `TORRENT_STATS_*`
estão na tabela de [Variáveis de ambiente](#variáveis-de-ambiente).

`STORE_TORRENT_FILE_PUBLIC_DOWNLOAD_BASE_URL` continua necessária na API: ela monta a
`download_url` dos itens antigos, que só têm `download_path`. O volume `torrents` e o mount no
Nginx também continuam, apenas para servir esses `.torrent` legados - o BeTor não gera mais
arquivos `.torrent`.
