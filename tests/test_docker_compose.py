import pathlib
from typing import Any, Dict, Set

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]

BASE_SERVICES = {
    "mongodb",
    "mongo-express",
    "redis",
    "flaresolverr",
    "celery-worker",
    "celery-flower",
    "scrapyd",
    "betor-api",
    "nginx",
}
MONITORING_SERVICES = {"influxdb", "grafana", "otel-collector", "prometheus"}


def load_compose(name: str) -> Dict[str, Any]:
    return yaml.safe_load((ROOT / name).read_text())


def services(compose: Dict[str, Any]) -> Set[str]:
    return set(compose["services"])


def test_base_compose_has_only_the_basic_services() -> None:
    compose = load_compose("docker-compose.yml")

    assert services(compose) == BASE_SERVICES
    assert services(compose).isdisjoint(MONITORING_SERVICES)


def test_otel_compose_adds_the_otel_monitoring_services() -> None:
    compose = load_compose("docker-compose.otel.yml")

    assert services(compose) == BASE_SERVICES | {
        "otel-collector",
        "prometheus",
        "grafana",
    }


def test_influx_compose_adds_the_influx_monitoring_services() -> None:
    compose = load_compose("docker-compose.influxdb.yml")

    assert services(compose) == BASE_SERVICES | {"influxdb", "grafana"}


def test_scrapyd_in_the_base_compose_has_no_monitoring_dependency() -> None:
    compose = load_compose("docker-compose.yml")

    depends_on = set(compose["services"]["scrapyd"]["depends_on"])

    assert depends_on == {"mongodb", "redis", "flaresolverr"}


@pytest.mark.parametrize(
    "compose_name, env_file",
    [
        ("docker-compose.yml", ".docker.env"),
        ("docker-compose.otel.yml", ".docker.otel.env"),
        ("docker-compose.influxdb.yml", ".docker.influx.env"),
    ],
)
def test_every_service_uses_the_env_file_of_its_own_compose(
    compose_name: str, env_file: str
) -> None:
    compose = load_compose(compose_name)

    env_files = {
        name: service["env_file"]
        for name, service in compose["services"].items()
        if "env_file" in service
    }

    assert set(env_files) == {
        "celery-worker",
        "celery-flower",
        "scrapyd",
        "betor-api",
    }
    assert all(files == [env_file] for files in env_files.values())


def test_acceptance_tests_compose_keeps_the_default_env_file() -> None:
    compose = load_compose("acceptance-tests.docker-compose.yml")

    assert all(
        service["env_file"] == [".docker.env"]
        for service in compose["services"].values()
        if "env_file" in service
    )


def test_env_files_carry_the_collector_switch() -> None:
    base = (ROOT / ".docker.env").read_text()
    otel = (ROOT / ".docker.otel.env").read_text()
    influx = (ROOT / ".docker.influx.env").read_text()

    assert "INFLUXDB_STATS_COLLECTOR_HOST" not in base
    assert "OTEL_EXPORTER_OTLP_ENDPOINT" not in base
    assert "OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318" in otel
    assert "INFLUXDB_STATS_COLLECTOR_HOST=http://influxdb:8181" in influx


def test_otel_collector_receives_otlp_http_and_exposes_prometheus() -> None:
    config = yaml.safe_load((ROOT / "docker/otel/otel-collector.yml").read_text())

    assert config["receivers"]["otlp"]["protocols"]["http"]["endpoint"] == (
        "0.0.0.0:4318"
    )
    assert config["exporters"]["prometheus"]["endpoint"] == "0.0.0.0:8889"
    assert config["service"]["pipelines"]["metrics"]["exporters"] == ["prometheus"]


def test_otel_collector_service_publishes_both_ports() -> None:
    compose = load_compose("docker-compose.otel.yml")

    ports = compose["services"]["otel-collector"]["ports"]

    assert "4318:4318" in ports
    assert "8889:8889" in ports


def test_influx_compose_publishes_the_influxdb_port() -> None:
    compose = load_compose("docker-compose.influxdb.yml")

    assert "8181:8181" in compose["services"]["influxdb"]["ports"]


def test_influx_compose_scrapyd_waits_for_influxdb() -> None:
    compose = load_compose("docker-compose.influxdb.yml")

    assert "influxdb" in compose["services"]["scrapyd"]["depends_on"]


def test_prometheus_scrapes_the_collector() -> None:
    config = yaml.safe_load((ROOT / "docker/prometheus/prometheus.yml").read_text())

    targets = [
        target
        for job in config["scrape_configs"]
        for static_config in job["static_configs"]
        for target in static_config["targets"]
    ]

    assert targets == ["otel-collector:8889"]


def test_grafana_provisions_the_prometheus_datasource() -> None:
    compose = load_compose("docker-compose.otel.yml")
    grafana = compose["services"]["grafana"]

    assert (
        "./docker/grafana/provisioning:/etc/grafana/provisioning:ro"
        in grafana["volumes"]
    )
    datasource = yaml.safe_load(
        (ROOT / "docker/grafana/provisioning/datasources/prometheus.yml").read_text()
    )
    assert datasource["datasources"][0]["url"] == "http://prometheus:9090"
    assert datasource["datasources"][0]["type"] == "prometheus"
