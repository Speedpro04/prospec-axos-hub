# Painel do Prospector Axos: build do Vite + nginx servindo os arquivos.
# O nginx também repassa /api, /webhook e /saude para o backend (BACKEND_URL),
# então o painel e o backend ficam no mesmo endereço, sem CORS.

FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .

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
    || (echo "Faltam VITE_SUPABASE_URL e VITE_SUPABASE_PUBLISHABLE_KEY nas variáveis do build." && exit 1)
RUN case "$VITE_SUPABASE_PUBLISHABLE_KEY" in sb_secret_*) \
      echo "VITE_SUPABASE_PUBLISHABLE_KEY recebeu a chave secreta. Use a sb_publishable_." && exit 1;; esac
RUN npm run build

FROM nginx:stable-alpine
# Endereço interno do backend. No EasyPanel: http://<projeto>_<serviço>:8000
ENV BACKEND_URL=http://backend:8000
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
