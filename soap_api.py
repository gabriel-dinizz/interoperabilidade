"""Servico SOAP do Sistema Financeiro (Entrega 4 — Web Service).

App independente da API REST (Entrega 5): roda na porta 8001 e nao altera
nenhum modulo existente. XML no fio (envelope SOAP 1.1), mesma persistencia
XML em `saida/` via armazenamento.py / armazenamento_soap.py.

  POST /soap        -> endpoint unico; a operacao vai no Body do envelope
  GET  /soap?wsdl   -> contrato WSDL
  GET  /ui          -> pagina de demonstracao
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from lxml import etree

import armazenamento
import armazenamento_soap
import importador_atendimento
from governanca import audit_middleware, logger

SOAP_ENV = "http://schemas.xmlsoap.org/soap/envelope/"
TNS = "http://financeiro.interoperabilidade/soap"
WSDL_FILE = Path(__file__).resolve().parent / "schemas" / "financeiro.wsdl"
UI_FILE = Path(__file__).resolve().parent / "static" / "soap.html"
STATUS_VALIDOS = {"REGULAR", "PENDENTE", "BLOQUEADO"}

# Parser endurecido: sem entidades/DTD/rede -> mitiga XXE e billion laughs
PARSER = etree.XMLParser(
    resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False
)

app = FastAPI(
    title="Sistema Financeiro - SOAP (Entrega 4)",
    version="1.0.0",
    description="Web Service SOAP 1.1 com WSDL e 5 operacoes. XML no fio.",
)
app.middleware("http")(audit_middleware)


class SoapFault(Exception):
    def __init__(self, codigo: str, mensagem: str):
        self.codigo = codigo
        self.mensagem = mensagem


# ─── Helpers XML ─────────────────────────────────────────────────────────────

def _txt(elem: etree._Element, tag: str, default: str = "") -> str:
    """Texto de um filho, tolerante a payload com ou sem namespace."""
    filho = elem.find(f"{{{TNS}}}{tag}")
    if filho is None:
        filho = elem.find(tag)
    if filho is None or filho.text is None:
        return default
    return filho.text.strip()


def _int(elem: etree._Element, tag: str, default: int = 0) -> int:
    bruto = _txt(elem, tag)
    if not bruto:
        return default
    try:
        return int(bruto)
    except ValueError:
        raise SoapFault("Client", f"Campo '{tag}' deve ser inteiro, recebido '{bruto}'")


def _float(elem: etree._Element, tag: str, default: float = 0.0) -> float:
    bruto = _txt(elem, tag)
    if not bruto:
        return default
    try:
        return float(bruto)
    except ValueError:
        raise SoapFault("Client", f"Campo '{tag}' deve ser decimal, recebido '{bruto}'")


def _el(parent: etree._Element, tag: str, texto=None) -> etree._Element:
    e = etree.SubElement(parent, f"{{{TNS}}}{tag}")
    if texto is not None:
        e.text = str(texto)
    return e


def _envelope_resposta(conteudo: etree._Element, request_id: str | None) -> Response:
    env = etree.Element(f"{{{SOAP_ENV}}}Envelope", nsmap={"soap": SOAP_ENV, "fin": TNS})
    header = etree.SubElement(env, f"{{{SOAP_ENV}}}Header")
    if request_id:
        etree.SubElement(header, f"{{{TNS}}}RequestId").text = request_id
    body = etree.SubElement(env, f"{{{SOAP_ENV}}}Body")
    body.append(conteudo)
    xml = etree.tostring(env, xml_declaration=True, encoding="utf-8", pretty_print=True)
    return Response(content=xml, media_type="text/xml; charset=utf-8")


def _fault(codigo: str, mensagem: str) -> Response:
    """SOAP Fault 1.1 — status HTTP 500 conforme a especificacao."""
    env = etree.Element(f"{{{SOAP_ENV}}}Envelope", nsmap={"soap": SOAP_ENV})
    body = etree.SubElement(env, f"{{{SOAP_ENV}}}Body")
    fault = etree.SubElement(body, f"{{{SOAP_ENV}}}Fault")
    etree.SubElement(fault, "faultcode").text = f"soap:{codigo}"
    etree.SubElement(fault, "faultstring").text = mensagem
    xml = etree.tostring(env, xml_declaration=True, encoding="utf-8", pretty_print=True)
    return Response(content=xml, media_type="text/xml; charset=utf-8", status_code=500)


# ─── Operacoes (Body -> elemento de resposta) ───────────────────────────────

def op_importar_pacientes_atendimento(req: etree._Element) -> etree._Element:
    base_url = _txt(req, "atendimento_base_url") or None
    try:
        resultado = importador_atendimento.importar_pacientes(base_url)
    except importador_atendimento.ImportacaoAtendimentoErro as exc:
        raise SoapFault("Server", str(exc))

    resp = etree.Element(f"{{{TNS}}}importarPacientesAtendimentoResponse", nsmap={"fin": TNS})
    _el(resp, "mensagem", "Importacao de pacientes concluida")
    for campo in (
        "origem",
        "total_recebidos",
        "criados",
        "atualizados",
        "existentes",
        "ignorados",
        "duracao_ms",
    ):
        _el(resp, campo, resultado[campo])
    return resp


def op_registrar_atendimento(req: etree._Element) -> etree._Element:
    id_atendimento = _int(req, "id_atendimento")
    cpf = _txt(req, "cpf_paciente")
    if not cpf or not id_atendimento:
        raise SoapFault("Client", "Campos obrigatorios: id_atendimento e cpf_paciente")
    armazenamento.registrar_atendimento({
        "id_atendimento": id_atendimento,
        "cpf_paciente": cpf,
        "data_atendimento": _txt(req, "data_atendimento"),
        "tipo_atendimento": _txt(req, "tipo_atendimento"),
        "cid": _txt(req, "cid"),
        "codigo_tuss": _txt(req, "codigo_tuss"),
        "convenio": _txt(req, "convenio", "PARTICULAR"),
        "carteirinha": _txt(req, "carteirinha"),
        "qtd_medicamentos": _int(req, "qtd_medicamentos"),
        "valor_total": _float(req, "valor_total"),
    })
    resp = etree.Element(f"{{{TNS}}}registrarAtendimentoResponse", nsmap={"fin": TNS})
    _el(resp, "mensagem", "Atendimento recebido para faturamento")
    _el(resp, "id_atendimento", id_atendimento)
    return resp


def op_consultar_status(req: etree._Element) -> etree._Element:
    cpf = _txt(req, "cpf")
    status = armazenamento.obter_status(cpf)
    if status is None:
        raise SoapFault("Client", f"Paciente nao encontrado: {cpf}")
    resp = etree.Element(f"{{{TNS}}}consultarStatusFinanceiroResponse", nsmap={"fin": TNS})
    for campo, valor in status.items():
        _el(resp, campo, valor)
    return resp


def op_atualizar_status(req: etree._Element) -> etree._Element:
    cpf = _txt(req, "cpf")
    status = _txt(req, "status_financeiro")
    if status not in STATUS_VALIDOS:
        raise SoapFault("Client", f"status_financeiro invalido '{status}'; use REGULAR, PENDENTE ou BLOQUEADO")
    ok = armazenamento_soap.atualizar_status(
        cpf=cpf,
        status_financeiro=status,
        qtd_pendencias=_int(req, "qtd_pendencias"),
        valor_total_pendente=_float(req, "valor_total_pendente"),
        observacao=_txt(req, "observacao"),
        permite_atendimento=_txt(req, "permite_atendimento") or None,
    )
    if not ok:
        raise SoapFault("Client", f"Paciente nao encontrado: {cpf}")
    resp = etree.Element(f"{{{TNS}}}atualizarStatusFinanceiroResponse", nsmap={"fin": TNS})
    _el(resp, "mensagem", f"Status atualizado para {status}")
    return resp


def op_consultar_faturamento(req: etree._Element) -> etree._Element:
    cpf = _txt(req, "cpf")
    atendimentos = armazenamento_soap.listar_faturamento(cpf)
    resp = etree.Element(f"{{{TNS}}}consultarFaturamentoResponse", nsmap={"fin": TNS})
    for atendimento in atendimentos:
        item = _el(resp, "atendimento")
        for campo, valor in atendimento.items():
            _el(item, campo, valor)
    return resp


OPERACOES = {
    "importarPacientesAtendimento": op_importar_pacientes_atendimento,
    "registrarAtendimento": op_registrar_atendimento,
    "consultarStatusFinanceiro": op_consultar_status,
    "atualizarStatusFinanceiro": op_atualizar_status,
    "consultarFaturamento": op_consultar_faturamento,
}


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/", tags=["meta"])
def raiz() -> dict[str, str]:
    return {
        "servico": "soap-financeiro-service",
        "entrega": "4 - Web Service SOAP",
        "endpoint": "POST /soap",
        "wsdl": "/soap?wsdl",
        "ui": "/ui",
        "operacoes": ", ".join(OPERACOES),
    }


@app.get("/ui", response_class=FileResponse, tags=["meta"])
def ui() -> FileResponse:
    return FileResponse(UI_FILE, media_type="text/html")


@app.get("/soap", tags=["soap"])
def wsdl(request: Request):
    if "wsdl" in request.query_params:
        return FileResponse(WSDL_FILE, media_type="text/xml")
    return raiz()


@app.post("/soap", tags=["soap"])
async def soap_endpoint(request: Request) -> Response:
    corpo = await request.body()
    try:
        envelope = etree.fromstring(corpo, parser=PARSER)
    except etree.XMLSyntaxError as exc:
        return _fault("Client", f"Envelope XML invalido: {exc}")

    # Header: RequestId de auditoria (opcional), ecoado na resposta
    request_id = None
    header = envelope.find(f"{{{SOAP_ENV}}}Header")
    if header is not None:
        rid = header.find(f"{{{TNS}}}RequestId")
        if rid is None:
            rid = header.find("RequestId")
        if rid is not None and rid.text:
            request_id = rid.text.strip()

    body = envelope.find(f"{{{SOAP_ENV}}}Body")
    if body is None:
        return _fault("Client", "Envelope sem soap:Body")
    filhos = [f for f in body if isinstance(f.tag, str)]
    if not filhos:
        return _fault("Client", "soap:Body vazio — informe a operacao")

    nome = etree.QName(filhos[0]).localname
    handler = OPERACOES.get(nome)
    if handler is None:
        return _fault("Client", f"Operacao desconhecida: {nome}. Validas: {', '.join(OPERACOES)}")

    logger.info("soap operacao=%s request_id=%s", nome, request_id or "-")
    try:
        conteudo = handler(filhos[0])
    except SoapFault as falta:
        return _fault(falta.codigo, falta.mensagem)
    except Exception:  # nunca vazar stack trace no fio
        logger.exception("soap erro interno na operacao %s", nome)
        return _fault("Server", f"Erro interno ao processar {nome}")
    return _envelope_resposta(conteudo, request_id)
