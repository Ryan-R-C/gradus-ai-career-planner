"""Lacunas, prioridade, ordem e pontos fortes (RN-502 a RN-506, RN-410; tarefa 01.13).

Matriz curada fictícia da fábrica: COMP-FIC-A a COMP-FIC-H, com importância ESSENCIAL,
IMPORTANTE e DESEJAVEL em ciclo (A, D, G essenciais; B, E, H importantes; C, F desejáveis).
No degrau DEG-FIC-2, o nível esperado é 2 para A, C, E, G e 3 para B, D, F, H.
"""

import dataclasses

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.dominio.lacunas import MapaLacunas, calcular_lacunas, ordenar_lacunas, pontos_fortes
from gradus.dominio.modelos import (
    AvaliacaoCompetencia,
    Degrau,
    Importancia,
    Lacuna,
    Matriz,
    Prioridade,
    TipoLacuna,
)
from tests.dominio import fabricas

MATRIZ = fabricas.matriz_curada_completa()
DEGRAU = "DEG-FIC-2"
LETRAS = "ABCDEFGH"


def _avaliacao(letra: str, nivel: int) -> AvaliacaoCompetencia:
    """Avaliação fictícia; nível ≥ 1 leva evidência e o indicador daquele nível na matriz."""
    return AvaliacaoCompetencia(
        competencia_id=f"COMP-FIC-{letra}",
        nivel_atual=nivel,
        evidencia_ids=(f"ev-ficticia-{letra}",) if nivel else (),
        indicador_id=f"IND-FIC-{letra}-{nivel}" if nivel else None,
    )


def _todas(**niveis: int) -> list[AvaliacaoCompetencia]:
    """Uma avaliação por competência; quem não aparece em `niveis` fica no nível 4."""
    return [_avaliacao(letra, niveis.get(letra, 4)) for letra in LETRAS]


def _fortes(avaliacoes: list[AvaliacaoCompetencia], degrau: str = DEGRAU) -> frozenset[str]:
    """Pontos fortes com o mapa calculado das mesmas avaliações."""
    return pontos_fortes(MATRIZ, calcular_lacunas(MATRIZ, degrau, avaliacoes), avaliacoes)


def _mapa_vazio(matriz: Matriz = MATRIZ, degrau: str = DEGRAU) -> MapaLacunas:
    return MapaLacunas(
        matriz_id=matriz.id, matriz_versao=matriz.versao, degrau_id=degrau, lacunas=()
    )


def _por_id(mapa: MapaLacunas) -> dict[str, Lacuna]:
    return {lacuna.competencia_id: lacuna for lacuna in mapa.lacunas}


# ---------------------------------------------------------------- RN-503


def test_rn503_e_lacuna_quando_esperado_maior_que_atual() -> None:
    mapa = calcular_lacunas(MATRIZ, DEGRAU, _todas(A=1, B=1))
    lacunas = _por_id(mapa)
    assert set(lacunas) == {"COMP-FIC-A", "COMP-FIC-B"}
    assert (lacunas["COMP-FIC-A"].nivel_atual, lacunas["COMP-FIC-A"].nivel_esperado) == (1, 2)
    assert lacunas["COMP-FIC-A"].distancia == 1
    assert lacunas["COMP-FIC-B"].distancia == 2


@pytest.mark.parametrize("nivel", [2, 3, 4])
def test_rn503_atual_igual_ou_acima_do_esperado_nao_e_lacuna(nivel: int) -> None:
    """COMP-FIC-A espera 2 no DEG-FIC-2."""
    assert calcular_lacunas(MATRIZ, DEGRAU, _todas(A=nivel)).lacunas == ()


def test_rn503_competencia_sem_avaliacao_conta_como_nivel_0() -> None:
    sem_b = [a for a in _todas() if a.competencia_id != "COMP-FIC-B"]
    (lacuna,) = calcular_lacunas(MATRIZ, DEGRAU, sem_b).lacunas
    assert (lacuna.competencia_id, lacuna.nivel_atual, lacuna.distancia) == ("COMP-FIC-B", 0, 3)
    todas = calcular_lacunas(MATRIZ, DEGRAU, [])
    assert len(todas.lacunas) == 8


def test_rn503_avaliacao_de_competencia_fora_da_matriz_e_recusada() -> None:
    estranha = dataclasses.replace(_avaliacao("A", 1), competencia_id="COMP-INEXISTENTE")
    with pytest.raises(ValueError, match="COMP-INEXISTENTE"):
        calcular_lacunas(MATRIZ, DEGRAU, [*_todas(), estranha])
    with pytest.raises(ValueError, match="COMP-INEXISTENTE"):
        pontos_fortes(MATRIZ, _mapa_vazio(), [*_todas(), estranha])


