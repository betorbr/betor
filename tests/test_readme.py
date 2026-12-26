import inspect
import pathlib
import re
from typing import Dict, List, Optional

from pydantic_settings import BaseSettings

from betor import settings as betor_settings

README = pathlib.Path(__file__).resolve().parent.parent / "README.md"

ENV_SECTION = "## Variáveis de ambiente"
TORRENT_STATS_SECTION = "## Integração com o torrent-stats"
S3_SECTION = "### Dump de itens no S3"

SCRAPYD_VARS = {
    "FLARESOLVERR_MAX_SESSIONS": "3",
    "FLARESOLVERR_SESSION_CREATE_TIMEOUT": "5",
}

S3_BLOCK_VARS = [
    "DOWNLOAD_ITEMS_STORE_SAVE_URL",
    "DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_DEFAULT_REGION",
]

ROW_RE = re.compile(r"^\|\s*`([A-Z0-9_]+)`\s*\|\s*`?([^|`]*)`?\s*\|")


def readme_text() -> str:
    return README.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """The lines under `heading`, up to the next heading of the same or a higher level."""
    lines = text.splitlines()
    level = len(heading) - len(heading.lstrip("#"))
    start = None
    for index, line in enumerate(lines):
        if line.strip() == heading:
            start = index + 1
            break
    if start is None:
        raise AssertionError(f"README has no section {heading!r}")
    body: List[str] = []
    for line in lines[start:]:
        if line.startswith("#"):
            depth = len(line) - len(line.lstrip("#"))
            if depth <= level:
                break
        body.append(line)
    return "\n".join(body)


def table(text: str) -> Dict[str, str]:
    documented: Dict[str, str] = {}
    for line in text.splitlines():
        match = ROW_RE.match(line)
        if match:
            documented[match.group(1)] = match.group(2).strip()
    return documented


def row(text: str, variable: str) -> str:
    for line in text.splitlines():
        if f"`{variable}`" in line:
            return line
    raise AssertionError(f"README has no row for {variable}")


def fenced_block(text: str, language: str) -> str:
    match = re.search(
        rf"```{language}\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE
    )
    if not match:
        raise AssertionError(f"README has no {language} block")
    return match.group(1)


def documented_default(value: object) -> str:
    if value is None:
        return "vazio"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def expected_settings() -> Dict[str, str]:
    expected: Dict[str, str] = {}
    for klass in vars(betor_settings).values():
        if not inspect.isclass(klass) or not issubclass(klass, BaseSettings):
            continue
        if klass is BaseSettings:
            continue
        prefix = str(klass.model_config.get("env_prefix", ""))
        for field_name, field in klass.model_fields.items():
            if field_name == "model_config":
                continue
            env_name = f"{prefix}{field_name}".upper()
            if env_name == "MODEL_CONFIG":
                continue
            default: Optional[object] = None if field.is_required() else field.default
            expected[env_name] = documented_default(default)
    return expected


def test_readme_documents_every_setting_with_its_default():
    """Every setting of betor/settings.py is in the table with the default from the code."""
    expected = expected_settings()
    assert len(expected) == 27

    documented = table(section(readme_text(), ENV_SECTION))

    missing = sorted(set(expected) - set(documented))
    assert missing == []
    wrong = {
        name: (documented[name], expected[name])
        for name in expected
        if documented[name] != expected[name]
    }
    assert wrong == {}


def test_readme_has_a_single_torrent_stats_table():
    """The 7 TORRENT_STATS_* rows live in the environment table, not in the integration prose."""
    text = readme_text()
    documented = table(section(text, ENV_SECTION))
    torrent_stats = sorted(
        name for name in documented if name.startswith("TORRENT_STATS_")
    )

    assert len(torrent_stats) == 7
    integration = section(text, TORRENT_STATS_SECTION)
    assert "| Variável |" not in integration
    assert "|---" not in integration
    assert ENV_SECTION.lstrip("# ") in integration


def test_readme_documents_scrapyd_flaresolverr_settings():
    """The two Scrapy-side FlareSolverr settings are listed with their defaults and a note."""
    text = readme_text()
    env_section = section(text, ENV_SECTION)
    documented = table(env_section)

    for name, default in SCRAPYD_VARS.items():
        assert documented.get(name) == default
        row_text = row(env_section, name).lower()
        assert "scrapyd" in row_text
        assert "não pela api" in row_text


def test_readme_s3_block_lists_the_dump_env():
    """The S3 subsection carries a dotenv example with the store keys and the AWS ones."""
    block = fenced_block(section(readme_text(), S3_SECTION), "dotenv")

    for name in S3_BLOCK_VARS:
        assert f"{name}=" in block
    assert "s3://betor-items/dumps" in block


def test_readme_explains_dump_file_url_and_cache():
    """The subsection states the file name, how download_url is composed, and the cache TTL."""
    s3_section = section(readme_text(), S3_SECTION)
    flat = " ".join(s3_section.replace("`", "").split())

    assert "items_<timestamp>_<uuid>.json" in s3_section
    assert (
        "DOWNLOAD_ITEMS_STORE_PUBLIC_DOWNLOAD_BASE_URL mais o nome do arquivo" in flat
    )
    assert "mesmo bucket/prefixo" in flat
    assert "DOWNLOAD_ITEMS_CACHE_TTL_SECONDS" in s3_section
    assert "3600" in s3_section


def test_readme_keeps_the_torrent_legacy_section():
    """What is about torrents stays documented as it was."""
    text = readme_text()
    flat = " ".join(text.split())

    assert "STORE_TORRENT_FILE_PUBLIC_DOWNLOAD_BASE_URL" in flat
    assert "O volume `torrents` e o mount no Nginx também continuam" in flat
