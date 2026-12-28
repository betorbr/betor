from datetime import datetime
from unittest import mock

import pytest
from fastapi.testclient import TestClient

from betor.api.fast_api import BetorFastAPI
from betor.api.v1.admin.router import admin_router
from betor.services.admin_download_items_service import (
    AdminDownloadItemsService,
    DumpCache,
)

DOWNLOAD_ITEMS_PATH = "/v1/admin/download-items/"


@pytest.fixture
def client() -> TestClient:
    app = BetorFastAPI()
    app.mongodb_client = mock.MagicMock()
    app.redis_client = mock.MagicMock()
    app.scheduler = mock.MagicMock()
    app.include_router(admin_router, prefix="/v1/admin")
    return TestClient(app)


def test_download_items_returns_public_url_without_s3_scheme(client: TestClient):
    """The route answers 200 with the public base URL plus the dump filename."""
    cached_dump: DumpCache = DumpCache(
        items_total=2,
        dump_time_seconds=1.5,
        download_url=(
            "https://example.com/dumps/"
            "items_20261226T120000Z_12345678-1234-5678-1234-567812345678.json"
        ),
        generated_at=datetime(2026, 12, 26, 12, 0, 0),
    )

    with mock.patch.object(
        AdminDownloadItemsService,
        "get_or_create_dump",
        mock.AsyncMock(return_value=cached_dump),
    ):
        response = client.get(DOWNLOAD_ITEMS_PATH)

    assert response.status_code == 200
    body = response.json()
    assert body["download_url"] == (
        "https://example.com/dumps/"
        "items_20261226T120000Z_12345678-1234-5678-1234-567812345678.json"
    )
    assert body["items_total"] == 2
    assert "s3://" not in response.text
    assert set(body) == {
        "items_total",
        "dump_time_seconds",
        "download_url",
        "generated_at",
    }


def test_download_items_returns_400_when_store_disabled(client: TestClient):
    """A deployment without a storage answers 400 with the settings hint."""
    with mock.patch(
        "betor.services.admin_download_items_service.download_items_store_settings"
    ) as store_settings_mock:
        store_settings_mock.enabled = False

        response = client.get(DOWNLOAD_ITEMS_PATH)

    assert response.status_code == 400
    assert "Download items store not enabled" in response.json()["detail"]
