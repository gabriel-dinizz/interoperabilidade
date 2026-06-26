"""Importa cadastros de pacientes a partir do Sistema de Atendimento."""

from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import armazenamento


DEFAULT_ATENDIMENTO_BASE_URL = os.getenv("ATENDIMENTO_BASE_URL", "http://127.0.0.1:5002")
ATENDIMENTO_TIMEOUT = float(os.getenv("ATENDIMENTO_TIMEOUT", "10"))


class ImportacaoAtendimentoErro(Exception):
    pass


def _base_url(base_url: str | None = None) -> str:
    return (base_url or DEFAULT_ATENDIMENTO_BASE_URL).rstrip("/")


def buscar_pacientes(base_url: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    base = _base_url(base_url)
    url = f"{base}/api/pacientes"
    req = Request(url, headers={"Accept": "application/json"})

    try:
        with urlopen(req, timeout=ATENDIMENTO_TIMEOUT) as resp:
            status = getattr(resp, "status", 200)
            corpo = resp.read().decode("utf-8")
    except HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")
        raise ImportacaoAtendimentoErro(f"Atendimento respondeu HTTP {exc.code}: {detalhe}") from exc
    except URLError as exc:
        raise ImportacaoAtendimentoErro(f"Nao foi possivel conectar ao Atendimento em {url}: {exc}") from exc

    if status < 200 or status >= 300:
        raise ImportacaoAtendimentoErro(f"Atendimento respondeu HTTP {status}")

    try:
        dados = json.loads(corpo)
    except json.JSONDecodeError as exc:
        raise ImportacaoAtendimentoErro(f"Resposta do Atendimento nao e JSON valido: {exc}") from exc

    pacientes = dados.get("pacientes")
    if not isinstance(pacientes, list):
        raise ImportacaoAtendimentoErro("Resposta do Atendimento nao contem lista 'pacientes'")

    return base, [p for p in pacientes if isinstance(p, dict)]


def importar_pacientes(base_url: str | None = None) -> dict[str, Any]:
    inicio = time.perf_counter()
    origem, pacientes = buscar_pacientes(base_url)
    resumo = armazenamento.importar_pacientes(pacientes)
    return {
        "origem": origem,
        "total_recebidos": len(pacientes),
        **resumo,
        "duracao_ms": round((time.perf_counter() - inicio) * 1000, 2),
    }
