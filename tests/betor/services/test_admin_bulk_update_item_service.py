import asyncio
from unittest import mock

import motor.motor_asyncio
import pytest

from betor.celery import tasks
from betor.entities import Item
from betor.services import BulkUpdateItemsService
from betor.services.admin_bulk_update_item_service import AdminBulkUpdateItemService


@pytest.fixture
def mongodb_client_mock():
    """Mock MongoDB AsyncIO client."""
    return mock.AsyncMock(spec=motor.motor_asyncio.AsyncIOMotorClient)


@pytest.fixture
def admin_bulk_update_item_service(
    mongodb_client_mock: motor.motor_asyncio.AsyncIOMotorClient,
) -> AdminBulkUpdateItemService:
    """Create an instance with mocked repositories."""
    service = AdminBulkUpdateItemService(mongodb_client_mock)
    service.items_repository = mock.AsyncMock()
    return service


class TestAdminBulkUpdateItemServiceProcess:
    """Test AdminBulkUpdateItemService.process"""

    @pytest.mark.asyncio
    async def test_unknown_item_raises_and_queues_nothing(
        self, admin_bulk_update_item_service: AdminBulkUpdateItemService
    ):
        admin_bulk_update_item_service.items_repository.get_by_id.return_value = None
        item_id = "507f1f77bcf86cd799439011"

        with (
            mock.patch(
                "betor.services.admin_bulk_update_item_service.celery_app.signature"
            ) as signature_mock,
            pytest.raises(ValueError, match="Item not found"),
        ):
            await admin_bulk_update_item_service.process(item_id)

        signature_mock.assert_not_called()

    @pytest.mark.asyncio
    async def test_missing_magnet_uri_raises_and_queues_nothing(
        self, admin_bulk_update_item_service: AdminBulkUpdateItemService, item: Item
    ):
        item_without_magnet = {**item, "magnet_uri": None}
        admin_bulk_update_item_service.items_repository.get_by_id.return_value = (
            item_without_magnet
        )
        item_id = "507f1f77bcf86cd799439011"

        with (
            mock.patch(
                "betor.services.admin_bulk_update_item_service.celery_app.signature"
            ) as signature_mock,
            pytest.raises(ValueError, match="Item has no magnet_uri"),
        ):
            await admin_bulk_update_item_service.process(item_id)

        signature_mock.assert_not_called()

    @pytest.mark.parametrize(
        "item",
        [
            {"download_path": "some.torrent"},
            {"download_path": None},
        ],
        indirect=["item"],
    )
    @pytest.mark.asyncio
    async def test_always_queues_one_sync_without_old_tasks(
        self,
        admin_bulk_update_item_service: AdminBulkUpdateItemService,
        item: Item,
    ):
        admin_bulk_update_item_service.items_repository.get_by_id.return_value = item
        item_id = "507f1f77bcf86cd799439011"

        with mock.patch(
            "betor.services.admin_bulk_update_item_service.celery_app.signature"
        ) as signature_mock:
            signature_mock.return_value.delay.return_value.id = "sync-task-id"
            result = await admin_bulk_update_item_service.process(item_id)

        assert result["queued_tasks"] == [
            {"task": "sync_item_torrent_info", "task_id": "sync-task-id"}
        ]
        signature_mock.assert_called_once_with("sync_item_torrent_info")
        called_names = [call.args[0] for call in signature_mock.call_args_list]
        assert "update_item_torrent_info" not in called_names
        assert "update_item_torrent_trackers_info" not in called_names


class TestBulkUpdateDispatchesSync:
    def test_bulk_endpoint_dispatches_sync_per_item(self):
        mongodb_client = mock.MagicMock(spec=motor.motor_asyncio.AsyncIOMotorClient)
        bulk_update_items_service = BulkUpdateItemsService(mongodb_client)
        items = [
            {"_id": "507f1f77bcf86cd799439011", "magnet_uri": "magnet:?xt=urn:btih:a"},
            {"_id": "507f1f77bcf86cd799439012", "magnet_uri": "magnet:?xt=urn:btih:b"},
        ]
        cursor = mock.MagicMock()
        cursor.__aiter__.return_value = iter(items)
        collection = mock.MagicMock()
        collection.find.return_value.sort.return_value.limit.return_value = cursor
        collection.count_documents = mock.AsyncMock(side_effect=[0, 2])
        bulk_update_items_service.items_repository = mock.MagicMock()
        bulk_update_items_service.items_repository.collection = collection
        with mock.patch(
            "betor.services.bulk_update_items_service.celery_app.signature"
        ) as dispatch_mock:
            dispatch_mock.return_value.delay.return_value.id = "admin-task-id"
            response = asyncio.run(
                bulk_update_items_service.dispatch_maintenance_tasks(
                    limit=2, exclude_updated_within_days=0
                )
            )

        assert response.processed_count == 2

        with (
            mock.patch.object(
                tasks, "get_mongodb_client", return_value=mock.MagicMock()
            ),
            mock.patch(
                "betor.services.admin_bulk_update_item_service.celery_app.signature"
            ) as signature_mock,
        ):
            admin_service = AdminBulkUpdateItemService(mock.MagicMock())
            admin_service.items_repository = mock.AsyncMock()
            admin_service.items_repository.get_by_id = mock.AsyncMock(
                side_effect=lambda item_id: next(
                    {**item, "id": item_id}
                    for item in items
                    if str(item["_id"]) == item_id
                )
            )
            with mock.patch(
                "betor.services.admin_bulk_update_item_service.AdminBulkUpdateItemService",
                return_value=admin_service,
            ):
                for updated_item in response.updated_items:
                    tasks._admin_bulk_update_item(updated_item.item_id)

        assert signature_mock.call_count == 2
        assert [call.args[0] for call in signature_mock.call_args_list] == [
            "sync_item_torrent_info",
            "sync_item_torrent_info",
        ]
        assert [
            call.args[0] for call in signature_mock.return_value.delay.call_args_list
        ] == ["magnet:?xt=urn:btih:a", "magnet:?xt=urn:btih:b"]
