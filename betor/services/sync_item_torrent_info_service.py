from datetime import UTC, datetime
from logging import getLogger
from typing import List, Literal, Optional, Tuple, TypedDict

import motor.motor_asyncio
import torf

from betor.celery.app import celery_app
from betor.entities import TorrentFailurePoint, TorrentInfo
from betor.exceptions import InvalidMagnetURI
from betor.external_apis.torrent_stats_api import (
    TorrentStatsAPI,
    TorrentStatsTask,
    TorrentStatsTorrentDetail,
    TorrentStatsTrackerStats,
)
from betor.repositories import ItemsRepository
from betor.settings import torrent_stats_settings
from betor.utils import extract_magnet_info_hash

logger = getLogger(__name__)

SYNC_FAILURE_POINT: TorrentFailurePoint = "sync_item_torrent_info"
SUPPORTED_TRACKER_SCHEMES = ("udp", "http", "https")
ACTIVE_TASK_STATUSES = ("pending", "claimed", "scraping")
TERMINAL_TASK_STATUS = "failed"
TORRENT_SCRAPE_TASK_TYPE = "scrape_torrent"


class TorrentSyncResult(TypedDict):
    status: Literal["complete", "pending", "failed", "invalid"]
    info_hash: str
    has_files: bool
    has_stats: bool


class SyncItemTorrentInfoService:
    def __init__(
        self,
        mongodb_client: motor.motor_asyncio.AsyncIOMotorClient,
        torrent_stats_api: Optional[TorrentStatsAPI] = None,
    ):
        self.items_repository = ItemsRepository(mongodb_client)
        self.torrent_stats_api = torrent_stats_api or TorrentStatsAPI()

    async def sync(self, magnet_uri: str) -> TorrentSyncResult:
        info_hash = extract_magnet_info_hash(magnet_uri)
        if not info_hash:
            logger.info(
                "Torrent stats sync",
                extra={"info_hash": None, "status": "invalid"},
            )
            raise InvalidMagnetURI(
                f"Could not extract torrent info hash from {magnet_uri}"
            )
        detail = await self.torrent_stats_api.get_torrent(
            info_hash,
            trackers=self.build_trackers(magnet_uri),
            record_hit=torrent_stats_settings.record_hit,
        )
        has_files = detail.get("files") is not None
        has_stats = bool(
            self.select_stats(detail.get("tracker_stats") or [])[0] is not None
        )
        if self.is_complete(detail):
            await self.persist_complete(magnet_uri, detail)
            logger.info(
                "Torrent stats sync",
                extra={"info_hash": info_hash, "status": "complete"},
            )
            return TorrentSyncResult(
                status="complete",
                info_hash=info_hash,
                has_files=True,
                has_stats=has_stats,
            )
        tasks = await self.torrent_stats_api.get_tasks(info_hash)
        status = self.determine_status(tasks)
        logger.info(
            "Torrent stats sync",
            extra={"info_hash": info_hash, "status": status},
        )
        return TorrentSyncResult(
            status=status,
            info_hash=info_hash,
            has_files=has_files,
            has_stats=has_stats,
        )

    async def record_failure(self, magnet_uri: str) -> None:
        info_hash = extract_magnet_info_hash(magnet_uri)
        await self.items_repository.record_torrent_failure(
            magnet_uri,
            {
                "occurred_at": datetime.now(UTC),
                "failure_point": SYNC_FAILURE_POINT,
            },
        )
        logger.warning(
            "Torrent metadata is not available",
            extra={
                "info_hash": info_hash,
                "status": "failed",
                "failure_point": SYNC_FAILURE_POINT,
            },
        )

    @staticmethod
    def is_complete(detail: TorrentStatsTorrentDetail) -> bool:
        return (
            detail.get("name") is not None
            and detail.get("total_size") is not None
            and detail.get("files") is not None
        )

    @staticmethod
    def determine_status(tasks: List[TorrentStatsTask]) -> Literal["pending", "failed"]:
        if any(task.get("status") in ACTIVE_TASK_STATUSES for task in tasks):
            return "pending"
        if any(
            task.get("task_type") == TORRENT_SCRAPE_TASK_TYPE
            and task.get("status") == TERMINAL_TASK_STATUS
            for task in tasks
        ):
            return "failed"
        return "pending"

    @staticmethod
    def select_stats(
        tracker_stats: List[TorrentStatsTrackerStats],
    ) -> Tuple[Optional[int], Optional[int]]:
        with_seeds = [stat for stat in tracker_stats if stat.get("seeds") is not None]
        if not with_seeds:
            return None, None
        best = max(
            with_seeds,
            key=lambda stat: (stat["seeds"] or 0, stat.get("peers") or 0),
        )
        return best["seeds"], best.get("peers")

    @staticmethod
    def build_trackers(magnet_uri: str) -> List[str]:
        if not torrent_stats_settings.send_magnet_trackers:
            return []
        try:
            magnet = torf.Magnet.from_string(magnet_uri)
        except torf.MagnetError:
            return []
        trackers: List[str] = []
        for tracker_url in magnet.tr:
            scheme = tracker_url.split(":", 1)[0].lower()
            if scheme not in SUPPORTED_TRACKER_SCHEMES:
                continue
            if tracker_url in trackers:
                continue
            trackers.append(tracker_url)
        max_trackers = torrent_stats_settings.max_trackers
        if max_trackers is not None:
            trackers = trackers[:max_trackers]
        return trackers

    def map_torrent_info(self, detail: TorrentStatsTorrentDetail) -> TorrentInfo:
        seeds, peers = self.select_stats(detail.get("tracker_stats") or [])
        return TorrentInfo(
            torrent_name=detail.get("name"),
            torrent_files=[file["path"] for file in detail.get("files") or []],
            torrent_size=detail.get("total_size"),
            torrent_num_peers=peers,
            torrent_num_seeds=seeds,
            torrent_stats_download_url=detail.get("download_url"),
            download_path=None,
            torrent_stats_synced_at=datetime.now(UTC).replace(tzinfo=None),
        )

    async def persist_complete(
        self, magnet_uri: str, detail: TorrentStatsTorrentDetail
    ) -> TorrentInfo:
        torrent_info = self.map_torrent_info(detail)
        payload = {
            field: value for field, value in torrent_info.items() if value is not None
        }
        await self.items_repository.update_torrent_info(magnet_uri, payload)
        await self.items_repository.maintain_torrent_health(
            magnet_uri, clear_failures=True
        )
        items = await self.items_repository.get_all_by_magnet_uri(magnet_uri)
        for item in items:
            celery_app.signature("update_item_languages_info").delay(item["id"])
        celery_app.signature("update_item_episodes_info").delay(
            magnet_uri=magnet_uri, torrent_info=torrent_info
        )
        return torrent_info
