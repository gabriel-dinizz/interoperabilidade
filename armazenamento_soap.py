"""Persistencia extra usada apenas pelo servico SOAP (Entrega 4).

Mantem `armazenamento.py` (Entrega 5) intocado: importa os helpers de la
e opera sobre os mesmos XMLs em `saida/`.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from armazenamento import (
    ARQ_FATURAMENTO,
    ARQ_PACIENTES,
    _carregar,
    _salvar,
    _texto,
)

# permite_atendimento padrao por status, quando o cliente nao informa
PERMITE_PADRAO = {"REGULAR": "S", "PENDENTE": "S", "BLOQUEADO": "N"}


def atualizar_status(
    cpf: str,
    status_financeiro: str,
    qtd_pendencias: int,
    valor_total_pendente: float,
    observacao: str,
    permite_atendimento: str | None = None,
) -> bool:
    """Atualiza o status financeiro de um paciente existente.

    Retorna False se o CPF nao existir (o chamador converte em SOAP Fault).
    """
    root = _carregar(ARQ_PACIENTES, "pacientes")
    for paciente in root.findall("paciente"):
        if _texto(paciente, "cpf") == str(cpf):
            novos = {
                "status_financeiro": status_financeiro,
                "permite_atendimento": permite_atendimento
                or PERMITE_PADRAO.get(status_financeiro, "S"),
                "qtd_pendencias": str(qtd_pendencias),
                "valor_total_pendente": f"{valor_total_pendente:.2f}",
                "observacao": observacao,
            }
            for tag, valor in novos.items():
                elem = paciente.find(tag)
                if elem is None:
                    elem = ET.SubElement(paciente, tag)
                elem.text = valor
            _salvar(root, ARQ_PACIENTES)
            return True
    return False


def listar_faturamento(cpf: str) -> list[dict[str, str]]:
    """Lista os atendimentos de um CPF registrados em faturamento.xml."""
    if not ARQ_FATURAMENTO.exists():
        return []
    root = _carregar(ARQ_FATURAMENTO, "faturamento")
    return [
        {filho.tag: (filho.text or "").strip() for filho in atendimento}
        for atendimento in root.findall("atendimento")
        if _texto(atendimento, "cpf_paciente") == str(cpf)
    ]
