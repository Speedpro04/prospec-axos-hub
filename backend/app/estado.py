"""Estado compartilhado entre as cópias do backend (decisão de 21/12/2026: Redis).

Fica aqui, e não na memória do processo:
- a agenda das respostas da IA (a espera que junta mensagens seguidas do lead);
- a trava de cada conversa: duas cópias do backend não respondem a mesma conversa;
- o registro do que o sistema enviou, para reconhecer o eco do WhatsApp;
- a liderança: só uma cópia roda o worker de envio e a agenda do garimpo;
- o próximo envio liberado de cada campanha e a última rodada do worker.

Assim, reiniciar ou atualizar o backend não perde a resposta que estava para sair, e
a troca de versão no EasyPanel (a nova sobe antes de a antiga parar) não manda nada em dobro.

Sem REDIS_URL, tudo fica na memória (testes e desenvolvimento). Aí só pode haver uma cópia do backend.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Protocol

log = logging.getLogger(__name__)

PREFIXO = "prospector:"


class Estado(Protocol):
    tipo: str  # "redis" ou "memoria"

    async def ping(self) -> None: ...  # levanta erro se não houver conexão
    async def fechar(self) -> None: ...

    # travas com validade: devolvem o "dono", que é preciso para renovar e soltar
    async def travar(self, chave: str, segundos: float) -> str | None: ...
    async def renovar(self, chave: str, dono: str, segundos: float) -> bool: ...
    async def soltar(self, chave: str, dono: str) -> None: ...

    # agenda: cada membro tem um horário (segundos desde 1970); agendar de novo troca o horário
    async def agendar(self, agenda: str, membro: str, quando: float) -> None: ...
    async def desagendar(self, agenda: str, membro: str) -> None: ...
    async def vencidos(self, agenda: str, ate: float, limite: int = 20) -> list[str]: ...
    async def proximo_horario(self, agenda: str) -> float | None: ...
    async def concluir(self, agenda: str, membro: str, inicio: float) -> bool: ...

    # valores simples com validade
    async def guardar(self, chave: str, valor: str, segundos: float | None = None) -> None: ...
    async def ler(self, chave: str) -> str | None: ...


def _novo_dono() -> str:
    return uuid.uuid4().hex


class EstadoMemoria:
    """Na memória do processo. Para testes e para rodar sem Redis (uma cópia do backend só)."""

    tipo = "memoria"

    def __init__(self) -> None:
        self._valores: dict[str, tuple[str, float | None]] = {}  # chave -> (valor, expira em)
        self._agendas: dict[str, dict[str, float]] = {}

    def _vivo(self, chave: str) -> str | None:
        item = self._valores.get(chave)
        if item is None:
            return None
        valor, expira = item
        if expira is not None and time.time() >= expira:
            del self._valores[chave]
            return None
        return valor

    @staticmethod
    def _expira(segundos: float | None) -> float | None:
        return None if segundos is None else time.time() + segundos

    async def ping(self) -> None:
        return None

    async def fechar(self) -> None:
        return None

    async def travar(self, chave, segundos):
        if self._vivo(chave) is not None:
            return None
        dono = _novo_dono()
        self._valores[chave] = (dono, self._expira(segundos))
        return dono

    async def renovar(self, chave, dono, segundos):
        if self._vivo(chave) != dono:
            return False
        self._valores[chave] = (dono, self._expira(segundos))
        return True

    async def soltar(self, chave, dono):
        if self._vivo(chave) == dono:
            del self._valores[chave]

    async def agendar(self, agenda, membro, quando):
        self._agendas.setdefault(agenda, {})[membro] = float(quando)

    async def desagendar(self, agenda, membro):
        self._agendas.get(agenda, {}).pop(membro, None)

    async def vencidos(self, agenda, ate, limite=20):
        itens = sorted(self._agendas.get(agenda, {}).items(), key=lambda x: x[1])
        return [m for m, quando in itens if quando <= ate][:limite]

    async def proximo_horario(self, agenda):
        horarios = self._agendas.get(agenda, {}).values()
        return min(horarios) if horarios else None

    async def concluir(self, agenda, membro, inicio):
        itens = self._agendas.get(agenda, {})
        if membro in itens and itens[membro] <= inicio:
            del itens[membro]
            return True
        return False

    async def guardar(self, chave, valor, segundos=None):
        self._valores[chave] = (valor, self._expira(segundos))

    async def ler(self, chave):
        return self._vivo(chave)


# Scripts Lua: conferir e mudar numa operação só (funcionam a partir do Redis 2.6).
_RENOVAR = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('PEXPIRE', KEYS[1], ARGV[2])
end
return 0
"""
_SOLTAR = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""
# Tira da agenda só se ninguém agendou de novo depois que o processamento começou.
_CONCLUIR = """
local quando = redis.call('ZSCORE', KEYS[1], ARGV[1])
if quando and tonumber(quando) <= tonumber(ARGV[2]) then
  return redis.call('ZREM', KEYS[1], ARGV[1])
end
return 0
"""


