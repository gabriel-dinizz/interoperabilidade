# Entrega 4 — Serviço SOAP: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Serviço SOAP 1.1 com WSDL e 5 operações na porta 8001, reusando a persistência XML existente, sem alterar nenhum arquivo da Entrega 5.

**Architecture:** App FastAPI independente (`soap_api.py`) com um endpoint `POST /soap` que parseia o envelope com lxml (entidades desabilitadas), despacha pela tag do Body e responde XML SOAP; WSDL escrito à mão servido em `GET /soap?wsdl`; página de demo própria em `GET /ui`. Persistência nova isolada em `armazenamento_soap.py`, que importa helpers de `armazenamento.py` (intocado) e opera nos mesmos `saida/*.xml`.

**Tech Stack:** Python 3.13, FastAPI + uvicorn (já instalados), lxml (já instalado), stdlib `urllib` no cliente. Zero dependências novas. Sem pytest no repo: verificação por script-cliente e comandos com saída esperada.

**Contexto de execução:** venv em `.venv\` na raiz do repo. Todos os comandos abaixo assumem cwd = raiz do repo. O servidor REST da Entrega 5 (porta 8000) não é tocado.

---

### Task 1: Persistência extra (`armazenamento_soap.py`)

**Files:**
- Create: `armazenamento_soap.py`

- [ ] **Step 1: Escrever o módulo completo**

```python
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
```

- [ ] **Step 2: Verificar com smoke test (usa os dados reais de saida/)**

Run (PowerShell, na raiz do repo):
```powershell
& .venv\Scripts\python.exe -c "import armazenamento, armazenamento_soap as s; armazenamento.registrar_paciente({'cpf':'11122233344','nome':'TESTE PLANO'}); print('atualizar:', s.atualizar_status('11122233344','BLOQUEADO',3,1500.0,'teste plano')); print('status:', armazenamento.obter_status('11122233344')['status_financeiro']); print('inexistente:', s.atualizar_status('00000000000','REGULAR',0,0.0,'')); print('faturamento:', s.listar_faturamento('06156977392'))"
```
Expected:
```
atualizar: True
status: BLOQUEADO
inexistente: False
faturamento: [{'id_atendimento': '18', ...}]
```
(o dict do faturamento existe porque o atendimento 18 foi registrado nos testes REST; se `saida/` estiver vazio, `faturamento: []` também é correto)

- [ ] **Step 3: Commit**

```powershell
git add armazenamento_soap.py
git commit -m "Entrega 4: persistencia extra do SOAP (atualizar_status, listar_faturamento)"
```

---

### Task 2: WSDL (`schemas/financeiro.wsdl`)

**Files:**
- Create: `schemas/financeiro.wsdl`

- [ ] **Step 1: Escrever o WSDL completo (document/literal, SOAP 1.1)**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions name="FinanceiroService"
    targetNamespace="http://financeiro.interoperabilidade/soap"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="http://financeiro.interoperabilidade/soap">

  <!-- ============ TYPES: contratos XSD das 5 operacoes ============ -->
  <wsdl:types>
    <xs:schema targetNamespace="http://financeiro.interoperabilidade/soap"
               elementFormDefault="qualified">

      <xs:element name="cadastrarPaciente">
        <xs:complexType><xs:sequence>
          <xs:element name="cpf" type="xs:string"/>
          <xs:element name="nome" type="xs:string"/>
          <xs:element name="data_nasc" type="xs:string" minOccurs="0"/>
          <xs:element name="telefone" type="xs:string" minOccurs="0"/>
          <xs:element name="email" type="xs:string" minOccurs="0"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="cadastrarPacienteResponse">
        <xs:complexType><xs:sequence>
          <xs:element name="mensagem" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>

      <xs:element name="registrarAtendimento">
        <xs:complexType><xs:sequence>
          <xs:element name="id_atendimento" type="xs:int"/>
          <xs:element name="cpf_paciente" type="xs:string"/>
          <xs:element name="data_atendimento" type="xs:string"/>
          <xs:element name="tipo_atendimento" type="xs:string"/>
          <xs:element name="cid" type="xs:string" minOccurs="0"/>
          <xs:element name="codigo_tuss" type="xs:string" minOccurs="0"/>
          <xs:element name="convenio" type="xs:string" minOccurs="0"/>
          <xs:element name="carteirinha" type="xs:string" minOccurs="0"/>
          <xs:element name="qtd_medicamentos" type="xs:int" minOccurs="0"/>
          <xs:element name="valor_total" type="xs:decimal" minOccurs="0"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="registrarAtendimentoResponse">
        <xs:complexType><xs:sequence>
          <xs:element name="mensagem" type="xs:string"/>
          <xs:element name="id_atendimento" type="xs:int"/>
        </xs:sequence></xs:complexType>
      </xs:element>

      <xs:element name="consultarStatusFinanceiro">
        <xs:complexType><xs:sequence>
          <xs:element name="cpf" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="consultarStatusFinanceiroResponse">
        <xs:complexType><xs:sequence>
          <xs:element name="cpf_paciente" type="xs:string"/>
          <xs:element name="status_financeiro" type="xs:string"/>
          <xs:element name="permite_atendimento" type="xs:string"/>
          <xs:element name="qtd_pendencias" type="xs:int"/>
          <xs:element name="valor_total_pendente" type="xs:decimal"/>
          <xs:element name="observacao" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>

      <xs:element name="atualizarStatusFinanceiro">
        <xs:complexType><xs:sequence>
          <xs:element name="cpf" type="xs:string"/>
          <xs:element name="status_financeiro" type="xs:string"/>
          <xs:element name="qtd_pendencias" type="xs:int"/>
          <xs:element name="valor_total_pendente" type="xs:decimal"/>
          <xs:element name="observacao" type="xs:string"/>
          <xs:element name="permite_atendimento" type="xs:string" minOccurs="0"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="atualizarStatusFinanceiroResponse">
        <xs:complexType><xs:sequence>
          <xs:element name="mensagem" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>

      <xs:element name="consultarFaturamento">
        <xs:complexType><xs:sequence>
          <xs:element name="cpf" type="xs:string"/>
        </xs:sequence></xs:complexType>
      </xs:element>
      <xs:element name="consultarFaturamentoResponse">
        <xs:complexType><xs:sequence>
          <xs:element name="atendimento" minOccurs="0" maxOccurs="unbounded">
            <xs:complexType><xs:sequence>
              <xs:element name="id_atendimento" type="xs:string"/>
              <xs:element name="cpf_paciente" type="xs:string"/>
              <xs:element name="data_atendimento" type="xs:string"/>
              <xs:element name="tipo_atendimento" type="xs:string"/>
              <xs:element name="cid" type="xs:string" minOccurs="0"/>
              <xs:element name="codigo_tuss" type="xs:string" minOccurs="0"/>
              <xs:element name="convenio" type="xs:string" minOccurs="0"/>
              <xs:element name="carteirinha" type="xs:string" minOccurs="0"/>
              <xs:element name="qtd_medicamentos" type="xs:string" minOccurs="0"/>
              <xs:element name="valor_total" type="xs:string" minOccurs="0"/>
            </xs:sequence></xs:complexType>
          </xs:element>
        </xs:sequence></xs:complexType>
      </xs:element>
    </xs:schema>
  </wsdl:types>

  <!-- ============ MESSAGES ============ -->
  <wsdl:message name="cadastrarPacienteIn"><wsdl:part name="parameters" element="tns:cadastrarPaciente"/></wsdl:message>
  <wsdl:message name="cadastrarPacienteOut"><wsdl:part name="parameters" element="tns:cadastrarPacienteResponse"/></wsdl:message>
  <wsdl:message name="registrarAtendimentoIn"><wsdl:part name="parameters" element="tns:registrarAtendimento"/></wsdl:message>
  <wsdl:message name="registrarAtendimentoOut"><wsdl:part name="parameters" element="tns:registrarAtendimentoResponse"/></wsdl:message>
  <wsdl:message name="consultarStatusFinanceiroIn"><wsdl:part name="parameters" element="tns:consultarStatusFinanceiro"/></wsdl:message>
  <wsdl:message name="consultarStatusFinanceiroOut"><wsdl:part name="parameters" element="tns:consultarStatusFinanceiroResponse"/></wsdl:message>
  <wsdl:message name="atualizarStatusFinanceiroIn"><wsdl:part name="parameters" element="tns:atualizarStatusFinanceiro"/></wsdl:message>
  <wsdl:message name="atualizarStatusFinanceiroOut"><wsdl:part name="parameters" element="tns:atualizarStatusFinanceiroResponse"/></wsdl:message>
  <wsdl:message name="consultarFaturamentoIn"><wsdl:part name="parameters" element="tns:consultarFaturamento"/></wsdl:message>
  <wsdl:message name="consultarFaturamentoOut"><wsdl:part name="parameters" element="tns:consultarFaturamentoResponse"/></wsdl:message>

  <!-- ============ PORTTYPE: as 5 operacoes ============ -->
  <wsdl:portType name="FinanceiroPortType">
    <wsdl:operation name="cadastrarPaciente">
      <wsdl:input message="tns:cadastrarPacienteIn"/>
      <wsdl:output message="tns:cadastrarPacienteOut"/>
    </wsdl:operation>
    <wsdl:operation name="registrarAtendimento">
      <wsdl:input message="tns:registrarAtendimentoIn"/>
      <wsdl:output message="tns:registrarAtendimentoOut"/>
    </wsdl:operation>
    <wsdl:operation name="consultarStatusFinanceiro">
      <wsdl:input message="tns:consultarStatusFinanceiroIn"/>
      <wsdl:output message="tns:consultarStatusFinanceiroOut"/>
    </wsdl:operation>
    <wsdl:operation name="atualizarStatusFinanceiro">
      <wsdl:input message="tns:atualizarStatusFinanceiroIn"/>
      <wsdl:output message="tns:atualizarStatusFinanceiroOut"/>
    </wsdl:operation>
    <wsdl:operation name="consultarFaturamento">
      <wsdl:input message="tns:consultarFaturamentoIn"/>
      <wsdl:output message="tns:consultarFaturamentoOut"/>
    </wsdl:operation>
  </wsdl:portType>

  <!-- ============ BINDING SOAP 1.1 ============ -->
  <wsdl:binding name="FinanceiroBinding" type="tns:FinanceiroPortType">
    <soap:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="cadastrarPaciente">
      <soap:operation soapAction="http://financeiro.interoperabilidade/soap/cadastrarPaciente"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
    <wsdl:operation name="registrarAtendimento">
      <soap:operation soapAction="http://financeiro.interoperabilidade/soap/registrarAtendimento"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
    <wsdl:operation name="consultarStatusFinanceiro">
      <soap:operation soapAction="http://financeiro.interoperabilidade/soap/consultarStatusFinanceiro"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
    <wsdl:operation name="atualizarStatusFinanceiro">
      <soap:operation soapAction="http://financeiro.interoperabilidade/soap/atualizarStatusFinanceiro"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
    <wsdl:operation name="consultarFaturamento">
      <soap:operation soapAction="http://financeiro.interoperabilidade/soap/consultarFaturamento"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
  </wsdl:binding>

  <!-- ============ SERVICE ============ -->
  <wsdl:service name="FinanceiroService">
    <wsdl:port name="FinanceiroPort" binding="tns:FinanceiroBinding">
      <soap:address location="http://localhost:8001/soap"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
```

