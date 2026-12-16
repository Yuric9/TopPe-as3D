"""
Filtro de peças 3D: a busca da Shopee por "3d" também traz impressoras, filamentos,
canetas 3D, papel de parede 3D... Aqui ficam só as PEÇAS impressas.
"""
import unicodedata
from typing import Iterable


def normalizar(texto: str) -> str:
    """Minúsculas e sem acento: 'Impressão' -> 'impressao'."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acento.lower().split())


def e_peca_3d(titulo: str, exigir: Iterable[str], excluir: Iterable[str]) -> bool:
    """True se o título tem pelo menos uma palavra de 'exigir' e nenhuma de 'excluir'."""
    t = normalizar(titulo)
    exigir = [normalizar(p) for p in exigir if p]
    if exigir and not any(p in t for p in exigir):
        return False
    return not any(normalizar(p) in t for p in excluir if p)
