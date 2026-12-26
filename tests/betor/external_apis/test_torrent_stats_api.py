from typing import Any, Dict
from unittest import mock
from urllib.parse import quote

import httpx
import pytest

from betor.exceptions import TorrentStatsAPIError
from betor.external_apis.torrent_stats_api import BETOR_USER_AGENT, TorrentStatsAPI
from betor.services.sync_item_torrent_info_service import SyncItemTorrentInfoService

INFO_HASH = "dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c"
MAGNET_URI = f"magnet:?xt=urn:btih:{INFO_HASH}&dn=Big+Buck+Bunny"
MAGNET_WITH_TRACKER = (
    f"{MAGNET_URI}&tr=udp%3A%2F%2Fexplodie.org%3A6969"
    "&tr=wss%3A%2F%2Ftracker.btorrent.xyz"
)
DETAIL: Dict[str, Any] = {
    "info_hash": INFO_HASH,
    "name": "Big Buck Bunny",
    "total_size": 1000,
    "download_url": "https://torrent-stats-s3.dgls.me/torrents/dd8255.torrent",
    "files": [{"path": "Big Buck Bunny/bunny.mp4", "length": 1000}],
    "tracker_stats": [
        {"tracker_url": "udp://a", "seeds": 10, "peers": 2, "updated_at": None}
    ],
}


def build_response(payload: Any, status_code: int = 200) -> httpx.Response:
    request = httpx.Request("GET", "https://torrent-stats.test/torrents/x")
    return httpx.Response(status_code, json=payload, request=request)


def build_torrent_stats_api() -> TorrentStatsAPI:
    return TorrentStatsAPI(base_url="https://torrent-stats.test", timeout=5)


def trackers_of(params) -> list:
    return [value for key, value in params if key == "trackers"]


class TestGetTorrent:
    @pytest.mark.asyncio
    async def test_user_agent_identifies_betor(self):
        api = build_torrent_stats_api()
        with mock.patch(
            "httpx.AsyncClient.get", return_value=build_response(DETAIL)
        ) as get_mock:
            await api.get_torrent(INFO_HASH)
            await api.get_tasks(INFO_HASH)

        assert get_mock.call_args_list[0].kwargs["headers"] == {
            "User-Agent": BETOR_USER_AGENT
        }
        assert get_mock.call_args_list[1].kwargs["headers"] == {
            "User-Agent": BETOR_USER_AGENT
        }
        assert BETOR_USER_AGENT == "betor/2.0.0"

    @pytest.mark.parametrize(
        "info_hash",
        [
            "3WBFL3G4PSSV7MF37AJSHWDQMLNR63I4",
            "DD8255ECDC7CA55FB0BBF81323D87062DB1F6D1C",
            INFO_HASH,
        ],
    )
    @pytest.mark.asyncio
    async def test_hash_is_normalized_to_lowercase_hex(self, info_hash: str):
        api = build_torrent_stats_api()
        with mock.patch(
            "httpx.AsyncClient.get", return_value=build_response(DETAIL)
        ) as get_mock:
            await api.get_torrent(info_hash)

        assert (
            get_mock.call_args.args[0]
            == f"https://torrent-stats.test/torrents/{INFO_HASH}"
        )

    @pytest.mark.asyncio
    async def test_record_hit_is_always_true(self):
        api = build_torrent_stats_api()
        with mock.patch(
            "httpx.AsyncClient.get", return_value=build_response(DETAIL)
        ) as get_mock:
            await api.get_torrent(INFO_HASH)
            await api.get_torrent(INFO_HASH, record_hit=False)

        assert ("record_hit", "true") in get_mock.call_args_list[0].kwargs["params"]
        assert ("record_hit", "false") in get_mock.call_args_list[1].kwargs["params"]

    @pytest.mark.parametrize("status_code", [404, 500, 503])
    @pytest.mark.asyncio
    async def test_http_error_raises_api_error(self, status_code: int):
        api = build_torrent_stats_api()
        with mock.patch(
            "httpx.AsyncClient.get",
            return_value=build_response({}, status_code=status_code),
        ):
            with pytest.raises(TorrentStatsAPIError):
                await api.get_torrent(INFO_HASH)

    @pytest.mark.asyncio
    async def test_timeout_raises_api_error(self):
        api = build_torrent_stats_api()
        with mock.patch(
            "httpx.AsyncClient.get",
            side_effect=httpx.ConnectTimeout("timed out"),
        ):
            with pytest.raises(TorrentStatsAPIError):
                await api.get_torrent(INFO_HASH)

    @pytest.mark.asyncio
    async def test_tasks_http_error_raises_api_error(self):
        api = build_torrent_stats_api()
        with mock.patch(
            "httpx.AsyncClient.get",
            return_value=build_response({}, status_code=503),
        ):
            with pytest.raises(TorrentStatsAPIError):
                await api.get_tasks(INFO_HASH)


