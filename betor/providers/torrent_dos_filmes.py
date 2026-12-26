from .provider import Provider

# provider-scan: aceita base_url-query
# A `base_url` carrega `?s` de propósito: a home do site não entrega a listagem no
# markup que o `parse` do spider reconhece (ele cai em `parse_item`), enquanto a
# busca sem termo (`/?s`) devolve a listagem paginada com `wp-pagenavi` e os posts
# `post green`/`post blue`. Como `page_url` e as duas URLs de busca já derivam
# desse mesmo formato, manter as URLs como estão deixa a spider com um único
# caminho de listagem; apontar a `base_url` para a home exigiria um segundo
# seletor, usado só por ela.
torrent_dos_filmes = Provider(
    "torrent-dos-filmes",
    "https://torrentdosfilmes-v2.xyz/?s",
    "https://torrentdosfilmes-v2.xyz/page/{page}/?s",
    "https://torrentdosfilmes-v2.xyz/?s={qs}",
    "https://torrentdosfilmes-v2.xyz/page/{page}/?s={qs}",
    append_domains=["torrentdosfilmes.se"],
    cf_clearance_domain=".torrentdosfilmes-v2.xyz",
)