@pytest.mark.parametrize("nivel_repetido", [1, 4], ids=["nivel-diferente", "identica"])
def test_rn503_avaliacao_repetida_da_mesma_competencia_e_recusada(nivel_repetido: int) -> None:
    """Duas avaliações da mesma competência deixariam o nível atual ambíguo."""
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        calcular_lacunas(MATRIZ, DEGRAU, [*_todas(), _avaliacao("A", nivel_repetido)])
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        pontos_fortes(MATRIZ, _mapa_vazio(), [*_todas(), _avaliacao("A", nivel_repetido)])


def test_rn503_degrau_inexistente_ou_incompleto_e_recusado() -> None:
    with pytest.raises(ValueError, match="DEG-INEXISTENTE"):
        calcular_lacunas(MATRIZ, "DEG-INEXISTENTE", _todas())
    with pytest.raises(ValueError, match="DEG-INEXISTENTE"):
        pontos_fortes(MATRIZ, _mapa_vazio(degrau="DEG-INEXISTENTE"), _todas())
    degrau = MATRIZ.degraus[1]
    incompleto = dataclasses.replace(
        degrau, nivel_esperado={c: n for c, n in degrau.nivel_esperado.items() if c != "COMP-FIC-E"}
    )
    matriz = dataclasses.replace(MATRIZ, degraus=(MATRIZ.degraus[0], incompleto))
    with pytest.raises(ValueError, match="COMP-FIC-E"):
        calcular_lacunas(matriz, DEGRAU, _todas())
    with pytest.raises(ValueError, match="COMP-FIC-E"):
        pontos_fortes(matriz, _mapa_vazio(matriz), _todas())


def test_rn503_lacuna_nova_comeca_nao_classificada_e_sem_aprofundamento() -> None:
    for lacuna in calcular_lacunas(MATRIZ, DEGRAU, []).lacunas:
        assert lacuna.tipo is TipoLacuna.NAO_CLASSIFICADA
        assert lacuna.aprofundamentos == 0


# ---------------------------------------------------------------- RN-504 e RN-505


def test_rn504_prioridade_da_lacuna_pela_importancia() -> None:
    lacunas = _por_id(calcular_lacunas(MATRIZ, DEGRAU, []))
    esperado = {
        "COMP-FIC-A": (Importancia.ESSENCIAL, Prioridade.ALTA),
        "COMP-FIC-B": (Importancia.IMPORTANTE, Prioridade.MEDIA),
        "COMP-FIC-C": (Importancia.DESEJAVEL, Prioridade.BAIXA),
    }
    for competencia_id, (importancia, prioridade) in esperado.items():
        lacuna = lacunas[competencia_id]
        assert (lacuna.importancia, lacuna.prioridade) == (importancia, prioridade)


def test_rn505_ordem_por_prioridade_distancia_e_posicao_na_matriz() -> None:
    """Empates em cada critério:

    - ALTA: A (dist. 2), D (dist. 3), G (dist. 2): D primeiro pela distância; A antes de G pela
      posição na matriz;
    - MEDIA: B (dist. 1), E (dist. 1), H (dist. 3): H pela distância; B antes de E pela posição;
    - BAIXA: C (dist. 1), F (dist. 3): F pela distância.
    Uma BAIXA de distância 3 vem depois de uma ALTA de distância 2: prioridade primeiro.
    """
    avaliacoes = _todas(A=0, B=2, C=1, D=0, E=1, F=0, G=0, H=0)
    mapa = calcular_lacunas(MATRIZ, DEGRAU, avaliacoes)
    ordem = [lacuna.competencia_id[-1] for lacuna in mapa.lacunas]
    assert ordem == ["D", "A", "G", "H", "B", "E", "F", "C"]
    assert [lacuna.ordem for lacuna in mapa.lacunas] == list(range(1, 9))


def test_rn505_ordem_segue_a_posicao_na_matriz_e_nao_o_id() -> None:
    """Na matriz invertida, G vem antes de A no empate de prioridade e distância."""
    invertida = dataclasses.replace(MATRIZ, competencias=tuple(reversed(MATRIZ.competencias)))
    mapa = calcular_lacunas(invertida, DEGRAU, _todas(A=0, G=0))
    assert [lacuna.competencia_id for lacuna in mapa.lacunas] == ["COMP-FIC-G", "COMP-FIC-A"]


def test_rn505_ordem_comeca_em_1_e_nao_tem_buracos() -> None:
    for avaliacoes in (_todas(B=0), _todas(B=0, F=1, H=2), []):
        mapa = calcular_lacunas(MATRIZ, DEGRAU, avaliacoes)
        assert [lacuna.ordem for lacuna in mapa.lacunas] == list(range(1, len(mapa.lacunas) + 1))


