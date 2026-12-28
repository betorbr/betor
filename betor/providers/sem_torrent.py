from .provider import Provider

sem_torrent = Provider(
    "sem-torrent",
    "https://semtorrent.com",
    "{base_url}/pagina/{page}/",
    "{base_url}/index.php?busca={qs}",
    "{base_url}/pesquisa/{qs}/pagina/{page}/",
)
