from unittest import mock

from betor.api.v1.items.schemas import ItemSchema
from betor.entities import Item


def test_download_url_falls_back_to_legacy_base(item: Item):
    payload = {**item, "download_path": "foo.torrent"}

    with mock.patch(
        "betor.api.v1.items.schemas.store_torrent_file_settings",
        mock.Mock(public_download_base_url="https://example.com/downloads"),
    ):
        schema = ItemSchema.model_validate(payload)
        assert schema.download_url == "https://example.com/downloads/foo.torrent"
