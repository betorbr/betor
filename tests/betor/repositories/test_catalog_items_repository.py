from betor.repositories.catalog_items_repository import CatalogItemsRepository


def test_catalog_keeps_download_path_only():
    result = {
        "_id": {"item_type": "movie", "imdb_id": "tt1", "tmdb_id": "2"},
        "last_updated": None,
        "providers": [
            {
                "slug": "sem-torrent",
                "url": "https://example.com/item",
                "torrents": [
                    {
                        "magnet_uri": "magnet:?xt=urn:btih:dd82",
                        "languages": ["pt-BR"],
                        "torrent_name": "Big Buck Bunny",
                        "torrent_size": 1000,
                        "torrent_files": ["bunny.mp4"],
                        "download_path": "dd82.torrent",
                        "download_url": "https://torrent-stats-s3.dgls.me/torrents/dd82.torrent",
                        "torrent_num_peers": 1,
                        "torrent_num_seeds": 2,
                        "seasons": [],
                        "inserted_at": None,
                    }
                ],
            }
        ],
    }

    catalog_item = CatalogItemsRepository.parse_result(result)
    torrent = catalog_item["providers"][0]["torrents"][0]

    assert torrent["download_path"] == "dd82.torrent"
    assert "download_url" not in torrent
    pipeline = CatalogItemsRepository.__new__(CatalogItemsRepository).aggr_pipeline
    assert '"download_url": "$download_url"' not in str(pipeline)
