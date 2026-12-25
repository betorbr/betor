from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, model_validator

from betor.entities import Episode, TorrentFailure
from betor.enums import ItemType
from betor.settings import store_torrent_file_settings
from betor.types import Languages


class ItemSchema(BaseModel):
    id: Optional[str]
    provider_slug: str
    provider_url: str
    imdb_id: Optional[str]
    imdb_score_value: Optional[float]
    tmdb_id: Optional[str]
    tmdb_score_value: Optional[float]
    item_type: Optional[ItemType]
    magnet_uri: str
    magnet_xt: str
    magnet_dn: Optional[str]
    torrent_name: Optional[str]
    torrent_num_peers: Optional[int]
    torrent_num_seeds: Optional[int]
    torrent_files: Optional[List[str]]
    torrent_size: Optional[int]
    torrent_failure_history: List[TorrentFailure]
    torrent_failure_days: int
    torrent_is_dying: bool
    torrent_is_dead: bool
    download_path: Optional[str]
    download_url: Optional[str] = None
    torrent_stats_synced_at: Optional[datetime] = None
    languages: Languages
    episodes: List[Episode]
    seasons: List[int]
    inserted_at: Optional[datetime]
    updated_at: Optional[datetime]

    @model_validator(mode="before")
    @classmethod
    def fill_legacy_download_url(cls, data: Any) -> Any:
        if not isinstance(data, dict) or data.get("download_url"):
            return data
        download_path = data.get("download_path")
        public_download_base_url = store_torrent_file_settings.public_download_base_url
        if not download_path or not public_download_base_url:
            return data
        return {
            **data,
            "download_url": f"{public_download_base_url}/{download_path}",
        }
