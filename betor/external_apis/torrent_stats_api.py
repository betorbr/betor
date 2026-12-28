from typing import Dict, List, Optional, Tuple, TypedDict, Union, cast

import httpx

from betor.exceptions import TorrentStatsAPIError
from betor.settings import torrent_stats_settings
from betor.utils import normalize_info_hash

BETOR_USER_AGENT = "betor/2.0.0"


class TorrentStatsFile(TypedDict):
    path: str
    length: int


class TorrentStatsTrackerStats(TypedDict):
    tracker_url: str
    seeds: Optional[int]
    peers: Optional[int]
    updated_at: Optional[str]


class TorrentStatsTorrentDetail(TypedDict):
    info_hash: str
    name: Optional[str]
    total_size: Optional[int]
    download_url: Optional[str]
    files: Optional[List[TorrentStatsFile]]
    tracker_stats: List[TorrentStatsTrackerStats]


class TorrentStatsTask(TypedDict):
    task_id: str
    task_type: str
    status: str
    tracker_url: Optional[str]
    error_message: Optional[str]


class TorrentStatsAPI:
    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
    ):
        self.base_url = base_url or torrent_stats_settings.base_url
        self.timeout = timeout or torrent_stats_settings.timeout

    @property
    def headers(self) -> Dict[str, str]:
        return {"User-Agent": BETOR_USER_AGENT}

    @staticmethod
    def _hash_path(info_hash: str) -> str:
        return normalize_info_hash(info_hash) or info_hash.lower()

    async def get_torrent(
        self,
        info_hash: str,
        trackers: Optional[List[str]] = None,
        record_hit: bool = True,
    ) -> TorrentStatsTorrentDetail:
        url = f"{self.base_url.rstrip('/')}/torrents/{self._hash_path(info_hash)}"
        params: List[Tuple[str, Union[str, int, float, bool, None]]] = [
            ("record_hit", "true" if record_hit else "false")
        ]
        for tracker in trackers or []:
            params.append(("trackers", tracker))
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    url,
                    params=params,
                    headers=self.headers,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                return cast(TorrentStatsTorrentDetail, response.json())
            except (httpx.HTTPStatusError, httpx.RequestError) as e:
                raise TorrentStatsAPIError(
                    f"Error fetching torrent {info_hash} from torrent-stats"
                ) from e

    async def get_tasks(self, info_hash: str) -> List[TorrentStatsTask]:
        url = f"{self.base_url.rstrip('/')}/torrents/{self._hash_path(info_hash)}/tasks"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    url,
                    headers=self.headers,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                return cast(List[TorrentStatsTask], response.json())
            except (httpx.HTTPStatusError, httpx.RequestError) as e:
                raise TorrentStatsAPIError(
                    f"Error fetching torrent tasks {info_hash} from torrent-stats"
                ) from e
