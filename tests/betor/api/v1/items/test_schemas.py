from datetime import datetime
from unittest import mock

from betor.api.v1.items.schemas import ItemSchema
from betor.entities import Item

INSTANCE_URL = (
    "https://torrent-stats-s3.dgls.me/torrents/"
    "cb00111409d9944050431f8ba144e3104b2427f3.torrent"
)
FULL_PATH = (
    "Evil Dead Burn (2026) [720p] [WEBRip] [YTS.GG - YTS.BZ]/"
    "Evil.Dead.Burn.2026.720p.WEBRip.x264.AAC-[YTS.GG - YTS.BZ].mp4"
)


def legacy_settings(public_download_base_url):
    return mock.patch(
        "betor.api.v1.items.schemas.store_torrent_file_settings",
        mock.Mock(public_download_base_url=public_download_base_url),
    )


def test_download_url_returns_stored_instance_value(item: Item):
    payload = {**item, "download_url": INSTANCE_URL}

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)

    assert schema.download_url == INSTANCE_URL


def test_download_url_prefers_stored_over_legacy(item: Item):
    payload = {
        **item,
        "download_url": INSTANCE_URL,
        "download_path": "x.torrent",
    }

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)

    assert schema.download_url == INSTANCE_URL


def test_download_url_falls_back_to_legacy_base(item: Item):
    payload = {**item, "download_url": None, "download_path": "x.torrent"}

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)

    assert schema.download_url == "https://example.com/downloads/x.torrent"


def test_download_url_is_null_when_both_absent(item: Item):
    payload = {**item, "download_url": None, "download_path": None}

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)

    assert schema.download_url is None


def test_download_url_is_null_without_legacy_base(item: Item):
    payload = {**item, "download_url": None, "download_path": "x.torrent"}

    with legacy_settings(None):
        schema = ItemSchema.model_validate(payload)

    assert schema.download_url is None


def test_synced_at_is_exposed_and_itorrent_absent(item: Item):
    payload = {
        **item,
        "torrent_stats_synced_at": datetime(2026, 12, 25, 20, 24, 25),
    }

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)
        dumped = schema.model_dump()

    assert dumped["torrent_stats_synced_at"] == datetime(2026, 12, 25, 20, 24, 25)
    assert "itorrent_uploaded_at" not in dumped
    assert "itorrent_uploaded_at" not in ItemSchema.model_fields


def test_legacy_item_ignores_itorrent_field(item: Item):
    payload = {
        **item,
        "download_url": None,
        "download_path": "legacy.torrent",
        "itorrent_uploaded_at": datetime(2026, 1, 2, 3, 4, 5),
    }

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)
        dumped = schema.model_dump()

    assert schema.download_url == "https://example.com/downloads/legacy.torrent"
    assert "itorrent_uploaded_at" not in dumped


def test_payload_keeps_download_path(item: Item):
    payload = {**item, "download_path": "x.torrent", "download_url": INSTANCE_URL}

    with legacy_settings("https://example.com/downloads"):
        dumped = ItemSchema.model_validate(payload).model_dump()

    assert dumped["download_path"] == "x.torrent"

    with legacy_settings("https://example.com/downloads"):
        dumped_null = ItemSchema.model_validate(
            {**item, "download_path": None}
        ).model_dump()

    assert dumped_null["download_path"] is None


def test_item_with_only_itorrent_field_has_null_download_url(item: Item):
    payload = {
        **item,
        "download_url": None,
        "download_path": None,
        "itorrent_uploaded_at": datetime(2026, 1, 2, 3, 4, 5),
    }

    with legacy_settings("https://example.com/downloads"):
        schema = ItemSchema.model_validate(payload)

    assert schema.download_url is None
