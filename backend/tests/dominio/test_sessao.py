"""Máquina de estados da sessão: fluxo das etapas 1 a 4 (seção 4, `Sessao`; tarefa 01.22).

CONCLUIDA e a sessão de check-in entram na tarefa 01.23, que depende da Q-01-11 (issue #2).
Até lá, nenhum evento sai dessas etapas nem chega a elas.
"""

import dataclasses
from itertools import product

import pytest
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from gradus.dominio.modelos import EtapaSessao
from gradus.dominio.sessao import (
    Evento,
    Sessao,
    TransicaoInvalida,
    eventos_permitidos,
    nova_sessao_de_analise,
    transicionar,
)

CURRICULO, OBJETIVO, LACUNAS, PLANO = (
    EtapaSessao.CURRICULO,
    EtapaSessao.OBJETIVO,
    EtapaSessao.LACUNAS,
    EtapaSessao.PLANO,
)

# Especificação desta tarefa: (etapa, evento) → etapa seguinte. OBJETIVO_CONFIRMADO depende de
# haver lacunas (RN-508: sem lacunas, a etapa 3 é pulada) e fica fora desta tabela.
PERMITIDAS = {
    (CURRICULO, Evento.PERFIL_CONFIRMADO): OBJETIVO,  # RN-309
    (LACUNAS, Evento.PERGUNTA_FEITA): LACUNAS,  # RN-511
    (LACUNAS, Evento.ENTREVISTA_ENCERRADA): PLANO,  # RN-508
    (LACUNAS, Evento.VOLTAR_AO_OBJETIVO): OBJETIVO,  # RN-514
    (PLANO, Evento.VOLTAR_AO_OBJETIVO): OBJETIVO,  # RN-514
}


def _sessao(etapa: EtapaSessao = CURRICULO, perguntas_feitas: int = 0) -> Sessao:
    return Sessao(id="sessao-1", conta_id="conta-1", etapa=etapa, perguntas_feitas=perguntas_feitas)


def test_secao4_sessao_de_analise_comeca_em_curriculo_sem_perguntas() -> None:
    sessao = nova_sessao_de_analise(id="sessao-1", conta_id="conta-1")
    assert (sessao.etapa, sessao.perguntas_feitas) == (CURRICULO, 0)


def test_rn309_perfil_confirmado_leva_de_curriculo_a_objetivo() -> None:
    assert transicionar(_sessao(CURRICULO), Evento.PERFIL_CONFIRMADO).etapa is OBJETIVO


def test_rn508_objetivo_confirmado_com_lacunas_leva_a_lacunas() -> None:
    sessao = transicionar(_sessao(OBJETIVO), Evento.OBJETIVO_CONFIRMADO, ha_lacunas=True)
    assert sessao.etapa is LACUNAS


def test_rn508_objetivo_confirmado_sem_lacunas_pula_para_plano() -> None:
    sessao = transicionar(_sessao(OBJETIVO), Evento.OBJETIVO_CONFIRMADO, ha_lacunas=False)
    assert sessao.etapa is PLANO


@pytest.mark.parametrize("ha_lacunas", [None, 1, 0, "sim", ""])
def test_rn508_objetivo_confirmado_exige_dizer_se_ha_lacunas(ha_lacunas: object) -> None:
    """Só True ou False: um 0 ou um texto vazio pularia a entrevista sem ninguém ter decidido."""
    with pytest.raises(ValueError, match="ha_lacunas") as erro:
        transicionar(
            _sessao(OBJETIVO),
            Evento.OBJETIVO_CONFIRMADO,
            ha_lacunas=ha_lacunas,  # type: ignore[arg-type]
        )
    assert not isinstance(erro.value, TransicaoInvalida)


def test_secao4_transicao_invalida_e_value_error_e_guarda_etapa_e_evento() -> None:
    assert issubclass(TransicaoInvalida, ValueError)
    with pytest.raises(ValueError, match="CURRICULO") as erro:
        transicionar(_sessao(CURRICULO), Evento.ENTREVISTA_ENCERRADA)
    assert isinstance(erro.value, TransicaoInvalida)
    assert (erro.value.etapa, erro.value.evento) == (CURRICULO, Evento.ENTREVISTA_ENCERRADA)


