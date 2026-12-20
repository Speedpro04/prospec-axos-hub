// Copia os tokens do axos-design para o painel (rodar depois de mudar os tokens lá).
// O painel guarda uma cópia para o build funcionar sem o outro repositório (Docker, EasyPanel).
import { copyFileSync } from "node:fs";

const origem = process.env.AXOS_DESIGN ?? "C:/ARTDESIGN-AXOS/axos-design";
copyFileSync(`${origem}/tokens/dist/tokens.css`, new URL("../src/styles/axos-tokens.css", import.meta.url));
console.log("Tokens copiados de", origem);
