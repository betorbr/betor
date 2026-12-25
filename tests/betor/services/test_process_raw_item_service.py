from unittest import mock

import motor.motor_asyncio
import pytest
import redis
from faker import Faker

from betor.entities import BaseItem, Item, Job, RawItem
from betor.enums import ItemType
from betor.repositories import ItemsRepository, RawItemsRepository
from betor.services import DeterminesIMDbTMDBIdsService, ProcessRawItemService

MAGNET_LINK_1 = "magnet:?xt=urn:btih:dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c&dn=Big+Buck+Bunny&tr=udp%3A%2F%2Fexplodie.org%3A6969&tr=udp%3A%2F%2Ftracker.coppersurfer.tk%3A6969&tr=udp%3A%2F%2Ftracker.empire-js.us%3A1337&tr=udp%3A%2F%2Ftracker.leechers-paradise.org%3A6969&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337&tr=wss%3A%2F%2Ftracker.btorrent.xyz&tr=wss%3A%2F%2Ftracker.fastcast.nz&tr=wss%3A%2F%2Ftracker.openwebtorrent.com&ws=https%3A%2F%2Fwebtorrent.io%2Ftorrents%2F&xs=https%3A%2F%2Fwebtorrent.io%2Ftorrents%2Fbig-buck-bunny.torrent"


@pytest.fixture
def mongodb_client_mock():
    return mock.AsyncMock(spec=motor.motor_asyncio.AsyncIOMotorClient)


@pytest.fixture
def redis_client_mock():
    return mock.MagicMock(spec=redis.Redis)


@pytest.fixture
def process_raw_item_service(mongodb_client_mock, redis_client_mock):
    with (
        mock.patch(
            "betor.services.process_raw_item_service.RawItemsRepository",
            new_callable=mock.MagicMock,
            spec=RawItemsRepository,
        ),
        mock.patch(
            "betor.services.process_raw_item_service.ItemsRepository",
            new_callable=mock.MagicMock,
            spec=ItemsRepository,
        ),
        mock.patch(
            "betor.services.process_raw_item_service.DeterminesIMDbTMDBIdsService",
            new_callable=mock.MagicMock,
            spec=DeterminesIMDbTMDBIdsService,
        ),
    ):
        yield ProcessRawItemService(mongodb_client_mock, redis_client_mock)


class TestProcess:
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "magnet_uris": [
                    "magnet:?xt=urn:btih:abcf1eaa3eb970de111e83be6cdd57260c1664ec"
                ]
            }
        ],
        indirect=["raw_item"],
    )
    @pytest.mark.asyncio
    async def test_ok(
        self,
        raw_item: RawItem,
        fake: Faker,
        process_raw_item_service: ProcessRawItemService,
    ):
        imdb_id = fake.numerify("tt########")
        tmdb_id = "12345678"
        process_raw_item_service.raw_items_repository.get.return_value = raw_item  # type: ignore[attr-defined]
        process_raw_item_service.determines_imdb_tmdb_ids_service.determines.return_value = tuple(  # type: ignore[attr-defined]
            [
                imdb_id,
                2.0,
                tmdb_id,
                1.0,
                ItemType.movie,
            ]
        )
        with mock.patch.object(
            process_raw_item_service,
            "process_raw_item_magnet_uri",
            new_callable=mock.AsyncMock,
            return_value={"id": None},
        ):
            assert await process_raw_item_service.process(
                raw_item["provider_slug"], raw_item["provider_url"]
            ) == {
                "base_item": {
                    "provider_slug": raw_item["provider_slug"],
                    "provider_url": raw_item["provider_url"],
                    "imdb_id": imdb_id,
                    "imdb_score_value": 2.0,
                    "tmdb_id": tmdb_id,
                    "tmdb_score_value": 1.0,
                    "item_type": ItemType.movie,
                },
                "items": [{"id": None}],
            }

    @pytest.mark.parametrize("raw_item", [{}], indirect=["raw_item"])
    @pytest.mark.asyncio
    async def test_none_ids(
        self,
        raw_item: RawItem,
        fake: Faker,
        process_raw_item_service: ProcessRawItemService,
    ):
        process_raw_item_service.raw_items_repository.get.return_value = raw_item  # type: ignore[attr-defined]
        process_raw_item_service.determines_imdb_tmdb_ids_service.determines.return_value = tuple(  # type: ignore[attr-defined]
            [
                None,
                None,
                None,
                None,
                None,
            ]
        )
        with mock.patch.object(
            process_raw_item_service,
            "process_raw_item_magnet_uri",
            new_callable=mock.AsyncMock,
            return_value={"id": None},
        ) as process_raw_item_magnet_uri:
            assert await process_raw_item_service.process(
                raw_item["provider_slug"], raw_item["provider_url"]
            ) == {
                "base_item": {
                    "provider_slug": raw_item["provider_slug"],
                    "provider_url": raw_item["provider_url"],
                    "imdb_id": None,
                    "imdb_score_value": None,
                    "tmdb_id": None,
                    "tmdb_score_value": None,
                    "item_type": None,
                },
                "items": [],
            }
            process_raw_item_magnet_uri.assert_not_called()