- [ ] **Step 2: Verificar que o WSDL é XML bem-formado**

Run:
```powershell
& .venv\Scripts\python.exe -c "from lxml import etree; d = etree.parse('schemas/financeiro.wsdl'); ops = d.findall('.//{http://schemas.xmlsoap.org/wsdl/}portType/{http://schemas.xmlsoap.org/wsdl/}operation'); print('WSDL OK, operacoes:', len(ops))"
```
Expected: `WSDL OK, operacoes: 5`

- [ ] **Step 3: Commit**

```powershell
git add schemas/financeiro.wsdl
git commit -m "Entrega 4: WSDL do servico Financeiro (5 operacoes, doc/literal)"
```

---

### Task 3: Servidor SOAP (`soap_api.py`)

**Files:**
- Create: `soap_api.py`

- [ ] **Step 1: Escrever o servidor completo**

```python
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

def op_cadastrar_paciente(req: etree._Element) -> etree._Element:
    cpf, nome = _txt(req, "cpf"), _txt(req, "nome")
    if not cpf or not nome:
        raise SoapFault("Client", "Campos obrigatorios: cpf e nome")
    criado = armazenamento.registrar_paciente({
        "cpf": cpf,
        "nome": nome,
        "data_nasc": _txt(req, "data_nasc"),
        "telefone": _txt(req, "telefone"),
        "email": _txt(req, "email"),
    })
    resp = etree.Element(f"{{{TNS}}}cadastrarPacienteResponse", nsmap={"fin": TNS})
    _el(resp, "mensagem", "Paciente cadastrado" if criado else "Paciente ja cadastrado (idempotente)")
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
    "cadastrarPaciente": op_cadastrar_paciente,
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
    except Exception as exc:  # nunca vazar stack trace no fio
        logger.exception("soap erro interno na operacao %s", nome)
        return _fault("Server", f"Erro interno ao processar {nome}")
    return _envelope_resposta(conteudo, request_id)
```

