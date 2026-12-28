from unittest import mock

import motor.motor_asyncio
import pytest

from betor.entities import Item, LanguagesInfo, RawItem
from betor.services import UpdateItemLanguagesInfoService
from betor.types import Languages


@pytest.fixture
def mongodb_client_mock():
    return mock.AsyncMock(spec=motor.motor_asyncio.AsyncIOMotorClient)


@pytest.fixture
def update_item_languages_info_service(mongodb_client_mock):
    return UpdateItemLanguagesInfoService(mongodb_client_mock)


class TestDeterminesLanguagesInfo:
    @pytest.mark.parametrize(
        ("item", "raw_item"),
        [
            (
                {
                    "torrent_name": "Big Buck Bunny",
                    "torrent_files": ["Dublado/Big.Buck.Bunny.1080p.mkv"],
                },
                {"title": "Big Buck Bunny", "languages": ["pt"]},
            ),
        ],
        indirect=["item", "raw_item"],
    )
    @pytest.mark.asyncio
    async def test_folder_token_detects_dublado(
        self,
        item: Item,
        raw_item: RawItem,
        update_item_languages_info_service: UpdateItemLanguagesInfoService,
    ):
        languages_info = (
            await update_item_languages_info_service.determines_languages_info(
                item, raw_item
            )
        )

        assert languages_info == LanguagesInfo(languages=["pt-BR"])

    @pytest.mark.parametrize(
        (
            "item",
            "raw_item",
            "expected_languages",
        ),
        [
            (
                {},
                {},
                [],
            ),
            (
                {
                    "torrent_name": "The.Magicians.en.S05E05.WEB.H264-XLF[rartv]",
                },
                {"title": "The Magicians", "languages": ["en"]},
                ["en"],
            ),
            (
                {
                    "torrent_name": "The.Magicians.WEB.H264-XLF[rartv]",
                    "torrent_files": [
                        "The.Magicians.en.S05E05.WEB.H264-XLF[rartv].mkv"
                    ],
                },
                {"title": "The Magicians", "languages": ["en"]},
                ["en"],
            ),
            (
                {"torrent_name": "Moana", "torrent_files": ["Moana.DUAL.mkv"]},
                {
                    "title": "Moana o filme",
                    "raw_title": "MOANA O FILME - Dublado",
                    "languages": ["pt", "en"],
                },
                ["pt", "en"],
            ),
            (
                {"torrent_name": "Moana", "torrent_files": ["Moana.DUBLADO.mkv"]},
                {
                    "title": "Moana o filme",
                    "languages": ["pt"],
                },
                ["pt-BR"],
            ),
            (
                {"magnet_dn": "Jurassic.World.Recomeço.2025.1080p.WEB-DL.DUAL.5.1"},
                {
                    "raw_title": "Jurassic World: Recomeço (2025) Dual Áudio 5.1 WEB-DL 720p | 1080p | 4K",
                    "languages": ["pt", "en"],
                },
                ["pt", "en"],
            ),
            (
                {
                    "magnet_dn": "Jurassic World – O Mundo dos Dinossauros 2015 [BluRay] [1080p] [DUAL] comando.la"
                },
                {
                    "title": "Jurassic World",
                    "translated_title": "Jurassic World – O Mundo dos Dinossauros",
                    "languages": ["pt", "en"],
                },
                ["pt", "en"],
            ),
        ],
        indirect=["item", "raw_item"],
    )
    @pytest.mark.asyncio
    async def test_ok(
        self,
        update_item_languages_info_service: UpdateItemLanguagesInfoService,
        item: Item,
        raw_item: RawItem,
        expected_languages: Languages,
    ):
        result = await update_item_languages_info_service.determines_languages_info(
            item, raw_item
        )
        assert set(result["languages"]) == set(expected_languages)
