"""Base de CNPJ da Receita Federal (dados abertos), filtrada pelas atividades (CNAE) dos produtos.

Os arquivos ficam num compartilhamento público do SERPRO, lido por WebDAV:
  https://arquivos.receitafederal.gov.br/public.php/webdav/Dados/Cadastros/CNPJ/<AAAA-MM>/
Cada mês traz Estabelecimentos0..9.zip (cerca de 5,5 GB), Empresas0..9.zip (cerca de 1,4 GB) e
tabelas pequenas (Municipios, Cnaes). Cada zip tem um CSV só, sem cabeçalho, separado por ";",
com os campos entre aspas, em latin-1. O layout está em gov.br/receitafederal/dados/cnpj-metadados.pdf.

Os arquivos são lidos enquanto baixam, sem gravar em disco: o cabeçalho local do zip é pulado e
o conteúdo é descompactado em fluxo. Se a conexão cair, o download continua de onde parou (Range).
Tudo aqui é síncrono: o backend chama em uma thread (asyncio.to_thread) para não travar o resto.
"""

from __future__ import annotations

import csv
import logging
import re
import struct
import threading
import time
import zlib
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date

import httpx

from app.garimpo.filtro import bate, para_busca
from app.telefone import normalizar

log = logging.getLogger(__name__)

URL_PADRAO = "https://arquivos.receitafederal.gov.br/public.php/webdav/Dados/Cadastros/CNPJ"
TOKEN_PADRAO = "gn672Ad4CF8N6TK"   # código público do compartilhamento (não é segredo)
PARTES = 10                        # Estabelecimentos0..9 e Empresas0..9
SITUACAO_ATIVA = "02"
NATUREZA_EMPRESARIO_INDIVIDUAL = "2135"   # fica de fora: o nome empresarial tem o nome e o CPF da pessoa
_MES = re.compile(r"/(\d{4}-\d{2})/$")
_SO_DIGITOS = re.compile(r"\D+")
_PALAVRAS_MINUSCULAS = {"de", "da", "do", "das", "dos", "e", "d'"}


class ErroReceita(Exception):
    """A Receita recusou, o arquivo veio cortado ou mudou de formato."""


def telefone_receita(ddd: str | None, numero: str | None) -> str | None:
    """DDD e número como vêm da Receita, em E.164. Celular antigo de 8 dígitos ganha o nono dígito."""
    ddd = _SO_DIGITOS.sub("", ddd or "").lstrip("0")
    n = _SO_DIGITOS.sub("", numero or "")
    if not ddd and len(n) in (10, 11):
        ddd, n = n[:2], n[2:]
    if len(ddd) != 2 or not n or len(set(n)) == 1:
        return None
    if len(n) == 8 and n[0] in "6789":
        n = "9" + n
    if (len(n) == 9 and n[0] != "9") or (len(n) == 8 and n[0] not in "2345") or len(n) not in (8, 9):
        return None
    return normalizar(ddd + n)


def telefones_receita(pares: list[tuple[str, str]]) -> list[str]:
    """Os telefones válidos, sem repetir, com os celulares primeiro."""
    vistos: list[str] = []
    for ddd, numero in pares:
        t = telefone_receita(ddd, numero)
        if t and t not in vistos:
            vistos.append(t)
    return sorted(vistos, key=lambda t: 0 if len(t) == 14 else 1)  # +55 DD 9XXXX-XXXX tem 14 caracteres


def nome_proprio(texto: str) -> str:
    """"SAO JOSE DOS CAMPOS" vira "Sao Jose dos Campos" (a Receita grava sem acento)."""
    palavras = texto.strip().lower().split()
    return " ".join(p if i and p in _PALAVRAS_MINUSCULAS else p.capitalize() for i, p in enumerate(palavras))


def _data(texto: str) -> date | None:
    try:
        return date(int(texto[:4]), int(texto[4:6]), int(texto[6:8])) if len(texto) == 8 else None
    except ValueError:
        return None


def _campos(linha: bytes) -> list[str]:
    return next(csv.reader([linha.decode("latin-1")], delimiter=";", quotechar='"'))


