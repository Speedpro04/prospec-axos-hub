"""Mídias da campanha (aba Mídias): imagem, vídeo, áudio e PDF que a IA pode enviar na conversa.

Decisão de 21/12/2026: só a IA envia, depois que o lead responde, quando o "quando usar" indica.
A primeira mensagem continua só com texto.

O tipo do arquivo é conferido pelos primeiros bytes, não pelo nome nem pelo que o navegador diz:
um arquivo renomeado para .pdf não passa. O arquivo vai para o bucket privado "midias" do
Supabase; a Evolution baixa por um link assinado, gerado na hora do envio.
"""

from __future__ import annotations

import re
import unicodedata
import uuid

from app.midia_info import ROTULO
from app.repo import Repo
from app.servicos.painel import AcaoNegada, NaoEncontrado

MB = 1024 * 1024
LIMITE_BYTES = {"imagem": 5 * MB, "video": 16 * MB, "audio": 16 * MB, "documento": 16 * MB}
LIMITE_UPLOAD = max(LIMITE_BYTES.values())
MAX_POR_CAMPANHA = 10
ACEITOS = "imagem JPG ou PNG, vídeo MP4, áudio MP3, OGG ou M4A, ou PDF"

_AUDIO_MP4 = {b"M4A ", b"M4B ", b"M4P "}


def identificar(dados: bytes, nome_arquivo: str = "") -> tuple[str, str, str]:
    """Devolve (tipo, mime, extensão) pelo começo do arquivo. Levanta AcaoNegada se não for aceito."""
    ext = nome_arquivo.rsplit(".", 1)[-1].lower() if "." in nome_arquivo else ""
    inicio = dados[:16]
    if inicio.startswith(b"\xff\xd8\xff"):
        return "imagem", "image/jpeg", "jpg"
    if inicio.startswith(b"\x89PNG\r\n\x1a\n"):
        return "imagem", "image/png", "png"
    if inicio.startswith(b"%PDF-"):
        return "documento", "application/pdf", "pdf"
    if inicio.startswith(b"OggS"):
        return "audio", "audio/ogg", "ogg"
    if inicio.startswith(b"ID3"):
        return "audio", "audio/mpeg", "mp3"
    if len(inicio) >= 12 and inicio[4:8] == b"ftyp":
        marca = inicio[8:12]
        if marca in _AUDIO_MP4 or ext in ("m4a", "aac"):
            return "audio", "audio/mp4", "m4a"
        if marca.startswith(b"qt"):
            raise AcaoNegada("Vídeo .mov não abre em todo celular. Converta para MP4 e envie de novo.")
        return "video", "video/mp4", "mp4"
    if len(inicio) >= 2 and inicio[0] == 0xFF:
        if inicio[1] & 0xF6 == 0xF0:  # cabeçalho ADTS
            return "audio", "audio/aac", "aac"
        if inicio[1] & 0xE0 == 0xE0:  # quadro de MP3 sem ID3
            return "audio", "audio/mpeg", "mp3"
    raise AcaoNegada(f"Este arquivo não é aceito. Envie {ACEITOS}.")


def limpar_nome(nome: str) -> str:
    """Nome que aparece para o lead no WhatsApp: sem caminho, sem caracteres de controle, até 120."""
    nome = unicodedata.normalize("NFC", (nome or "").replace("\\", "/").rsplit("/", 1)[-1])
    nome = "".join(c for c in nome if unicodedata.category(c)[0] != "C")
    return " ".join(nome.split())[:120].strip()


def _sem_extensao(nome: str) -> str:
    return re.sub(r"\.[A-Za-z0-9]{1,5}$", "", nome).strip() or nome


def _conferir_texto(nome: str, quando_usar: str) -> tuple[str, str]:
    nome = limpar_nome(nome)
    quando = " ".join((quando_usar or "").split())
    if not nome:
        raise AcaoNegada("Dê um nome ao arquivo (até 120 caracteres).")
    if not 5 <= len(quando) <= 300:
        raise AcaoNegada("Escreva quando a IA deve usar o arquivo (de 5 a 300 caracteres).")
    return nome, quando


async def enviar(repo: Repo, campanha_id: str, dados: bytes, nome: str, quando_usar: str,
                 nome_arquivo: str = "") -> dict:
    """`nome` é o que o Marcos deu ao arquivo; `nome_arquivo`, o nome original (só ajuda a ver o tipo)."""
    if await repo.campanha(campanha_id) is None:
        raise NaoEncontrado("Campanha não encontrada.")
    if not dados:
        raise AcaoNegada("O arquivo chegou vazio. Envie de novo.")
    nome, quando = _conferir_texto(_sem_extensao(limpar_nome(nome or nome_arquivo)), quando_usar)
    tipo, mime, ext = identificar(dados, nome_arquivo or nome)
    if len(dados) > LIMITE_BYTES[tipo]:
        raise AcaoNegada(f"O arquivo passa de {LIMITE_BYTES[tipo] // MB} MB, o limite para {ROTULO[tipo]}.")
    if len(await repo.midias(campanha_id)) >= MAX_POR_CAMPANHA:
        raise AcaoNegada(f"A campanha já tem {MAX_POR_CAMPANHA} arquivos. Tire um antes de enviar outro.")
    midia_id = str(uuid.uuid4())
    caminho = f"{campanha_id}/{midia_id}.{ext}"
    await repo.guardar_arquivo(caminho, dados, mime)
    try:
        return await repo.criar_midia({"id": midia_id, "campanha_id": campanha_id, "tipo": tipo, "nome": nome,
                                       "quando_usar": quando, "caminho": caminho, "mime": mime,
                                       "tamanho_bytes": len(dados)})
    except Exception:
        await repo.apagar_arquivo(caminho)  # não deixa arquivo sem linha no banco
        raise


async def editar(repo: Repo, midia_id: str, nome: str | None, quando_usar: str | None) -> dict:
    atual = await repo.midia(midia_id)
    if atual is None:
        raise NaoEncontrado("Arquivo não encontrado.")
    nome, quando = _conferir_texto(atual["nome"] if nome is None else nome,
                                   atual["quando_usar"] if quando_usar is None else quando_usar)
    await repo.atualizar_midia(midia_id, nome=nome, quando_usar=quando)
    return await repo.midia(midia_id)


async def apagar(repo: Repo, midia_id: str) -> dict:
    atual = await repo.midia(midia_id)
    if atual is None:
        raise NaoEncontrado("Arquivo não encontrado.")
    await repo.apagar_midia(midia_id)  # as mensagens que levaram o arquivo ficam, sem o anexo
    await repo.apagar_arquivo(atual["caminho"])
    return {"ok": True}
