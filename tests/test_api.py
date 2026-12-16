from fastapi.testclient import TestClient

from app import historico, main
from app.config import settings
from app.models import Peca
from app.tempo import hoje as hoje_brasilia

client = TestClient(main.app)
AUTH = {"X-API-Key": "segredo"}


def preparar():
    hoje = hoje_brasilia()
    from datetime import timedelta
    p = lambda i, v, b: Peca(item_id=i, titulo=f"Peça {i} 3D", preco=15, vendidos=v, buscas=[b])
    historico.registrar([p("a", 100, "chaveiro 3d"), p("b", 1000, "vaso 3d")], hoje - timedelta(days=7))
    historico.registrar([p("a", 400, "chaveiro 3d"), p("b", 1050, "vaso 3d")], hoje)


def test_painel_e_saude_abrem_sem_chave():
    assert client.get("/").status_code == 200
    assert client.get("/saude").json()["status"].startswith("TopPeças")


def test_rotas_exigem_api_key():
    assert client.get("/api/pecas/ranking").status_code == 401
    assert client.get("/api/pecas/ranking", headers={"X-API-Key": "errada"}).status_code == 401


def test_ranking_e_categorias():
    preparar()
    r = client.get("/api/pecas/ranking?dias=7", headers=AUTH).json()
    assert [p["item_id"] for p in r["pecas"]] == ["a", "b"] and r["pecas"][0]["vendas_periodo"] == 300
    r = client.get("/api/pecas/ranking?dias=7&ordem=vendidos", headers=AUTH).json()
    assert r["pecas"][0]["item_id"] == "b"
    c = client.get("/api/pecas/categorias?dias=7", headers=AUTH).json()
    assert c["categorias"][0]["busca"] == "chaveiro 3d"
    assert client.get("/api/pecas/ranking?ordem=desconto", headers=AUTH).status_code == 422


def test_historico_da_peca():
    preparar()
    assert len(client.get("/api/pecas/a/historico", headers=AUTH).json()["dias"]) == 2
    assert client.get("/api/pecas/nada/historico", headers=AUTH).status_code == 404


def test_busca_ao_vivo_filtra_e_ordena(monkeypatch):
    monkeypatch.setattr(main.shopee, "buscar_pecas", lambda q, paginas: [
        Peca(item_id="1", titulo="Vaso 3D", preco=10, vendidos=5),
        Peca(item_id="2", titulo="Impressora 3D", preco=999, vendidos=900),
        Peca(item_id="3", titulo="Luminária impressa 3D", preco=30, vendidos=50)])
    r = client.get("/api/pecas/buscar?q=3d", headers=AUTH).json()
    assert [p["item_id"] for p in r["pecas"]] == ["3", "1"]


def test_busca_ao_vivo_sem_chaves(monkeypatch):
    monkeypatch.setattr(settings, "shopee_secret", "")
    assert client.get("/api/pecas/buscar?q=3d", headers=AUTH).status_code == 400


def test_demo_mostra_dados_de_exemplo(monkeypatch):
    monkeypatch.setattr(settings, "demo", True)
    r = client.get("/api/pecas/ranking", headers=AUTH).json()
    assert r["total"] == 7 and all("[EXEMPLO]" in p["titulo"] for p in r["pecas"])
