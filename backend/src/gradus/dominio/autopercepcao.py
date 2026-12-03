"""Autopercepção: nível em que a pessoa se vê contra o nível que as evidências sustentam.

O que o assistente diz em cada caso, citando qual evidência, fica com a etapa 5. Aqui fica só
o cálculo, sem texto. Só biblioteca padrão.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from gradus.dominio.modelos import (
    NIVEL_MAX,
    NIVEL_MIN,
    Autopercepcao,
    CompetenciaObservada,
)


@dataclass(frozen=True, kw_only=True)
class ResultadoAutopercepcao:
    """Nível evidenciado, a comparação com o autodeclarado e as competências do maior nível.

    `competencias_de_maior_nivel` vem na ordem recebida e fica vazia quando o nível evidenciado
    é 0, porque aí não há evidência a citar.
    """

    nivel_evidenciado: int
    autopercepcao: Autopercepcao
    competencias_de_maior_nivel: tuple[CompetenciaObservada, ...]


def avaliar_autopercepcao(
    nivel_autodeclarado: int, competencias: Iterable[CompetenciaObservada]
) -> ResultadoAutopercepcao:
    """RN-308: compara o nível autodeclarado (1 a 4) com o maior nível aceito observado.

    `nivel_evidenciado` é o maior nível entre as competências observadas, ou 0 sem nenhuma:
    o nível 0 da seção 2.1 é "nenhuma evidência válida". Acima do autodeclarado é
    SUBESTIMACAO; igual, ALINHADA; abaixo, SEM_EVIDENCIA_DO_NIVEL_DECLARADO, que a RN-308
    proíbe chamar de superestimação: só ainda não há evidência daquele nível.

    Conta o nível aceito (`CompetenciaObservada.nivel`), nunca o do indicador `GEN_n` citado,
    que é só o teto (RN-304). Competência editada pela pessoa entra como as outras: a edição só
    baixa o nível ou passa por um exemplo novo (RN-309).
    """
    if (
        not isinstance(nivel_autodeclarado, int)
        or isinstance(nivel_autodeclarado, bool)
        or not NIVEL_MIN + 1 <= nivel_autodeclarado <= NIVEL_MAX
    ):
        raise ValueError(
            f"nivel_autodeclarado precisa ser um inteiro de {NIVEL_MIN + 1} a {NIVEL_MAX}: "
            f"{nivel_autodeclarado!r}"
        )
    # Como `modelos._tupla_de`: texto e mapa não são coleção de competências. A mensagem leva só
    # o tipo, nunca o conteúdo, que pode ter rótulos e trechos da pessoa (RN-804).
    if not isinstance(competencias, Iterable) or isinstance(competencias, str | Mapping):
        tipo = type(competencias).__name__
        raise ValueError(f"competencias precisa ser uma coleção de CompetenciaObservada: {tipo}")
    observadas = tuple(competencias)
    for competencia in observadas:
        if not isinstance(competencia, CompetenciaObservada):
            tipo = type(competencia).__name__
            raise ValueError(f"competencias só aceita CompetenciaObservada: {tipo}")
    nivel_evidenciado = max((c.nivel for c in observadas), default=NIVEL_MIN)
    if nivel_evidenciado > nivel_autodeclarado:
        autopercepcao = Autopercepcao.SUBESTIMACAO
    elif nivel_evidenciado == nivel_autodeclarado:
        autopercepcao = Autopercepcao.ALINHADA
    else:
        autopercepcao = Autopercepcao.SEM_EVIDENCIA_DO_NIVEL_DECLARADO
    de_maior_nivel = (
        tuple(c for c in observadas if c.nivel == nivel_evidenciado)
        if nivel_evidenciado > NIVEL_MIN
        else ()
    )
    return ResultadoAutopercepcao(
        nivel_evidenciado=nivel_evidenciado,
        autopercepcao=autopercepcao,
        competencias_de_maior_nivel=de_maior_nivel,
    )
