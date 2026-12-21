# Prospector Axos em um serviço só (decisão de 21/12/2026).
# O EasyPanel lê este arquivo na raiz do repositório, sem Build Path.
# 1ª etapa: monta as telas do painel (Vite). 2ª etapa: o backend (FastAPI) roda a API
# e também entrega as telas, no mesmo endereço e na mesma porta (8000).

# --- 1. painel ------------------------------------------------------------------
FROM node:24-alpine AS painel
WORKDIR /painel
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./

# O Vite grava estas variáveis no JavaScript na hora do build.
# Só valores públicos: a URL do Supabase e a publishable key (nunca a sb_secret_).
ARG VITE_SUPABASE_URL
ARG VITE_SUPABASE_PUBLISHABLE_KEY
ARG VITE_COTACAO_DOLAR=5.50
ENV VITE_SUPABASE_URL=$VITE_SUPABASE_URL \
    VITE_SUPABASE_PUBLISHABLE_KEY=$VITE_SUPABASE_PUBLISHABLE_KEY \
    VITE_COTACAO_DOLAR=$VITE_COTACAO_DOLAR \
    VITE_MODO_DEMO=0
RUN test -n "$VITE_SUPABASE_URL" && test -n "$VITE_SUPABASE_PUBLISHABLE_KEY" \
    || (echo "Faltam VITE_SUPABASE_URL e VITE_SUPABASE_PUBLISHABLE_KEY nas variáveis do serviço." && exit 1)
RUN case "$VITE_SUPABASE_PUBLISHABLE_KEY" in sb_secret_*) \
      echo "VITE_SUPABASE_PUBLISHABLE_KEY recebeu a chave secreta. Use a sb_publishable_." && exit 1;; esac
RUN npm run build

# --- 2. backend -----------------------------------------------------------------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PAINEL_DIR=/app/painel
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=painel /painel/dist ./painel
RUN useradd --create-home prospector
USER prospector
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saude', timeout=4)" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