- [ ] **Step 2: Subir o servidor SOAP (porta 8001, em background)**

Run:
```powershell
& .venv\Scripts\python.exe -m uvicorn soap_api:app --port 8001
```
Expected no log: `Uvicorn running on http://127.0.0.1:8001`

- [ ] **Step 3: Verificar WSDL servido e Fault de operação desconhecida**

Run:
```powershell
(Invoke-WebRequest -Uri "http://127.0.0.1:8001/soap?wsdl").StatusCode
```
Expected: `200`

Run (envelope com operação inválida — deve voltar Fault):
```powershell
$env = '<?xml version="1.0"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><foo/></soap:Body></soap:Envelope>'
try { Invoke-WebRequest -Uri "http://127.0.0.1:8001/soap" -Method Post -ContentType "text/xml" -Body $env } catch { $_.Exception.Response.StatusCode.value__; (New-Object IO.StreamReader($_.Exception.Response.GetResponseStream())).ReadToEnd() }
```
Expected: `500` e XML contendo `<faultstring>Operacao desconhecida: foo...`

- [ ] **Step 4: Verificar operação de sucesso (consultarStatusFinanceiro)**

Run:
```powershell
$env = '<?xml version="1.0"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:fin="http://financeiro.interoperabilidade/soap"><soap:Header><fin:RequestId>demo-001</fin:RequestId></soap:Header><soap:Body><fin:consultarStatusFinanceiro><fin:cpf>06156977392</fin:cpf></fin:consultarStatusFinanceiro></soap:Body></soap:Envelope>'
(Invoke-WebRequest -Uri "http://127.0.0.1:8001/soap" -Method Post -ContentType "text/xml" -Body $env).Content
```
Expected: envelope de resposta com `<fin:RequestId>demo-001</fin:RequestId>` no Header e `<fin:status_financeiro>...` no Body.

