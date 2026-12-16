"""
Histórico de vendas: todo dia o robô anota quantas vendas cada peça tem no total.

A Shopee informa só o TOTAL de vendas desde que o anúncio existe. Comparando o total de hoje
com o de dias atrás, dá para saber quantas peças foram vendidas NO PERÍODO, ou seja, o que
está vendendo AGORA (e não só o que vendeu muito há dois anos).

Arquivo: dados/historico.json
{ "item_id": { "titulo": ..., "link": ..., "buscas": [...], "dias": { "2026-12-16": {"v": 1520, "p": 19.9} } } }
"""
import json
import threading
from datetime import date, timedelta
from typing import Iterable, Optional

from app.config import settings
from app.models import Peca
from app.tempo import hoje as hoje_brasilia

_lock = threading.Lock()
ARQUIVO = "historico.json"


def _arquivo():
    return settings.data_dir / ARQUIVO


def ler() -> dict:
    if settings.demo:
        from app.exemplo import historico_exemplo
        return historico_exemplo()
    arquivo = _arquivo()
    if not arquivo.exists():
        return {}
    try:
        with open(arquivo, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def salvar(dados: dict):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    temporario = _arquivo().with_suffix(".tmp")
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    temporario.replace(_arquivo())  # troca de uma vez: o arquivo nunca fica pela metade


def registrar(pecas: Iterable[Peca], hoje: Optional[date] = None) -> dict:
    """Anota o total de vendas e o preço de hoje de cada peça e apaga o que passou de GUARDAR_DIAS."""
    hoje = hoje or hoje_brasilia()
    dia = hoje.isoformat()
    limite = (hoje - timedelta(days=settings.guardar_dias)).isoformat()
    with _lock:
        dados = ler()
        for p in pecas:
            if not p.item_id:
                continue
            item = dados.setdefault(p.item_id, {"dias": {}, "buscas": []})
            item.update(titulo=p.titulo, link=p.link, imagem=p.imagem, loja=p.loja,
                        avaliacao=p.avaliacao, preco=p.preco, visto_em=dia)
            item["buscas"] = sorted(set(item.get("buscas", [])) | set(p.buscas))
            anterior = item["dias"].get(dia, {})
            item["dias"][dia] = {
                "v": max(p.vendidos, anterior.get("v", 0)),  # vendas nunca diminuem
                "p": min(p.preco, anterior.get("p", p.preco)),
            }
        for item_id in list(dados):
            dados[item_id]["dias"] = {d: v for d, v in dados[item_id]["dias"].items() if d >= limite}
            if not dados[item_id]["dias"]:
                del dados[item_id]
        if not settings.demo:
            salvar(dados)
    return dados
