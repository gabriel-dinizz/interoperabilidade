"""
Modelos de dados para os layouts do sistema Financeiro (XML).

Layout 1 - Status Financeiro do Paciente (Header / Detail / Trailer)
Layout 2 - Registro de Atendimento
"""

from dataclasses import dataclass, fields
import hashlib
import xml.etree.ElementTree as ET

VERSAO_ATUAL = "01.00"

STATUS_VALIDOS = ("REGULAR", "PENDENTE", "BLOQUEADO")
PERMITE_VALIDOS = ("S", "N", "E")
TIPOS_ATENDIMENTO = ("CONSULTA", "EXAME", "PROCEDIMENTO")
FORMAS_PAGAMENTO = ("CONVENIO", "PARTICULAR", "CORTESIA")


def _dc_to_xml(record, tag: str) -> ET.Element:
    """Converte qualquer dataclass em um elemento XML."""
    elem = ET.Element(tag)
    for f in fields(record):
        val = getattr(record, f.name)
        child = ET.SubElement(elem, f.name)
        if isinstance(val, float):
            child.text = f"{val:.2f}"
        else:
            child.text = str(val)
    return elem


def _xml_to_dict(elem: ET.Element) -> dict[str, str]:
    """Extrai todos os sub-elementos de um Element como dict nome→texto."""
    return {child.tag: (child.text or "") for child in elem}


# ─── Layout 1: Status Financeiro ─────────────────────────────────────────────

@dataclass
class HeaderRecord:
    data_geracao: str      # ISO 8601: AAAA-MM-DD
    hora_geracao: str      # ISO 8601: HH:MM:SS
    versao_layout: str     # Ex: "01.00"

    def para_xml(self) -> ET.Element:
        return _dc_to_xml(self, "header")

    @classmethod
    def da_xml(cls, elem: ET.Element) -> "HeaderRecord":
        d = _xml_to_dict(elem)
        return cls(
            data_geracao=d["data_geracao"],
            hora_geracao=d["hora_geracao"],
            versao_layout=d["versao_layout"],
        )


@dataclass
class DetailRecord:
    cpf_paciente: str
    status_financeiro: str      # REGULAR | PENDENTE | BLOQUEADO
    qtd_pendencias: int
    valor_total_pendente: float
    data_vencimento_mais_antiga: str  # ISO 8601 (AAAA-MM-DD) ou vazio
    permite_atendimento: str          # S | N | E
    observacao: str

    def para_xml(self) -> ET.Element:
        return _dc_to_xml(self, "detalhe")

    @classmethod
    def da_xml(cls, elem: ET.Element) -> "DetailRecord":
        d = _xml_to_dict(elem)
        return cls(
            cpf_paciente=d["cpf_paciente"],
            status_financeiro=d["status_financeiro"],
            qtd_pendencias=int(d["qtd_pendencias"]),
            valor_total_pendente=float(d["valor_total_pendente"]),
            data_vencimento_mais_antiga=d["data_vencimento_mais_antiga"],
            permite_atendimento=d["permite_atendimento"],
            observacao=d["observacao"],
        )


@dataclass
class TrailerRecord:
    total_detalhes: int
    soma_valor_total: float
    qtd_bloqueados: int
    qtd_regulares: int
    hash_controle: str  # MD5

    def para_xml(self) -> ET.Element:
        return _dc_to_xml(self, "trailer")

    @classmethod
    def da_xml(cls, elem: ET.Element) -> "TrailerRecord":
        d = _xml_to_dict(elem)
        return cls(
            total_detalhes=int(d["total_detalhes"]),
            soma_valor_total=float(d["soma_valor_total"]),
            qtd_bloqueados=int(d["qtd_bloqueados"]),
            qtd_regulares=int(d["qtd_regulares"]),
            hash_controle=d["hash_controle"],
        )


def calcular_hash_detalhes(detalhes: list[DetailRecord]) -> str:
    """Gera MD5 a partir da representação XML canônica dos registros D."""
    root = ET.Element("detalhes")
    for d in detalhes:
        root.append(d.para_xml())
    return hashlib.md5(ET.tostring(root, encoding="unicode").encode("utf-8")).hexdigest()


# ─── Layout 2: Registro de Atendimento ───────────────────────────────────────

@dataclass
class RegistroRecord:
    id_atendimento: str
    nome_paciente: str
    cpf_paciente: str
    tipo_atendimento: str       # CONSULTA | EXAME | PROCEDIMENTO
    codigo_procedimento: str    # TUSS/CBHPM
    descricao_procedimento: str
    valor_consulta: float
    data_atendimento: str       # ISO 8601 (AAAA-MM-DD)
    forma_pagamento: str        # CONVENIO | PARTICULAR | CORTESIA
    codigo_convenio: str        # "0" se não houver
    numero_carteirinha: str     # vazio se não houver
    observacao: str

    def para_xml(self) -> ET.Element:
        return _dc_to_xml(self, "registro")

    @classmethod
    def da_xml(cls, elem: ET.Element) -> "RegistroRecord":
        d = _xml_to_dict(elem)
        return cls(
            id_atendimento=d["id_atendimento"],
            nome_paciente=d["nome_paciente"],
            cpf_paciente=d["cpf_paciente"],
            tipo_atendimento=d["tipo_atendimento"],
            codigo_procedimento=d["codigo_procedimento"],
            descricao_procedimento=d["descricao_procedimento"],
            valor_consulta=float(d["valor_consulta"]),
            data_atendimento=d["data_atendimento"],
            forma_pagamento=d["forma_pagamento"],
            codigo_convenio=d["codigo_convenio"],
            numero_carteirinha=d["numero_carteirinha"],
            observacao=d["observacao"],
        )
