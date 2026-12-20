"""Proteção dos logs: o token do webhook vai no caminho da URL e não pode aparecer no log de acesso."""

from __future__ import annotations

import logging
import re

_WEBHOOK = re.compile(r"(/webhook/evolution/)[^/?\s\"]+")


def mascarar(texto: str) -> str:
    return _WEBHOOK.sub(r"\1***", texto)


class EsconderTokenWebhook(logging.Filter):
    """Troca o token do webhook por *** antes de o uvicorn gravar a linha de acesso."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(mascarar(a) if isinstance(a, str) else a for a in record.args)
        elif isinstance(record.msg, str):
            record.msg = mascarar(record.msg)
        return True


def proteger_log_de_acesso() -> None:
    acesso = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, EsconderTokenWebhook) for f in acesso.filters):
        acesso.addFilter(EsconderTokenWebhook())
