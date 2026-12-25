import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Dict, Generator, List
from unittest import mock

import pytest

from betor.exceptions import InvalidMagnetURI, TorrentStatsAPIError
from betor.external_apis.torrent_stats_api import TorrentStatsAPI
from betor.repositories import ItemsRepository
from betor.services.sync_item_torrent_info_service import (
    SYNC_FAILURE_POINT,
    SyncItemTorrentInfoService,
)

INFO_HASH = "dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c"
MAGNET_URI = f"magnet:?xt=urn:btih:{INFO_HASH}&dn=Big+Buck+Bunny"
DOWNLOAD_URL = "https://torrent-stats-s3.dgls.me/torrents/dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c.torrent"
FULL_PATH = "Big Buck Bunny (2008) [1080p]/Big.Buck.Bunny.1080p.mp4"


def build_detail(**overrides: Any) -> Dict[str, Any]:
    detail: Dict[str, Any] = {
        "info_hash": INFO_HASH,
        "name": "Big Buck Bunny (2008) [1080p]",
        "total_size": 1065504654,
        "download_url": DOWNLOAD_URL,
        "files": [{"path": FULL_PATH, "length": 1065256644}],
        "tracker_stats": [
            {"tracker_url": "udp://a", "seeds": 103, "peers": 16, "updated_at": None},
            {"tracker_url": "udp://b", "seeds": 186, "peers": 20, "updated_at": None},
            {
                "tracker_url": "udp://c",
                "seeds": None,
                "peers": None,
                "updated_at": None,
            },
        ],
    }
    detail.update(overrides)
    return detail


def build_task(task_type: str, status: str) -> Dict[str, Any]:
    return {
        "task_id": f"task-{task_type}-{status}",
        "task_type": task_type,
        "status": status,
        "tracker_url": None,
        "error_message": None,
    }


@pytest.fixture(autouse=True)
def celery_signature() -> Generator[mock.MagicMock, None, None]:
    with mock.patch(
        "betor.services.sync_item_torrent_info_service.celery_app.signature"
    ) as signature_mock:
        yield signature_mock


@pytest.fixture
def items_repository() -> mock.MagicMock:
    repository = mock.MagicMock(spec=ItemsRepository)
    repository.update_torrent_info = mock.AsyncMock()
    repository.maintain_torrent_health = mock.AsyncMock()
    repository.record_torrent_failure = mock.AsyncMock()
    repository.get_all_by_magnet_uri = mock.AsyncMock(
        return_value=[{"id": "item-1"}, {"id": "item-2"}]
    )
    return repository


@pytest.fixture
def torrent_stats_api() -> mock.MagicMock:
    api = mock.MagicMock(spec=TorrentStatsAPI)
    api.get_torrent = mock.AsyncMock(return_value=build_detail())
    api.get_tasks = mock.AsyncMock(
        return_value=[build_task("scrape_torrent", "completed")]
    )
    return api


@pytest.fixture
def service(
    items_repository: mock.MagicMock, torrent_stats_api: mock.MagicMock
) -> SyncItemTorrentInfoService:
    sync_service = SyncItemTorrentInfoService(mock.MagicMock())
    sync_service.items_repository = items_repository
    sync_service.torrent_stats_api = torrent_stats_api
    return sync_service


def persisted(items_repository: mock.MagicMock) -> Dict[str, Any]:
    return items_repository.update_torrent_info.call_args.args[1]


