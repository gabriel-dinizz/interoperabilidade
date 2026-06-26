"""API REST do Sistema Financeiro (papel: callee atras de VPN).

JSON no fio, XML internamente. O Financeiro importa pacientes do Atendimento
e depois responde status financeiro e recebe atendimentos para faturamento.

  Importar  POST /api/importar-pacientes-atendimento
  Receber   POST /api/atendimentos
  Enviar    GET  /api/pacientes/{cpf}/status-financeiro
  Benchmark POST /api/benchmark   (uso academico)
"""

from __future__ import annotations

import time
from pathlib import Path
from statistics import mean

from fastapi import APIRouter, Body, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

import armazenamento
import armazenamento_soap
import comparativo
import importador_atendimento
from contratos_api import (
    AtendimentoIn,
    AtendimentoResponse,
    AtualizarStatusFinanceiroRequest,
    BenchmarkAmostra,
    BenchmarkResumo,
    BenchmarkXmlRequest,
    BenchmarkXmlResponse,
    ComparativoBenchmarkRequest,
    ComparativoLimitesRequest,
    HealthResponse,
    ImportarPacientesRequest,
    ImportarPacientesResponse,
    StatusFinanceiroOut,
)
from gerador import gerar_registros, gerar_status_financeiro
from governanca import audit_middleware
from leitor import ler_registros, ler_status_financeiro
from validador import validar_registros, validar_status_financeiro

SERVICE_NAME = "xml-financeiro-service"
API_VERSION = "2.0.0"
DIR_SAIDA = Path(__file__).resolve().parent / "saida"
UI_FILE = Path(__file__).resolve().parent / "static" / "ui.html"

