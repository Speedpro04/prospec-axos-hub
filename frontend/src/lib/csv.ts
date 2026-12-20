/**
 * Leitura e escrita de CSV, pensando no Excel em português:
 * - separador ";" (padrão do Excel no Brasil), "," ou tabulação, descoberto pela primeira linha;
 * - aspas com aspas duplas dentro ("") e quebra de linha dentro de aspas;
 * - arquivo em UTF-8 ou no Windows-1252 que o Excel costuma salvar.
 */

export function decodificar(bytes: ArrayBuffer): string {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

function separadorDe(texto: string): string {
  let dentro = false;
  const conta: Record<string, number> = { ";": 0, ",": 0, "\t": 0 };
  for (const c of texto) {
    if (c === '"') dentro = !dentro;
    else if (!dentro && (c === "\n" || c === "\r")) break;
    else if (!dentro && c in conta) conta[c]++;
  }
  const [melhor] = Object.entries(conta).sort((a, b) => b[1] - a[1]);
  return melhor[1] > 0 ? melhor[0] : ";";
}

/** Linhas do CSV, cada uma com as células já sem aspas. Linhas em branco são ignoradas. */
export function lerCsv(bruto: string): string[][] {
  const texto = bruto.replace(/^\uFEFF/, "");
  const sep = separadorDe(texto);
  const linhas: string[][] = [];
  let linha: string[] = [];
  let celula = "";
  let dentro = false;

  const fecharLinha = () => {
    linha.push(celula);
    if (linha.some((c) => c.trim() !== "")) linhas.push(linha);
    linha = [];
    celula = "";
  };

  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (dentro) {
      if (c === '"' && texto[i + 1] === '"') {
        celula += '"';
        i++;
      } else if (c === '"') {
        dentro = false;
      } else {
        celula += c;
      }
    } else if (c === '"' && celula.trim() === "") {
      dentro = true;
      celula = "";
    } else if (c === sep) {
      linha.push(celula);
      celula = "";
    } else if (c === "\n" || c === "\r") {
      if (c === "\r" && texto[i + 1] === "\n") i++;
      fecharLinha();
    } else {
      celula += c;
    }
  }
  if (celula !== "" || linha.length) fecharLinha();
  return linhas.map((l) => l.map((c) => c.trim()));
}

/**
 * Célula segura para abrir no Excel: texto que começa com =, @ ou + e - seguidos de letra
 * viraria fórmula. Telefone (+55 ...) e número negativo passam como estão.
 */
function semFormula(valor: string): string {
  if (/^[=@\t\r]/.test(valor) || (/^[+-]/.test(valor) && !/^[+-][\d\s().-]*$/.test(valor))) return `'${valor}`;
  return valor;
}

export function escreverCsv(linhas: (string | number | null | undefined)[][], sep = ";"): string {
  const celula = (v: string | number | null | undefined) => {
    const texto = semFormula(v == null ? "" : String(v));
    return /["\n\r]/.test(texto) || texto.includes(sep) ? `"${texto.replace(/"/g, '""')}"` : texto;
  };
  // BOM para o Excel reconhecer os acentos
  return "\uFEFF" + linhas.map((l) => l.map(celula).join(sep)).join("\r\n") + "\r\n";
}

export function baixarArquivo(nome: string, conteudo: string, tipo = "text/csv;charset=utf-8") {
  const url = URL.createObjectURL(new Blob([conteudo], { type: tipo }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
