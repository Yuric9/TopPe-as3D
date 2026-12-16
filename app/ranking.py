"""
Ranking: transforma o histórico em "o que mais vende".

- vendidos: total que a Shopee informa (desde que o anúncio existe)
- vendas_periodo: quantas vendas a peça ganhou nos últimos N dias (o que vende AGORA)
- tendencia: compara o ritmo dos últimos N dias com os N dias antes deles
"""
import statistics
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from app.models import Categoria, PecaRanking
from app.tempo import hoje as hoje_brasilia

ORDENS = ("periodo", "vendidos")


def _valor_em(dias: Dict[str, dict], dia: date) -> Optional[Tuple[date, int]]:
    """Última anotação feita até o dia informado: (data, total de vendas)."""
    alvo = dia.isoformat()
    anteriores = [d for d in dias if d <= alvo]
    if not anteriores:
        return None
    ultimo = max(anteriores)
    return date.fromisoformat(ultimo), int(dias[ultimo].get("v", 0))


def vendas_no_periodo(dias: Dict[str, dict], hoje: date, janela: int) -> Tuple[Optional[int], int]:
    """(vendas no período, quantos dias de fato foram observados). None se só tem um dia de dados."""
    fim = _valor_em(dias, hoje)
    if not fim:
        return None, 0
    inicio = _valor_em(dias, hoje - timedelta(days=janela))
    if not inicio:  # histórico mais curto que a janela: usa a primeira anotação
        primeiro = min(dias)
        inicio = date.fromisoformat(primeiro), int(dias[primeiro].get("v", 0))
    observados = (fim[0] - inicio[0]).days
    if observados <= 0:
        return None, 0
    return max(0, fim[1] - inicio[1]), observados


def tendencia(dias: Dict[str, dict], hoje: date, janela: int) -> str:
    agora = _valor_em(dias, hoje)
    meio = _valor_em(dias, hoje - timedelta(days=janela))
    antes = _valor_em(dias, hoje - timedelta(days=2 * janela))
    if not (agora and meio and antes) or meio[0] == antes[0] or agora[0] == meio[0]:
        return "acompanhando"
    ritmo_recente = (agora[1] - meio[1]) / (agora[0] - meio[0]).days
    ritmo_anterior = (meio[1] - antes[1]) / (meio[0] - antes[0]).days
    if ritmo_anterior <= 0:
        return "subindo" if ritmo_recente > 0 else "estavel"
    proporcao = ritmo_recente / ritmo_anterior
    if proporcao >= 1.2:
        return "subindo"
    if proporcao <= 0.8:
        return "caindo"
    return "estavel"


def _linha(item_id: str, item: dict, hoje: date, janela: int) -> PecaRanking:
    dias = item.get("dias", {})
    total = _valor_em(dias, hoje)
    vendas, observados = vendas_no_periodo(dias, hoje, janela)
    return PecaRanking(
        item_id=item_id,
        titulo=item.get("titulo", ""),
        preco=float(item.get("preco") or 0),
        vendidos=total[1] if total else 0,
        avaliacao=float(item.get("avaliacao") or 0),
        loja=item.get("loja", ""),
        link=item.get("link", ""),
        imagem=item.get("imagem", ""),
        buscas=item.get("buscas", []),
        vendas_periodo=vendas,
        dias_observados=observados,
        media_dia=round(vendas / observados, 1) if vendas is not None and observados else None,
        tendencia=tendencia(dias, hoje, janela),
    )


def _ativas(historico: dict, hoje: date, janela: int):
    """Só peças vistas dentro da janela (anúncio que sumiu da busca há muito tempo sai do ranking)."""
    corte = (hoje - timedelta(days=janela)).isoformat()
    for item_id, item in historico.items():
        if item.get("visto_em", max(item.get("dias", {"": 0}))) >= corte:
            yield item_id, item


def montar_ranking(historico: dict, hoje: Optional[date] = None, janela: int = 7, ordem: str = "periodo",
                   limite: int = 20, busca: str = "", vendidos_min: int = 0) -> List[PecaRanking]:
    hoje = hoje or hoje_brasilia()
    if ordem not in ORDENS:
        raise ValueError(f"ordem inválida: {ordem}. Use: {', '.join(ORDENS)}")
    linhas = [_linha(i, item, hoje, janela) for i, item in _ativas(historico, hoje, janela)]
    if busca:
        linhas = [p for p in linhas if busca.lower() in [b.lower() for b in p.buscas]]
    linhas = [p for p in linhas if p.vendidos >= vendidos_min]
    if ordem == "periodo" and any(p.vendas_periodo is not None for p in linhas):
        linhas.sort(key=lambda p: (p.vendas_periodo if p.vendas_periodo is not None else -1, p.vendidos), reverse=True)
    else:  # sem histórico ainda (primeiro dia), o jeito é ordenar pelo total
        linhas.sort(key=lambda p: p.vendidos, reverse=True)
    return linhas[:limite]


def resumo_categorias(historico: dict, hoje: Optional[date] = None, janela: int = 7) -> List[Categoria]:
    """Um resumo por busca (tipo de peça): soma das vendas, preço comum e a peça campeã."""
    hoje = hoje or hoje_brasilia()
    grupos: Dict[str, List[PecaRanking]] = {}
    for item_id, item in _ativas(historico, hoje, janela):
        linha = _linha(item_id, item, hoje, janela)
        for busca in linha.buscas or ["(sem busca)"]:
            grupos.setdefault(busca, []).append(linha)

    categorias = []
    for busca, pecas in grupos.items():
        periodos = [p.vendas_periodo for p in pecas if p.vendas_periodo is not None]
        precos = [p.preco for p in pecas if p.preco > 0]
        campea = max(pecas, key=lambda p: (p.vendas_periodo or 0, p.vendidos))
        categorias.append(Categoria(
            busca=busca,
            pecas=len(pecas),
            vendidos_total=sum(p.vendidos for p in pecas),
            vendas_periodo=sum(periodos) if periodos else None,
            preco_mediano=round(statistics.median(precos), 2) if precos else None,
            mais_vendida=campea.titulo,
        ))
    tem_periodo = any(c.vendas_periodo is not None for c in categorias)
    categorias.sort(key=lambda c: (c.vendas_periodo or 0) if tem_periodo else c.vendidos_total, reverse=True)
    return categorias


def historico_da_peca(historico: dict, item_id: str) -> Optional[dict]:
    item = historico.get(item_id)
    if not item:
        return None
    dias = sorted(item.get("dias", {}).items())
    return {
        "item_id": item_id,
        "titulo": item.get("titulo", ""),
        "link": item.get("link", ""),
        "buscas": item.get("buscas", []),
        "dias": [{"data": d, "vendidos": v.get("v", 0), "preco": v.get("p")} for d, v in dias],
    }
