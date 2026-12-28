from .provider import Provider

comando_torrents = Provider(
    "comando-torrents",
    "https://comando1.com",
    "{base_url}/page/{page}/",
    "{base_url}/search/{qs}/",
    "{base_url}/search/{qs}/page/{page}/",
    append_domains=["comando.la"],
    cf_clearance_domain=".comando1.com",
)