app = FastAPI(
    title="Sistema Financeiro - REST/XML",
    version=API_VERSION,
    description=(
        "Servico Financeiro com importacao de pacientes do Atendimento, "
        "consulta de status financeiro e recebimento de faturamento."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(audit_middleware)


# ─── Meta ────────────────────────────────────────────────────────────────────

@app.get("/", tags=["meta"])
def raiz() -> dict[str, str]:
    return {
        "servico": SERVICE_NAME,
        "versao": API_VERSION,
        "ui": "/ui",
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/ui", response_class=FileResponse, tags=["meta"])
def ui() -> FileResponse:
    return FileResponse(UI_FILE, media_type="text/html")


@app.get("/health", response_model=HealthResponse, tags=["meta"])
def health() -> HealthResponse:
    return HealthResponse(status="ok", servico=SERVICE_NAME, versao=API_VERSION)


# ─── Importar pacientes do Atendimento ───────────────────────────────────────

@app.get("/api/pacientes", tags=["importar"])
def listar_pacientes_financeiro() -> dict[str, object]:
    """Lista os pacientes ja importados para a base XML do Financeiro."""
    pacientes = armazenamento.listar_pacientes()
    return {"pacientes": pacientes, "total": len(pacientes)}


@app.post("/api/pacientes", tags=["importar"])
def receber_paciente_desativado():
    """Cadastro direto desativado: o Financeiro importa do Atendimento."""
    return JSONResponse(
        status_code=410,
        content={
            "erro": "Cadastro direto de paciente desativado",
            "orientacao": "Use POST /api/importar-pacientes-atendimento para importar da API do Atendimento.",
        },
    )


@app.post(
    "/api/importar-pacientes-atendimento",
    response_model=ImportarPacientesResponse,
    tags=["importar"],
)
def importar_pacientes_atendimento(
    payload: ImportarPacientesRequest = Body(default=ImportarPacientesRequest()),
):
    """Busca /api/pacientes no Atendimento e importa/atualiza a base financeira."""
    try:
        resultado = importador_atendimento.importar_pacientes(payload.atendimento_base_url)
    except importador_atendimento.ImportacaoAtendimentoErro as exc:
        return JSONResponse(status_code=502, content={"erro": str(exc)})

    return ImportarPacientesResponse(
        mensagem="Importacao de pacientes concluida",
        **resultado,
    )


# ─── Receber ─────────────────────────────────────────────────────────────────

@app.post("/api/atendimentos", response_model=AtendimentoResponse, tags=["receber"])
def receber_atendimento(atendimento: AtendimentoIn) -> AtendimentoResponse:
    """Recebe a finalizacao de um atendimento para faturamento (persiste em XML)."""
    armazenamento.registrar_atendimento(atendimento.model_dump())
    return AtendimentoResponse(
        mensagem="Atendimento recebido para faturamento",
        id_atendimento=atendimento.id_atendimento,
    )


# ─── Enviar ──────────────────────────────────────────────────────────────────

@app.get(
    "/api/pacientes/{cpf}/status-financeiro",
    response_model=StatusFinanceiroOut,
    responses={404: {"description": "Paciente nao encontrado"}},
    tags=["enviar"],
)
def enviar_status_financeiro(cpf: str):
    """Envia o status financeiro do paciente (lido do XML) ao Atendimento."""
    status = armazenamento.obter_status(cpf)
    if status is None:
        return JSONResponse(status_code=404, content={"erro": "Paciente nao encontrado"})
    return StatusFinanceiroOut(**status)


@app.put(
    "/api/pacientes/{cpf}/status-financeiro",
    response_model=StatusFinanceiroOut,
    responses={404: {"description": "Paciente nao encontrado"}},
    tags=["enviar"],
)
def atualizar_status_financeiro_rest(cpf: str, payload: AtualizarStatusFinanceiroRequest):
    """Atualiza o status financeiro via REST e devolve o novo estado."""
    ok = armazenamento_soap.atualizar_status(
        cpf=cpf,
        status_financeiro=payload.status_financeiro,
        qtd_pendencias=payload.qtd_pendencias,
        valor_total_pendente=payload.valor_total_pendente,
        observacao=payload.observacao,
        permite_atendimento=payload.permite_atendimento,
    )
    if not ok:
        return JSONResponse(status_code=404, content={"erro": "Paciente nao encontrado"})
    status = armazenamento.obter_status(cpf)
    return StatusFinanceiroOut(**status)


# ─── Benchmark (academico) ───────────────────────────────────────────────────

def _ms(inicio: float) -> float:
    return round((time.perf_counter() - inicio) * 1000, 3)


def _throughput(registros: int, total_ms: float) -> float:
    if total_ms <= 0:
        return 0.0
    return round(registros / (total_ms / 1000), 3)


def _amostra_status(qtd: int) -> tuple[BenchmarkAmostra, Path]:
    caminho = DIR_SAIDA / f"benchmark_status_{time.perf_counter_ns()}.xml"
    inicio = time.perf_counter()
    gerar_status_financeiro(str(caminho), qtd_pacientes=qtd)
    gerar_ms = _ms(inicio)

    inicio = time.perf_counter()
    header, detalhes, trailer = ler_status_financeiro(str(caminho))
    ler_ms = _ms(inicio)

    inicio = time.perf_counter()
    erros = validar_status_financeiro(str(caminho), header, detalhes, trailer)
    validar_ms = _ms(inicio)

    total_ms = round(gerar_ms + ler_ms + validar_ms, 3)
    tamanho = caminho.stat().st_size
    return BenchmarkAmostra(
        layout="status_financeiro",
        arquivo=caminho.name,
        registros=len(detalhes),
        tamanho_bytes=tamanho,
        tamanho_mb=round(tamanho / 1024 / 1024, 6),
        gerar_ms=gerar_ms,
        ler_ms=ler_ms,
        validar_ms=validar_ms,
        total_ms=total_ms,
        throughput_registros_s=_throughput(len(detalhes), total_ms),
        valido=not erros,
        erros=erros,
    ), caminho


def _amostra_registros(qtd: int) -> tuple[BenchmarkAmostra, Path]:
    caminho = DIR_SAIDA / f"benchmark_registros_{time.perf_counter_ns()}.xml"
    inicio = time.perf_counter()
    gerar_registros(str(caminho), qtd_registros=qtd)
    gerar_ms = _ms(inicio)

    inicio = time.perf_counter()
    registros = ler_registros(str(caminho))
    ler_ms = _ms(inicio)

    inicio = time.perf_counter()
    erros = validar_registros(str(caminho), registros)
    validar_ms = _ms(inicio)

    total_ms = round(gerar_ms + ler_ms + validar_ms, 3)
    tamanho = caminho.stat().st_size
    return BenchmarkAmostra(
        layout="registros_atendimento",
        arquivo=caminho.name,
        registros=len(registros),
        tamanho_bytes=tamanho,
        tamanho_mb=round(tamanho / 1024 / 1024, 6),
        gerar_ms=gerar_ms,
        ler_ms=ler_ms,
        validar_ms=validar_ms,
        total_ms=total_ms,
        throughput_registros_s=_throughput(len(registros), total_ms),
        valido=not erros,
        erros=erros,
    ), caminho


def _resumir(amostras: list[BenchmarkAmostra], layout: str) -> BenchmarkResumo:
    grupo = [a for a in amostras if a.layout == layout]
    erros = [erro for a in grupo for erro in a.erros]
    return BenchmarkResumo(
        layout=layout,
        repeticoes=len(grupo),
        registros_por_repeticao=grupo[0].registros if grupo else 0,
        tamanho_medio_bytes=round(mean(a.tamanho_bytes for a in grupo), 3),
        gerar_ms_medio=round(mean(a.gerar_ms for a in grupo), 3),
        ler_ms_medio=round(mean(a.ler_ms for a in grupo), 3),
        validar_ms_medio=round(mean(a.validar_ms for a in grupo), 3),
        total_ms_medio=round(mean(a.total_ms for a in grupo), 3),
        throughput_medio_registros_s=round(mean(a.throughput_registros_s for a in grupo), 3),
        valido=not erros,
        erros=erros,
    )


@app.post("/api/benchmark", response_model=BenchmarkXmlResponse, tags=["benchmark"])
def benchmark(payload: BenchmarkXmlRequest) -> BenchmarkXmlResponse:
    """Mede geracao, leitura e validacao XML para os dois layouts (academico)."""
    DIR_SAIDA.mkdir(parents=True, exist_ok=True)
    inicio_total = time.perf_counter()
    amostras: list[BenchmarkAmostra] = []
    caminhos: list[Path] = []

    for _ in range(payload.repeticoes):
        for fabricar, qtd in (
            (_amostra_status, payload.qtd_pacientes),
            (_amostra_registros, payload.qtd_registros),
        ):
            amostra, caminho = fabricar(qtd)
            amostras.append(amostra)
            caminhos.append(caminho)

    total_ms = round((time.perf_counter() - inicio_total) * 1000, 3)
    tamanho_total = sum(a.tamanho_bytes for a in amostras)
    resumos = [_resumir(amostras, layout) for layout in ("status_financeiro", "registros_atendimento")]

    if not payload.preservar_arquivos:
        for caminho in caminhos:
            caminho.unlink(missing_ok=True)

    return BenchmarkXmlResponse(
        repeticoes=payload.repeticoes,
        arquivos_preservados=payload.preservar_arquivos,
        total_ms=total_ms,
        tamanho_total_bytes=tamanho_total,
        resumos=resumos,
        amostras=amostras,
        observacao="Tempos medidos com perf_counter; arquivos gerados em saida/ (apagados salvo preservar_arquivos).",
    )


# ─── Comparativo de formatos XML vs JSON vs CSV (academico) ──────────────────
# Router isolado: NAO toca nos endpoints de integracao com o Atendimento.

comparativo_router = APIRouter(prefix="/api/comparativo", tags=["comparativo"])


@comparativo_router.post("/benchmark")
def comparativo_benchmark(payload: ComparativoBenchmarkRequest) -> dict:
    """Velocidade, consumo de dados, overhead e throughput por formato."""
    return comparativo.medir(payload.qtd_registros, repeticoes=payload.repeticoes)


@comparativo_router.post("/limites")
def comparativo_limites(payload: ComparativoLimitesRequest) -> dict:
    """Curva tempo x volume — limites e escalabilidade de cada formato."""
    return comparativo.limites(payload.volumes, repeticoes=payload.repeticoes)


@comparativo_router.get("/seguranca")
def comparativo_seguranca() -> dict:
    """Vulnerabilidades por formato: XXE, billion laughs, CSV injection."""
    return comparativo.seguranca()


@comparativo_router.get("/debug")
def comparativo_debug() -> dict:
    """Mesmo erro injetado nos 3 formatos: quem aponta o local?"""
    return comparativo.debug()


app.include_router(comparativo_router)
