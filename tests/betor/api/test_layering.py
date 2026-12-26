import pathlib

import betor.api


def test_api_layer_does_not_import_torrent_stats():
    api_dir = pathlib.Path(betor.api.__file__).parent

    offenders = sorted(
        str(path.relative_to(api_dir))
        for path in api_dir.rglob("*.py")
        if "torrent_stats_api" in path.read_text()
        or "TorrentStatsAPI" in path.read_text()
    )

    assert offenders == []
