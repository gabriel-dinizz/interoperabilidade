"""
Dados ficticios compartilhados pelos geradores CSV, XML e DB.

Mantem listas e helpers em um unico lugar para reduzir duplicacao,
sem alterar a logica especifica de cada formato.
"""

import random
from datetime import datetime
from typing import Optional

NOMES = [
    "Maria Silva", "Joao Oliveira", "Ana Santos", "Carlos Souza",
    "Beatriz Lima", "Pedro Almeida", "Fernanda Costa", "Lucas Pereira",
    "Juliana Rocha", "Rafael Mendes", "Camila Barbosa", "Bruno Ribeiro",
]

PROCEDIMENTOS = [
    ("10101012", "Consulta em consultorio"),
    ("40301010", "Hemograma completo"),
    ("40302040", "Glicose serica"),
    ("31401070", "Eletrocardiograma convencional"),
    ("20101015", "Radiografia de torax"),
    ("40304361", "Colesterol total"),
]


def cpf_aleatorio() -> str:
    return f"{random.randint(0, 99999999999):011d}"


def data_aammdd(data: Optional[datetime] = None) -> str:
    d = data or datetime.now()
    return d.strftime("%y%m%d")


def hora_hhmmss() -> str:
    return datetime.now().strftime("%H%M%S")


def data_iso(data: Optional[datetime] = None) -> str:
    """Data em ISO 8601 (AAAA-MM-DD), padrao TISS/hospitalar brasileiro."""
    d = data or datetime.now()
    return d.strftime("%Y-%m-%d")


def hora_iso() -> str:
    """Hora em ISO 8601 (HH:MM:SS)."""
    return datetime.now().strftime("%H:%M:%S")
