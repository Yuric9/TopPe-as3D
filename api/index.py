"""Entrada da Vercel: publica a mesma API (só leitura) com os dados que o robô guarda em dados/."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app  # noqa: E402,F401
