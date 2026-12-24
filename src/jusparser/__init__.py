"""Leitura, por regra e sem LLM, do que decidem as sentenças que o juscraper coleta."""

from .dano_moral import DanoMoral, ler_dano_moral, ler_tabela

__all__ = ["DanoMoral", "ler_dano_moral", "ler_tabela"]
