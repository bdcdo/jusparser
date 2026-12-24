"""A condenação por dano moral e o valor dela, lidos do texto integral da sentença, por regra, sem LLM.

A leitura tem quatro passos: isola o dispositivo, tira dele as custas, os
honorários e o recurso, classifica cada valor pelo que o cerca (dano moral,
multa, dívida, dano material, pedido) e, se o dispositivo condena sem dizer o
valor, procura na fundamentação o valor fixado.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, NamedTuple

from .texto import VALOR, inicio_do_dispositivo, ler_valor, normalizar

if TYPE_CHECKING:
    import pandas as pd

VALOR_MINIMO, VALOR_MAXIMO = 100, 1e6
"""Fora dessa faixa, em reais, o número não é lido como indenização."""


class DanoMoral(NamedTuple):
    """O que a sentença decidiu sobre o dano moral."""

    condena: bool
    """``True`` se há condenação por dano moral."""
    valor: float | None = None
    """O valor em reais, como está na sentença; ``None`` sem condenação, ou quando ele não foi achado."""
    salarios_minimos: float | None = None
    """O valor em salários mínimos, quando a sentença o fixa assim."""
    via: str = ""
    """O caminho que levou à leitura, para conferir os casos por tipo."""


_SALARIOS = {
    "um": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9,
    "dez": 10, "doze": 12, "quinze": 15, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50,
}  # fmt: skip
_SALARIO_MINIMO = re.compile(
    r"\b(\d{1,3}|" + "|".join(_SALARIOS) + r")\b ?(?:\([^)]{1,25}\) ?)?(?:vezes o )?(?:salarios?[- ]minimos?)"
)
_MORAL = (
    r"(?:danos?|prejuizos?|abalos?|lesao|lesoes)[^.;]{0,25}? "
    r"(?:mora(?:l|is)|extra ?-?patrimonia(?:l|is)|imateria(?:l|is)|anim\w+)"
    r"|mora(?:l|is) (?:sofrid|suportad|experimentad)"
    r"|(?:indenizacao|reparacao|compensacao)(?: \w+){0,3} mora(?:l|is)\b"
    r"|titulo de (?:indenizacao por )?mora(?:l|is)"
)
_DANO_MORAL = re.compile(_MORAL)
_FIM_DO_MERITO = re.compile(
    r"\b(?:sucumben\w+|honorarios?\b|custas\b|preparo\b|transitad[ao] em julgado|transito em julgado"
    r"|publique-se|p\. ?r\. ?i|recurso inominado)"
)
_OUTRA_VERBA = re.compile(
    r"(?:multa|astreinte|valor da causa|causa em|debitos?|dividas?|contratos?|titulos?|protest\w+|cheques?"
    r"|parcelas?|faturas?|mensalidades?|notas?|duplicatas?|honorari\w+|custas|preparo|limitad[ao]s?|limite|teto"
    r"|ate o maximo|materia(?:l|is)|emergentes?|cessantes?|repetic\w+|restitu\w+|devol\w+|ressarc\w+|reembols\w+"
    r"|diari[ao]s?|por dia|inexigi\w+|inexist\w+|no importe original|quantia paga)[^$]{0,70}$"
)
_PEDIDO = re.compile(
    r"(?:pleite\w+|postul\w+|pretend\w+|requer(?:eu|endo|ida pel\w+)?\b|pedid[oa] de indenizacao|pede\b|pediu"
    r"|sugerid\w+|estimad\w+|atribuiu)[^.;$]{0,90}$"
)
_FIXADO = re.compile(r"\b(?:fixo|arbitro|fixad[ao]|arbitrad[ao]|fixando|arbitrando)\b[^$]{0,60}$")
_FIXACAO = re.compile(
    r"\b(?:fixacao|patamar de|estabelecer|quantificar|quantifico|fixo|fixa-se|fixar|fixad[ao]|fixando|arbitro"
    r"|arbitra-se|arbitrar|arbitrad[ao]|arbitrando|estabeleco|estipulo|reputo|tenho|entendo|considero|mostra-se"
    r"|afigura-se|condeno|condenar|condenando|conden\w+)\b"
)
_NEGADO = re.compile(
    r"(?:improced\w+|afast\w+|rejeit\w+|indefir\w+|descab\w+"
    r"|nao (?:acolh\w+|ha (?:que se falar|falar)[^.;]{0,10}|reconhec\w+))"
    r"(?:(?!conden)[^.;$]){0,70}?(?:" + _MORAL + r")"
    r"|(?:" + _MORAL + r")(?:(?!conden)[^.;$]){0,40}?"
    r"(?:improced\w+|nao (?:sao|e|foram|restaram|restou|merece|procede)|rejeitad\w+|indeferid\w+|afastad\w+)"
)
_REINICIO = re.compile(
    _MORAL + r"|\bconden\w+|\bindeniz\w+(?! (?:por|pelos?|de|a titulo de) (?:danos? )?materia)"
    r"|\bcompensac\w+|\breparac\w+"
)
_SO_CONTRA_O_REU = (
    r"(?!(?:,? \w+,?)? ?(?:[oa]s? )?"
    r"(?:autor\w*|requerentes?|demandantes?|parte (?:autora|requerente|vencida)|vencid\w+|embargante)\b)"
)
_CONTRA_O_AUTOR = re.compile(
    r"reconven|contraposto|conden\w+ (?:[oa]s? )?(?:parte )?(?:autor\w*|requerentes?|demandantes?)\b"
)
_CONDENA = r"\bconden(?:o|a-se|ar|ando|ad[ao])\b"
_CONDENA_A_INDENIZAR = re.compile(
    _CONDENA + _SO_CONTRA_O_REU + r"[^.;]{0,200}?(?:indeniz|" + _MORAL + r"|compensac|reparac)"
)
_PONTO_QUE_NAO_ENCERRA = re.compile(r"\d\.\d|r\$|n\.|art\.|sr\.|s\.a\.?|ltda\.|fls?\.")


def ler_dano_moral(texto: str | None) -> DanoMoral:
    """Lê se a sentença condena por dano moral e em quanto.

    Args:
        texto: O inteiro teor da sentença, em texto. Só o dispositivo também
            serve, mas o valor que estiver na fundamentação se perde.

    Returns:
        A leitura, com ``via`` dizendo por qual caminho ela saiu.
    """
    normalizado = normalizar(texto)
    inicio = inicio_do_dispositivo(normalizado)
    if inicio is None:
        return DanoMoral(False, via="sem dispositivo")
    decisao, fundamentacao = _so_o_merito(normalizado[inicio:]), normalizado[:inicio]

    if _so_homologa(decisao):
        return DanoMoral(False, via="homologacao")
    tem_condenacao = re.search(
        r"\bconden(?:o|a-se|ar|ando|acao|ad[ao])\b|\bpag(?:ar|amento|ue)\b|\bfix(?:o|ar|ando|ad[oa])\b|\barbitr\w+",
        decisao,
    )
    tem_procedencia = re.search(r"(?<!im)procedente", decisao)
    if not (tem_condenacao or tem_procedencia):
        return DanoMoral(False, via="so improcedencia")
    if _improcedente(decisao):
        return DanoMoral(False, via="improcedente")

    if tem_condenacao:
        if valor := _valor_do_dano_moral(decisao):
            return DanoMoral(True, valor, via="dispositivo")
        if salarios := _em_salarios_minimos(decisao):
            return DanoMoral(True, None, salarios, "salario minimo")
    if _NEGADO.search(decisao):
        return DanoMoral(False, via="negado")
    if valor := _condenacao_sem_dizer_moral(decisao, fundamentacao):
        return DanoMoral(True, valor, via="condena sem dizer moral")

    condena = _condena_a_indenizar(decisao)
    remete = (
        tem_procedencia
        and re.search(r"fins (?:acima|supra|retro)", decisao)
        and _DANO_MORAL.search(fundamentacao[-3000:])
    )
    if condena or remete:
        if valor := _valor_na_fundamentacao(fundamentacao):
            return DanoMoral(True, valor, via="fundamentacao")
        if condena and _DANO_MORAL.search(decisao):
            return DanoMoral(True, via="condena sem valor")
    return DanoMoral(False, via="sem dano moral no dispositivo")


def ler_tabela(tabela: pd.DataFrame, coluna: str = "decisao") -> pd.DataFrame:
    """Acrescenta à tabela a leitura de cada sentença.

    Args:
        tabela: Uma sentença por linha, como a devolvida pelo ``cjpg`` do juscraper.
        coluna: A coluna com o inteiro teor.

    Returns:
        Uma cópia, com ``dano_moral_condena``, ``dano_moral_valor``,
            ``dano_moral_salarios_minimos`` e ``dano_moral_via``. A linha sem
            texto fica com as quatro vazias.
    """
    leituras = [ler_dano_moral(texto) if isinstance(texto, str) and texto.strip() else None for texto in tabela[coluna]]
    saida = tabela.copy()
    tipos = {"condena": "boolean", "valor": "Float64", "salarios_minimos": "Float64", "via": "string"}
    for campo, tipo in tipos.items():
        valores = [None if leitura is None else getattr(leitura, campo) for leitura in leituras]
        saida[f"dano_moral_{campo}"] = _serie(valores, saida.index, tipo)
    return saida


def _serie(valores: list, indice: pd.Index, tipo: str) -> pd.Series:
    import pandas as pd  # só quem usa tabela precisa dele

    return pd.Series(valores, index=indice, dtype=tipo)


def _so_o_merito(decisao: str) -> str:
    """Tira os períodos que só tratam de custas, honorários e recurso, sem perder o que tem dano moral."""
    periodos = []
    for periodo in re.split(r"(?<=[a-z)0-9])[.;](?= )", decisao):
        fim = _FIM_DO_MERITO.search(periodo)
        periodos.append(periodo if not fim or _DANO_MORAL.search(periodo, fim.end()) else periodo[: fim.start()])
    return ". ".join(periodos)


def _so_homologa(decisao: str) -> bool:
    homologa = re.search(r"\bhomologo\b[^.;]{0,120}\b(?:acordo|transacao|composicao|desistencia|renuncia)", decisao)
    return bool(homologa) and not re.search(r"\bconden(?:o|ar|ando)\b", decisao)


def _improcedente(decisao: str) -> bool:
    return bool(re.search(r"julgo[^.;]{0,120}improcedente", decisao)) and not re.search(
        r"(?<!im)procedente|\bconden(?:o|ar|ando)\b[^.;]{0,160}(?:indeniz|dano|mora(?:l|is))", decisao
    )


def _de_outra_verba(antes: str) -> bool:
    """O valor é de outra verba? Só conta o que vem depois da última menção a condenação, indenização ou dano moral."""
    inicio = max((m.end() for m in _REINICIO.finditer(antes)), default=0)
    return bool(_OUTRA_VERBA.search(antes[inicio:]))


def _na_faixa(valor: float) -> bool:
    return VALOR_MINIMO <= valor <= VALOR_MAXIMO


def _valor_do_dano_moral(decisao: str, alcance: int = 200) -> float | None:
    """O valor mais próximo de uma menção a dano moral, fora os de outra verba, os pedidos e os contra o autor."""
    mencoes = [m.span() for m in _DANO_MORAL.finditer(decisao)]
    melhor: tuple[int, float] | None = None
    for m in VALOR.finditer(decisao):
        antes = decisao[max(0, m.start() - 110) : m.start()]
        if _de_outra_verba(antes) or (_PEDIDO.search(antes[-90:]) and not _FIXADO.search(antes)):
            continue
        if _CONTRA_O_AUTOR.search(decisao[max(0, m.start() - 220) : m.start()]):
            continue
        valor = ler_valor(m)
        if not _na_faixa(valor):
            continue
        for inicio, fim in mencoes:
            distancia = m.start() - fim if m.start() >= fim else inicio - m.end() + 15
            entre = decisao[min(fim, m.end()) : max(inicio, m.start())]
            if "." in _PONTO_QUE_NAO_ENCERRA.sub("", entre):
                distancia += 120  # em outro período
            if 0 <= distancia <= alcance and (melhor is None or distancia < melhor[0]):
                melhor = (distancia, valor)
    return melhor and melhor[1]


def _em_salarios_minimos(decisao: str) -> float | None:
    for m in _SALARIO_MINIMO.finditer(decisao):
        escrito = m.group(1)
        quantos = float(_SALARIOS.get(escrito, escrito if escrito.isdigit() else 0))
        perto = decisao[max(0, m.start() - 200) : m.end() + 160]
        e_limite = re.search(r"(?:teto|limite|alcada|ate)[^.]{0,30}$", decisao[max(0, m.start() - 40) : m.start()])
        if _DANO_MORAL.search(perto) and not e_limite and quantos <= 200:
            return quantos
    return None


def _condenacao_sem_dizer_moral(decisao: str, fundamentacao: str) -> float | None:
    """A condenação a indenizar que não repete "dano moral", quando a sentença trata dele."""
    if not (_DANO_MORAL.search(fundamentacao[-6000:]) or _DANO_MORAL.search(decisao)):
        return None
    for m in re.finditer(_CONDENA + _SO_CONTRA_O_REU, decisao):
        trecho = decisao[m.start() : m.start() + 420]
        achado = VALOR.search(trecho)
        if not achado or _CONTRA_O_AUTOR.search(decisao[max(0, m.start() - 160) : m.end()]):
            continue
        antes = trecho[: achado.start()]
        if _de_outra_verba(antes) or not re.search(
            r"indeniz|compensa|reparac|quantia|importancia|pagamento|pagar", antes
        ):
            continue
        if re.search(r"materia(?:l|is)|restitu|devolv", trecho[: achado.start() + 60]):
            continue
        if _na_faixa(valor := ler_valor(achado)):
            return valor
    return None


def _condena_a_indenizar(decisao: str) -> bool:
    m = _CONDENA_A_INDENIZAR.search(decisao)
    return m is not None and not re.search(
        r"(?:deix\w+ de|nao ha(?: que)?|sem) $", decisao[max(0, m.start() - 12) : m.start()]
    )


def _valor_na_fundamentacao(fundamentacao: str) -> float | None:
    """O último valor fixado (e não pedido) perto de uma menção a dano moral, no fim da fundamentação."""
    fim = fundamentacao[-7000:]
    ultimo = None
    for m in VALOR.finditer(fim):
        antes = fim[max(0, m.start() - 160) : m.start()]
        if not _FIXACAO.search(antes) or _PEDIDO.search(antes) or _de_outra_verba(antes[-110:]):
            continue
        if _DANO_MORAL.search(fim[max(0, m.start() - 500) : m.end() + 200]):
            ultimo = ler_valor(m)
    return ultimo if ultimo is not None and _na_faixa(ultimo) else None
