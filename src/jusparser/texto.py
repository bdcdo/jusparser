"""O que serve a qualquer leitura de decisão: normalizar o texto, ler números e achar o dispositivo."""

from __future__ import annotations

import re
import unicodedata

NUMERO = r"(\d{1,3}(?:[. ]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)"
VALOR = re.compile(r"(?:r ?\$|rs) ?:? ?" + NUMERO + r"( mil\b)?")

_MILHARES = {
    "mil": 1, "um mil": 1, "dois mil": 2, "tres mil": 3, "quatro mil": 4, "cinco mil": 5, "seis mil": 6,
    "sete mil": 7, "oito mil": 8, "nove mil": 9, "dez mil": 10, "onze mil": 11, "doze mil": 12, "treze mil": 13,
    "quatorze mil": 14, "catorze mil": 14, "quinze mil": 15, "vinte mil": 20, "vinte e cinco mil": 25,
    "trinta mil": 30, "quarenta mil": 40, "cinquenta mil": 50,
}  # fmt: skip
_POR_EXTENSO = re.compile(r"\b(" + "|".join(sorted(_MILHARES, key=len, reverse=True)) + r") reais\b(?! e)")

_MARCO = re.compile(
    r"(?:ante|diante|pelo|por todo|em face|em razao|a vista|a luz|face|em virtude|por tudo|dado|isto|isso|feitas)"
    r"[^.;]{0,25}(?:exposto|posto|expendido|explanado|considerac\w+)\b"
    r"|\b(?:posto|isto|ex)\s+(?:isso|isto|posto|positis)\b|\bdispositivo\b|\bdecido\b"
)
_ATO = re.compile(
    r"\bjulg(?:o|a-se|am-se|ar|ando)\b|\bconden(?:o|a-se|ar|ando)\b|\bhomolog(?:o|a-se)\b"
    r"|\bexting(?:o|ue-se|uindo)\b|\bacolh(?:o|e-se)\b|\brejeit(?:o|a-se)\b|\bindefiro\b|\bdeclaro\b"
)
_JULGAMENTO = re.compile(
    r"\bjulg(?:o|a-se|am-se|ar)\b[^.;]{0,160}?\b(?:im)?procedente|\bacolho\b[^.;]{0,60}\bpedid"
    r"|\brejeito\b[^.;]{0,40}\bpedid|\bhomologo\b|\bjulgo extint|\bjulgo[^.;]{0,60}extint"
)


def normalizar(texto: str | None) -> str:
    """Minúsculas, sem acento, com um espaço só, e os milhares por extenso em algarismos."""
    texto = (texto or "").lower().replace("º", "o").replace("°", "o")
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return _POR_EXTENSO.sub(_em_algarismos, re.sub(r"\s+", " ", texto))


def _em_algarismos(achado: re.Match[str]) -> str:
    """``oito mil reais`` vira ``r$ 8000,00``.

    Fica como está entre parênteses (repete o valor em algarismos) ou como
    parte de um número maior.
    """
    antes = achado.string[max(0, achado.start() - 60) : achado.start()]
    if antes.rfind("(") > antes.rfind(")") or re.search(r"(?: e|r\$[\d., ]+,?|\d) ?$", antes):
        return achado.group(0)
    return f"r$ {_MILHARES[achado.group(1)] * 1000},00"


def ler_valor(achado: re.Match[str]) -> float:
    """O número de um achado de :data:`VALOR`; ``8 mil`` vale 8000."""
    valor = float(re.sub(r"[. ]", "", achado.group(1)).replace(",", "."))
    return valor * 1000 if achado.group(2) and valor < 1000 else valor


def inicio_do_dispositivo(texto: str) -> int | None:
    """Onde começa o dispositivo no texto normalizado; ``None`` quando não há decisão reconhecível.

    É o último marco (``ante o exposto``, ``dispositivo``) seguido de um ato
    decisório. Sem marco, o último ``julgo ... procedente``; sem ele, a última
    condenação a indenizar.
    """
    marcos = [m.start() for m in _MARCO.finditer(texto) if _ATO.search(texto, m.end(), m.end() + 350)]
    julgamentos = [m.start() for m in _JULGAMENTO.finditer(texto)]
    if marcos:
        inicio = marcos[-1]
        # Marco repetido logo depois do julgamento ("dispositivo" e, adiante, "ante o exposto"): vale o primeiro.
        anteriores = [m for m in marcos if inicio - m < 1500 and _JULGAMENTO.search(texto, m, inicio)]
        if anteriores:
            inicio = anteriores[0]
        if julgamentos and 0 < inicio - julgamentos[-1] < 1500:
            inicio = julgamentos[-1]
        return inicio
    if julgamentos:
        return julgamentos[-1]
    ultimo = None
    base = max(0, len(texto) - 6000)
    fim = texto[-6000:]
    for m in re.finditer(r"\bconden(?:o|ad[ao]|ar|ando)\b", fim):
        if re.search(r"indeniz|dano", fim[m.start() : m.start() + 200]):
            ultimo = base + m.start()
    return ultimo
