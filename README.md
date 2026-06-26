# Sistema Financeiro — API REST/XML

Este servico representa o **Sistema Financeiro** no estudo de interoperabilidade.
Ele roda **atras de VPN** e mantem a base financeira em XML. O cadastro de
pacientes nao e mais empurrado pelo Atendimento: o Financeiro importa os
pacientes consultando a API do Atendimento.

| Capacidade | Endpoint(s) | Papel |
| --- | --- | --- |
| **Importar** | `POST /api/importar-pacientes-atendimento`, `GET /api/pacientes` | Busca cadastros no Atendimento e lista a base importada |
| **Receber** | `POST /api/atendimentos` | Recebe finalizacao de atendimento para faturamento |
| **Status** | `GET /api/pacientes/{cpf}/status-financeiro`, `PUT /api/pacientes/{cpf}/status-financeiro` | Devolve e atualiza o status financeiro do paciente |
| **Benchmark** | `POST /api/benchmark` | Mede desempenho do XML (uso academico) |

**JSON no fio, XML internamente.** O contrato com o Atendimento e JSON; o estado
e persistido em XML (`saida/pacientes.xml`, `saida/faturamento.xml`).

> Seguranca: como o servico roda atras de VPN e o cliente do Atendimento nao
> envia `X-API-Key`, **nao ha autenticacao por chave** — a VPN e a fronteira de
> seguranca. Mantem-se apenas auditoria (`X-Request-Id` + log de acesso).

## Como executar

```bash
git clone https://github.com/gabriel-dinizz/interoperabilidade.git
cd interoperabilidade
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn api:app --port 8000
```

- UI academica: http://localhost:8000/ui
- Swagger UI: http://localhost:8000/docs
- OpenAPI: http://localhost:8000/openapi.json
- Health: http://localhost:8000/health

Para expor na VPN (para o Sistema de Atendimento chamar este servico), suba
ouvindo em todas as interfaces e divulgue o IP da sua VPN:

```bash
.venv/bin/python -m uvicorn api:app --host 0.0.0.0 --port 8000
# os peers apontam FINANCEIRO_BASE_URL para http://<seu-ip-vpn>:8000
```

## Contrato (visao do Atendimento)

### Importar — pacientes do Atendimento
`POST /api/importar-pacientes-atendimento`
```json
{ "atendimento_base_url": "http://10.8.0.7:5002" }
```

Resposta:
```json
{ "mensagem": "Importacao de pacientes concluida", "origem": "http://10.8.0.7:5002",
  "total_recebidos": 12, "criados": 2, "atualizados": 1,
  "existentes": 9, "ignorados": 0, "duracao_ms": 38.4 }
```

Pacientes novos entram como `REGULAR`, sem pendencias. Pacientes ja existentes
tem apenas dados cadastrais atualizados; status financeiro, pendencias e
permissao de atendimento sao preservados.

`POST /api/pacientes` foi desativado para cadastro direto e responde `410`.

### Enviar — status financeiro
`GET /api/pacientes/{cpf}/status-financeiro`
```json
{ "cpf_paciente": "06156977392", "status_financeiro": "REGULAR",
  "permite_atendimento": "S", "qtd_pendencias": 0,
  "valor_total_pendente": 0.00, "observacao": "Sem pendencias" }
```
Se o paciente nao existir: `404` com `{ "erro": "Paciente nao encontrado" }`.

`permite_atendimento`: `S` (abre qualquer atendimento), `E` (so EMERGENCIA),
`N` (bloqueia qualquer atendimento).

### Atualizar — status financeiro
`PUT /api/pacientes/{cpf}/status-financeiro`
```json
{ "status_financeiro": "PENDENTE", "permite_atendimento": "E",
  "qtd_pendencias": 2, "valor_total_pendente": 320.50,
  "observacao": "Pendencia financeira - somente emergencia" }
```

Resposta: o mesmo formato do `GET`, ja com o novo status gravado no XML.

Para o Atendimento consultar via REST, a URL base do Financeiro deve apontar para:

```text
http://10.8.0.5:8001
```

Endpoint final consultado pelo Atendimento:

```text
GET http://10.8.0.5:8001/api/pacientes/<cpf>/status-financeiro
```

### Receber — finalizacao de atendimento
`POST /api/atendimentos`
```json
{ "id_atendimento": 18, "cpf_paciente": "06156977392",
  "data_atendimento": "2026-05-28", "tipo_atendimento": "CONSULTA",
  "cid": "I10", "codigo_tuss": "30601039", "convenio": "PARTICULAR",
  "carteirinha": "", "qtd_medicamentos": 1, "valor_total": 180.00 }
```
Resposta: `{ "mensagem": "Atendimento recebido para faturamento", "id_atendimento": 18 }`.

## Exemplos

```bash
curl -X POST http://localhost:8000/api/importar-pacientes-atendimento \
  -H "Content-Type: application/json" \
  -d '{"atendimento_base_url":"http://10.8.0.7:5002"}'

curl http://localhost:8000/api/pacientes/06156977392/status-financeiro
```

## Arquitetura do codigo

| Camada | Arquivo |
| --- | --- |
| Service Interface (REST) | `api.py` |
| Contrato JSON (Pydantic) | `contratos_api.py` |
| Persistencia XML | `armazenamento.py` (`saida/pacientes.xml`, `saida/faturamento.xml`) |
| Importacao do Atendimento | `importador_atendimento.py` |
| Auditoria | `governanca.py` (`X-Request-Id` + log) |
| Pipeline XML do benchmark | `gerador.py`, `leitor.py`, `validador.py`, `modelos.py` |
| Dados ficticios | `_dados_ficticios.py` |
| Comparativo de formatos | `comparativo.py` (router `/api/comparativo`) |
| Contrato XML (XSD) | `schemas/` |
| UI academica | `static/ui.html` |
| Saida (runtime, gitignored) | `saida/` |

Entrada: `api.py` (uvicorn). A UI em `/ui` consome exatamente os mesmos
endpoints REST.

## Comparativo de formatos (XML vs JSON vs CSV)

Endpoints academicos que medem **o mesmo dataset** serializado nos tres formatos,
cobrindo os criterios comparativos do trabalho. Tudo isolado em `comparativo.py`
e no router `/api/comparativo` — nao afeta a API de integracao.

| Endpoint | Criterios | O que mede |
| --- | --- | --- |
| `POST /api/comparativo/benchmark` | velocidade, consumo, overhead, throughput | tempo de serializar+parsear, bytes (bruto e gzip), % de sintaxe sobre dado util, registros/s |
| `POST /api/comparativo/limites` | limites, escalabilidade | curva tempo x volume (100 -> 50k) por formato |
| `GET /api/comparativo/seguranca` | vulnerabilidade | XXE e billion laughs (XML), formula injection (CSV) |
| `GET /api/comparativo/debug` | dificuldade de debug | mesmo erro nos 3 formatos; quem aponta linha/regra |

A aba **Comparativo** na UI (`/ui`) dispara os quatro e mostra tabelas prontas
para a apresentacao. Metodologia: warm-up descartado, N repeticoes, serializacao
compacta nos tres formatos para comparacao justa.