class TestSyncComplete:
    @pytest.mark.asyncio
    async def test_complete_persists_every_mapped_field(
        self, service: SyncItemTorrentInfoService, items_repository: mock.MagicMock
    ):
        result = await service.sync(MAGNET_URI)

        assert result["status"] == "complete"
        assert items_repository.update_torrent_info.call_args.args[0] == MAGNET_URI
        payload = persisted(items_repository)
        assert payload["torrent_name"] == "Big Buck Bunny (2008) [1080p]"
        assert payload["torrent_size"] == 1065504654
        assert payload["torrent_files"] == [FULL_PATH]
        assert payload["torrent_stats_download_url"] == DOWNLOAD_URL

    @pytest.mark.parametrize(
        ("tracker_stats", "expected"),
        [
            (
                [(103, 16), (186, 20), (None, None)],
                (186, 20),
            ),
            (
                [(186, 20), (186, 31)],
                (186, 31),
            ),
        ],
    )
    @pytest.mark.asyncio
    async def test_best_tracker_by_seeds_uses_its_peers(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
        tracker_stats: List[Any],
        expected: Any,
    ):
        torrent_stats_api.get_torrent.return_value = build_detail(
            tracker_stats=[
                {
                    "tracker_url": f"udp://tracker{i}",
                    "seeds": seeds,
                    "peers": peers,
                    "updated_at": None,
                }
                for i, (seeds, peers) in enumerate(tracker_stats)
            ]
        )

        await service.sync(MAGNET_URI)

        payload = persisted(items_repository)
        assert (
            payload["torrent_num_seeds"],
            payload["torrent_num_peers"],
        ) == expected

    @pytest.mark.asyncio
    async def test_no_seeds_keeps_stored_counters(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        torrent_stats_api.get_torrent.return_value = build_detail(
            tracker_stats=[
                {
                    "tracker_url": "udp://a",
                    "seeds": None,
                    "peers": None,
                    "updated_at": None,
                },
                {
                    "tracker_url": "udp://b",
                    "seeds": None,
                    "peers": 4,
                    "updated_at": None,
                },
            ]
        )

        await service.sync(MAGNET_URI)

        payload = persisted(items_repository)
        assert "torrent_num_seeds" not in payload
        assert "torrent_num_peers" not in payload

    @pytest.mark.asyncio
    async def test_null_download_url_keeps_stored_value(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        torrent_stats_api.get_torrent.return_value = build_detail(download_url=None)

        await service.sync(MAGNET_URI)

        payload = persisted(items_repository)
        assert "torrent_stats_download_url" not in payload
        assert payload["torrent_name"] == "Big Buck Bunny (2008) [1080p]"

    @pytest.mark.asyncio
    async def test_synced_at_is_naive_utc(
        self, service: SyncItemTorrentInfoService, items_repository: mock.MagicMock
    ):
        before = datetime.now(UTC).replace(tzinfo=None)

        await service.sync(MAGNET_URI)

        synced_at = persisted(items_repository)["torrent_stats_synced_at"]
        assert synced_at.tzinfo is None
        assert before - timedelta(seconds=5) <= synced_at
        assert synced_at <= datetime.now(UTC).replace(tzinfo=None) + timedelta(
            seconds=5
        )

    @pytest.mark.asyncio
    async def test_complete_clears_health(
        self, service: SyncItemTorrentInfoService, items_repository: mock.MagicMock
    ):
        await service.sync(MAGNET_URI)

        items_repository.maintain_torrent_health.assert_awaited_once_with(
            MAGNET_URI, clear_failures=True
        )

    @pytest.mark.asyncio
    async def test_complete_queues_languages_per_item_and_episodes_once(
        self,
        service: SyncItemTorrentInfoService,
        celery_signature: mock.MagicMock,
    ):
        await service.sync(MAGNET_URI)
        signature_mock = celery_signature

        assert signature_mock.call_args_list == [
            mock.call("update_item_languages_info"),
            mock.call("update_item_languages_info"),
            mock.call("update_item_episodes_info"),
        ]
        languages_calls = signature_mock.return_value.delay.call_args_list[:2]
        assert [call.args[0] for call in languages_calls] == ["item-1", "item-2"]
        episodes_call = signature_mock.return_value.delay.call_args_list[2]
        assert episodes_call.kwargs["magnet_uri"] == MAGNET_URI
        assert episodes_call.kwargs["torrent_info"]["torrent_files"] == [FULL_PATH]

    @pytest.mark.asyncio
    async def test_unmapped_fields_are_ignored(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        torrent_stats_api.get_torrent.return_value = build_detail(
            storage_profile_key="s3",
            storage_params={"bucket": "torrent-stats"},
            total_hits=1,
            last_hit_at="2026-12-25T20:24:25.377014Z",
        )

        await service.sync(MAGNET_URI)

        payload = persisted(items_repository)
        assert set(payload) == {
            "torrent_name",
            "torrent_files",
            "torrent_size",
            "torrent_num_peers",
            "torrent_num_seeds",
            "torrent_stats_download_url",
            "torrent_stats_synced_at",
        }

    @pytest.mark.asyncio
    async def test_each_sync_writes_the_whole_field_set(
        self, service: SyncItemTorrentInfoService, items_repository: mock.MagicMock
    ):
        await service.sync(MAGNET_URI)
        first = dict(persisted(items_repository))
        await service.sync(MAGNET_URI)
        second = dict(persisted(items_repository))

        assert set(first) == set(second)
        first.pop("torrent_stats_synced_at")
        second.pop("torrent_stats_synced_at")
        assert first == second
        assert len(first) == 6


class TestSyncPendingAndFailed:
    @pytest.mark.asyncio
    async def test_incomplete_detail_consults_tasks_and_ignores_scrape_stats(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        complete_detail = build_detail()
        torrent_stats_api.get_torrent.return_value = complete_detail
        torrent_stats_api.get_tasks.return_value = [
            build_task("scrape_stats", "failed"),
            build_task("scrape_torrent", "completed"),
        ]
        result = await service.sync(MAGNET_URI)
        assert result["status"] == "complete"
        torrent_stats_api.get_tasks.assert_not_awaited()

        torrent_stats_api.get_torrent.return_value = build_detail(
            name=None, total_size=None, files=None
        )
        torrent_stats_api.get_tasks.return_value = [
            build_task("scrape_stats", "failed"),
            build_task("scrape_torrent", "completed"),
        ]

        result = await service.sync(MAGNET_URI)

        torrent_stats_api.get_tasks.assert_awaited_once_with(INFO_HASH)
        assert result["status"] == "pending"
        assert result["has_files"] is False
        assert result["has_stats"] is True
        items_repository.record_torrent_failure.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_exhausted_while_pending_records_no_failure(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        # the task has already retried sync_max_attempts times when this path is reached;
        # the service itself never records a failure for a pending snapshot
        torrent_stats_api.get_torrent.return_value = build_detail(
            name=None, total_size=None, files=None
        )
        torrent_stats_api.get_tasks.return_value = [
            build_task("scrape_torrent", "pending")
        ]

        result = await service.sync(MAGNET_URI)

        assert result["status"] == "pending"
        items_repository.record_torrent_failure.assert_not_awaited()
        items_repository.maintain_torrent_health.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_terminal_failure_records_one_event(
        self, service: SyncItemTorrentInfoService, items_repository: mock.MagicMock
    ):
        await service.record_failure(MAGNET_URI)

        items_repository.record_torrent_failure.assert_awaited_once()
        magnet_uri, failure = items_repository.record_torrent_failure.call_args.args
        assert magnet_uri == MAGNET_URI
        assert failure["failure_point"] == SYNC_FAILURE_POINT
        assert isinstance(failure["occurred_at"], datetime)

    @pytest.mark.asyncio
    async def test_invalid_magnet_raises_without_retry(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        with pytest.raises(InvalidMagnetURI):
            await service.sync("magnet:?xt=urn:btih:nao-hex&dn=x")

        torrent_stats_api.get_torrent.assert_not_awaited()
        torrent_stats_api.get_tasks.assert_not_awaited()
        items_repository.record_torrent_failure.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_http_error_raises_and_leaves_item_untouched(
        self,
        service: SyncItemTorrentInfoService,
        torrent_stats_api: mock.MagicMock,
        items_repository: mock.MagicMock,
    ):
        torrent_stats_api.get_torrent.side_effect = TorrentStatsAPIError("boom")

        with pytest.raises(TorrentStatsAPIError):
            await service.sync(MAGNET_URI)

        items_repository.update_torrent_info.assert_not_awaited()
        items_repository.maintain_torrent_health.assert_not_awaited()
        items_repository.record_torrent_failure.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_logs_info_hash_and_status(
        self, service: SyncItemTorrentInfoService, caplog: pytest.LogCaptureFixture
    ):
        with caplog.at_level(logging.INFO):
            await service.sync(MAGNET_URI)
            await service.record_failure(MAGNET_URI)
            with pytest.raises(InvalidMagnetURI):
                await service.sync("magnet:?xt=urn:btih:nao-hex&dn=x")

        sync_records = [
            record for record in caplog.records if record.status == "complete"
        ]
        assert len(sync_records) == 1
        assert sync_records[0].info_hash == INFO_HASH

        failure_records = [
            record for record in caplog.records if record.status == "failed"
        ]
        assert len(failure_records) == 1
        assert failure_records[0].failure_point == SYNC_FAILURE_POINT
        assert failure_records[0].info_hash == INFO_HASH

        invalid_records = [
            record for record in caplog.records if record.status == "invalid"
        ]
        assert len(invalid_records) == 1
        assert invalid_records[0].info_hash is None