class TestTrackers:
    @pytest.mark.asyncio
    async def test_trackers_are_filtered_and_deduplicated(self):
        api = build_torrent_stats_api()
        magnet_trackers = [
            "udp://open.stealth.si:80/announce",
            "wss://tracker.btorrent.xyz",
            "udp://tracker.opentrackr.org:1337",
            "ws://tracker.example.com",
            "http://ipv4announce.sktorrent.eu:6969/announce",
            "udp://open.stealth.si:80/announce",
            "udp://zer0day.ch:1337/announce",
            "http://tracker.example.net/announce",
            "https://tracker.example.org/announce",
            "udp://tracker.torrent.eu.org:451/announce",
            "wss://tracker.fastcast.nz",
            "udp://evan.im:6969/announce",
            "https://tracker.example.info/announce",
        ]
        magnet_uri = f"{MAGNET_URI}" + "".join(
            f"&tr={quote(tracker)}" for tracker in magnet_trackers
        )

        with mock.patch(
            "betor.services.sync_item_torrent_info_service.torrent_stats_settings",
            mock.Mock(send_magnet_trackers=True, max_trackers=None),
        ):
            built = SyncItemTorrentInfoService.build_trackers(magnet_uri)

        assert built == [
            "udp://open.stealth.si:80/announce",
            "udp://tracker.opentrackr.org:1337",
            "http://ipv4announce.sktorrent.eu:6969/announce",
            "udp://zer0day.ch:1337/announce",
            "http://tracker.example.net/announce",
            "https://tracker.example.org/announce",
            "udp://tracker.torrent.eu.org:451/announce",
            "udp://evan.im:6969/announce",
            "https://tracker.example.info/announce",
        ]

        with mock.patch(
            "httpx.AsyncClient.get", return_value=build_response(DETAIL)
        ) as get_mock:
            await api.get_torrent(INFO_HASH, trackers=built)

        assert len(trackers_of(get_mock.call_args.kwargs["params"])) == 9

    @pytest.mark.asyncio
    async def test_max_trackers_caps_the_query(self):
        api = build_torrent_stats_api()
        magnet_trackers = [
            f"udp://tracker{i}.example.com:80/announce" for i in range(25)
        ]
        magnet_uri = f"{MAGNET_URI}" + "".join(
            f"&tr={quote(tracker)}" for tracker in magnet_trackers
        )

        with mock.patch(
            "betor.services.sync_item_torrent_info_service.torrent_stats_settings",
            mock.Mock(send_magnet_trackers=True, max_trackers=10),
        ):
            built = SyncItemTorrentInfoService.build_trackers(magnet_uri)

        with mock.patch(
            "httpx.AsyncClient.get", return_value=build_response(DETAIL)
        ) as get_mock:
            await api.get_torrent(INFO_HASH, trackers=built)

        sent = trackers_of(get_mock.call_args.kwargs["params"])
        assert len(sent) == 10
        assert sent[0] == "udp://tracker0.example.com:80/announce"
        assert sent[-1] == "udp://tracker9.example.com:80/announce"

    @pytest.mark.asyncio
    async def test_no_trackers_param_when_disabled_or_absent(self):
        api = build_torrent_stats_api()

        with mock.patch(
            "betor.services.sync_item_torrent_info_service.torrent_stats_settings",
            mock.Mock(send_magnet_trackers=False, max_trackers=None),
        ):
            disabled_trackers = SyncItemTorrentInfoService.build_trackers(
                MAGNET_WITH_TRACKER
            )

        with mock.patch(
            "betor.services.sync_item_torrent_info_service.torrent_stats_settings",
            mock.Mock(send_magnet_trackers=True, max_trackers=None),
        ):
            absent_trackers = SyncItemTorrentInfoService.build_trackers(MAGNET_URI)

        assert disabled_trackers == []
        assert absent_trackers == []

        with mock.patch(
            "httpx.AsyncClient.get", return_value=build_response(DETAIL)
        ) as get_mock:
            await api.get_torrent(INFO_HASH, trackers=disabled_trackers)
            await api.get_torrent(INFO_HASH, trackers=absent_trackers)

        for call in get_mock.call_args_list:
            assert trackers_of(call.kwargs["params"]) == []
            assert all(key != "trackers" for key, _ in call.kwargs["params"])