def test_rn505_ordenar_lacunas_reordena_e_renumera() -> None:
    mapa = calcular_lacunas(MATRIZ, DEGRAU, _todas(A=0, B=2, C=1))
    embaralhadas = tuple(
        dataclasses.replace(lacuna, ordem=9 - i) for i, lacuna in enumerate(reversed(mapa.lacunas))
    )
    assert ordenar_lacunas(embaralhadas, MATRIZ) == mapa.lacunas


def test_rn505_ordenar_lacunas_mantem_tipo_e_aprofundamentos_de_cada_lacuna() -> None:
    mapa = calcular_lacunas(MATRIZ, DEGRAU, _todas(A=0, C=0, H=0))
    marcas = {
        "COMP-FIC-A": (TipoLacuna.PENDENTE, 0),
        "COMP-FIC-C": (TipoLacuna.COMPETENCIA, 2),
        "COMP-FIC-H": (TipoLacuna.EVIDENCIA, 1),
    }
    classificadas = tuple(
        dataclasses.replace(
            lacuna,
            tipo=marcas[lacuna.competencia_id][0],
            aprofundamentos=marcas[lacuna.competencia_id][1],
        )
        for lacuna in reversed(mapa.lacunas)
    )
    reordenadas = ordenar_lacunas(classificadas, MATRIZ)
    assert [lacuna.competencia_id for lacuna in reordenadas] == [
        lacuna.competencia_id for lacuna in mapa.lacunas
    ]
    for lacuna in reordenadas:
        assert (lacuna.tipo, lacuna.aprofundamentos) == marcas[lacuna.competencia_id]


def test_rn505_ordenar_lacunas_recusa_competencia_fora_da_matriz_ou_repetida() -> None:
    (lacuna,) = calcular_lacunas(MATRIZ, DEGRAU, _todas(A=0)).lacunas
    with pytest.raises(ValueError, match="COMP-INEXISTENTE"):
        ordenar_lacunas((dataclasses.replace(lacuna, competencia_id="COMP-INEXISTENTE"),), MATRIZ)
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        ordenar_lacunas((lacuna, lacuna), MATRIZ)


# ---------------------------------------------------------------- RN-506


def test_rn506_essencial_ou_importante_no_esperado_ou_acima_e_ponto_forte() -> None:
    """A (ESSENCIAL) espera 2; B (IMPORTANTE) espera 3. No esperado e acima contam."""
    fortes = _fortes(_todas(A=2, B=4, D=0, E=1, G=0, H=0))
    assert fortes == frozenset({"COMP-FIC-A", "COMP-FIC-B"})


def test_rn506_desejavel_nunca_e_ponto_forte() -> None:
    fortes = _fortes(_todas())
    assert "COMP-FIC-C" not in fortes
    assert "COMP-FIC-F" not in fortes
    assert fortes == frozenset(
        {"COMP-FIC-A", "COMP-FIC-B", "COMP-FIC-D", "COMP-FIC-E", "COMP-FIC-G", "COMP-FIC-H"}
    )


def test_rn506_lacuna_informacao_nao_e_ponto_forte() -> None:
    """Q-01-5 (A), issue #2: a lacuna que vira INFORMACAO continua lacuna, com o nível aceito e
    distância 0, e não conta como ponto forte, mesmo com nível atual acima do esperado."""
    mapa = calcular_lacunas(MATRIZ, DEGRAU, _todas(A=1))
    (lacuna,) = mapa.lacunas
    informacao = dataclasses.replace(lacuna, tipo=TipoLacuna.INFORMACAO, nivel_atual=4, distancia=0)
    mapa = dataclasses.replace(mapa, lacunas=(informacao,))
    fortes = pontos_fortes(MATRIZ, mapa, _todas(A=4))
    assert "COMP-FIC-A" not in fortes
    assert "COMP-FIC-D" in fortes


def test_rn503_lacuna_e_ponto_forte_dependem_do_degrau_alvo() -> None:
    """A (ESSENCIAL) espera 1 no DEG-FIC-1 e 2 no DEG-FIC-2."""
    avaliacoes = _todas(A=1)
    assert calcular_lacunas(MATRIZ, "DEG-FIC-1", avaliacoes).lacunas == ()
    assert "COMP-FIC-A" in _fortes(avaliacoes, "DEG-FIC-1")
    (lacuna,) = calcular_lacunas(MATRIZ, DEGRAU, avaliacoes).lacunas
    assert (lacuna.competencia_id, lacuna.distancia) == ("COMP-FIC-A", 1)
    assert "COMP-FIC-A" not in _fortes(avaliacoes, DEGRAU)


