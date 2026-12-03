"""Parâmetros configuráveis (docs/regras-de-negocio.md, seção 13).

Cada parâmetro entra aqui quando a regra que o usa for implementada, com o valor
inicial da seção 13 e sobrescrita por variável de ambiente. Nunca fixe esses
valores no código das regras.

O campo de `Parametros` é o nome da seção 13 em minúsculas, e a variável de ambiente é o
nome em maiúsculas (ex.: `teto_perguntas` e `TETO_PERGUNTAS`). O domínio não importa este
módulo: quem compõe a aplicação lê `carregar_parametros(os.environ)` e passa cada valor às
funções do domínio como argumento nomeado. `tests/test_config.py` confere que os valores
iniciais são os da tabela da seção 13.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from types import MappingProxyType

from gradus.dominio.modelos import Importancia


class ParametroInvalido(ValueError):
    """Valor de parâmetro fora do formato ou da faixa aceita. A mensagem traz o nome."""

    def __init__(self, nome: str, valor: object, motivo: str) -> None:
        super().__init__(f"{nome}={valor!r}: {motivo}")
        self.nome = nome


def _pesos_iniciais() -> Mapping[Importancia, int]:
    return MappingProxyType(
        {Importancia.ESSENCIAL: 3, Importancia.IMPORTANTE: 2, Importancia.DESEJAVEL: 1}
    )


_PODEM_SER_ZERO = frozenset({"max_aprofundamentos"})


@dataclass(frozen=True, kw_only=True)
class Parametros:
    """Parâmetros da seção 13 usados até agora, com os valores iniciais do documento.

    A regra que usa cada um está na tabela da seção 13; o ID não é repetido aqui porque a
    rastreabilidade conta toda menção em `src/` como implementação da regra.
    """

    min_palavras_evidencia_nivel: int = 6
    max_prazo_meses: int = 60
    max_horas_semana: int = 40
    teto_perguntas: int = 15
    max_aprofundamentos: int = 1
    horizonte_semanas: int = 13
    peso_importancia: Mapping[Importancia, int] = field(default_factory=_pesos_iniciais)
    min_horas_item: int = 4
    max_itens_simultaneos: int = 2
    min_competencias_matriz: int = 8
    max_competencias_matriz: int = 15

    def __post_init__(self) -> None:
        for campo in fields(self):
            valor = getattr(self, campo.name)
            nome = campo.name.upper()
            if campo.name == "peso_importancia":
                object.__setattr__(self, campo.name, _validar_pesos(nome, valor))
                continue
            minimo = 0 if campo.name in _PODEM_SER_ZERO else 1
            if not _inteiro_valido(valor, minimo):
                raise ParametroInvalido(
                    nome, valor, f"precisa ser um inteiro maior ou igual a {minimo}"
                )
        if self.min_competencias_matriz > self.max_competencias_matriz:
            raise ParametroInvalido(
                "MAX_COMPETENCIAS_MATRIZ",
                self.max_competencias_matriz,
                "precisa ser maior ou igual a MIN_COMPETENCIAS_MATRIZ "
                f"({self.min_competencias_matriz})",
            )


def _inteiro_valido(valor: object, minimo: int) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor >= minimo


def _validar_pesos(nome: str, pesos: object) -> Mapping[Importancia, int]:
    """Confere os pesos e devolve uma cópia imutável com chaves `Importancia`."""
    if not isinstance(pesos, Mapping):
        raise ParametroInvalido(nome, pesos, "precisa ser um peso para cada importância")
    try:
        normalizados = {Importancia(chave): peso for chave, peso in pesos.items()}
    except ValueError:
        raise ParametroInvalido(nome, pesos, "tem importância que não existe") from None
    if len(normalizados) != len(pesos) or set(normalizados) != set(Importancia):
        raise ParametroInvalido(nome, pesos, "precisa ter um peso para cada importância")
    if not all(_inteiro_valido(peso, 1) for peso in normalizados.values()):
        raise ParametroInvalido(nome, pesos, "cada peso precisa ser um inteiro maior que zero")
    return MappingProxyType(normalizados)


_INTEIRO = re.compile(r"-?[0-9]{1,9}")
_ESPACOS_EM_VOLTA = " \t\r\n"


def _ler_inteiro(nome: str, texto: str) -> int:
    """Só dígitos ASCII, até 9: `int()` aceitaria "1_5" e dígitos de outras escritas."""
    limpo = texto.strip(_ESPACOS_EM_VOLTA)
    if not _INTEIRO.fullmatch(limpo):
        raise ParametroInvalido(nome, texto, "não é um número inteiro")
    return int(limpo)


def _ler_pesos(nome: str, texto: str) -> Mapping[Importancia, int]:
    """Formato `ESSENCIAL=3,IMPORTANTE=2,DESEJAVEL=1`, com os nomes da especificação."""
    pesos: dict[Importancia, int] = {}
    for item in texto.split(","):
        chave, separador, valor = item.partition("=")
        chave = chave.strip()
        if not separador or chave not in Importancia.__members__:
            raise ParametroInvalido(
                nome, texto, "use o formato ESSENCIAL=3,IMPORTANTE=2,DESEJAVEL=1"
            )
        importancia = Importancia[chave]
        if importancia in pesos:
            raise ParametroInvalido(nome, texto, f"{chave} aparece mais de uma vez")
        pesos[importancia] = _ler_inteiro(nome, valor)
    return pesos


def carregar_parametros(ambiente: Mapping[str, str]) -> Parametros:
    """Lê os parâmetros do ambiente (nome em maiúsculas); os ausentes ficam com o valor inicial.

    Valor inválido gera `ParametroInvalido` com o nome do parâmetro, para a aplicação não
    subir com um parâmetro errado.
    """
    valores: dict[str, object] = {}
    for campo in fields(Parametros):
        nome = campo.name.upper()
        if nome not in ambiente:
            continue
        texto = ambiente[nome]
        if campo.name == "peso_importancia":
            valores[campo.name] = _ler_pesos(nome, texto)
        else:
            valores[campo.name] = _ler_inteiro(nome, texto)
    return Parametros(**valores)  # type: ignore[arg-type]