def _ms(segundos: float) -> int:
    return max(1, int(segundos * 1000))


class EstadoRedis:
    """No Redis (REDIS_URL). Todas as chaves começam com "prospector:"."""

    tipo = "redis"

    def __init__(self, url: str, prefixo: str = PREFIXO) -> None:
        from redis.asyncio import Redis

        # protocol=2 funciona com qualquer versão do Redis (o do Windows de desenvolvimento é a 3.0)
        self._r = Redis.from_url(url, decode_responses=True, protocol=2, socket_timeout=5,
                                 socket_connect_timeout=5, health_check_interval=30)
        self._p = prefixo
        self._renovar = self._r.register_script(_RENOVAR)
        self._soltar = self._r.register_script(_SOLTAR)
        self._concluir = self._r.register_script(_CONCLUIR)

    def _k(self, chave: str) -> str:
        return self._p + chave

    async def ping(self) -> None:
        await self._r.ping()

    async def fechar(self) -> None:
        await self._r.aclose()

    async def travar(self, chave, segundos):
        dono = _novo_dono()
        ok = await self._r.set(self._k(chave), dono, px=_ms(segundos), nx=True)
        return dono if ok else None

    async def renovar(self, chave, dono, segundos):
        return bool(await self._renovar(keys=[self._k(chave)], args=[dono, _ms(segundos)]))

    async def soltar(self, chave, dono):
        await self._soltar(keys=[self._k(chave)], args=[dono])

    async def agendar(self, agenda, membro, quando):
        await self._r.zadd(self._k(agenda), {membro: float(quando)})

    async def desagendar(self, agenda, membro):
        await self._r.zrem(self._k(agenda), membro)

    async def vencidos(self, agenda, ate, limite=20):
        return list(await self._r.zrangebyscore(self._k(agenda), "-inf", ate, start=0, num=limite))

    async def proximo_horario(self, agenda):
        primeiro = await self._r.zrange(self._k(agenda), 0, 0, withscores=True)
        return float(primeiro[0][1]) if primeiro else None

    async def concluir(self, agenda, membro, inicio):
        return bool(await self._concluir(keys=[self._k(agenda)], args=[membro, repr(float(inicio))]))

    async def guardar(self, chave, valor, segundos=None):
        await self._r.set(self._k(chave), valor, px=None if segundos is None else _ms(segundos))

    async def ler(self, chave):
        return await self._r.get(self._k(chave))


def criar_estado(redis_url: str) -> Estado:
    return EstadoRedis(redis_url) if redis_url else EstadoMemoria()


class Lider:
    """Só uma cópia do backend roda o worker de envio e a agenda do garimpo: a que segura a trava.

    A trava vale `validade_seg` e é renovada a cada `intervalo_seg`. Se a cópia líder cair,
    outra assume quando a trava vencer. Sem conexão com o Redis, ninguém é líder: o worker para
    (melhor parado do que mandando em dobro).
    """

    CHAVE = "lider"

    def __init__(self, estado: Estado, validade_seg: float = 60.0, intervalo_seg: float = 20.0) -> None:
        self.estado = estado
        self.validade = validade_seg
        self.intervalo = intervalo_seg
        self.ativo = False
        self._dono: str | None = None

    async def tentar(self) -> bool:
        antes = self.ativo
        try:
            if self._dono and await self.estado.renovar(self.CHAVE, self._dono, self.validade):
                self.ativo = True
            else:
                self._dono = await self.estado.travar(self.CHAVE, self.validade)
                self.ativo = self._dono is not None
        except Exception as e:  # noqa: BLE001 - sem Redis, esta cópia deixa de ser líder e tenta de novo
            log.warning("Não deu para conferir a liderança no Redis: %s", type(e).__name__)
            self.ativo = False
        if self.ativo != antes:
            log.info("Esta cópia do backend %s o worker e a agenda do garimpo",
                     "assumiu" if self.ativo else "deixou")
        return self.ativo

    async def rodar_sempre(self) -> None:
        while True:
            await asyncio.sleep(self.intervalo)
            await self.tentar()

    async def soltar(self) -> None:
        if self._dono:
            try:
                await self.estado.soltar(self.CHAVE, self._dono)
            except Exception:  # noqa: BLE001 - no desligamento, a trava vence sozinha
                pass
        self._dono, self.ativo = None, False
