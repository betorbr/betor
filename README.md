# BeTor

BeTor é o buscador de filmes e séries com o jeitinho mais brasileiro da internet.

## Provedores:

- [BLUDV](https://bludv1.com/)
- [Comando Torrents](https://comando.la/)
- [Torrent Dos Filmes](https://torrentdosfilmes.se/)
- [Starck Filmes](https://www.starckfilmes.site/)
- [Rede Torrent](https://redetorrent.com/)
- [Sem Torrent](https://semtorrent.com/)

### Solicitação de provedor

- Abra uma issue para avaliação dos manetedores.

## Documentação

### RestFul API

A API do Betor foi desenvolvida utilizando FastAPI, e a documentação dos endpoints pode ser acessada em `http://localhost:8000/docs`.

### Componentes

| Componente                    | Tipo / Tecnologia     | Função Principal                                                      | Comunicação / Observações                                                 |
|-------------------------------|-----------------------|-----------------------------------------------------------------------|---------------------------------------------------------------------------|
| **Betor API**                 | Python + FastAPI      | Orquestra raspagens, consulta items e acompanha status de tarefas     | MongoDB, Redis Cache, ScrapyD, Betor Items Queue (Celery API)             |
| **Betor ScrapyD**             | ScrapyD               | Executa e gerencia spiders remotamente                                | FlareSolverr (HTTP), MongoDB, Redis Cache, Redis Lock, Betor Items Queue  |
| **Betor Worker Items**        | Celery Worker         | Processa raw items e sincroniza os dados de torrent via torrent-stats  | Consome Betor Items Queue, atualiza MongoDB, chama o torrent-stats, determina IMDb/TMDB |
| **Betor Worker API Requests** | Celery Worker         | Consulta APIs externas                                                | Consome Betor API Requests Queue, faz requisições para API externas       |

## Executando com Docker

Para subir a stack completa do BeTor utilizando Docker, você pode utilizar um arquivo `docker-compose.yml`. As imagens oficiais do BeTor são publicadas no GitHub Container Registry (`ghcr.io/dougppaz/betor`).

### Serviços Externos (Infrastrutura)

#### Obrigatórios:
- **MongoDB**: Banco de dados principal para armazenamento de itens, metadados e provedores.
- **Redis**: Broker de mensagens para o Celery, cache e controle de locks.
- **FlareSolverr**: Utilizado pelos scrapers para contornar proteções Cloudflare dos sites dos provedores.

#### Opcionais:
- **InfluxDB e Grafana**: Para coleta e visualização de métricas de monitoramento.
- **Mongo Express**: Interface web para gerenciamento do MongoDB.
- **Nginx**: Servidor web estático para disponibilizar os `.torrent` legados (itens antigos, gravados antes da v2) e os dumps de itens baixados.

### Exemplo de `docker-compose.yml`

```yaml
version: '3.8'

services:
    mongodb:
        image: mongo:8
        ports:
            - "27017:27017"
        environment:
            MONGO_INITDB_ROOT_USERNAME: betor
            MONGO_INITDB_ROOT_PASSWORD: betor
        healthcheck:
            test: ["CMD", "mongosh", "localhost:27017/test", "--quiet", "--eval", "db.runCommand('ping').ok"]
            interval: 5s
            timeout: 10s
            retries: 5
            start_period: 10s

    redis:
        image: redis:8
        ports:
            - "6379:6379"
        healthcheck:
            test: ["CMD", "redis-cli", "--raw", "incr", "ping"]
            interval: 5s
            timeout: 10s
            retries: 5
            start_period: 10s

    flaresolverr:
        image: ghcr.io/flaresolverr/flaresolverr:latest
        ports:
            - "8191:8191"

    celery-worker-items:
        image: ghcr.io/dougppaz/betor:latest
        command: ["celery", "-A", "betor.celery.app", "worker", "-Q", "items"]
        depends_on:
            redis:
                condition: service_healthy
        environment:
            - DATABASE_MONGO_DB_CONNECTION_URI=mongodb://betor:betor@mongodb:27017
            - DATABASE_REDIS_URL=redis://redis:6379/0
            - BETOR_CELERY_BACKEND_URL=redis://redis:6379/1
            - BETOR_CELERY_BROKER_URL=redis://redis:6379/1
            - SCRAPYD_BASE_URL=http://scrapyd:6800
            - FLARESOLVERR_BASE_URL=http://flaresolverr:8191
            - TORRENT_STATS_BASE_URL=https://torrent-stats.dgls.me

    celery-worker-api-requests:
        image: ghcr.io/dougppaz/betor:latest
        command: ["celery", "-A", "betor.celery.app", "worker", "-Q", "api-requests"]
        depends_on:
            redis:
                condition: service_healthy
        environment:
            - DATABASE_MONGO_DB_CONNECTION_URI=mongodb://betor:betor@mongodb:27017
            - DATABASE_REDIS_URL=redis://redis:6379/0
            - BETOR_CELERY_BACKEND_URL=redis://redis:6379/1
            - BETOR_CELERY_BROKER_URL=redis://redis:6379/1
            - SCRAPYD_BASE_URL=http://scrapyd:6800
            - FLARESOLVERR_BASE_URL=http://flaresolverr:8191

    scrapyd:
        image: ghcr.io/dougppaz/betor:latest
        command: ["scrapyd"]
        depends_on:
            mongodb:
                condition: service_healthy
            redis:
                condition: service_healthy
            flaresolverr:
                condition: service_started
        environment:
            - DATABASE_MONGO_DB_CONNECTION_URI=mongodb://betor:betor@mongodb:27017
            - DATABASE_REDIS_URL=redis://redis:6379/0
            - BETOR_CELERY_BACKEND_URL=redis://redis:6379/1
            - BETOR_CELERY_BROKER_URL=redis://redis:6379/1
            - SCRAPYD_BASE_URL=http://scrapyd:6800
            - FLARESOLVERR_BASE_URL=http://flaresolverr:8191
        ports:
            - "6800:6800"

    betor-api:
        image: ghcr.io/dougppaz/betor:latest
        command: ["fastapi", "run", "betor/api/app.py"]
        depends_on:
            mongodb:
                condition: service_healthy
            redis:
                condition: service_healthy
            scrapyd:
                condition: service_started
        environment:
            - DATABASE_MONGO_DB_CONNECTION_URI=mongodb://betor:betor@mongodb:27017
            - DATABASE_REDIS_URL=redis://redis:6379/0
            - BETOR_CELERY_BACKEND_URL=redis://redis:6379/1
            - BETOR_CELERY_BROKER_URL=redis://redis:6379/1
            - SCRAPYD_BASE_URL=http://scrapyd:6800
            - FLARESOLVERR_BASE_URL=http://flaresolverr:8191
            - DOWNLOAD_ITEMS_STORE_SAVE_URL=local:///items-data
            - DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL=http://localhost:8001/items-data
            - STORE_TORRENT_FILE_PUBLIC_DOWNLOAD_BASE_URL=http://localhost:8001/torrents
        ports:
            - "8000:8000"
        volumes:
            - items-data:/items-data

    nginx:
        image: nginx:latest
        ports:
            - "8001:80"
        volumes:
            - torrents:/usr/share/nginx/html/torrents
            - items-data:/usr/share/nginx/html/items-data

volumes:
    torrents: {}
    items-data: {}
```

## Integração com o torrent-stats

Os metadados do torrent (nome, árvore de arquivos, tamanho), a `download_url` e o par seeds/peers
vêm do [torrent-stats](https://github.com/dougppaz/torrent-stats) - projeto aberto, sob licença MIT,
que resolve o info hash no DHT e nos trackers e publica o `.torrent`, a lista de arquivos e as stats
por tracker via HTTP.

O BeTor usa a **instância pública do projeto**, em
[torrent-stats.dgls.me](https://torrent-stats.dgls.me/docs). Outra instância (self-host, ou uma
segunda pública) entra apenas trocando `TORRENT_STATS_BASE_URL` - o código não tem caminho
alternativo nem fallback de instância.

A chamada acontece só em tarefas do Celery. A leitura de items, busca e catálogo continua batendo só
no MongoDB: nenhum endpoint da API chama o torrent-stats.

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