- [ ] **Step 5: Commit**

```powershell
git add soap_api.py
git commit -m "Entrega 4: servidor SOAP com envelope/header/body, 5 operacoes e faults"
```

---

### Task 4: Cliente de linha de comando (`cliente_soap.py`)

**Files:**
- Create: `cliente_soap.py`

- [ ] **Step 1: Escrever o cliente completo (stdlib, sem dependências)**

```python
"""Cliente SOAP de demonstracao (Entrega 4).

Executa as 5 operacoes contra http://127.0.0.1:8001/soap imprimindo
requisicao e resposta. Serve de teste de fumaca e plano B da apresentacao.

Uso: python cliente_soap.py
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8001/soap"
TNS = "http://financeiro.interoperabilidade/soap"
CPF_DEMO = "98765432100"


def envelope(operacao_xml: str, request_id: str) -> str:
    return f"""<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<soap:Envelope xmlns:soap=\"http://schemas.xmlsoap.org/soap/envelope/\"
               xmlns:fin=\"{TNS}\">
  <soap:Header>
    <fin:RequestId>{request_id}</fin:RequestId>
  </soap:Header>
  <soap:Body>
{operacao_xml}
  </soap:Body>
</soap:Envelope>"""


def chamar(nome: str, operacao_xml: str, esperado: str) -> bool:
    corpo = envelope(operacao_xml, f"cli-{nome}")
    req = urllib.request.Request(
        URL,
        data=corpo.encode("utf-8"),
        headers={"Content-Type": "text/xml; charset=utf-8",
                 "SOAPAction": f"{TNS}/{nome}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resposta:
            texto = resposta.read().decode("utf-8")
    except urllib.error.HTTPError as erro:  # faults vem com HTTP 500
        texto = erro.read().decode("utf-8")

    ok = esperado in texto
    print(f"\n{'=' * 70}\n[{nome}] {'OK' if ok else 'FALHOU (esperava: ' + esperado + ')'}")
    print("--- requisicao ---")
    print(corpo)
    print("--- resposta ---")
    print(texto)
    return ok


def main() -> int:
    resultados = [
        chamar(
            "cadastrarPaciente",
            f"""    <fin:cadastrarPaciente>
      <fin:cpf>{CPF_DEMO}</fin:cpf>
      <fin:nome>MARIA DEMO SOAP</fin:nome>
      <fin:data_nasc>1985-03-20</fin:data_nasc>
      <fin:telefone>47988887777</fin:telefone>
      <fin:email>maria@demo.com</fin:email>
    </fin:cadastrarPaciente>""",
            "Paciente",  # "Paciente cadastrado" ou "ja cadastrado" (idempotente)
        ),
        chamar(
            "registrarAtendimento",
            f"""    <fin:registrarAtendimento>
      <fin:id_atendimento>901</fin:id_atendimento>
      <fin:cpf_paciente>{CPF_DEMO}</fin:cpf_paciente>
      <fin:data_atendimento>2026-06-12</fin:data_atendimento>
      <fin:tipo_atendimento>CONSULTA</fin:tipo_atendimento>
      <fin:cid>I10</fin:cid>
      <fin:codigo_tuss>30601039</fin:codigo_tuss>
      <fin:convenio>PARTICULAR</fin:convenio>
      <fin:qtd_medicamentos>2</fin:qtd_medicamentos>
      <fin:valor_total>250.00</fin:valor_total>
    </fin:registrarAtendimento>""",
            "Atendimento recebido para faturamento",
        ),
        chamar(
            "consultarStatusFinanceiro",
            f"""    <fin:consultarStatusFinanceiro>
      <fin:cpf>{CPF_DEMO}</fin:cpf>
    </fin:consultarStatusFinanceiro>""",
            "status_financeiro",
        ),
        chamar(
            "atualizarStatusFinanceiro",
            f"""    <fin:atualizarStatusFinanceiro>
      <fin:cpf>{CPF_DEMO}</fin:cpf>
      <fin:status_financeiro>BLOQUEADO</fin:status_financeiro>
      <fin:qtd_pendencias>4</fin:qtd_pendencias>
      <fin:valor_total_pendente>3200.50</fin:valor_total_pendente>
      <fin:observacao>Bloqueado via SOAP na demo</fin:observacao>
    </fin:atualizarStatusFinanceiro>""",
            "Status atualizado para BLOQUEADO",
        ),
        chamar(
            "consultarFaturamento",
            f"""    <fin:consultarFaturamento>
      <fin:cpf>{CPF_DEMO}</fin:cpf>
    </fin:consultarFaturamento>""",
            "consultarFaturamentoResponse",
        ),
    ]
    total_ok = sum(resultados)
    print(f"\n{'=' * 70}\n{total_ok}/{len(resultados)} operacoes OK")
    return 0 if total_ok == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Rodar o cliente contra o servidor de pé**

Run (com o servidor da Task 3 ainda rodando):
```powershell
& .venv\Scripts\python.exe cliente_soap.py
```
Expected: imprime os 5 pares requisição/resposta e termina com `5/5 operacoes OK` (exit code 0).

- [ ] **Step 3: Verificar interoperabilidade com a Entrega 5 (REST lê o que o SOAP escreveu)**

Run (REST na 8000 precisa estar de pé):
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/pacientes/98765432100/status-financeiro" | ConvertTo-Json
```
Expected: JSON com `"status_financeiro": "BLOQUEADO"` e `"permite_atendimento": "N"` — o bloqueio feito via SOAP visível na API REST.

