"""Governanca minima da API Financeiro.

Como o servico roda atras de VPN (a VPN e a fronteira de seguranca) e o
Sistema de Atendimento chama os endpoints sem `X-API-Key`, nao exigimos
autenticacao por chave. Mantemos apenas auditoria: cada resposta recebe um
`X-Request-Id` e o acesso e registrado em log (util para o benchmark).
"""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import Request

logger = logging.getLogger("xml_financeiro.audit")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
)


async def audit_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:12]
    inicio = time.time()
    request.state.request_id = request_id

    response = await call_next(request)

    duracao_ms = (time.time() - inicio) * 1000
    response.headers["X-Request-Id"] = request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%s duracao_ms=%.1f client=%s",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        duracao_ms,
        request.client.host if request.client else "-",
    )
    return response
