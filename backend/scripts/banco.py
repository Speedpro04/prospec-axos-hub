"""Confere o banco pelo terminal, usando a chave do .env.

Uso (dentro de backend/):
  .venv\\Scripts\\python -m scripts.banco                      mostra campanhas e leads
  .venv\\Scripts\\python -m scripts.banco lead +5512999998888  cria o lead de teste no Programa Atlas
"""

from __future__ import annotations

import sys

from supabase import create_client

from app.config import config
from app.telefone import normalizar


def main() -> None:
    cfg = config()
    if not cfg.supabase_url or not cfg.supabase_secret_key:
        sys.exit("Preencha SUPABASE_URL e SUPABASE_SECRET_KEY no arquivo backend/.env.")
    db = create_client(cfg.supabase_url, cfg.supabase_secret_key)

    if len(sys.argv) >= 3 and sys.argv[1] == "lead":
        telefone = normalizar(sys.argv[2])
        if not telefone:
            sys.exit(f"Número inválido: {sys.argv[2]}")
        existe = db.table("leads").select("id").eq("telefone", telefone).execute().data
        if existe:
            print(f"O lead {telefone} já existe. Nada foi criado.")
        else:
            campanha = db.table("campanhas").select("id").eq("produto", "programa_atlas").limit(1).execute().data
            if not campanha:
                sys.exit("Não achei a campanha do Programa Atlas. Rode o seed das campanhas primeiro.")
            db.table("leads").insert({
                "campanha_id": campanha[0]["id"], "nome": "Marcos (teste)", "telefone": telefone,
                "empresa": "Marina Teste", "cidade": "Ilhabela", "uf": "SP",
                "status": "na_fila", "origem": "teste",
            }).execute()
            print(f"Lead de teste criado: {telefone}")

    campanhas = db.table("campanhas").select("nome, produto, ativa").order("nome").execute().data
    leads = db.table("leads").select("nome, telefone, status").order("nome").execute().data
    print(f"\nCampanhas ({len(campanhas)}):")
    for c in campanhas:
        print(f"  - {c['nome']}  [{c['produto']}]  ativa={c['ativa']}")
    print(f"\nLeads ({len(leads)}):")
    for l in leads:
        print(f"  - {l['nome']}  {l['telefone']}  {l['status']}")


if __name__ == "__main__":
    main()