@dataclass
class Progresso:
    """Quantos arquivos já foram lidos; o painel mostra enquanto a base atualiza."""

    total: int = 0
    lidos: int = 0
    etapa: str = ""
    _trava: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def comecar(self, etapa: str, total: int) -> None:
        with self._trava:
            self.etapa, self.total, self.lidos = etapa, total, 0

    def mais_um(self) -> None:
        with self._trava:
            self.lidos += 1


@dataclass
class Resultado:
    referencia: str
    empresas: list[dict]
    cnaes: dict[str, str]
    estatisticas: dict[str, int]


class Receita:
    def __init__(self, token: str = TOKEN_PADRAO, url: str = URL_PADRAO, http: httpx.Client | None = None,
                 paralelos: int = 3, tentativas: int = 6, espera_seg: float = 5.0) -> None:
        self._token = token
        self._url = url.rstrip("/")
        self._http = http or httpx.Client(timeout=httpx.Timeout(60.0, read=120.0),
                                          headers={"User-Agent": "ProspectorAxos/1.0"})
        self.paralelos = paralelos
        self.tentativas = tentativas
        self.espera_seg = espera_seg

    # --- listagem ------------------------------------------------------------
    def _listar(self, caminho: str) -> str:
        try:
            r = self._http.request("PROPFIND", f"{self._url}/{caminho}", auth=(self._token, ""),
                                   headers={"Depth": "1"})
        except httpx.HTTPError as e:
            raise ErroReceita(f"Não consegui falar com a Receita ({type(e).__name__}).") from e
        if r.status_code != 207:
            raise ErroReceita(f"A Receita respondeu {r.status_code} ao listar os arquivos.")
        return r.text

    def meses(self) -> list[str]:
        return sorted({m.group(1) for m in (_MES.search(h) for h in re.findall(r"<d:href>([^<]+)</d:href>",
                                                                                self._listar(""))) if m})

    def ultimo_mes(self) -> str:
        meses = self.meses()
        if not meses:
            raise ErroReceita("A pasta da Receita não tem nenhum mês publicado.")
        return meses[-1]

    # --- leitura em fluxo ----------------------------------------------------
    def _bytes(self, url: str) -> Iterator[bytes]:
        """O arquivo inteiro, em pedaços; se a conexão cair, continua de onde parou."""
        feito, falhas = 0, 0
        while True:
            cabecalhos = {"Range": f"bytes={feito}-"} if feito else {}
            try:
                with self._http.stream("GET", url, auth=(self._token, ""), headers=cabecalhos) as r:
                    if r.status_code == 404:
                        raise ErroReceita(f"Arquivo não encontrado na Receita: {url.rsplit('/', 1)[-1]}.")
                    if r.status_code >= 400:
                        raise httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                    if feito and r.status_code != 206:
                        raise ErroReceita("A Receita não deixou continuar o download do ponto onde parou.")
                    for pedaco in r.iter_bytes():  # como chega da rede: se cair, perde pouco
                        feito += len(pedaco)
                        falhas = 0
                        yield pedaco
                return
            except (httpx.TransportError, httpx.HTTPStatusError) as e:
                falhas += 1
                if falhas > self.tentativas:
                    raise ErroReceita(f"O download da Receita caiu {falhas} vezes seguidas ({type(e).__name__}).") from e
                log.warning("Download da Receita caiu (%s), tentando de novo do byte %d", type(e).__name__, feito)
                time.sleep(self.espera_seg * falhas)

    def _conteudo(self, url: str) -> Iterator[bytes]:
        """O CSV de dentro do zip, descompactado enquanto baixa."""
        cabecalho = bytearray()
        inflar = None
        for pedaco in self._bytes(url):
            if inflar is None:
                cabecalho += pedaco
                if len(cabecalho) < 30:
                    continue
                if cabecalho[:4] != b"PK\x03\x04":
                    raise ErroReceita(f"{url.rsplit('/', 1)[-1]} não é um zip.")
                metodo = struct.unpack("<H", cabecalho[8:10])[0]
                tam_nome, tam_extra = struct.unpack("<HH", cabecalho[26:30])
                inicio = 30 + tam_nome + tam_extra
                if len(cabecalho) < inicio:
                    continue
                if metodo != 8:
                    raise ErroReceita(f"{url.rsplit('/', 1)[-1]} usa uma compressão que não sei ler ({metodo}).")
                inflar = zlib.decompressobj(-15)
                pedaco = bytes(cabecalho[inicio:])
            saida = inflar.decompress(pedaco)
            if saida:
                yield saida
            if inflar.eof:
                return
        raise ErroReceita(f"{url.rsplit('/', 1)[-1]} veio cortado.")

    def _blocos(self, url: str) -> Iterator[bytes]:
        """Pedaços do CSV que terminam sempre no fim de uma linha."""
        resto = b""
        for dados in self._conteudo(url):
            dados = resto + dados if resto else dados
            corte = dados.rfind(b"\n") + 1
            if corte:
                yield dados[:corte]
                resto = dados[corte:]
            else:
                resto = dados
        if resto.strip():
            yield resto + b"\n"

    def _arquivo(self, mes: str, nome: str) -> str:
        return f"{self._url}/{mes}/{nome}"

    # --- tabelas -------------------------------------------------------------
    def tabela(self, mes: str, nome: str) -> dict[str, str]:
        """Municipios.zip, Cnaes.zip: código e descrição."""
        saida: dict[str, str] = {}
        for bloco in self._blocos(self._arquivo(mes, nome)):
            for linha in bloco.splitlines():
                if linha.strip():
                    c = _campos(linha)
                    if len(c) >= 2:
                        saida[c[0].strip()] = c[1].strip()
        return saida

    def estabelecimentos(self, mes: str, parte: int, filtros: dict[str, dict],
                         estatisticas: dict[str, int], trava: threading.Lock) -> dict[str, tuple]:
        """Estabelecimentos ativos, com telefone, que têm a atividade de algum produto.

        As palavras no nome ficam para depois: o nome empresarial só vem no arquivo de Empresas.
        Guarda tuplas (e não dicionários) porque podem ser centenas de milhares.
        """
        cnaes = {c for f in filtros.values() for c in f["cnaes"]}
        padrao = re.compile(rb"(?<![0-9])(?:" + b"|".join(c.encode() for c in sorted(cnaes)) + rb")(?![0-9])")
        achados: dict[str, tuple] = {}
        conta = {"linhas": 0, "ativas_na_atividade": 0, "sem_telefone": 0}
        for bloco in self._blocos(self._arquivo(mes, f"Estabelecimentos{parte}.zip")):
            conta["linhas"] += bloco.count(b"\n")
            inicios = {bloco.rfind(b"\n", 0, m.start()) + 1 for m in padrao.finditer(bloco)}
            for inicio in sorted(inicios):
                c = _campos(bloco[inicio:bloco.find(b"\n", inicio)])
                if len(c) < 28 or c[5] != SITUACAO_ATIVA:
                    continue
                secundarias = tuple(s for s in c[12].split(",") if s.strip())
                if not any(c[11] in f["cnaes"] or (f["secundaria"] and set(f["cnaes"]).intersection(secundarias))
                           for f in filtros.values()):
                    continue
                conta["ativas_na_atividade"] += 1
                telefones = tuple(telefones_receita([(c[21], c[22]), (c[23], c[24])]))
                if not telefones:
                    conta["sem_telefone"] += 1
                    continue
                numero = c[15].strip()
                rua = " ".join(p.strip() for p in (c[13], c[14]) if p.strip())
                endereco = ", ".join(p for p in (rua, numero if numero and numero.upper() != "S/N" else "",
                                                 c[17].strip()) if p)
                achados[c[0] + c[1] + c[2]] = (
                    c[4].strip(), c[3] == "1", c[11], secundarias, c[19].strip().upper(), c[20],
                    endereco[:300], c[18].strip(), telefones, c[10])
        with trava:
            for k, v in conta.items():
                estatisticas[k] = estatisticas.get(k, 0) + v
        return achados

    def empresas(self, mes: str, parte: int, basicos: set[bytes]) -> dict[str, tuple[str, str, str]]:
        """Nome empresarial, natureza jurídica e porte de cada CNPJ básico pedido."""
        achadas: dict[str, tuple[str, str, str]] = {}
        for bloco in self._blocos(self._arquivo(mes, f"Empresas{parte}.zip")):
            for linha in bloco.split(b"\n"):
                if linha[1:9] in basicos:
                    c = _campos(linha)
                    if len(c) >= 6:
                        achadas[c[0]] = (c[1].strip(), c[2].strip(), c[5].strip())
        return achadas

    # --- a base do mês -------------------------------------------------------
    def baixar_base(self, filtros: dict[str, dict], mes: str | None = None, progresso: Progresso | None = None,
                    cancelar: Callable[[], bool] | None = None) -> Resultado:
        """Lê o mês inteiro e devolve só as empresas que servem a algum produto, prontas para gravar.

        `filtros`: por produto, {"cnaes": [...], "secundaria": bool, "palavras": [...]} com as palavras
        já em maiúsculas e sem acento (para_busca).
        """
        filtros = {p: f for p, f in filtros.items() if f.get("cnaes")}
        if not filtros:
            raise ErroReceita("Nenhuma atividade (CNAE) escolhida nos produtos.")
        progresso = progresso or Progresso()
        mes = mes or self.ultimo_mes()
        estatisticas: dict[str, int] = {}
        trava = threading.Lock()

        progresso.comecar("tabelas", 2)
        municipios = self.tabela(mes, "Municipios.zip")
        progresso.mais_um()
        descricoes = self.tabela(mes, "Cnaes.zip")
        progresso.mais_um()

        def rodar(funcao, partes):
            saida = []
            with ThreadPoolExecutor(max_workers=self.paralelos) as pool:
                futuros = [pool.submit(funcao, p) for p in partes]
                for f in futuros:
                    if cancelar and cancelar():
                        for g in futuros:
                            g.cancel()
                        raise ErroReceita("Atualização cancelada.")
                    saida.append(f.result())
                    progresso.mais_um()
            return saida

        progresso.comecar("estabelecimentos", PARTES)
        achados: dict[str, tuple] = {}
        for parte in rodar(lambda p: self.estabelecimentos(mes, p, filtros, estatisticas, trava), range(PARTES)):
            achados.update(parte)

        progresso.comecar("empresas", PARTES)
        basicos = {cnpj[:8].encode() for cnpj in achados}
        nomes: dict[str, tuple[str, str, str]] = {}
        for parte in rodar(lambda p: self.empresas(mes, p, basicos), range(PARTES)):
            nomes.update(parte)
        del basicos

        empresas = []
        for cnpj, (fantasia, matriz, principal, secundarias, uf, municipio, endereco, cep, telefones,
                   inicio) in achados.items():
            razao, natureza, porte = nomes.get(cnpj[:8], ("", "", ""))
            if natureza == NATUREZA_EMPRESARIO_INDIVIDUAL:
                estatisticas["empresario_individual"] = estatisticas.get("empresario_individual", 0) + 1
                continue
            if not (razao or fantasia):
                continue
            linha = {
                "cnpj": cnpj, "razao_social": razao or None, "nome_fantasia": fantasia or None,
                "nome_busca": para_busca(f"{razao} {fantasia}"), "matriz": matriz,
                "cnae_principal": principal, "cnaes_secundarios": list(secundarias),
                "uf": uf or None, "cidade": nome_proprio(municipios.get(municipio, "")) or None,
                "endereco": endereco or None, "cep": cep or None, "telefones": list(telefones),
                "natureza": natureza or None, "porte": porte or None, "inicio": _data(inicio), "referencia": mes,
            }
            servem = [p for p, f in filtros.items() if bate(linha, f)]
            if not servem:
                estatisticas["fora_das_palavras"] = estatisticas.get("fora_das_palavras", 0) + 1
                continue
            for p in servem:
                estatisticas[f"produto_{p}"] = estatisticas.get(f"produto_{p}", 0) + 1
            empresas.append(linha)
        estatisticas["gravadas"] = len(empresas)
        return Resultado(referencia=mes, empresas=empresas, cnaes=descricoes, estatisticas=estatisticas)

    def fechar(self) -> None:
        self._http.close()
