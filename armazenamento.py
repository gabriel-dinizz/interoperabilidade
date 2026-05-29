"""Persistencia em XML do Sistema Financeiro.

O servico fala JSON no fio, mas guarda o estado em arquivos XML em `saida/`:

  - pacientes.xml   -> cadastro + status financeiro de cada paciente
  - faturamento.xml -> atendimentos finalizados recebidos do Atendimento

E aqui que mora o "XML internamente": cada mensagem JSON recebida vira
elemento XML, e a consulta de status le o XML de volta e serializa em JSON.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.dom import minidom

DIR_SAIDA = Path(__file__).resolve().parent / "saida"
ARQ_PACIENTES = DIR_SAIDA / "pacientes.xml"
ARQ_FATURAMENTO = DIR_SAIDA / "faturamento.xml"

# Status padrao de um paciente recem-cadastrado.
STATUS_PADRAO = {
    "status_financeiro": "REGULAR",
    "permite_atendimento": "S",
    "qtd_pendencias": "0",
    "valor_total_pendente": "0.00",
    "observacao": "Sem pendencias",
}


def _carregar(arquivo: Path, raiz: str) -> ET.Element:
    """Le o XML do arquivo ou devolve um elemento raiz vazio."""
    if arquivo.exists():
        return ET.parse(arquivo).getroot()
    return ET.Element(raiz)


def _salvar(root: ET.Element, arquivo: Path) -> None:
    DIR_SAIDA.mkdir(parents=True, exist_ok=True)
    bruto = ET.tostring(root, encoding="unicode")
    bonito = minidom.parseString(bruto).toprettyxml(indent="  ")
    arquivo.write_text(bonito, encoding="utf-8")


def _texto(elem: ET.Element, tag: str, default: str = "") -> str:
    filho = elem.find(tag)
    return (filho.text or "") if filho is not None else default


# ─── Pacientes (Receber + Enviar) ────────────────────────────────────────────

def registrar_paciente(dados: dict[str, Any]) -> bool:
    """Insere/atualiza um paciente. Retorna True se foi criado agora.

    Idempotente: se o CPF ja existir, mantem o cadastro e devolve False.
    """
    root = _carregar(ARQ_PACIENTES, "pacientes")
    cpf = str(dados["cpf"])

    for paciente in root.findall("paciente"):
        if _texto(paciente, "cpf") == cpf:
            return False  # ja existe -> idempotente

    paciente = ET.SubElement(root, "paciente")
    campos = {
        "cpf": cpf,
        "nome": dados.get("nome") or "",
        "data_nasc": dados.get("data_nasc") or "",
        "telefone": dados.get("telefone") or "",
        "email": dados.get("email") or "",
        **STATUS_PADRAO,
    }
    for tag, valor in campos.items():
        ET.SubElement(paciente, tag).text = str(valor)

    _salvar(root, ARQ_PACIENTES)
    return True


def obter_status(cpf: str) -> dict[str, Any] | None:
    """Le o status financeiro de um paciente do XML. None se nao existir."""
    if not ARQ_PACIENTES.exists():
        return None

    root = ET.parse(ARQ_PACIENTES).getroot()
    for paciente in root.findall("paciente"):
        if _texto(paciente, "cpf") == str(cpf):
            return {
                "cpf_paciente": _texto(paciente, "cpf"),
                "status_financeiro": _texto(paciente, "status_financeiro", "REGULAR"),
                "permite_atendimento": _texto(paciente, "permite_atendimento", "S"),
                "qtd_pendencias": int(_texto(paciente, "qtd_pendencias", "0")),
                "valor_total_pendente": float(_texto(paciente, "valor_total_pendente", "0")),
                "observacao": _texto(paciente, "observacao", "Sem pendencias"),
            }
    return None


# ─── Faturamento (Receber) ───────────────────────────────────────────────────

def registrar_atendimento(dados: dict[str, Any]) -> None:
    """Acrescenta um atendimento finalizado ao XML de faturamento."""
    root = _carregar(ARQ_FATURAMENTO, "faturamento")
    atendimento = ET.SubElement(root, "atendimento")
    for tag, valor in dados.items():
        ET.SubElement(atendimento, tag).text = "" if valor is None else str(valor)
    _salvar(root, ARQ_FATURAMENTO)
