/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_SUPABASE_URL: string;
  readonly VITE_SUPABASE_PUBLISHABLE_KEY: string;
  readonly VITE_MODO_DEMO?: string;
  readonly VITE_COTACAO_DOLAR?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
