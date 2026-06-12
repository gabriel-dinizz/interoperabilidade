# Design — Entrega 4: Serviço SOAP (Web Service)

Data: 2026-06-12
Status: aprovado pelo usuário (apresentação no mesmo dia)

## Objetivo

Implementar a Entrega 4 (Web Service SOAP com WSDL e 5 operações) no mesmo
repositório, **sem alterar nenhum arquivo da Entrega 5** (API REST validada,
apresentada hoje em sequência: primeiro a 4, depois a 5).

## Restrições

- Nenhuma modificação em `api.py`, `contratos_api.py`, `armazenamento.py`,
  `governanca.py`, `static/ui.html`, `requirements.txt` ou qualquer arquivo
  existente. Somente arquivos novos.
- Nenhuma dependência nova: usar apenas FastAPI e lxml (já instaladas).
- Processo separado: SOAP na porta **8001**; REST permanece na **8000**.
- Prazo: hoje. Priorizar simplicidade e robustez de demo.

## Arquitetura

| Arquivo novo | Papel |
| --- | --- |
| `soap_api.py` | App FastAPI independente (porta 8001). `POST /soap` recebe o envelope; `GET /soap?wsdl` devolve o WSDL; `GET /ui` serve a página de demo. |
| `schemas/financeiro.wsdl` | WSDL 1.1 escrito à mão: `types` (XSD inline), `messages`, `portType` com 5 operações, `binding` SOAP 1.1 document/literal, `service` apontando para `http://localhost:8001/soap`. |
| `armazenamento_soap.py` | Funções novas de persistência: `atualizar_status(...)` e `listar_faturamento(cpf)`. Importa helpers de `armazenamento.py` (que fica intocado). Opera nos mesmos XMLs `saida/pacientes.xml` e `saida/faturamento.xml`. |
| `static/soap.html` | Página de demo (mesmo visual de `ui.html`): para cada operação mostra envelope de requisição e resposta lado a lado; botão para abrir o WSDL. |
| `cliente_soap.py` | Cliente de linha de comando que executa as 5 operações e imprime os envelopes — plano B da apresentação e teste de fumaça. |

## Estrutura SOAP

- **Envelope** SOAP 1.1 (`http://schemas.xmlsoap.org/soap/envelope/`),
  namespace do serviço: `http://financeiro.interoperabilidade/soap`.
- **Header**: `<RequestId>` opcional de auditoria; ecoado na resposta e
  registrado no logger de `governanca.py` (reuso por import).
- **Body**: elemento da operação (estilo wrapped). Erros de negócio e de
  parsing viram **SOAP Fault** (`faultcode` Client/Server + `faultstring`).
- Parsing com `lxml.etree.XMLParser(resolve_entities=False, no_network=True,
  dtd_validation=False, load_dtd=False)` — mitiga XXE/billion laughs,
  conectando com o endpoint `/api/comparativo/seguranca` da Entrega 5.

## Operações (5)

1. `cadastrarPaciente` — reusa `armazenamento.registrar_paciente`; idempotente.
2. `registrarAtendimento` — reusa `armazenamento.registrar_atendimento`.
3. `consultarStatusFinanceiro` — reusa `armazenamento.obter_status`; CPF
   inexistente → SOAP Fault (Client).
4. `atualizarStatusFinanceiro` — nova (`armazenamento_soap.atualizar_status`):
   altera status (REGULAR/PENDENTE/BLOQUEADO), `permite_atendimento`,
   pendências, valor e observação de um paciente existente.
5. `consultarFaturamento` — nova (`armazenamento_soap.listar_faturamento`):
   lista os atendimentos de um CPF a partir de `faturamento.xml`.

## Fluxo de demo (apresentação)

1. Abrir `http://localhost:8001/ui` (Entrega 4) — executar as 5 operações
   mostrando envelope/header/body de ida e volta; abrir o WSDL no navegador.
2. Momento forte: `atualizarStatusFinanceiro` bloqueia um paciente via SOAP;
   em seguida a consulta REST da Entrega 5 (`:8000`) reflete o bloqueio —
   os dois estilos interoperando sobre a mesma persistência XML.
3. Encerrar com a Entrega 5 em `http://localhost:8000/ui`.

## Tratamento de erros

- XML malformado ou envelope inválido → Fault `Client` com mensagem clara.
- Operação desconhecida no Body → Fault `Client`.
- Paciente não encontrado → Fault `Client` com `faultstring` descritivo.
- Exceção inesperada → Fault `Server` (sem stack trace no fio).

## Testes / verificação

- `cliente_soap.py` executa as 5 operações em sequência contra `:8001` e
  valida as respostas (também serve de roteiro do apresentador).
- Verificação manual: WSDL abre no navegador; `saida/*.xml` refletem as
  escritas; REST `:8000` lê o que o SOAP escreveu.

## Decisões registradas

- **SOAP artesanal** (FastAPI + lxml) em vez de Spyne: zero dependência nova,
  compatibilidade garantida com Python 3.13 e WSDL didático (escrito à mão,
  explicável tag a tag para a banca).
- **Página separada** (`static/soap.html` em `:8001/ui`) em vez de aba na
  `ui.html`: não tocar em artefato validado da Entrega 5 no dia da
  apresentação.
- Commits puramente aditivos na `main` (nenhum arquivo existente alterado).
