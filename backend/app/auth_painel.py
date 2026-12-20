"""Acesso do painel às rotas /api: valida a sessão do Supabase Auth e confere se é operador."""

from __future__ import annotations

import httpx
from fastapi import Header, HTTPException, Request

from app.config import config


async def usuario_da_sessao(token: str) -> str | None:
    """Pergunta ao Supabase Auth de quem é o token. Devolve o id do usuário ou None."""
    cfg = config()
    async with httpx.AsyncClient(timeout=10.0) as http:
        r = await http.get(
            f"{cfg.supabase_url.rstrip('/')}/auth/v1/user",
            headers={"apikey": cfg.supabase_secret_key, "Authorization": f"Bearer {token}"},
        )
    if r.status_code != 200:
        return None
    return r.json().get("id")


async def exigir_operador(request: Request, authorization: str = Header(default="")) -> str:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Entre no painel para ver esta informação.")
    user_id = await usuario_da_sessao(authorization[7:].strip())
    if not user_id:
        raise HTTPException(status_code=401, detail="Sessão expirada. Entre de novo.")
    if not await request.app.state.repo.eh_operador(user_id):
        raise HTTPException(status_code=403, detail="Este usuário não está cadastrado como operador do painel.")
    return user_id
