import hashlib
import json

import pytest

from app.config import settings
from app.services import shopee


class Resposta:
    def __init__(self, dados, status=200):
        self._dados, self.status_code = dados, status
        self.content = json.dumps(dados).encode()

    def json(self):
        return self._dados


class SessaoFalsa:
    """Finge ser a API da Shopee: devolve as páginas na ordem e guarda o que foi enviado."""
    def __init__(self, paginas):
        self.paginas, self.chamadas = list(paginas), []

    def post(self, url, data, headers, timeout):
        self.chamadas.append({"url": url, "corpo": data.decode(), "headers": headers})
        return self.paginas.pop(0)


def pagina(nodes, tem_mais=False):
    return Resposta({"data": {"productOfferV2": {"nodes": nodes, "pageInfo": {"hasNextPage": tem_mais}}}})


NODE = {"itemId": 111, "productName": "Chaveiro impresso em 3D", "priceMin": "9.90", "priceMax": "12.90",
        "sales": 3400, "ratingStar": "4.9", "shopName": "Loja X", "offerLink": "https://s.shopee.com.br/abc",
        "productLink": "https://shopee.com.br/p", "imageUrl": "https://img/1.jpg", "commissionRate": "0.08"}


def test_assinatura_segue_a_regra_da_shopee():
    h = shopee.cabecalho_assinado('{"query":"x"}', timestamp=1700000000)
    esperado = hashlib.sha256(b'1231700000000{"query":"x"}abc').hexdigest()
    assert h["Authorization"] == f"SHA256 Credential=123, Timestamp=1700000000, Signature={esperado}"


def test_busca_pede_os_mais_vendidos_e_converte():
    sessao = SessaoFalsa([pagina([NODE])])
    pecas = shopee.buscar_pecas("chaveiro 3d", sessao=sessao)
    corpo = json.loads(sessao.chamadas[0]["corpo"])["query"]
    assert "sortType: 2" in corpo and 'keyword: "chaveiro 3d"' in corpo and "limit: 50" in corpo
    p = pecas[0]
    assert (p.item_id, p.vendidos, p.preco, p.preco_max, p.avaliacao) == ("111", 3400, 9.9, 12.9, 4.9)
    assert p.link == "https://s.shopee.com.br/abc" and p.comissao == 8.0 and p.buscas == ["chaveiro 3d"]


def test_paginacao_para_quando_nao_tem_mais():
    sessao = SessaoFalsa([pagina([NODE], tem_mais=True), pagina([{**NODE, "itemId": 222}], tem_mais=False)])
    pecas = shopee.buscar_pecas("x", paginas=5, sessao=sessao)
    assert [p.item_id for p in pecas] == ["111", "222"] and len(sessao.chamadas) == 2


def test_termo_com_aspas_nao_quebra_a_query():
    query = shopee.montar_query('pente "3d"', 1, 50, "vendidos")
    assert 'keyword: "pente \\"3d\\""' in query


def test_erro_da_api_vira_mensagem_clara():
    erro = Resposta({"errors": [{"message": "Invalid Signature", "extensions": {"code": 10020}}]})
    with pytest.raises(shopee.ShopeeErro, match="10020"):
        shopee.buscar_pecas("x", sessao=SessaoFalsa([erro]))


def test_sem_chaves_avisa(monkeypatch):
    monkeypatch.setattr(settings, "shopee_secret", "")
    with pytest.raises(shopee.ShopeeErro, match="SHOPEE_APP_ID"):
        shopee.buscar_pecas("x", sessao=SessaoFalsa([]))
