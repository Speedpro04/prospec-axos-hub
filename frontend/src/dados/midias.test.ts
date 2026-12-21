import { describe, expect, it } from "vitest";
import { textoAcao } from "./campanhas";
import { anexoDe } from "./conversas";
import { MB, conferirArquivo, formatarTamanho, nomeSemExtensao, tipoDoArquivo, validarMidia } from "./midias";

describe("mídias da campanha", () => {
  it("reconhece o tipo pelo nome e recusa o que o WhatsApp não abre bem", () => {
    expect(tipoDoArquivo("Apresentação.PDF")).toBe("documento");
    expect(tipoDoArquivo("foto.jpeg")).toBe("imagem");
    expect(tipoDoArquivo("voz.ogg")).toBe("audio");
    expect(tipoDoArquivo("demo.mp4")).toBe("video");
    expect(tipoDoArquivo("planilha.xlsx")).toBeNull();
    expect(conferirArquivo({ name: "iphone.mov", size: 10 }, 0)).toMatch(/MP4/);
    expect(conferirArquivo({ name: "planilha.xlsx", size: 10 }, 0)).toMatch(/não é aceito/);
  });

  it("confere tamanho, arquivo vazio e o limite de 10 por campanha", () => {
    expect(conferirArquivo({ name: "a.pdf", size: 2 * MB }, 3)).toBeNull();
    expect(conferirArquivo({ name: "a.png", size: 6 * MB }, 0)).toMatch(/limite de 5 MB para imagem/);
    expect(conferirArquivo({ name: "a.mp4", size: 17 * MB }, 0)).toMatch(/16 MB/);
    expect(conferirArquivo({ name: "a.pdf", size: 0 }, 0)).toMatch(/vazio/);
    expect(conferirArquivo({ name: "a.pdf", size: 10 }, 10)).toMatch(/10 arquivos/);
  });

  it("valida o nome e o quando usar", () => {
    expect(validarMidia("Apresentação", "quando pedirem material")).toEqual({});
    expect(validarMidia(" ", "oi")).toEqual({ nome: "Dê um nome ao arquivo.", quando_usar: "Diga em que momento a IA deve enviar o arquivo." });
    expect(validarMidia("a", "x".repeat(301)).quando_usar).toMatch(/300/);
  });

  it("formata tamanho e nome", () => {
    expect(formatarTamanho(512)).toBe("512 bytes");
    expect(formatarTamanho(340 * 1024)).toBe("340 KB");
    expect(formatarTamanho(1.25 * MB)).toBe("1,3 MB");
    expect(nomeSemExtensao("Apresentação Atlas.pdf")).toBe("Apresentação Atlas");
  });

  it("mostra o anexo na conversa e a ação no simulador", () => {
    expect(anexoDe("[arquivo enviado: Apresentação (PDF)]")).toBe("Arquivo enviado: Apresentação (PDF)");
    expect(anexoDe("Te mando a apresentação.")).toBeNull();
    expect(textoAcao({ ferramenta: "enviar_midia", entrada: { midia: "x", nome: "Demonstração", tipo: "video" } })).toBe("Enviaria o arquivo: Demonstração");
  });
});
