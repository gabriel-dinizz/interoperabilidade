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
    _limpar_whitespace(root)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(arquivo, encoding="utf-8", xml_declaration=True)


def _limpar_whitespace(elem: ET.Element) -> None:
    if elem.text is not None and not elem.text.strip():
        elem.text = None
    if elem.tail is not None and not elem.tail.strip():
        elem.tail = None
    for filho in list(elem):
        _limpar_whitespace(filho)


def _texto(elem: ET.Element, tag: str, default: str = "") -> str:
    filho = elem.find(tag)
    return (filho.text or "") if filho is not None else default


# ─── Pacientes (Importar + Enviar) ───────────────────────────────────────────

def _campos_cadastrais(dados: dict[str, Any]) -> dict[str, str]:
    return {
        "cpf": str(dados.get("cpf") or "").replace(".", "").replace("-", ""),
        "nome": dados.get("nome") or "",
        "data_nasc": dados.get("data_nasc") or "",
        "telefone": dados.get("telefone") or "",
        "email": dados.get("email") or "",
    }


def _aplicar_campos(paciente: ET.Element, campos: dict[str, str]) -> bool:
    alterou = False
    for tag, valor in campos.items():
        elem = paciente.find(tag)
        if elem is None:
            elem = ET.SubElement(paciente, tag)
            alterou = True
        if (elem.text or "") != str(valor):
            elem.text = str(valor)
            alterou = True
    return alterou


def importar_paciente(dados: dict[str, Any]) -> str:
    """Importa um paciente vindo do Atendimento.

    Retorna: criado, atualizado, existente ou ignorado. Em pacientes ja
    existentes, atualiza apenas dados cadastrais e preserva status financeiro.
    """
    root = _carregar(ARQ_PACIENTES, "pacientes")
    campos = _campos_cadastrais(dados)
    cpf = campos["cpf"]
    if len(cpf) != 11 or not cpf.isdigit() or not campos["nome"]:
        return "ignorado"

    for paciente in root.findall("paciente"):
        if _texto(paciente, "cpf") == cpf:
            if _aplicar_campos(paciente, campos):
                _salvar(root, ARQ_PACIENTES)
                return "atualizado"
            return "existente"

    paciente = ET.SubElement(root, "paciente")
    _aplicar_campos(paciente, {**campos, **STATUS_PADRAO})
    _salvar(root, ARQ_PACIENTES)
    return "criado"


def importar_pacientes(pacientes: list[dict[str, Any]]) -> dict[str, int]:
    resumo = {"criados": 0, "atualizados": 0, "existentes": 0, "ignorados": 0}
    for paciente in pacientes:
        resultado = importar_paciente(paciente)
        if resultado == "criado":
            resumo["criados"] += 1
        elif resultado == "atualizado":
            resumo["atualizados"] += 1
        elif resultado == "existente":
            resumo["existentes"] += 1
        else:
            resumo["ignorados"] += 1
    return resumo


def registrar_paciente(dados: dict[str, Any]) -> bool:
    """Compatibilidade interna: cria se nao existir, sem sobrescrever status."""
    return importar_paciente(dados) == "criado"


def listar_pacientes() -> list[dict[str, Any]]:
    if not ARQ_PACIENTES.exists():
        return []

    root = ET.parse(ARQ_PACIENTES).getroot()
    pacientes = []
    for paciente in root.findall("paciente"):
        pacientes.append({
            "cpf": _texto(paciente, "cpf"),
            "nome": _texto(paciente, "nome"),
            "data_nasc": _texto(paciente, "data_nasc") or None,
            "telefone": _texto(paciente, "telefone") or None,
            "email": _texto(paciente, "email") or None,
            "status_financeiro": _texto(paciente, "status_financeiro", "REGULAR"),
            "permite_atendimento": _texto(paciente, "permite_atendimento", "S"),
            "qtd_pendencias": int(_texto(paciente, "qtd_pendencias", "0")),
            "valor_total_pendente": float(_texto(paciente, "valor_total_pendente", "0")),
            "observacao": _texto(paciente, "observacao", "Sem pendencias"),
        })
    return pacientes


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
