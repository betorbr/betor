import re
from typing import Iterator, List, Optional, Set, Tuple

import motor.motor_asyncio

from betor.entities import Episode, EpisodesInfo, TorrentInfo
from betor.exceptions import ItemNotFound
from betor.repositories import ItemsRepository
from betor.utils import DETERMINES_EPISODES_REGEX, DETERMINES_SEASON_REGEX


class UpdateItemEpisodesInfoService:
    def __init__(self, mongodb_client: motor.motor_asyncio.AsyncIOMotorClient):
        self.items_repository = ItemsRepository(mongodb_client)

    async def update_item(self, item_id: str) -> EpisodesInfo:
        item = await self.items_repository.get_by_id(item_id)
        if not item:
            raise ItemNotFound()
        torrent_info = TorrentInfo(
            torrent_name=item.get("torrent_name"),
            torrent_files=item.get("torrent_files"),
            torrent_size=item.get("torrent_size"),
            torrent_num_peers=item.get("torrent_num_peers"),
            torrent_num_seeds=item.get("torrent_num_seeds"),
            torrent_stats_download_url=item.get("torrent_stats_download_url"),
            download_path=item.get("download_path"),
            torrent_stats_synced_at=item.get("torrent_stats_synced_at"),
        )
        episodes = self.determines_episodes(torrent_info)
        seasons = self.determines_seasons(
            item.get("torrent_name") or item.get("magnet_dn"),
            episodes,
        )
        episodes_info = EpisodesInfo(episodes=episodes, seasons=seasons)
        assert item["id"]
        await self.items_repository.update_item_episodes_info(item["id"], episodes_info)
        return episodes_info

    async def update_magnet_uri(
        self, magnet_uri: str, torrent_info: TorrentInfo
    ) -> EpisodesInfo:
        episodes = self.determines_episodes(torrent_info)
        seasons = self.determines_seasons(torrent_info["torrent_name"], episodes)
        episodes_info = EpisodesInfo(episodes=episodes, seasons=seasons)
        await self.items_repository.update_episodes_info(magnet_uri, episodes_info)
        return episodes_info

    def determines_episodes(self, torrent_info: TorrentInfo) -> List[Episode]:
        if not torrent_info["torrent_files"]:
            return []
        episodes: List[Episode] = []
        seen: Set[Tuple[int, int]] = set()
        for f in torrent_info["torrent_files"]:
            for episode in self.determines_episodes_from_file(f):
                key = (episode["season"], episode["episode"])
                if key in seen:
                    continue
                seen.add(key)
                episodes.append(episode)
        return episodes

    def determines_episodes_from_file(self, torrent_file: str) -> Iterator[Episode]:
        """
        Yields the episodes described by a single torrent file path.

        The same episode is usually described more than once: the torrent
        directory name repeats the release name (and so its episode range) for
        every file inside it, and files that only carry the release name (sidecar
        files) repeat it again. Deduplication is the caller's responsibility.
        """
        for result in DETERMINES_EPISODES_REGEX.finditer(torrent_file):
            season = int(result.group("season"))
            start_episode = int(result.group("episode"))
            suffix = torrent_file[result.end() :]  # noqa: E203
            parsed_episodes = [start_episode]
            pos = 0
            while pos < len(suffix):
                match = re.match(
                    r"(?i)^([-_]+E?|E)(?P<episode>\d{1,2})(?!\d)", suffix[pos:]
                )
                if not match:
                    break
                parsed_episodes.append(int(match.group("episode")))
                pos += match.end()

            episode_numbers = range(min(parsed_episodes), max(parsed_episodes) + 1)
            for episode_number in episode_numbers:
                yield Episode(season=season, episode=episode_number)

    def determines_seasons(
        self,
        torrent_name: Optional[str] = None,
        episodes: Optional[List[Episode]] = None,
    ) -> List[int]:
        seasons = []
        if torrent_name:
            result = DETERMINES_SEASON_REGEX.search(torrent_name)
            if result:
                seasons.append(int(result.group("season")))
        if not episodes:
            return seasons
        for e in episodes:
            if e["season"] in seasons:
                continue
            seasons.append(e["season"])
        return seasons