def test_secao4_evento_desconhecido_e_erro_de_entrada_e_nao_transicao_recusada() -> None:
    with pytest.raises(ValueError, match="PULAR_ETAPA") as erro:
        transicionar(_sessao(CURRICULO), "PULAR_ETAPA")  # type: ignore[arg-type]
    assert not isinstance(erro.value, TransicaoInvalida)
    em_texto = transicionar(_sessao(CURRICULO), "PERFIL_CONFIRMADO")  # type: ignore[arg-type]
    assert em_texto.etapa is OBJETIVO


@pytest.mark.parametrize(
    ("evento", "ha_lacunas"),
    list(product([e for e in Evento if e is not Evento.OBJETIVO_CONFIRMADO], [True, False])),
)
def test_secao4_ha_lacunas_so_vale_para_objetivo_confirmado(
    evento: Evento, ha_lacunas: bool
) -> None:
    with pytest.raises(ValueError, match="ha_lacunas"):
        transicionar(_sessao(LACUNAS), evento, ha_lacunas=ha_lacunas)


def test_rn508_entrevista_encerrada_leva_a_plano() -> None:
    sessao = transicionar(_sessao(LACUNAS, 4), Evento.ENTREVISTA_ENCERRADA)
    assert (sessao.etapa, sessao.perguntas_feitas) == (PLANO, 4)


@pytest.mark.parametrize("etapa", [LACUNAS, PLANO])
def test_rn514_voltar_ao_objetivo_de_lacunas_ou_plano_zera_perguntas_feitas(
    etapa: EtapaSessao,
) -> None:
    sessao = transicionar(_sessao(etapa, 7), Evento.VOLTAR_AO_OBJETIVO)
    assert (sessao.etapa, sessao.perguntas_feitas) == (OBJETIVO, 0)


def test_rn511_pergunta_feita_soma_1_so_em_lacunas() -> None:
    sessao = transicionar(_sessao(LACUNAS, 2), Evento.PERGUNTA_FEITA)
    assert (sessao.etapa, sessao.perguntas_feitas) == (LACUNAS, 3)
    for etapa in (CURRICULO, OBJETIVO, PLANO):
        with pytest.raises(TransicaoInvalida):
            transicionar(_sessao(etapa), Evento.PERGUNTA_FEITA)


@pytest.mark.parametrize(
    ("etapa", "evento"),
    [
        (CURRICULO, Evento.ENTREVISTA_ENCERRADA),  # CURRICULO → PLANO
        (CURRICULO, Evento.OBJETIVO_CONFIRMADO),
        (CURRICULO, Evento.VOLTAR_AO_OBJETIVO),  # a etapa 1 só termina confirmando (RN-309)
        (OBJETIVO, Evento.VOLTAR_AO_OBJETIVO),  # já está no objetivo
        (OBJETIVO, Evento.PERFIL_CONFIRMADO),
        (PLANO, Evento.ENTREVISTA_ENCERRADA),
        (EtapaSessao.CONCLUIDA, Evento.VOLTAR_AO_OBJETIVO),  # 01.23, Q-01-11
        (EtapaSessao.CHECKIN, Evento.PERGUNTA_FEITA),  # 01.23, Q-01-11
    ],
)
def test_secao4_transicao_nao_prevista_e_recusada(etapa: EtapaSessao, evento: Evento) -> None:
    ha_lacunas = True if evento is Evento.OBJETIVO_CONFIRMADO else None
    with pytest.raises(TransicaoInvalida, match=f"{etapa}.*{evento}"):
        transicionar(_sessao(etapa), evento, ha_lacunas=ha_lacunas)