- [ ] **Step 4: Commit**

```powershell
git add cliente_soap.py
git commit -m "Entrega 4: cliente SOAP de demonstracao (5 operacoes via stdlib)"
```

---

### Task 5: Página de demo (`static/soap.html`)

**Files:**
- Create: `static/soap.html`

- [ ] **Step 1: Escrever a página completa**

```html
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sistema Financeiro — SOAP (Entrega 4)</title>
<style>
  :root {
    --bg: #0f172a; --card: #1e293b; --line: #334155; --text: #e2e8f0;
    --muted: #94a3b8; --accent: #38bdf8; --ok: #4ade80; --err: #f87171;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font: 15px/1.5 system-ui, Segoe UI, sans-serif; padding: 24px; }
  header { display: flex; align-items: baseline; gap: 16px; flex-wrap: wrap; margin-bottom: 20px; }
  h1 { font-size: 22px; }
  header a { color: var(--accent); text-decoration: none; font-size: 14px; }
  .badge { background: var(--accent); color: #082f49; font-weight: 700; font-size: 12px; padding: 2px 10px; border-radius: 999px; }
  .tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; }
  .tabs button { background: var(--card); color: var(--text); border: 1px solid var(--line); padding: 8px 14px; border-radius: 8px; cursor: pointer; font-size: 14px; }
  .tabs button.ativa { background: var(--accent); color: #082f49; font-weight: 700; border-color: var(--accent); }
  .grid { display: grid; grid-template-columns: 320px 1fr 1fr; gap: 16px; align-items: start; }
  @media (max-width: 1100px) { .grid { grid-template-columns: 1fr; } }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px; }
  .card h2 { font-size: 14px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; margin-bottom: 12px; }
  label { display: block; font-size: 13px; color: var(--muted); margin: 10px 0 4px; }
  input, select { width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; font-size: 14px; }
  .enviar { margin-top: 16px; width: 100%; background: var(--ok); color: #052e16; font-weight: 700; border: 0; padding: 10px; border-radius: 8px; cursor: pointer; font-size: 15px; }
  pre { background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 12px; font-size: 12.5px; overflow: auto; max-height: 480px; white-space: pre-wrap; word-break: break-word; }
  .status { margin-top: 8px; font-size: 13px; }
  .status.ok { color: var(--ok); } .status.err { color: var(--err); }
</style>
</head>
<body>
<header>
  <span class="badge">ENTREGA 4</span>
  <h1>Sistema Financeiro — Web Service SOAP</h1>
  <a href="/soap?wsdl" target="_blank">Abrir WSDL</a>
  <a href="http://localhost:8000/ui" target="_blank">Ir para a Entrega 5 (REST)</a>
</header>

<div class="tabs" id="tabs"></div>

<div class="grid">
  <div class="card">
    <h2 id="tituloOp">Parâmetros</h2>
    <div id="campos"></div>
    <button class="enviar" onclick="enviar()">Enviar requisição SOAP</button>
    <div class="status" id="status"></div>
  </div>
  <div class="card">
    <h2>Envelope de requisição (Header + Body)</h2>
    <pre id="reqPre">—</pre>
  </div>
  <div class="card">
    <h2>Envelope de resposta</h2>
    <pre id="respPre">—</pre>
  </div>
</div>

<script>
const TNS = "http://financeiro.interoperabilidade/soap";

const OPS = {
  cadastrarPaciente: {
    rotulo: "1. cadastrarPaciente",
    campos: [
      ["cpf", "CPF", "98765432100"],
      ["nome", "Nome", "MARIA DEMO SOAP"],
      ["data_nasc", "Data de nascimento", "1985-03-20"],
      ["telefone", "Telefone", "47988887777"],
      ["email", "E-mail", "maria@demo.com"],
    ],
  },
  registrarAtendimento: {
    rotulo: "2. registrarAtendimento",
    campos: [
      ["id_atendimento", "ID do atendimento", "901"],
      ["cpf_paciente", "CPF do paciente", "98765432100"],
      ["data_atendimento", "Data", "2026-06-12"],
      ["tipo_atendimento", "Tipo", "CONSULTA"],
      ["cid", "CID", "I10"],
      ["codigo_tuss", "Código TUSS", "30601039"],
      ["convenio", "Convênio", "PARTICULAR"],
      ["qtd_medicamentos", "Qtd. medicamentos", "2"],
      ["valor_total", "Valor total", "250.00"],
    ],
  },
  consultarStatusFinanceiro: {
    rotulo: "3. consultarStatusFinanceiro",
    campos: [["cpf", "CPF", "98765432100"]],
  },
  atualizarStatusFinanceiro: {
    rotulo: "4. atualizarStatusFinanceiro",
    campos: [
      ["cpf", "CPF", "98765432100"],
      ["status_financeiro", "Status (REGULAR/PENDENTE/BLOQUEADO)", "BLOQUEADO"],
      ["qtd_pendencias", "Qtd. pendências", "4"],
      ["valor_total_pendente", "Valor pendente", "3200.50"],
      ["observacao", "Observação", "Bloqueado via SOAP na demo"],
    ],
  },
  consultarFaturamento: {
    rotulo: "5. consultarFaturamento",
    campos: [["cpf", "CPF", "98765432100"]],
  },
};

let opAtual = "cadastrarPaciente";

function montarTabs() {
  const tabs = document.getElementById("tabs");
  tabs.innerHTML = "";
  for (const [nome, cfg] of Object.entries(OPS)) {
    const b = document.createElement("button");
    b.textContent = cfg.rotulo;
    b.className = nome === opAtual ? "ativa" : "";
    b.onclick = () => { opAtual = nome; montarTabs(); montarCampos(); atualizarEnvelope(); };
    tabs.appendChild(b);
  }
}

function montarCampos() {
  const div = document.getElementById("campos");
  document.getElementById("tituloOp").textContent = OPS[opAtual].rotulo;
  div.innerHTML = "";
  for (const [id, rotulo, padrao] of OPS[opAtual].campos) {
    const l = document.createElement("label");
    l.textContent = rotulo;
    const i = document.createElement("input");
    i.id = "f_" + id;
    i.value = padrao;
    i.oninput = atualizarEnvelope;
    div.appendChild(l);
    div.appendChild(i);
  }
}

function escapar(v) {
  return String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function montarEnvelope() {
  const linhas = OPS[opAtual].campos
    .map(([id]) => `      <fin:${id}>${escapar(document.getElementById("f_" + id).value)}</fin:${id}>`)
    .join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:fin="${TNS}">
  <soap:Header>
    <fin:RequestId>ui-${Date.now()}</fin:RequestId>
  </soap:Header>
  <soap:Body>
    <fin:${opAtual}>
${linhas}
    </fin:${opAtual}>
  </soap:Body>
</soap:Envelope>`;
}

