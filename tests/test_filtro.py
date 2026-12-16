from app.filtro import e_peca_3d, normalizar

EXIGIR = ["3d", "impress"]
EXCLUIR = ["impressora", "filamento", "caneta 3d", "papel de parede"]


def test_normaliza_acento_e_maiuscula():
    assert normalizar("  Impressão   3D ") == "impressao 3d"


def test_aceita_pecas_impressas():
    assert e_peca_3d("Chaveiro personalizado 3D", EXIGIR, EXCLUIR)
    assert e_peca_3d("Pente de barba Impressão em PLA", EXIGIR, EXCLUIR)


def test_tira_o_que_nao_e_peca():
    for titulo in ["Impressora 3D Bambu Lab A1 Mini", "Filamento PLA 1kg para 3D", "Caneta 3D infantil",
                   "Papel de parede 3D tijolinho", "Camiseta básica"]:
        assert not e_peca_3d(titulo, EXIGIR, EXCLUIR), titulo