@pytest.mark.parametrize(
    ("etapa", "evento", "ha_lacunas"),
    [
        (etapa, evento, ha)
        for etapa, evento in product(EtapaSessao, Evento)
        for ha in ([True, False] if evento is Evento.OBJETIVO_CONFIRMADO else [None])
    ],
)
def test_secao4_todas_as_combinacoes_de_etapa_e_evento_seguem_a_tabela(
    etapa: EtapaSessao, evento: Evento, ha_lacunas: bool | None
) -> None:
    """Exaustivo: o que não está na tabela, inclusive saindo de CONCLUIDA e CHECKIN, é recusado."""
    if evento is Evento.OBJETIVO_CONFIRMADO:
        esperada = (LACUNAS if ha_lacunas else PLANO) if etapa is OBJETIVO else None
    else:
        esperada = PERMITIDAS.get((etapa, evento))
    if esperada is None:
        with pytest.raises(TransicaoInvalida):
            transicionar(_sessao(etapa), evento, ha_lacunas=ha_lacunas)
    else:
        assert transicionar(_sessao(etapa), evento, ha_lacunas=ha_lacunas).etapa is esperada


@pytest.mark.parametrize("etapa", list(EtapaSessao))
def test_secao4_eventos_permitidos_batem_com_a_tabela(etapa: EtapaSessao) -> None:
    esperados = {evento for (de, evento) in PERMITIDAS if de is etapa}
    if etapa is OBJETIVO:
        esperados.add(Evento.OBJETIVO_CONFIRMADO)
    assert eventos_permitidos(etapa) == esperados


def test_rn514_voltar_ao_objetivo_so_e_permitido_em_lacunas_e_plano() -> None:
    etapas = {e for e in EtapaSessao if Evento.VOLTAR_AO_OBJETIVO in eventos_permitidos(e)}
    assert etapas == {LACUNAS, PLANO}


def test_secao4_transicionar_nao_muda_a_sessao_original() -> None:
    original = _sessao(LACUNAS, 1)
    seguinte = transicionar(original, Evento.PERGUNTA_FEITA)
    assert (original.perguntas_feitas, seguinte.perguntas_feitas) == (1, 2)
    assert (seguinte.id, seguinte.conta_id) == (original.id, original.conta_id)


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("perguntas_feitas", -1), ("perguntas_feitas", True), ("id", ""), ("conta_id", " ")],
)
def test_secao4_sessao_com_valor_invalido_e_rejeitada(campo: str, valor: object) -> None:
    with pytest.raises(ValueError, match=campo):
        dataclasses.replace(_sessao(), **{campo: valor})  # type: ignore[arg-type]


class MaquinaDaSessao(RuleBasedStateMachine):
    """Qualquer sequência de eventos: transições previstas avançam, as outras são recusadas."""

    def __init__(self) -> None:
        super().__init__()
        self.sessao = nova_sessao_de_analise(id="sessao-1", conta_id="conta-1")

    @rule(evento=st.sampled_from(list(Evento)), ha_lacunas=st.booleans())
    def aplicar(self, evento: Evento, ha_lacunas: bool) -> None:
        antes = self.sessao
        if evento is Evento.OBJETIVO_CONFIRMADO:
            esperada = (LACUNAS if ha_lacunas else PLANO) if antes.etapa is OBJETIVO else None
            ha: bool | None = ha_lacunas
        else:
            esperada = PERMITIDAS.get((antes.etapa, evento))
            ha = None
        if esperada is None:
            with pytest.raises(TransicaoInvalida):
                transicionar(antes, evento, ha_lacunas=ha)
            return
        self.sessao = transicionar(antes, evento, ha_lacunas=ha)
        assert self.sessao.etapa is esperada
        if evento is Evento.PERGUNTA_FEITA:
            assert self.sessao.perguntas_feitas == antes.perguntas_feitas + 1
        elif evento is Evento.VOLTAR_AO_OBJETIVO:
            assert self.sessao.perguntas_feitas == 0
        else:
            assert self.sessao.perguntas_feitas == antes.perguntas_feitas

    @invariant()
    def estado_valido(self) -> None:
        assert self.sessao.etapa in EtapaSessao
        assert self.sessao.perguntas_feitas >= 0
        assert self.sessao.etapa not in (EtapaSessao.CONCLUIDA, EtapaSessao.CHECKIN)
        if self.sessao.etapa in (CURRICULO, OBJETIVO):
            assert self.sessao.perguntas_feitas == 0


test_secao4_propriedade_qualquer_sequencia_de_eventos_mantem_estado_valido = (
    MaquinaDaSessao.TestCase
)