function atualizarEnvelope() {
  document.getElementById("reqPre").textContent = montarEnvelope();
}

async function enviar() {
  const status = document.getElementById("status");
  const respPre = document.getElementById("respPre");
  const corpo = montarEnvelope();
  document.getElementById("reqPre").textContent = corpo;
  status.textContent = "Enviando...";
  status.className = "status";
  try {
    const r = await fetch("/soap", {
      method: "POST",
      headers: { "Content-Type": "text/xml; charset=utf-8", "SOAPAction": `${TNS}/${opAtual}` },
      body: corpo,
    });
    const texto = await r.text();
    respPre.textContent = texto;
    const fault = texto.includes("<soap:Fault>") || texto.includes(":Fault>");
    status.textContent = fault ? `SOAP Fault (HTTP ${r.status})` : `Sucesso (HTTP ${r.status})`;
    status.className = "status " + (fault ? "err" : "ok");
  } catch (erro) {
    respPre.textContent = String(erro);
    status.textContent = "Erro de rede — o servidor SOAP (porta 8001) está de pé?";
    status.className = "status err";
  }
}

montarTabs();
montarCampos();
atualizarEnvelope();
</script>
</body>
</html>
```

- [ ] **Step 2: Verificar que a página é servida**

Run (servidor da Task 3 de pé):
```powershell
(Invoke-WebRequest -Uri "http://127.0.0.1:8001/ui").StatusCode
```
Expected: `200`

Depois abrir `http://localhost:8001/ui` no navegador e executar a operação 3 (consultarStatusFinanceiro) com CPF `06156977392`: a resposta deve aparecer no painel direito.

