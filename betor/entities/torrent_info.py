from datetime import datetime
from typing import List, Optional, TypedDict


class TorrentInfo(TypedDict):
    torrent_name: Optional[str]
    torrent_files: Optional[List[str]]
    torrent_size: Optional[int]
    torrent_num_peers: Optional[int]
    torrent_num_seeds: Optional[int]
    torrent_stats_download_url: Optional[str]
    download_path: Optional[str]
    torrent_stats_synced_at: Optional[datetime]
