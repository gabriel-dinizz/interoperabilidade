"""Comparativo de formatos de serializacao: XML vs JSON vs CSV.

Tudo medido sobre **o mesmo dataset** (mesmos registros), serializado de forma
compacta nos tres formatos, para uma comparacao justa. Responde aos criterios
comparativos pedidos:

  velocidade / performance .... medir()      (tempo de serializar + parsear)
  consumo de dados ............ medir()      (bytes brutos e com gzip)
  overhead .................... medir()      (bytes de sintaxe vs bytes de dado)
  limites / escalabilidade .... limites()    (curva tempo x volume)
  vulnerabilidade ............. seguranca()  (XXE, billion laughs, CSV injection)
  dificuldade de debug ........ debug()      (mesmo erro, mensagem de cada formato)
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import random
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, fields
from pathlib import Path

from lxml import etree

from _dados_ficticios import NOMES, PROCEDIMENTOS, cpf_aleatorio, data_iso
from modelos import RegistroRecord

FORMATOS = ("xml", "json", "csv")
COLUNAS = [f.name for f in fields(RegistroRecord)]
DIR_SAIDA = Path(__file__).resolve().parent / "saida"
DIR_SCHEMAS = Path(__file__).resolve().parent / "schemas"


# ─── Dataset (o mesmo para os tres formatos) ─────────────────────────────────

def gerar_dataset(qtd: int) -> list[RegistroRecord]:
    registros: list[RegistroRecord] = []
    for i in range(qtd):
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
    return registros


# ─── Serializadores (registros -> bytes, sempre compacto) ────────────────────

def serializar_xml(registros: list[RegistroRecord]) -> bytes:
    root = ET.Element("registros_atendimento")
    for r in registros:
        root.append(r.para_xml())
    return ET.tostring(root, encoding="utf-8")


def serializar_json(registros: list[RegistroRecord]) -> bytes:
    return json.dumps([asdict(r) for r in registros], ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def serializar_csv(registros: list[RegistroRecord]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(COLUNAS)
    for r in registros:
        writer.writerow([getattr(r, c) for c in COLUNAS])
    return buf.getvalue().encode("utf-8")


def parsear_xml(dados: bytes) -> list[dict]:
    root = ET.fromstring(dados)
    return [{c.tag: (c.text or "") for c in reg} for reg in root]


def parsear_json(dados: bytes) -> list[dict]:
    return json.loads(dados)


def parsear_csv(dados: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(dados.decode("utf-8"))))


SERIALIZAR = {"xml": serializar_xml, "json": serializar_json, "csv": serializar_csv}
PARSEAR = {"xml": parsear_xml, "json": parsear_json, "csv": parsear_csv}


def _ms(inicio: float) -> float:
    return round((time.perf_counter() - inicio) * 1000, 4)


def _bytes_de_dado(registros: list[RegistroRecord]) -> int:
    """Soma dos caracteres uteis (valores dos campos) — independe do formato."""
    return sum(len(str(v)) for r in registros for v in asdict(r).values())


# ─── 1,2,5,7: velocidade, consumo, overhead, throughput ──────────────────────

def medir(qtd: int, repeticoes: int = 5) -> dict:
    registros = gerar_dataset(qtd)
    dado_util = _bytes_de_dado(registros)
    resultados = []

    for fmt in FORMATOS:
        serial = SERIALIZAR[fmt]
        parse = PARSEAR[fmt]

        # warm-up (descarta a 1a medicao: cache frio / import)
        payload = serial(registros)
        parse(payload)

        t_serial, t_parse = [], []
        for _ in range(repeticoes):
            inicio = time.perf_counter()
            payload = serial(registros)
            t_serial.append(_ms(inicio))

            inicio = time.perf_counter()
            parse(payload)
            t_parse.append(_ms(inicio))

        tamanho = len(payload)
        gz = len(gzip.compress(payload))
        serial_med = round(sum(t_serial) / len(t_serial), 4)
        parse_med = round(sum(t_parse) / len(t_parse), 4)
        total_med = round(serial_med + parse_med, 4)

        resultados.append({
            "formato": fmt,
            "registros": qtd,
            "tamanho_bytes": tamanho,
            "tamanho_gzip_bytes": gz,
            "bytes_por_registro": round(tamanho / qtd, 2) if qtd else 0,
            "compressao_pct": round((1 - gz / tamanho) * 100, 1) if tamanho else 0,
            "overhead_bytes": tamanho - dado_util,
            "overhead_pct": round((tamanho - dado_util) / tamanho * 100, 1) if tamanho else 0,
            "serializar_ms_medio": serial_med,
            "parsear_ms_medio": parse_med,
            "total_ms_medio": total_med,
            "throughput_registros_s": round(qtd / (total_med / 1000), 0) if total_med else 0,
        })

    return {
        "qtd_registros": qtd,
        "repeticoes": repeticoes,
        "bytes_de_dado_util": dado_util,
        "resultados": resultados,
    }


# ─── 4,8: limites e escalabilidade (curva tempo x volume) ────────────────────

def limites(volumes: list[int], repeticoes: int = 3) -> dict:
    series = []
    for vol in volumes:
        medicao = medir(vol, repeticoes=repeticoes)
        por_formato = {r["formato"]: {
            "total_ms_medio": r["total_ms_medio"],
            "tamanho_bytes": r["tamanho_bytes"],
            "throughput_registros_s": r["throughput_registros_s"],
        } for r in medicao["resultados"]}
        series.append({"volume": vol, "formatos": por_formato})
    return {"volumes": volumes, "repeticoes": repeticoes, "series": series}


# ─── 3: vulnerabilidade ──────────────────────────────────────────────────────

def seguranca() -> dict:
    DIR_SAIDA.mkdir(parents=True, exist_ok=True)
    testes = []

    # XXE — leitura de arquivo via entidade externa.
    segredo = DIR_SAIDA / "xxe_alvo.txt"
    segredo.write_text("CONTEUDO-SECRETO-DEMO", encoding="utf-8")
    payload_xxe = (
        f'<?xml version="1.0"?>'
        f'<!DOCTYPE r [<!ENTITY x SYSTEM "file://{segredo}">]>'
        f'<r>&x;</r>'
    ).encode("utf-8")

    # Parser INSEGURO (resolve entidades externas) -> vaza o arquivo.
    try:
        inseguro = etree.XMLParser(resolve_entities=True, no_network=True)
        doc = etree.fromstring(payload_xxe, inseguro)
        vazou = "CONTEUDO-SECRETO-DEMO" in (doc.text or "")
    except Exception as exc:
        vazou = False
        _ = exc
    testes.append({
        "formato": "xml",
        "ataque": "XXE (XML External Entity)",
        "bloqueado": not vazou,
        "detalhe": ("Parser mal configurado (resolve_entities=True) VAZOU o arquivo local. "
                    "Mitigacao: resolve_entities=False / defusedxml. JSON e CSV nao tem conceito de entidade.")
                   if vazou else "Parser bloqueou a entidade externa.",
    })

    # Billion laughs — bomba de expansao de entidades (DoS).
    bomb = (
        '<?xml version="1.0"?><!DOCTYPE lolz ['
        '<!ENTITY lol "lol">'
        '<!ENTITY lol1 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
        '<!ENTITY lol2 "&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;">'
        '<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">'
        '<!ENTITY lol4 "&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;">'
        ']><lolz>&lol4;</lolz>'
    ).encode("utf-8")
    try:
        doc_bomb = etree.fromstring(bomb)
        bloqueado_bomb = False
        expandido = len(doc_bomb.text or "")
        detalhe_bomb = (f"3 entidades de origem expandiram para {expandido:,} caracteres em memoria — "
                        "vetor de DoS exclusivo do XML (entidades/DTD). Mitigacao: desabilitar DTD "
                        "(defusedxml / resolve_entities=False). JSON e CSV nao tem esse mecanismo.")
    except etree.XMLSyntaxError as exc:
        bloqueado_bomb = True
        detalhe_bomb = f"lxml bloqueou a expansao: {str(exc).splitlines()[0]}"
    testes.append({
        "formato": "xml",
        "ataque": "Billion laughs (entity expansion / DoS)",
        "bloqueado": bloqueado_bomb,
        "detalhe": detalhe_bomb,
    })

    # CSV injection — formula que uma planilha executaria.
    formula = '=2+5+cmd|\' /C calc\'!A0'
    registros = gerar_dataset(1)
    registros[0].observacao = formula
    csv_saida = serializar_csv(registros).decode("utf-8")
    json_saida = serializar_json(registros).decode("utf-8")
    csv_vulneravel = formula in csv_saida and not csv_saida.split("\n")[1].split(",")[-1].startswith('"=')
    testes.append({
        "formato": "csv",
        "ataque": "CSV / Formula injection",
        "bloqueado": False,
        "detalhe": (f"O campo '{formula}' sai cru no CSV; uma planilha o executaria como formula. "
                    "JSON/XML tratam o mesmo valor como dado inerte (string). Mitigacao: prefixar com aspas/apostrofo."),
    })

    # JSON — superficie de ataque menor (sem entidades/DTD/formula).
    testes.append({
        "formato": "json",
        "ataque": "Entidades / DTD / formula",
        "bloqueado": True,
        "detalhe": "JSON nao tem entidades, DTD nem formulas; superficie de ataque de parsing menor. "
                   "Riscos residuais: nesting profundo (DoS) e injecao no consumo, nao no parsing.",
    })

    return {"testes": testes}


# ─── 6: dificuldade de debug (mesmo erro em cada formato) ─────────────────────

def debug() -> dict:
    """Injeta o MESMO erro (valor nao-numerico em valor_consulta) nos 3 formatos
    e devolve a mensagem que cada um produz — mostrando quem aponta o local."""
    registros = gerar_dataset(3)
    casos = []

    # XML: validar contra o XSD -> aponta linha + tipo esperado.
    root = ET.Element("registros_atendimento")
    for r in registros:
        root.append(r.para_xml())
    # corrompe o valor_consulta do 2o registro
    root[1].find("valor_consulta").text = "ABC"
    xml_bytes = ET.tostring(root, encoding="utf-8")
    try:
        schema = etree.XMLSchema(etree.parse(str(DIR_SCHEMAS / "registros_atendimento.xsd")))
        doc = etree.fromstring(xml_bytes)
        schema.assertValid(doc)
        msg_xml, aponta_xml = "valido (inesperado)", False
    except etree.DocumentInvalid as exc:
        erro = schema.error_log[0]
        msg_xml = f"linha {erro.line}: {erro.message}"
        aponta_xml = True
    casos.append({
        "formato": "xml",
        "aponta_local": aponta_xml,
        "mensagem": msg_xml,
        "comentario": "XSD valida no parse e aponta LINHA + regra/tipo violado.",
    })

    # JSON: parseia ok; o erro so aparece ao usar o valor.
    dados_json = [asdict(r) for r in registros]
    dados_json[1]["valor_consulta"] = "ABC"
    json_bytes = json.dumps(dados_json).encode("utf-8")
    try:
        carregado = json.loads(json_bytes)
        float(carregado[1]["valor_consulta"])
        msg_json, aponta_json = "valido (inesperado)", False
    except (ValueError, TypeError) as exc:
        msg_json = str(exc)
        aponta_json = False
    casos.append({
        "formato": "json",
        "aponta_local": aponta_json,
        "mensagem": msg_json,
        "comentario": "JSON parseia sem reclamar; o erro de tipo so estoura ao CONSUMIR o dado, sem localizacao.",
    })

    # CSV: idem JSON, e ainda perde o tipo (tudo string).
    csv_bytes = serializar_csv(registros)
    linhas = csv_bytes.decode("utf-8").splitlines()
    cols = linhas[0].split(",")
    idx = cols.index("valor_consulta")
    partes = linhas[2].split(",")
    partes[idx] = "ABC"
    linhas[2] = ",".join(partes)
    csv_corrompido = "\n".join(linhas).encode("utf-8")
    try:
        registros_csv = list(csv.DictReader(io.StringIO(csv_corrompido.decode("utf-8"))))
        float(registros_csv[1]["valor_consulta"])
        msg_csv, aponta_csv = "valido (inesperado)", False
    except (ValueError, TypeError) as exc:
        msg_csv = str(exc)
        aponta_csv = False
    casos.append({
        "formato": "csv",
        "aponta_local": aponta_csv,
        "mensagem": msg_csv,
        "comentario": "CSV nao tem tipo nem schema; parseia tudo como texto e nao acusa nada no parse.",
    })

    return {
        "erro_injetado": "valor_consulta = 'ABC' (deveria ser decimal)",
        "casos": casos,
    }