@pytest.mark.parametrize("campo", ["id", "versao"])
def test_rn410_pontos_fortes_recusa_mapa_de_outra_matriz_ou_versao(campo: str) -> None:
    mapa = calcular_lacunas(MATRIZ, DEGRAU, _todas())
    outra = dataclasses.replace(MATRIZ, **{campo: "OUTRA_FICTICIA"})
    with pytest.raises(ValueError, match="OUTRA_FICTICIA"):
        pontos_fortes(outra, mapa, _todas())


def test_rn506_sem_avaliacao_nao_e_ponto_forte() -> None:
    assert _fortes([]) == frozenset()


# ---------------------------------------------------------------- RN-410 e mapa


def test_rn410_mapa_de_lacunas_registra_matriz_id_e_versao() -> None:
    mapa = calcular_lacunas(MATRIZ, DEGRAU, [])
    assert (mapa.matriz_id, mapa.matriz_versao, mapa.degrau_id) == (
        MATRIZ.id,
        MATRIZ.versao,
        DEGRAU,
    )


def test_secao4_mapa_de_lacunas_exige_ordem_sem_buracos_e_competencias_unicas() -> None:
    lacunas = calcular_lacunas(MATRIZ, DEGRAU, _todas(A=0, B=0)).lacunas
    base = {"matriz_id": MATRIZ.id, "matriz_versao": MATRIZ.versao, "degrau_id": DEGRAU}
    assert MapaLacunas(**base, lacunas=list(lacunas)).lacunas == lacunas  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="ordem"):
        MapaLacunas(**base, lacunas=(dataclasses.replace(lacunas[0], ordem=2), lacunas[1]))
    with pytest.raises(ValueError, match="ordem"):
        MapaLacunas(
            **base,
            lacunas=(
                dataclasses.replace(lacunas[0], ordem=2),
                dataclasses.replace(lacunas[1], ordem=1),
            ),
        )
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        MapaLacunas(**base, lacunas=(lacunas[0], dataclasses.replace(lacunas[0], ordem=2)))
    with pytest.raises(ValueError, match="Lacuna"):
        MapaLacunas(**base, lacunas=("COMP-FIC-A",))  # type: ignore[arg-type]
    for campo in base:
        with pytest.raises(ValueError, match=campo):
            MapaLacunas(**{**base, campo: " "}, lacunas=())


def test_secao4_calcular_lacunas_recusa_entrada_que_nao_e_avaliacao() -> None:
    with pytest.raises(ValueError, match="AvaliacaoCompetencia"):
        calcular_lacunas(MATRIZ, DEGRAU, [*_todas(), "COMP-FIC-A"])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="AvaliacaoCompetencia"):
        calcular_lacunas(MATRIZ, DEGRAU, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Matriz"):
        calcular_lacunas("MATRIZ", DEGRAU, [])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Matriz"):
        ordenar_lacunas((), "MATRIZ")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Lacuna"):
        ordenar_lacunas(("COMP-FIC-A",), MATRIZ)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Lacuna"):
        ordenar_lacunas(None, MATRIZ)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Matriz"):
        pontos_fortes("MATRIZ", _mapa_vazio(), [])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="MapaLacunas"):
        pontos_fortes(MATRIZ, DEGRAU, [])  # type: ignore[arg-type]


# ---------------------------------------------------------------- RN-502


@given(
    niveis=st.lists(st.integers(min_value=0, max_value=4), min_size=8, max_size=8),
    presentes=st.lists(st.booleans(), min_size=8, max_size=8),
    permutacao=st.permutations(range(8)),
)
def test_rn502_propriedade_lacunas_nao_dependem_da_ordem_das_avaliacoes(
    niveis: list[int], presentes: list[bool], permutacao: list[int]
) -> None:
    avaliacoes = [
        _avaliacao(letra, nivel)
        for letra, nivel, presente in zip(LETRAS, niveis, presentes, strict=True)
        if presente
    ]
    embaralhadas = [avaliacoes[i] for i in permutacao if i < len(avaliacoes)]
    mapa = calcular_lacunas(MATRIZ, DEGRAU, avaliacoes)
    assert calcular_lacunas(MATRIZ, DEGRAU, embaralhadas) == mapa
    assert _fortes(embaralhadas) == _fortes(avaliacoes)
    degrau: Degrau | None = MATRIZ.degrau(DEGRAU)
    assert degrau is not None
    atuais = {a.competencia_id: a.nivel_atual for a in avaliacoes}
    for competencia in MATRIZ.competencias:
        atual = atuais.get(competencia.id, 0)
        esperado = degrau.nivel_esperado[competencia.id]
        lacuna = _por_id(mapa).get(competencia.id)
        assert (lacuna is not None) == (esperado > atual)
        e_forte = competencia.id in _fortes(avaliacoes)
        assert e_forte == (
            atual >= esperado and competencia.importancia is not Importancia.DESEJAVEL
        )
