"""
Validação estrutural dos arquivos XML do sistema Financeiro via XSD.

Cada função retorna uma lista de erros encontrados.
Lista vazia = arquivo válido.
"""

import os
from lxml import etree

from modelos import (
    HeaderRecord, DetailRecord, TrailerRecord, RegistroRecord,
    calcular_hash_detalhes,
)

DIR_SCHEMAS = os.path.join(os.path.dirname(__file__), "schemas")


def _carregar_schema(nome_xsd: str) -> etree.XMLSchema:
    """Carrega e compila um arquivo XSD."""
    caminho = os.path.join(DIR_SCHEMAS, nome_xsd)
    with open(caminho, "rb") as f:
        schema_doc = etree.parse(f)
    return etree.XMLSchema(schema_doc)


def _validar_contra_xsd(caminho_xml: str, nome_xsd: str) -> list[str]:
    """Valida um arquivo XML contra um schema XSD. Retorna lista de erros."""
    schema = _carregar_schema(nome_xsd)
    with open(caminho_xml, "rb") as f:
        doc = etree.parse(f)

    if schema.validate(doc):
        return []

    return [str(erro) for erro in schema.error_log]


# ─── Layout 1: Status Financeiro ─────────────────────────────────────────────

def validar_status_financeiro(
    caminho_xml: str,
    header: HeaderRecord,
    detalhes: list[DetailRecord],
    trailer: TrailerRecord,
) -> list[str]:
    """Valida arquivo de status financeiro via XSD + regras de negócio."""
    erros = _validar_contra_xsd(caminho_xml, "status_financeiro.xsd")

    # Regras que XSD não consegue expressar:

    # Consistência entre campos
    for i, d in enumerate(detalhes, start=1):
        ctx = f"Detalhe #{i}"
        if d.status_financeiro == "REGULAR" and d.qtd_pendencias != 0:
            erros.append(f"{ctx}: REGULAR mas QTD_PENDENCIAS = {d.qtd_pendencias}")
        if d.status_financeiro == "REGULAR" and d.valor_total_pendente != 0:
            erros.append(f"{ctx}: REGULAR mas VALOR_TOTAL_PENDENTE = {d.valor_total_pendente}")

    # Trailer - contagem
    if trailer.total_detalhes != len(detalhes):
        erros.append(
            f"Trailer: TOTAL_DETALHES ({trailer.total_detalhes}) "
            f"!= quantidade real ({len(detalhes)})"
        )

    # Trailer - soma
    soma_real = round(sum(d.valor_total_pendente for d in detalhes), 2)
    if abs(trailer.soma_valor_total - soma_real) > 0.01:
        erros.append(
            f"Trailer: SOMA_VALOR_TOTAL ({trailer.soma_valor_total:.2f}) "
            f"!= soma real ({soma_real:.2f})"
        )

    # Trailer - contadores
    bloqueados_real = sum(1 for d in detalhes if d.status_financeiro == "BLOQUEADO")
    regulares_real = sum(1 for d in detalhes if d.status_financeiro == "REGULAR")
    if trailer.qtd_bloqueados != bloqueados_real:
        erros.append(
            f"Trailer: QTD_BLOQUEADOS ({trailer.qtd_bloqueados}) "
            f"!= real ({bloqueados_real})"
        )
    if trailer.qtd_regulares != regulares_real:
        erros.append(
            f"Trailer: QTD_REGULARES ({trailer.qtd_regulares}) "
            f"!= real ({regulares_real})"
        )

    # Trailer - hash de integridade
    hash_real = calcular_hash_detalhes(detalhes)
    if trailer.hash_controle != hash_real:
        erros.append(
            f"Trailer: HASH_CONTROLE nao confere "
            f"(esperado={hash_real}, recebido={trailer.hash_controle})"
        )

    return erros


# ─── Layout 2: Registro de Atendimento ───────────────────────────────────────

def validar_registros(caminho_xml: str, registros: list[RegistroRecord]) -> list[str]:
    """Valida arquivo de registros de atendimento via XSD + regras de negócio."""
    erros = _validar_contra_xsd(caminho_xml, "registros_atendimento.xsd")

    if not registros:
        erros.append("Arquivo de registros esta vazio")
        return erros

    # Regra que XSD não consegue expressar: convênio exige código e carteirinha
    for i, r in enumerate(registros, start=1):
        ctx = f"Registro #{i}"
        if r.forma_pagamento == "CONVENIO":
            if not r.codigo_convenio or r.codigo_convenio == "0":
                erros.append(f"{ctx}: CONVENIO sem CODIGO_CONVENIO")
            if not r.numero_carteirinha:
                erros.append(f"{ctx}: CONVENIO sem NUMERO_CARTEIRINHA")

    return erros
