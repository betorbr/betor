import pathlib
import subprocess
import time
from typing import Iterator

import httpx
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECT = "betor-base-acceptance"
SCRAPYD_URL = "http://localhost:6800"


def compose(*args: str) -> None:
    subprocess.run(
        ["docker-compose", "-p", PROJECT, "-f", "docker-compose.yml", *args],
        check=True,
        cwd=ROOT,
        capture_output=True,
    )


@pytest.fixture(scope="module")
def scrapyd() -> Iterator[None]:
    compose("up", "-d", "--no-deps", "scrapyd")
    try:
        yield
    finally:
        compose("down")


def wait_for_scrapyd(timeout: float = 60) -> httpx.Response:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            response = httpx.get(f"{SCRAPYD_URL}/daemonstatus.json", timeout=5)
            if response.status_code == 200:
                return response
        except httpx.HTTPError as error:
            last_error = error
        time.sleep(2)
    raise AssertionError(f"scrapyd never answered: {last_error}")


def test_scrapyd_starts_without_any_monitoring_service(scrapyd: None) -> None:
    response = wait_for_scrapyd()

    assert response.json() == {
        "status": "ok",
        "running": 0,
        "pending": 0,
        "finished": 0,
        "node_name": response.json()["node_name"],
    }