class TestProcessRawItemMagnetURI:
    @pytest.mark.parametrize(
        "raw_item", [{"magnet_uris": [MAGNET_LINK_1]}], indirect=["raw_item"]
    )
    @pytest.mark.asyncio
    async def test_ok(
        self, raw_item: RawItem, process_raw_item_service: ProcessRawItemService
    ):
        base_item = BaseItem(
            provider_slug=raw_item["provider_slug"],
            provider_url=raw_item["provider_url"],
            imdb_id=None,
            imdb_score_value=None,
            tmdb_id=None,
            tmdb_score_value=None,
            item_type=None,
        )
        with (
            mock.patch.object(
                process_raw_item_service, "queue_sync_item_torrent_info"
            ) as queue_sync_item_torrent_info_mock,
            mock.patch.object(
                process_raw_item_service, "queue_update_item_languages_info"
            ) as queue_update_item_languages_info_mock,
            mock.patch.object(
                process_raw_item_service, "queue_update_item_episodes_info"
            ) as queue_update_item_episodes_info_mock,
        ):
            result = await process_raw_item_service.process_raw_item_magnet_uri(
                raw_item,
                base_item,
                MAGNET_LINK_1,
            )
        queue_sync_item_torrent_info_mock.assert_called_once()
        queue_update_item_languages_info_mock.assert_called_once()
        queue_update_item_episodes_info_mock.assert_called_once()
        assert result == process_raw_item_service.items_repository.get.return_value  # type: ignore[attr-defined]
        item = process_raw_item_service.items_repository.insert_or_update.call_args[0][  # type: ignore[attr-defined]
            0
        ]
        assert item
        assert item["magnet_uri"] == MAGNET_LINK_1
        assert item["magnet_xt"] == "urn:btih:dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c"
        assert item["magnet_dn"] == "Big Buck Bunny"

    @pytest.mark.parametrize(
        (
            "raw_item",
            "item",
        ),
        [
            (
                {"magnet_uris": [MAGNET_LINK_1]},
                {"torrent_name": None, "torrent_files": None, "torrent_size": None},
            ),
            (
                {"magnet_uris": [MAGNET_LINK_1]},
                {
                    "torrent_name": "Big Buck Bunny",
                    "torrent_files": ["bunny.mp4"],
                    "torrent_size": 1000,
                    "download_path": "dd8255.torrent",
                    "torrent_stats_download_url": "https://torrent-stats-s3.dgls.me/torrents/dd8255.torrent",
                },
            ),
        ],
        indirect=["raw_item", "item"],
    )
    @pytest.mark.asyncio
    async def test_queues_single_sync_per_magnet(
        self,
        raw_item: RawItem,
        item: Item,
        process_raw_item_service: ProcessRawItemService,
    ):
        process_raw_item_service.items_repository.get.return_value = item  # type: ignore[attr-defined]
        base_item = BaseItem(
            provider_slug=raw_item["provider_slug"],
            provider_url=raw_item["provider_url"],
            imdb_id=None,
            imdb_score_value=None,
            tmdb_id=None,
            tmdb_score_value=None,
            item_type=None,
        )
        with (
            mock.patch.object(
                process_raw_item_service, "queue_sync_item_torrent_info"
            ) as queue_sync_item_torrent_info_mock,
            mock.patch.object(
                process_raw_item_service, "queue_update_item_languages_info"
            ),
            mock.patch.object(
                process_raw_item_service, "queue_update_item_episodes_info"
            ),
        ):
            await process_raw_item_service.process_raw_item_magnet_uri(
                raw_item,
                base_item,
                MAGNET_LINK_1,
            )

        queue_sync_item_torrent_info_mock.assert_called_once()
        assert not hasattr(process_raw_item_service, "queue_update_item_torrent_info")
        assert not hasattr(
            process_raw_item_service, "queue_update_item_torrent_trackers_info"
        )

    @pytest.mark.asyncio
    async def test_records_job_monitor_with_sync_name(
        self,
        item: Item,
        process_raw_item_service: ProcessRawItemService,
    ):
        with (
            mock.patch(
                "betor.services.process_raw_item_service.celery_app.signature"
            ) as signature_mock,
            mock.patch.object(
                process_raw_item_service.job_monitor_repository, "add_job"
            ) as add_job_mock,
        ):
            signature_mock.return_value.delay.return_value.id = "task-id"
            job_index = process_raw_item_service.queue_sync_item_torrent_info(
                item, job_monitor_id="job-monitor"
            )

        add_job_mock.assert_called_once_with(
            "job-monitor",
            Job(type="celery-task", name="sync_item_torrent_info", id="task-id"),
            job_index=job_index,
        )
        signature_mock.assert_called_once_with("sync_item_torrent_info")
        assert signature_mock.return_value.delay.call_args.kwargs == {
            "job_monitor_id": "job-monitor",
            "job_index": job_index,
        }

    @pytest.mark.parametrize(
        "magnet_uri",
        [
            "https://example.com",
            "https://example.com?foo=bar",
            "magnet://example.com",
            "magnet:?foo=bar",
        ],
    )
    @pytest.mark.asyncio
    async def test_invalid_magnet_uri(
        self, process_raw_item_service: ProcessRawItemService, magnet_uri: str
    ):
        raw_item = mock.MagicMock(spec=RawItem)
        base_item = mock.MagicMock(spec=BaseItem)
        result = await process_raw_item_service.process_raw_item_magnet_uri(
            raw_item,
            base_item,
            magnet_uri,
        )
        assert result is None
