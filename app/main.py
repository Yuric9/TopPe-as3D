"""API do TopPeças 3D. Rode com ./run.sh (ou run.bat) e abra http://localhost:8000"""
import logging
import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app import historico, radar
from app.auth import exigir_api_key
from app.config import settings
from app.filtro import e_peca_3d
from app.ranking import historico_da_peca, montar_ranking, resumo_categorias
from app.services import shopee

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="TopPeças 3D API", version="1.0",
              description="Quais peças impressas em 3D mais vendem na Shopee.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["*"], allow_headers=["*"])

PAINEL = Path(__file__).parent / "static" / "painel.html"
NA_VERCEL = bool(os.getenv("VERCEL"))


def _dias_padrao() -> int:
    try:
        return radar.carregar().dias
    except Exception:
        return 7


@app.get("/", include_in_schema=False)
def painel():
    return FileResponse(PAINEL)


@app.get("/saude")
def saude():
    return {"status": "TopPeças 3D rodando", "docs": "/docs", "demo": settings.demo}


@app.get("/api/integracoes", dependencies=[Depends(exigir_api_key)])
def integracoes():
    """Quais chaves foram preenchidas (sem mostrar os valores)."""
    return {"shopee_afiliados": settings.shopee_configurada, "telegram": settings.telegram_configurado,
            "demo": settings.demo}


@app.get("/api/pecas/ranking", dependencies=[Depends(exigir_api_key)])
def ranking(dias: int = Query(None, ge=1, le=60), ordem: str = Query("periodo", pattern="^(periodo|vendidos)$"),
            limite: int = Query(20, ge=1, le=200), busca: str = "", vendidos_min: int = Query(0, ge=0)):
    """Peças 3D que mais venderam. ordem=periodo (últimos N dias) ou ordem=vendidos (total da Shopee)."""
    dias = dias or _dias_padrao()
    pecas = montar_ranking(historico.ler(), janela=dias, ordem=ordem, limite=limite, busca=busca,
                           vendidos_min=vendidos_min)
    return {"dias": dias, "ordem": ordem, "total": len(pecas), "pecas": pecas}


@app.get("/api/pecas/categorias", dependencies=[Depends(exigir_api_key)])
def categorias(dias: int = Query(None, ge=1, le=60)):
    """Que TIPO de peça vende mais (uma linha por busca do monitoramento.yml)."""
    dias = dias or _dias_padrao()
    return {"dias": dias, "categorias": resumo_categorias(historico.ler(), janela=dias)}


@app.get("/api/pecas/buscar", dependencies=[Depends(exigir_api_key)])
def buscar(q: str = Query(..., min_length=2), paginas: int = Query(1, ge=1, le=5), so_3d: bool = True):
    """Busca agora na Shopee, ordenado pelos mais vendidos (precisa das chaves de afiliado)."""
    if settings.demo or not settings.shopee_configurada:
        raise HTTPException(400, "Busca ao vivo precisa de SHOPEE_APP_ID e SHOPEE_SECRET (veja o README).")
    try:
        pecas = shopee.buscar_pecas(q, paginas)
    except shopee.ShopeeErro as e:
        raise HTTPException(502, str(e))
    if so_3d:
        filtro = radar.carregar().filtro
        pecas = [p for p in pecas if e_peca_3d(p.titulo, filtro.exigir, filtro.excluir)]
    pecas.sort(key=lambda p: p.vendidos, reverse=True)
    return {"termo": q, "total": len(pecas), "pecas": pecas}


@app.get("/api/pecas/{item_id}/historico", dependencies=[Depends(exigir_api_key)])
def historico_peca(item_id: str):
    """Total de vendas e preço de uma peça, dia a dia."""
    dados = historico_da_peca(historico.ler(), item_id)
    if not dados:
        raise HTTPException(404, "Peça não encontrada no histórico")
    return dados


@app.post("/api/radar/rodar", dependencies=[Depends(exigir_api_key)])
def rodar(simular: bool = True, completo: bool = False):
    """Roda uma conferência agora. Por padrão só simula (mostra a mensagem sem postar)."""
    if NA_VERCEL:
        raise HTTPException(400, "Na Vercel os dados são só de leitura. Rode pelo GitHub Actions "
                                 "(aba Actions → TopPeças 3D → Run workflow).")
    return radar.rodar(simular=simular, completo=completo or None)
