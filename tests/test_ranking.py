from datetime import date

from app import historico
from app.models import Peca
from app.ranking import historico_da_peca, montar_ranking, resumo_categorias, tendencia, vendas_no_periodo

HOJE = date(2026, 12, 16)


def dias(*pares):
    return {d: {"v": v, "p": 10.0} for d, v in pares}


def test_vendas_no_periodo_usa_a_diferenca_do_total():
    d = dias(("2026-12-09", 1000), ("2026-12-12", 1100), ("2026-12-16", 1300))
    assert vendas_no_periodo(d, HOJE, 7) == (300, 7)


def test_historico_curto_usa_o_primeiro_dia():
    d = dias(("2026-12-14", 500), ("2026-12-16", 540))
    assert vendas_no_periodo(d, HOJE, 7) == (40, 2)


def test_um_dia_so_ainda_nao_tem_periodo():
    assert vendas_no_periodo(dias(("2026-12-16", 500)), HOJE, 7) == (None, 0)


def test_tendencia():
    base = [("2026-12-02", 0), ("2026-12-09", 70)]
    assert tendencia(dias(*base, ("2026-12-16", 210)), HOJE, 7) == "subindo"   # 20/dia contra 10/dia
    assert tendencia(dias(*base, ("2026-12-16", 140)), HOJE, 7) == "estavel"
    assert tendencia(dias(*base, ("2026-12-16", 90)), HOJE, 7) == "caindo"
    assert tendencia(dias(("2026-12-15", 1), ("2026-12-16", 9)), HOJE, 7) == "acompanhando"


def peca(item_id, vendidos, busca, preco=10.0):
    return Peca(item_id=item_id, titulo=f"Peça {item_id} 3D", preco=preco, vendidos=vendidos, buscas=[busca])


def test_registrar_e_ranking_por_periodo():
    historico.registrar([peca("a", 5000, "vaso 3d"), peca("b", 100, "chaveiro 3d")], date(2026, 12, 9))
    dados = historico.registrar([peca("a", 5010, "vaso 3d"), peca("b", 400, "chaveiro 3d")], HOJE)
    ranking = montar_ranking(dados, HOJE, 7)
    # "b" vendeu muito mais na semana, mesmo tendo bem menos vendas no total
    assert [p.item_id for p in ranking] == ["b", "a"]
    assert ranking[0].vendas_periodo == 300 and ranking[0].media_dia == 42.9
    assert [p.item_id for p in montar_ranking(dados, HOJE, 7, ordem="vendidos")] == ["a", "b"]
    assert [p.item_id for p in montar_ranking(dados, HOJE, 7, busca="Vaso 3D")] == ["a"]


def test_primeiro_dia_ordena_pelo_total():
    dados = historico.registrar([peca("a", 50, "x"), peca("b", 900, "x")], HOJE)
    assert [p.item_id for p in montar_ranking(dados, HOJE, 7)] == ["b", "a"]


def test_vendas_nunca_diminuem_no_mesmo_dia():
    historico.registrar([peca("a", 300, "x")], HOJE)
    dados = historico.registrar([peca("a", 290, "x")], HOJE)
    assert dados["a"]["dias"]["2026-12-16"]["v"] == 300


def test_historico_salvo_em_arquivo_e_limpa_antigos():
    historico.registrar([peca("a", 1, "x")], date(2026, 1, 1))
    historico.registrar([peca("b", 2, "x")], HOJE)
    dados = historico.ler()
    assert "a" not in dados and "b" in dados  # passou de 120 dias


def test_categorias_somam_as_vendas_do_tipo():
    historico.registrar([peca("a", 100, "chaveiro 3d", 9), peca("b", 200, "chaveiro 3d", 11),
                         peca("c", 1000, "vaso 3d")], date(2026, 12, 9))
    dados = historico.registrar([peca("a", 150, "chaveiro 3d", 9), peca("b", 260, "chaveiro 3d", 11),
                                 peca("c", 1010, "vaso 3d")], HOJE)
    cats = resumo_categorias(dados, HOJE, 7)
    assert [c.busca for c in cats] == ["chaveiro 3d", "vaso 3d"]
    assert cats[0].vendas_periodo == 110 and cats[0].preco_mediano == 10 and cats[0].pecas == 2


def test_historico_da_peca():
    historico.registrar([peca("a", 1, "x")], HOJE)
    assert historico_da_peca(historico.ler(), "a")["dias"] == [{"data": "2026-12-16", "vendidos": 1, "preco": 10.0}]
    assert historico_da_peca(historico.ler(), "zzz") is None