- [ ] **Step 3: Commit**

```powershell
git add static/soap.html
git commit -m "Entrega 4: pagina de demo SOAP (envelope de ida e volta, link para WSDL)"
```

---

### Task 6: Verificação ponta a ponta (roteiro da apresentação)

**Files:** nenhum novo — só verificação.

- [ ] **Step 1: Confirmar os dois servidores de pé**

```powershell
(Invoke-RestMethod -Uri "http://127.0.0.1:8000/health").servico
(Invoke-RestMethod -Uri "http://127.0.0.1:8001/").servico
```
Expected: `xml-financeiro-service` e `soap-financeiro-service`

- [ ] **Step 2: Roteiro completo via cliente**

```powershell
& .venv\Scripts\python.exe cliente_soap.py
```
Expected: `5/5 operacoes OK`

- [ ] **Step 3: Prova de interoperabilidade SOAP -> REST**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/pacientes/98765432100/status-financeiro" | ConvertTo-Json
```
Expected: `"status_financeiro": "BLOQUEADO"` (escrito via SOAP, lido via REST)

- [ ] **Step 4: Checklist visual no navegador**

1. `http://localhost:8001/soap?wsdl` — WSDL abre com as 5 operações
2. `http://localhost:8001/ui` — as 5 abas funcionam, envelope visível dos dois lados
3. `http://localhost:8000/ui` — Entrega 5 intacta

- [ ] **Step 5: Confirmar que nenhum arquivo da Entrega 5 mudou**

```powershell
git status --short
git log --oneline -8
```
Expected: working tree limpo; commits novos são apenas de arquivos novos (`armazenamento_soap.py`, `schemas/financeiro.wsdl`, `soap_api.py`, `cliente_soap.py`, `static/soap.html`, docs).
