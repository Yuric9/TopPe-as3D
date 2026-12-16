from typing import List, Optional

from pydantic import BaseModel


class Peca(BaseModel):
    """Um produto encontrado na Shopee, do jeito que a API de Afiliados devolve."""
    item_id: str
    titulo: str
    preco: float
    preco_max: Optional[float] = None
    vendidos: int = 0  # total de vendas desde que o anúncio existe (informado pela Shopee)
    avaliacao: float = 0
    loja: str = ""
    link: str = ""
    imagem: str = ""
    comissao: float = 0  # % de comissão de afiliado
    buscas: List[str] = []  # em quais buscas do monitoramento.yml ela apareceu


class PecaRanking(BaseModel):
    item_id: str
    titulo: str
    preco: float
    vendidos: int
    avaliacao: float = 0
    loja: str = ""
    link: str = ""
    imagem: str = ""
    buscas: List[str] = []
    vendas_periodo: Optional[int] = None  # quantas vendas a mais nos últimos N dias
    dias_observados: int = 0
    media_dia: Optional[float] = None
    tendencia: str = "acompanhando"  # subindo, estavel, caindo ou acompanhando (pouco histórico)


class Categoria(BaseModel):
    """Resumo de um tipo de peça (uma busca do monitoramento.yml)."""
    busca: str
    pecas: int
    vendidos_total: int
    vendas_periodo: Optional[int] = None
    preco_mediano: Optional[float] = None
    mais_vendida: str = ""
