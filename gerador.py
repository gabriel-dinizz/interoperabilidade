"""
Gerador de arquivos XML do sistema Financeiro.

Simula o "Sistema A" (Atendimento) gerando arquivos para envio
ao "Sistema B" (Financeiro).
"""

import os
import random
import xml.etree.ElementTree as ET
from xml.dom import minidom

from modelos import (
    VERSAO_ATUAL,
    HeaderRecord, DetailRecord, TrailerRecord, RegistroRecord,
    calcular_hash_detalhes,
)
from _dados_ficticios import (
    NOMES,
    PROCEDIMENTOS,
    cpf_aleatorio,
    data_iso,
    hora_iso,
)


def _escrever_xml(root: ET.Element, caminho: str) -> None:
    """Serializa um ElementTree para arquivo XML com indentação."""
    xml_bruto = ET.tostring(root, encoding="unicode")
    xml_bonito = minidom.parseString(xml_bruto).toprettyxml(indent="  ")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(xml_bonito)


# ─── Layout 1: Status Financeiro ─────────────────────────────────────────────

def gerar_status_financeiro(caminho: str, qtd_pacientes: int = 10) -> str:
    """Gera arquivo XML com status financeiro de N pacientes."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)

    detalhes: list[DetailRecord] = []

    for _ in range(qtd_pacientes):
        status = random.choice(["REGULAR", "REGULAR", "PENDENTE", "BLOQUEADO"])

        if status == "REGULAR":
            qtd_pend = 0
            valor = 0.0
            data_venc = ""
            permite = "S"
            obs = ""
        elif status == "PENDENTE":
            qtd_pend = random.randint(1, 5)
            valor = round(random.uniform(50, 5000), 2)
            data_venc = data_iso()
            permite = "S"
            obs = "Debito em aberto"
        else:  # BLOQUEADO
            qtd_pend = random.randint(3, 10)
            valor = round(random.uniform(1000, 20000), 2)
            data_venc = data_iso()
            permite = "N"
            obs = "Paciente bloqueado para atendimento eletivo"

        detalhes.append(DetailRecord(
            cpf_paciente=cpf_aleatorio(),
            status_financeiro=status,
            qtd_pendencias=qtd_pend,
            valor_total_pendente=valor,
            data_vencimento_mais_antiga=data_venc,
            permite_atendimento=permite,
            observacao=obs,
        ))

    header = HeaderRecord(
        data_geracao=data_iso(),
        hora_geracao=hora_iso(),
        versao_layout=VERSAO_ATUAL,
    )

    trailer = TrailerRecord(
        total_detalhes=len(detalhes),
        soma_valor_total=round(sum(d.valor_total_pendente for d in detalhes), 2),
        qtd_bloqueados=sum(1 for d in detalhes if d.status_financeiro == "BLOQUEADO"),
        qtd_regulares=sum(1 for d in detalhes if d.status_financeiro == "REGULAR"),
        hash_controle=calcular_hash_detalhes(detalhes),
    )

    root = ET.Element("status_financeiro")
    root.append(header.para_xml())
    detalhes_elem = ET.SubElement(root, "detalhes")
    for d in detalhes:
        detalhes_elem.append(d.para_xml())
    root.append(trailer.para_xml())

    _escrever_xml(root, caminho)
    return caminho


# ─── Layout 2: Registro de Atendimento ───────────────────────────────────────

def gerar_registros(caminho: str, qtd_registros: int = 15) -> str:
    """Gera arquivo XML com registros de atendimento."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)

    registros: list[RegistroRecord] = []

    for i in range(qtd_registros):
        codigo, descricao = random.choice(PROCEDIMENTOS)
        forma = random.choice(["CONVENIO", "CONVENIO", "PARTICULAR", "CORTESIA"])

        registros.append(RegistroRecord(
            id_atendimento=str(100000 + i),
            nome_paciente=random.choice(NOMES),
            cpf_paciente=cpf_aleatorio(),
            tipo_atendimento=random.choice(["CONSULTA", "EXAME", "PROCEDIMENTO"]),
            codigo_procedimento=codigo,
            descricao_procedimento=descricao,
            valor_consulta=round(random.uniform(80, 3000), 2),
            data_atendimento=data_iso(),
            forma_pagamento=forma,
            codigo_convenio=str(random.randint(1, 999)) if forma == "CONVENIO" else "0",
            numero_carteirinha=f"CART{random.randint(10000, 99999)}" if forma == "CONVENIO" else "",
            observacao="",
        ))

    root = ET.Element("registros_atendimento")
    for r in registros:
        root.append(r.para_xml())

    _escrever_xml(root, caminho)
    return caminho
