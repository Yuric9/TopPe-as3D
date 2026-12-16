"""
DADOS DE EXEMPLO (inventados). Só aparecem com DEMO=true, para ver o painel e o formato da
mensagem sem ter as chaves da Shopee. Nada aqui é venda de verdade.
"""
from datetime import date, timedelta
from typing import Optional

from app.tempo import hoje as hoje_brasilia

PECAS = [
    # item_id, título, busca, preço, vendidos 14 dias atrás, vendas por dia
    ("900001", "[EXEMPLO] Chaveiro personalizado impresso em 3D", "chaveiro 3d", 9.9, 3100, 40),
    ("900002", "[EXEMPLO] Suporte de celular para mesa impressão 3D", "suporte celular 3d", 19.9, 2500, 22),
    ("900003", "[EXEMPLO] Pente de barba de bolso impresso em 3D", "pente 3d", 14.9, 600, 9),
    ("900004", "[EXEMPLO] Porta controle de videogame 3D", "suporte controle 3d", 34.9, 1800, 15),
    ("900005", "[EXEMPLO] Vaso geométrico decorativo impressão 3D", "vaso 3d", 29.9, 4200, 6),
    ("900006", "[EXEMPLO] Organizador de mesa impresso em 3D", "organizador 3d", 24.9, 900, 12),
    ("900007", "[EXEMPLO] Action figure personalizada impressão 3D", "action figure 3d", 89.9, 300, 3),
]


def historico_exemplo(hoje: Optional[date] = None) -> dict:
    hoje = hoje or hoje_brasilia()
    dados = {}
    for i, (item_id, titulo, busca, preco, inicial, por_dia) in enumerate(PECAS):
        dias = {}
        for d in range(14, -1, -1):
            dia = hoje - timedelta(days=d)
            # algumas peças aceleram na segunda semana, outras desaceleram (para ver a tendência)
            ritmo = por_dia * (1.5 if i % 3 == 0 and d < 7 else 0.6 if i % 3 == 1 and d < 7 else 1)
            dias[dia.isoformat()] = {"v": int(inicial + (14 - d) * ritmo), "p": preco}
        dados[item_id] = {"titulo": titulo, "link": "", "imagem": "", "loja": "Loja de exemplo",
                          "avaliacao": 4.8, "preco": preco, "buscas": [busca], "visto_em": hoje.isoformat(),
                          "dias": dias}
    return dados
