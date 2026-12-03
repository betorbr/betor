import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, TypedDict, cast
from uuid import uuid4

import fsspec
import motor.motor_asyncio
import redis

from betor.api.v1.items.schemas import ItemSchema
from betor.repositories.items_repository import ItemsRepository
from betor.settings import (
    download_items_cache_settings,
    download_items_store_settings,
)

logger = logging.getLogger(__name__)
_background_tasks: set = set()


class DumpCache(TypedDict):
    items_total: int
    dump_time_seconds: float
    download_url: str
    generated_at: datetime


class AdminDownloadItemsService:
    def __init__(
        self,
        mongodb_client: motor.motor_asyncio.AsyncIOMotorClient,
        redis_client: redis.Redis,
    ):
        self.items_repository = ItemsRepository(mongodb_client)
        self.redis = redis_client

    def get_cache(self, key: Optional[str] = None) -> Optional[DumpCache]:
        cached = cast(
            Optional[str],
            self.redis.get(key or download_items_cache_settings.cache_key),
        )
        if not cached:
            return None
        cache_data = cast(Dict[str, Any], json.loads(cached))
        return DumpCache(
            items_total=cache_data["it"],
            dump_time_seconds=cache_data["dts"],
            download_url=cache_data["du"],
            generated_at=datetime.fromisoformat(cache_data["ga"]),
        )

    @staticmethod
    def _serialize(cache_obj: DumpCache) -> str:
        return json.dumps(
            {
                "it": cache_obj["items_total"],
                "dts": cache_obj["dump_time_seconds"],
                "du": cache_obj["download_url"],
                "ga": cache_obj["generated_at"].isoformat(),
            }
        )

    def set_cache(self, cache_obj: DumpCache) -> None:
        expired_at = datetime.now() + timedelta(
            seconds=download_items_cache_settings.ttl_seconds
        )
        self.redis.set(
            download_items_cache_settings.cache_key,
            self._serialize(cache_obj),
            exat=int(expired_at.timestamp()),
        )

    def set_stale_cache(self, cache_obj: DumpCache) -> None:
        self.redis.set(
            download_items_cache_settings.stale_key,
            self._serialize(cache_obj),
            ex=download_items_cache_settings.stale_ttl_seconds,
        )

    def store_items(self, formatted_items: List[Dict[str, Any]]) -> str:
        assert download_items_store_settings.save_url
        filename = f"items_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid4()}.json"
        path = f"{download_items_store_settings.save_url.rstrip('/')}/{filename}"
        with fsspec.open(path, "w") as f:
            json.dump(formatted_items, f, default=str)

        if download_items_store_settings.public_download_base_url:
            return f"{download_items_store_settings.public_download_base_url.rstrip('/')}/{filename}"
        return filename

    def _format_and_store(self, items) -> tuple[int, str]:
        formatted_items = [
            ItemSchema.model_validate(item).model_dump() for item in items
        ]
        return len(formatted_items), self.store_items(formatted_items)

    async def _generate_dump(self) -> DumpCache:
        duration, items = await self.items_repository.dump_all_items()
        # trabalho síncrono (CPU e IO): fora do event loop
        items_total, download_url = await asyncio.to_thread(
            self._format_and_store, items
        )
        cache_obj = DumpCache(
            items_total=items_total,
            dump_time_seconds=duration,
            download_url=download_url,
            generated_at=datetime.now(),
        )
        self.set_cache(cache_obj)
        self.set_stale_cache(cache_obj)
        return cache_obj

    async def refresh_dump(self) -> Optional[DumpCache]:
        """Regenera o dump se o cache fresco expirou. Uma geração por vez."""
        if self.get_cache():
            return None
        settings = download_items_cache_settings
        if not self.redis.set(
            settings.lock_key, "1", nx=True, ex=settings.lock_ttl_seconds
        ):
            return None
        try:
            return await self._generate_dump()
        except Exception:
            logger.exception("download items refresh failed")
            return None
        finally:
            self.redis.delete(settings.lock_key)

    async def get_or_create_dump(self) -> DumpCache:
        if not download_items_store_settings.enabled:
            raise RuntimeError(
                "Download items store not enabled. Please configure the save_url in the settings download_items_store_settings."
            )
        cached = self.get_cache()
        if cached:
            return cached
        stale = self.get_cache(download_items_cache_settings.stale_key)
        if stale:
            task = asyncio.create_task(self.refresh_dump())
            _background_tasks.add(task)
            task.add_done_callback(_background_tasks.discard)
            return stale
        # primeira geração (sem cópia velha disponível)
        return await self._generate_dump()
