from types import SimpleNamespace
from unittest import mock

import pytest
from celery.exceptions import Retry  # type: ignore[import-untyped]

from betor.celery import tasks
from betor.celery.app import celery_app
from betor.exceptions import TorrentMetadataNotAvailable, TorrentStatsAPIError
from betor.settings import torrent_stats_settings

MAGNET_URI = "magnet:?xt=urn:btih:dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c&dn=x"
COMPLETE_RESULT = {
    "status": "complete",
    "info_hash": "dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c",
    "has_files": True,
    "has_stats": True,
}


class FakeTask:
    def __init__(self, retries: int = 0, max_retries: int = 9):
        self.request = SimpleNamespace(retries=retries)
        self.max_retries = max_retries

    def retry(self, countdown=None, **kwargs):
        raise Retry(when=countdown)


def build_service(sync_result=None, sync_side_effect=None) -> mock.MagicMock:
    service = mock.MagicMock()
    service.sync = mock.AsyncMock(
        return_value=sync_result, side_effect=sync_side_effect
    )
    service.record_failure = mock.AsyncMock()
    return service


def call_task(fake_task: FakeTask, service: mock.MagicMock):
    with (
        mock.patch.object(tasks, "get_mongodb_client", return_value=mock.MagicMock()),
        mock.patch.object(tasks, "SyncItemTorrentInfoService", return_value=service),
    ):
        return tasks._sync_item_torrent_info(fake_task, MAGNET_URI)


def test_pending_retries_with_30s_countdown():
    service = build_service({"status": "pending"})

    with pytest.raises(Retry) as retry_error:
        call_task(FakeTask(retries=0), service)

    assert retry_error.value.when == 30
    assert torrent_stats_settings.sync_retry_delay_seconds == 30
    service.sync.assert_awaited_once_with(MAGNET_URI)
    service.record_failure.assert_not_awaited()


def test_pending_executes_ten_attempts():
    assert torrent_stats_settings.sync_max_attempts == 10
    assert tasks.sync_item_torrent_info.max_retries == 9

    retries_made = 0
    for retries in range(9):
        service = build_service({"status": "pending"})
        with pytest.raises(Retry):
            call_task(FakeTask(retries=retries), service)
        retries_made += 1

    service = build_service({"status": "pending"})
    with pytest.raises(TorrentMetadataNotAvailable):
        call_task(FakeTask(retries=9), service)

    assert retries_made == 9
    assert retries_made + 1 == torrent_stats_settings.sync_max_attempts


def test_terminal_failure_ends_as_failure():
    service = build_service({"status": "failed"})

    with pytest.raises(TorrentMetadataNotAvailable):
        call_task(FakeTask(retries=9), service)

    service.record_failure.assert_awaited_once_with(MAGNET_URI)


def test_exhausted_while_pending_ends_as_failure():
    service = build_service({"status": "pending"})

    with pytest.raises(TorrentMetadataNotAvailable):
        call_task(FakeTask(retries=9), service)

    service.record_failure.assert_not_awaited()


def test_http_error_retries_the_task():
    service = build_service(sync_side_effect=TorrentStatsAPIError("boom"))

    assert TorrentStatsAPIError in tasks.sync_item_torrent_info.autoretry_for
    assert tasks.sync_item_torrent_info.default_retry_delay == 30
    with pytest.raises(TorrentStatsAPIError):
        call_task(FakeTask(retries=0), service)


def test_task_returns_sync_result():
    service = build_service(COMPLETE_RESULT)

    result = call_task(FakeTask(retries=0), service)

    assert result == COMPLETE_RESULT
    assert set(result) == {"status", "info_hash", "has_files", "has_stats"}


def test_after_return_records_result_in_job_monitor():
    redis_client = mock.MagicMock()
    add_job_results_service = mock.MagicMock()

    with (
        mock.patch.object(tasks, "get_redis_client", return_value=redis_client),
        mock.patch.object(
            tasks, "AddJobResultsService", return_value=add_job_results_service
        ),
    ):
        tasks.sync_item_torrent_info.after_return(
            "SUCCESS",
            COMPLETE_RESULT,
            "task-id",
            (),
            {"job_monitor_id": "job-monitor", "job_index": "job-index"},
            None,
        )
        tasks.sync_item_torrent_info.after_return(
            "RETRY",
            COMPLETE_RESULT,
            "task-id",
            (),
            {"job_monitor_id": "job-monitor", "job_index": "job-index"},
            None,
        )

    add_job_results_service.add.assert_called_once_with(
        "job-monitor", "job-index", COMPLETE_RESULT
    )


def test_task_is_routed_to_items_queue():
    assert celery_app.conf.task_routes["sync_item_torrent_info"] == {"queue": "items"}
    assert not any(
        route["queue"] == "torrents" for route in celery_app.conf.task_routes.values()
    )


def test_task_queues_only_items():
    assert [queue.name for queue in celery_app.conf.task_queues] == ["items"]
