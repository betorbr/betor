from typing import Any, Dict

import motor.motor_asyncio

from betor.celery.app import celery_app
from betor.repositories.items_repository import ItemsRepository


class AdminBulkUpdateItemService:
    """
    Admin service to queue maintenance tasks for a single item during bulk updates.

    Always queues one sync_item_torrent_info per item: the sync refreshes the
    torrent-stats snapshot (metadata, download_url and seeds/peers).
    """

    def __init__(self, mongodb_client: motor.motor_asyncio.AsyncIOMotorClient):
        self.items_repository = ItemsRepository(mongodb_client)
        self.mongodb_client = mongodb_client

    async def process(self, item_id: str) -> Dict[str, Any]:
        """
        Queue the torrent sync for a single item.

        Args:
            item_id: ObjectId of the item as string

        Returns:
            Dict with item_id, magnet_uri, and the queued task ids

        Raises:
            ValueError: If item not found or magnet_uri is missing
        """
        item = await self.items_repository.get_by_id(item_id)
        if not item:
            raise ValueError(f"Item not found: {item_id}")

        magnet_uri = item.get("magnet_uri")
        if not magnet_uri:
            raise ValueError(f"Item has no magnet_uri: {item_id}")

        result = celery_app.signature("sync_item_torrent_info").delay(magnet_uri)

        return {
            "item_id": item_id,
            "magnet_uri": magnet_uri,
            "queued_tasks": [{"task": "sync_item_torrent_info", "task_id": result.id}],
        }
