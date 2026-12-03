from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi_pagination import add_pagination
from prometheus_fastapi_instrumentator import Instrumentator

from betor.api.business_metrics import collect_items_metrics
from betor.databases.mongodb import get_mongodb_client
from betor.databases.redis import get_redis_client
from betor.services.admin_download_items_service import AdminDownloadItemsService
from betor.settings import download_items_cache_settings

from .fast_api import BetorFastAPI
from .v1.router import router as router_v1


async def lifespan(app: BetorFastAPI):
    app.mongodb_client = get_mongodb_client()
    app.redis_client = get_redis_client()
    app.scheduler = AsyncIOScheduler()
    app.scheduler.add_job(
        collect_items_metrics(app, instrumentator), "cron", minute="*", second="*/30"
    )

    async def refresh_download_items():
        service = AdminDownloadItemsService(app.mongodb_client, app.redis_client)
        await service.refresh_dump()

    app.scheduler.add_job(
        refresh_download_items,
        "interval",
        minutes=download_items_cache_settings.refresh_check_minutes,
        max_instances=1,
        coalesce=True,
    )
    app.scheduler.start()
    yield
    app.mongodb_client.close()
    app.redis_client.close()
    app.scheduler.shutdown()


app = BetorFastAPI(lifespan=lifespan, version="1.61.0", title="BeTor API")
instrumentator = Instrumentator()

add_pagination(app)
instrumentator.instrument(app).expose(app)

app.include_router(router_v1, prefix="/v1")
