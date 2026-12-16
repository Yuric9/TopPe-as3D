"""
Busca na Shopee pela API OFICIAL de Afiliados (Shopee Affiliate Open API).

Por que a API de Afiliados e não ler o site? Ler o site direto vai contra os termos da Shopee
e ela bloqueia. A API de Afiliados é o caminho permitido: devolve o nome, o preço, a nota e o
TOTAL DE VENDAS de cada produto, e já ordena pelos mais vendidos.

Para usar: cadastro em https://affiliate.shopee.com.br e, no painel, "Open API" -> AppID e Secret.
"""
import hashlib
import json
import time
from typing import List, Optional, Tuple

import requests

from app.config import settings
from app.models import Peca

AFILIADOS_URL = "https://open-api.affiliate.shopee.com.br/graphql"
CAMPOS = ("itemId productName priceMin priceMax sales ratingStar imageUrl shopName "
          "productLink offerLink commissionRate")
# sortType da API: 1 relevância, 2 mais vendidos, 3 maior preço, 4 menor preço, 5 maior comissão
ORDENS = {"relevancia": 1, "vendidos": 2, "maior_preco": 3, "menor_preco": 4, "comissao": 5}
LIMITE_POR_PAGINA = 50


class ShopeeErro(RuntimeError):
    pass


def cabecalho_assinado(corpo: str, timestamp: Optional[int] = None) -> dict:
    """Assinatura exigida pela API: SHA256(AppID + timestamp + corpo + Secret)."""
    timestamp = timestamp or int(time.time())
    base = f"{settings.shopee_app_id}{timestamp}{corpo}{settings.shopee_secret}"
    assinatura = hashlib.sha256(base.encode("utf-8")).hexdigest()
    return {
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={settings.shopee_app_id}, Timestamp={timestamp}, Signature={assinatura}",
    }


def montar_query(termo: str, pagina: int, limite: int, ordem: str) -> str:
    # json.dumps gera uma string com aspas e escapes válidos também em GraphQL
    return (f"{{ productOfferV2(keyword: {json.dumps(termo)}, sortType: {ORDENS[ordem]}, "
            f"page: {int(pagina)}, limit: {int(limite)}) {{ nodes {{ {CAMPOS} }} pageInfo {{ hasNextPage }} }} }}")


def converter(n: dict, termo: str = "") -> Peca:
    preco_max = float(n.get("priceMax") or 0)
    return Peca(
        item_id=str(n.get("itemId") or ""),
        titulo=n.get("productName") or "",
        preco=float(n.get("priceMin") or 0),
        preco_max=preco_max or None,
        vendidos=int(n.get("sales") or 0),
        avaliacao=float(n.get("ratingStar") or 0),
        loja=n.get("shopName") or "",
        link=n.get("offerLink") or n.get("productLink") or "",
        imagem=n.get("imageUrl") or "",
        comissao=round(float(n.get("commissionRate") or 0) * 100, 2),
        buscas=[termo] if termo else [],
    )


def buscar_pagina(termo: str, pagina: int = 1, limite: int = LIMITE_POR_PAGINA, ordem: str = "vendidos",
                  sessao=requests) -> Tuple[List[Peca], bool]:
    """Uma página de resultados. Devolve (peças, tem_mais_paginas)."""
    if not settings.shopee_configurada:
        raise ShopeeErro("Faltam SHOPEE_APP_ID e SHOPEE_SECRET (API de Afiliados da Shopee).")
    if ordem not in ORDENS:
        raise ValueError(f"ordem inválida: {ordem}. Use: {', '.join(ORDENS)}")
    corpo = json.dumps({"query": montar_query(termo, pagina, min(limite, LIMITE_POR_PAGINA), ordem)})
    # a assinatura precisa ser do texto exato que é enviado
    r = sessao.post(AFILIADOS_URL, data=corpo.encode("utf-8"), headers=cabecalho_assinado(corpo), timeout=20)
    try:
        dados = r.json() if r.content else {}
    except ValueError:
        dados = {}
    if dados.get("errors"):
        erro = dados["errors"][0]
        codigo = (erro.get("extensions") or {}).get("code", "")
        raise ShopeeErro(f"API de Afiliados recusou ({codigo}): {erro.get('message', 'erro desconhecido')}")
    if r.status_code >= 400:
        raise ShopeeErro(f"API de Afiliados respondeu HTTP {r.status_code}")
    resultado = (dados.get("data") or {}).get("productOfferV2") or {}
    pecas = [converter(n, termo) for n in resultado.get("nodes") or []]
    return pecas, bool((resultado.get("pageInfo") or {}).get("hasNextPage"))


def buscar_pecas(termo: str, paginas: int = 1, ordem: str = "vendidos", sessao=requests) -> List[Peca]:
    """Junta várias páginas (cada uma com até 50 produtos), já ordenadas pelos mais vendidos."""
    todas: List[Peca] = []
    for pagina in range(1, max(1, paginas) + 1):
        pecas, tem_mais = buscar_pagina(termo, pagina, LIMITE_POR_PAGINA, ordem, sessao)
        todas.extend(pecas)
        if not tem_mais:
            break
    return todas
