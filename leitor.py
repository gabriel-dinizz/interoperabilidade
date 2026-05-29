"""
Leitor de arquivos XML do sistema Financeiro.

Simula o "Sistema B" (Financeiro) recebendo e interpretando
os arquivos gerados pelo "Sistema A" (Atendimento).
"""

import xml.etree.ElementTree as ET

from modelos import HeaderRecord, DetailRecord, TrailerRecord, RegistroRecord


def ler_status_financeiro(caminho: str) -> tuple[HeaderRecord, list[DetailRecord], TrailerRecord]:
    """Lê arquivo XML de status financeiro e retorna (header, detalhes, trailer)."""
    tree = ET.parse(caminho)
    root = tree.getroot()

    header_elem = root.find("header")
    if header_elem is None:
        raise ValueError(f"Arquivo '{caminho}' nao contem elemento <header>")

    trailer_elem = root.find("trailer")
    if trailer_elem is None:
        raise ValueError(f"Arquivo '{caminho}' nao contem elemento <trailer>")

    detalhes_elem = root.find("detalhes")
    if detalhes_elem is None:
        raise ValueError(f"Arquivo '{caminho}' nao contem elemento <detalhes>")

    header = HeaderRecord.da_xml(header_elem)
    trailer = TrailerRecord.da_xml(trailer_elem)
    detalhes = [DetailRecord.da_xml(d) for d in detalhes_elem.findall("detalhe")]

    return header, detalhes, trailer


def ler_registros(caminho: str) -> list[RegistroRecord]:
    """Lê arquivo XML de registros de atendimento."""
    tree = ET.parse(caminho)
    root = tree.getroot()
    return [RegistroRecord.da_xml(r) for r in root.findall("registro")]
