import base64
import re
from typing import Any, Optional

import torf

# Formato de episódio usado pelos releases (S02E01, S02E07-08, ...).
DETERMINES_EPISODES_REGEX = re.compile(r"(?i)S(?P<season>\d{1,2})E(?P<episode>\d{1,2})")
# Temporada no nome do release/torrent (S02, ...).
DETERMINES_SEASON_REGEX = re.compile(r"(?i)S(?P<season>\d{1,2})")


def extract_year(value: Any) -> Optional[int]:
    """Extrai o ano de ``int``, ``"2026"`` ou data ISO ``"2026-10-29"``."""
    if value is None:
        return None
    try:
        return int(str(value).strip()[:4])
    except (TypeError, ValueError):
        return None


def jaccard_similarity(a: str, b: str) -> float:
    intersection_cardinality = len(set.intersection(*[set(a.lower()), set(b.lower())]))
    union_cardinality = len(set.union(*[set(a.lower()), set(b.lower())]))
    return intersection_cardinality / float(union_cardinality)


def normalize_info_hash(info_hash: str) -> Optional[str]:
    if len(info_hash) == 32:
        try:
            info_hash = base64.b32decode(
                info_hash.upper() + "=" * ((8 - len(info_hash) % 8) % 8)
            ).hex()
        except Exception:  # noqa: BLE001
            return None

    if len(info_hash) != 40:
        return None
    if not all(c in "0123456789abcdefABCDEF" for c in info_hash):
        return None
    return info_hash.lower()


def extract_magnet_info_hash(magnet_uri: str) -> Optional[str]:
    try:
        magnet = torf.Magnet.from_string(magnet_uri)
    except torf.MagnetError:
        return None

    return normalize_info_hash(magnet.infohash)


def extract_magnet_name(magnet_uri: str) -> Optional[str]:
    try:
        magnet = torf.Magnet.from_string(magnet_uri)
    except torf.MagnetError:
        return None

    return magnet.dn
