from datetime import datetime

from app import radar
from app.config import settings
from app.models import Peca
from app.services import telegram

HORA = radar.BRASILIA
CFG = radar.Monitoramento(buscas=["chaveiro 3d", {"termo": "vaso 3d", "paginas": 2}],
                          filtro=radar.Filtro(excluir=["impressora"], vendidos_min=5),
                          telegram=radar.TelegramCfg(relatorio_do_dia=8))


def fonte(vendas):
    """Busca falsa: devolve as peças com o total de vendas informado."""
    def buscar(termo, paginas):
        return [Peca(item_id=i, titulo=t, preco=10, vendidos=v, link=f"https://s.shopee.com.br/{i}")
                for i, (t, v, b) in vendas.items() if b == termo]
    return buscar


VENDAS = {"1": ("Chaveiro 3D", 100, "chaveiro 3d"), "2": ("Impressora 3D", 900, "chaveiro 3d"),
          "3": ("Vaso 3D", 50, "vaso 3d"), "4": ("Vaso 3d raro", 2, "vaso 3d")}


def test_monitoramento_do_projeto_e_valido():
    cfg = radar.carregar()
    assert cfg.buscas and cfg.telegram.enviar and "impressora" in cfg.filtro.excluir


def test_coleta_filtra_e_junta():
    pecas, avisos = radar.coletar(CFG, fonte(VENDAS))
    assert sorted(p.item_id for p in pecas) == ["1", "3"] and avisos == []


def test_uma_busca_com_erro_nao_derruba_as_outras():
    def buscar(termo, paginas):
        if termo == "vaso 3d":
            raise RuntimeError("fora do ar")
        return fonte(VENDAS)(termo, paginas)
    pecas, avisos = radar.coletar(CFG, buscar)
    assert [p.item_id for p in pecas] == ["1"] and "fora do ar" in avisos[0]


def test_primeira_rodada_manda_o_ranking_completo(monkeypatch):
    enviados = []
    monkeypatch.setattr(radar, "enviar_telegram", lambda m: enviados.append(m) or {"ok": True})
    r = radar.rodar(agora=datetime(2026, 12, 16, 3, 0, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    assert len(enviados) == 1 and "Tipos de peça que mais vendem" in enviados[0]
    assert (settings.data_dir / "historico.json").exists() and (settings.data_dir / "relatorio.md").exists()
    assert r["pecas"] == 2


def test_a_cada_30_min_manda_so_o_que_vendeu(monkeypatch):
    enviados = []
    monkeypatch.setattr(radar, "enviar_telegram", lambda m: enviados.append(m) or {"ok": True})
    radar.rodar(agora=datetime(2026, 12, 16, 3, 0, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    enviados.clear()

    # 30 min depois ninguém vendeu: não manda nada
    radar.rodar(agora=datetime(2026, 12, 16, 3, 30, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    assert enviados == []

    # mais 30 min: o chaveiro vendeu 7
    novas = {**VENDAS, "1": ("Chaveiro 3D", 107, "chaveiro 3d")}
    radar.rodar(agora=datetime(2026, 12, 16, 4, 0, tzinfo=HORA), buscar=fonte(novas), cfg=CFG)
    assert len(enviados) == 1 and "+7" in enviados[0] and "últimos 30 min" in enviados[0]


def test_ranking_completo_uma_vez_por_dia_na_hora_marcada(monkeypatch):
    enviados = []
    monkeypatch.setattr(radar, "enviar_telegram", lambda m: enviados.append(m) or {"ok": True})
    radar.rodar(agora=datetime(2026, 12, 16, 3, 0, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    radar.rodar(agora=datetime(2026, 12, 16, 8, 7, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    radar.rodar(agora=datetime(2026, 12, 16, 8, 37, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    completos = [m for m in enviados if "Tipos de peça" in m]
    assert len(completos) == 2  # o da primeira rodada e o das 8h (o das 8h37 não repete)


def test_simular_nao_envia(monkeypatch):
    monkeypatch.setattr(radar, "enviar_telegram", lambda m: (_ for _ in ()).throw(AssertionError("enviou")))
    r = radar.rodar(simular=True, agora=datetime(2026, 12, 16, 3, 0, tzinfo=HORA), buscar=fonte(VENDAS), cfg=CFG)
    assert r["mensagens"]


def test_sem_chaves_avisa_e_nao_busca(monkeypatch):
    monkeypatch.setattr(settings, "shopee_app_id", "")
    r = radar.rodar(buscar=lambda *a: (_ for _ in ()).throw(AssertionError("buscou")), cfg=CFG)
    assert "SHOPEE_APP_ID" in r["avisos"][0]


def test_demo_nao_envia_nem_grava(monkeypatch):
    monkeypatch.setattr(settings, "demo", True)
    monkeypatch.setattr(radar, "enviar_telegram", lambda m: (_ for _ in ()).throw(AssertionError("enviou")))
    r = radar.rodar(completo=True, cfg=CFG)
    assert "EXEMPLO" in r["mensagens"][0] and not (settings.data_dir / "historico.json").exists()


def test_mensagem_longa_e_dividida():
    partes = telegram.dividir("\n".join(["x" * 100] * 100), limite=1000)
    assert len(partes) > 1 and all(len(p) <= 1000 for p in partes)


def test_telegram_sem_configurar_nao_quebra():
    assert telegram.enviar_telegram("oi") == {"ok": False, "erro": "Telegram não configurado (TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID)"}


def test_testar_telegram_manda_mensagem_curta(monkeypatch):
    enviados = []
    monkeypatch.setattr(radar, "enviar_telegram", lambda texto: enviados.append(texto) or {"ok": True})
    assert radar.testar_telegram()["ok"]
    assert len(enviados) == 1 and "Teste do TopPeças 3D" in enviados[0]
