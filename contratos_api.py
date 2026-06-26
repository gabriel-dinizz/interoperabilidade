"""Contratos JSON da API Financeiro.

JSON no fio (compativel com o Sistema de Atendimento); XML internamente
(persistencia em `saida/` via `armazenamento.py`).

Capacidades principais:
  - Importar -> POST /api/importar-pacientes-atendimento
  - Receber  -> POST /api/atendimentos
  - Enviar   -> GET  /api/pacientes/{cpf}/status-financeiro
  - Benchmark-> POST /api/benchmark
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ─── Importar: pacientes do Atendimento ──────────────────────────────────────

class PacienteIn(BaseModel):
    cpf: str = Field(min_length=1, max_length=14)
    nome: str = Field(min_length=1, max_length=120)
    data_nasc: str | None = None
    telefone: str | None = None
    email: str | None = None

    model_config = ConfigDict(extra="ignore")


class MensagemResponse(BaseModel):
    mensagem: str


class ImportarPacientesRequest(BaseModel):
    atendimento_base_url: str | None = None

    model_config = ConfigDict(extra="forbid")


class ImportarPacientesResponse(BaseModel):
    mensagem: str
    origem: str
    total_recebidos: int
    criados: int
    atualizados: int
    existentes: int
    ignorados: int
    duracao_ms: float


class PacienteFinanceiroOut(BaseModel):
    cpf: str
    nome: str
    data_nasc: str | None = None
    telefone: str | None = None
    email: str | None = None
    status_financeiro: Literal["REGULAR", "PENDENTE", "BLOQUEADO"]
    permite_atendimento: Literal["S", "N", "E"]
    qtd_pendencias: int
    valor_total_pendente: float
    observacao: str


# ─── Enviar: status financeiro ───────────────────────────────────────────────

class StatusFinanceiroOut(BaseModel):
    cpf_paciente: str
    status_financeiro: Literal["REGULAR", "PENDENTE", "BLOQUEADO"]
    permite_atendimento: Literal["S", "N", "E"]
    qtd_pendencias: int
    valor_total_pendente: float
    observacao: str


class AtualizarStatusFinanceiroRequest(BaseModel):
    status_financeiro: Literal["REGULAR", "PENDENTE", "BLOQUEADO"]
    permite_atendimento: Literal["S", "N", "E"] | None = None
    qtd_pendencias: int = Field(default=0, ge=0)
    valor_total_pendente: float = Field(default=0.0, ge=0)
    observacao: str = ""

    model_config = ConfigDict(extra="forbid")


# ─── Receber: finalizacao de atendimento ─────────────────────────────────────

class AtendimentoIn(BaseModel):
    id_atendimento: int
    cpf_paciente: str
    data_atendimento: str
    tipo_atendimento: str
    cid: str = ""
    codigo_tuss: str = ""
    convenio: str = "PARTICULAR"
    carteirinha: str = ""
    qtd_medicamentos: int = 0
    valor_total: float = 0.0

    model_config = ConfigDict(extra="ignore")


class AtendimentoResponse(BaseModel):
    mensagem: str
    id_atendimento: int


# ─── Benchmark academico ─────────────────────────────────────────────────────

class BenchmarkXmlRequest(BaseModel):
    qtd_pacientes: int = Field(default=100, ge=1, le=100000)
    qtd_registros: int = Field(default=100, ge=1, le=100000)
    repeticoes: int = Field(default=1, ge=1, le=10)
    preservar_arquivos: bool = Field(default=False)

    model_config = ConfigDict(extra="forbid")


class BenchmarkAmostra(BaseModel):
    layout: Literal["status_financeiro", "registros_atendimento"]
    arquivo: str
    registros: int
    tamanho_bytes: int
    tamanho_mb: float
    gerar_ms: float
    ler_ms: float
    validar_ms: float
    total_ms: float
    throughput_registros_s: float
    valido: bool
    erros: list[str]


class BenchmarkResumo(BaseModel):
    layout: Literal["status_financeiro", "registros_atendimento"]
    repeticoes: int
    registros_por_repeticao: int
    tamanho_medio_bytes: float
    gerar_ms_medio: float
    ler_ms_medio: float
    validar_ms_medio: float
    total_ms_medio: float
    throughput_medio_registros_s: float
    valido: bool
    erros: list[str]


class BenchmarkXmlResponse(BaseModel):
    repeticoes: int
    arquivos_preservados: bool
    total_ms: float
    tamanho_total_bytes: int
    resumos: list[BenchmarkResumo]
    amostras: list[BenchmarkAmostra]
    observacao: str


# ─── Comparativo de formatos (XML vs JSON vs CSV) ────────────────────────────

class ComparativoBenchmarkRequest(BaseModel):
    qtd_registros: int = Field(default=1000, ge=1, le=200000)
    repeticoes: int = Field(default=5, ge=1, le=50)

    model_config = ConfigDict(extra="forbid")


class ComparativoLimitesRequest(BaseModel):
    volumes: list[int] = Field(default=[100, 1000, 10000, 50000], min_length=1, max_length=8)
    repeticoes: int = Field(default=3, ge=1, le=20)

    model_config = ConfigDict(extra="forbid")


# ─── Meta ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: Literal["ok"]
    servico: str
    versao: str


class ErroResponse(BaseModel):
    erro: str
