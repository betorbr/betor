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


def build(payload, public_download_base_url=None):
    """Validate and read the schema while the legacy settings are patched.

    `download_url` is a computed field evaluated on first access, so it has to be read
    inside the patch to see the patched base URL.
    """
    with mock.patch(
        "betor.api.v1.items.schemas.store_torrent_file_settings",
        mock.Mock(public_download_base_url=public_download_base_url),
    ):
        schema = ItemSchema.model_validate(payload)
        return schema.download_url, schema.model_dump()


def test_download_url_returns_stored_instance_value(item: Item):
    payload = {**item, "torrent_stats_download_url": INSTANCE_URL}

    download_url, _ = build(payload, "https://example.com/downloads")

    assert download_url == INSTANCE_URL


def test_download_url_prefers_stored_over_legacy(item: Item):
    payload = {
        **item,
        "torrent_stats_download_url": INSTANCE_URL,
        "download_path": "x.torrent",
    }

    download_url, _ = build(payload, "https://example.com/downloads")

    assert download_url == INSTANCE_URL


def test_download_url_falls_back_to_legacy_base(item: Item):
    payload = {**item, "torrent_stats_download_url": None, "download_path": "x.torrent"}

    download_url, _ = build(payload, "https://example.com/downloads")

    assert download_url == "https://example.com/downloads/x.torrent"


def test_download_url_is_null_when_both_absent(item: Item):
    payload = {**item, "torrent_stats_download_url": None, "download_path": None}

    download_url, _ = build(payload, "https://example.com/downloads")

    assert download_url is None


def test_download_url_is_null_without_legacy_base(item: Item):
    payload = {**item, "torrent_stats_download_url": None, "download_path": "x.torrent"}

    download_url, _ = build(payload, None)

    assert download_url is None


def test_synced_at_is_exposed_and_itorrent_absent(item: Item):
    payload = {
        **item,
        "torrent_stats_synced_at": datetime(2026, 12, 25, 20, 24, 25),
    }

    _, dumped = build(payload, "https://example.com/downloads")

    assert dumped["torrent_stats_synced_at"] == datetime(2026, 12, 25, 20, 24, 25)
    assert "itorrent_uploaded_at" not in dumped
    assert "itorrent_uploaded_at" not in ItemSchema.model_fields
    assert "torrent_stats_download_url" not in dumped
    assert "download_url" not in ItemSchema.model_fields


def test_legacy_item_ignores_itorrent_field(item: Item):
    payload = {
        **item,
        "torrent_stats_download_url": None,
        "download_path": "legacy.torrent",
        "itorrent_uploaded_at": datetime(2026, 1, 2, 3, 4, 5),
    }

    download_url, dumped = build(payload, "https://example.com/downloads")

    assert download_url == "https://example.com/downloads/legacy.torrent"
    assert "itorrent_uploaded_at" not in dumped


def test_payload_keeps_download_path(item: Item):
    payload = {
        **item,
        "download_path": "x.torrent",
        "torrent_stats_download_url": INSTANCE_URL,
    }

    _, dumped = build(payload, "https://example.com/downloads")
    _, dumped_null = build(
        {**item, "download_path": None}, "https://example.com/downloads"
    )

    assert dumped["download_path"] == "x.torrent"
    assert dumped_null["download_path"] is None


def test_item_with_only_itorrent_field_has_null_download_url(item: Item):
    payload = {
        **item,
        "torrent_stats_download_url": None,
        "download_path": None,
        "itorrent_uploaded_at": datetime(2026, 1, 2, 3, 4, 5),
    }

    download_url, _ = build(payload, "https://example.com/downloads")

    assert download_url is None
