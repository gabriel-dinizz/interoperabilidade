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
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:fin="{TNS}">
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
