"""Porta `Referencias` e adaptador das cópias locais (RN-404; tarefa 02.5).

As cópias são geradas pelo próprio script da tarefa 02.4 (`tests/referencias_ficticias.py`),
num diretório temporário: o formato é exatamente o que o script grava, e nada é lido nem
gravado em `dados/referencias/`. Códigos 9999xx e domínio `.invalid`.
"""

import csv
import shutil
from pathlib import Path

import pytest

from gradus.adaptadores.referencias.locais import ReferenciasLocais
from gradus.dominio.modelos import SistemaReferencia
from gradus.portas.referencias import CopiaLocalAusente, Referencias
from tests.referencias_ficticias import (
    HABILIDADE_ESCO,
    OCUPACAO_CBO,
    OCUPACAO_ESCO,
    gerar_copias,
)

ESCO = SistemaReferencia.ESCO
CBO = SistemaReferencia.CBO


@pytest.fixture
def copias(tmp_path: Path) -> Path:
    return gerar_copias(tmp_path / "referencias")


def _acrescentar_linha(arquivo: Path, **valores: str) -> None:
    """Acrescenta uma linha a uma cópia gerada, respeitando o cabeçalho que o script gravou."""
    with arquivo.open(encoding="utf-8", newline="") as leitura:
        cabecalho = next(csv.reader(leitura))
    with arquivo.open("a", encoding="utf-8", newline="") as escrita:
        csv.writer(escrita, lineterminator="\n").writerow([valores.get(c, "") for c in cabecalho])


# ---------------------------------------------------------------- encontrados


def test_rn404_identificador_esco_existente_e_encontrado(copias: Path) -> None:
    referencias = ReferenciasLocais(copias)
    assert referencias.existe(ESCO, OCUPACAO_ESCO)
    assert referencias.existe(ESCO, "http://exemplo.invalid/esco/ocupacao/ficticia-1")
    assert referencias.habilidade_esco_existe(HABILIDADE_ESCO)
    assert referencias.habilidade_esco_existe("http://exemplo.invalid/esco/habilidade/ficticia-a")


def test_rn404_codigo_cbo_existente_e_encontrado(copias: Path) -> None:
    referencias = ReferenciasLocais(copias)
    for codigo in ("999901", "999902", "999903"):
        assert referencias.existe(CBO, codigo)


def test_rn404_esco_une_os_dois_idiomas(copias: Path) -> None:
    """Um URI que só aparece na cópia em português (ou só em inglês) continua existindo."""
    so_pt = "http://exemplo.invalid/esco/habilidade/so-em-pt"
    so_en = "http://exemplo.invalid/esco/ocupacao/so-em-en"
    _acrescentar_linha(copias / "esco" / "habilidades_pt.csv", uri=so_pt, rotulo="só em pt")
    _acrescentar_linha(copias / "esco" / "ocupacoes_en.csv", uri=so_en, rotulo="only in en")
    referencias = ReferenciasLocais(copias)
    assert referencias.habilidade_esco_existe(so_pt)
    assert referencias.existe(ESCO, so_en)


# ---------------------------------------------------------------- não encontrados


@pytest.mark.parametrize(
    ("sistema", "identificador"),
    [
        (ESCO, "http://exemplo.invalid/esco/ocupacao/ficticia-9"),
        (ESCO, OCUPACAO_ESCO.upper()),
        (ESCO, f" {OCUPACAO_ESCO}"),
        (ESCO, OCUPACAO_CBO),
        (CBO, "999900"),
        (CBO, "9999"),
        (CBO, "9999-01"),
        (CBO, f" {OCUPACAO_CBO}"),
        (CBO, OCUPACAO_ESCO),
        (CBO, ""),
    ],
    ids=[
        "esco-desconhecido",
        "esco-caixa-alta",
        "esco-com-espaco",
        "esco-com-codigo-cbo",
        "cbo-desconhecido",
        "cbo-codigo-de-familia",
        "cbo-com-hifen",
        "cbo-com-espaco",
        "cbo-com-uri-esco",
        "cbo-vazio",
    ],
)
def test_rn404_identificador_inexistente_nao_e_encontrado(
    copias: Path, sistema: SistemaReferencia, identificador: str
) -> None:
    """Sem normalização: o ADR 0003 fixa a forma canônica (6 dígitos da ocupação na CBO; URI
    completo do conceito na ESCO). Código de família da CBO não é ocupação."""
    assert not ReferenciasLocais(copias).existe(sistema, identificador)


@pytest.mark.parametrize(
    "uri",
    ["http://exemplo.invalid/esco/habilidade/ficticia-z", HABILIDADE_ESCO.upper(), ""],
)
def test_rn404_habilidade_inexistente_nao_e_encontrada(copias: Path, uri: str) -> None:
    assert not ReferenciasLocais(copias).habilidade_esco_existe(uri)


def test_rn404_ocupacao_e_habilidade_esco_nao_se_trocam(copias: Path) -> None:
    """ADR 0003: a matriz cita ocupações; a competência cita uma habilidade."""
    referencias = ReferenciasLocais(copias)
    assert not referencias.existe(ESCO, HABILIDADE_ESCO)
    assert not referencias.habilidade_esco_existe(OCUPACAO_ESCO)


def test_rn404_sinonimo_da_cbo_nao_e_ocupacao(copias: Path) -> None:
    _acrescentar_linha(
        copias / "cbo" / "sinonimos.csv", codigo="999909", titulo="Sinônimo fictício"
    )
    assert not ReferenciasLocais(copias).existe(CBO, "999909")


@pytest.mark.parametrize("sistema", [SistemaReferencia.QBQ, SistemaReferencia.ESCADA_PUBLICADA])
def test_rn404_sistema_sem_copia_local_e_recusado(copias: Path, sistema: SistemaReferencia) -> None:
    """Só ESCO e CBO têm cópia local; perguntar por outro sistema é erro de programação."""
    with pytest.raises(ValueError, match=sistema.value):
        ReferenciasLocais(copias).existe(sistema, "qualquer")


# ---------------------------------------------------------------- cópia ausente ou incompleta


def test_rn404_sem_copia_local_o_adaptador_falha_com_mensagem_clara(tmp_path: Path) -> None:
    vazio = tmp_path / "referencias"
    vazio.mkdir()
    referencias = ReferenciasLocais(vazio)
    consultas = (
        ("CBO", lambda: referencias.existe(CBO, OCUPACAO_CBO)),
        ("ESCO", lambda: referencias.existe(ESCO, OCUPACAO_ESCO)),
        ("habilidade ESCO", lambda: referencias.habilidade_esco_existe(HABILIDADE_ESCO)),
    )
    for nome, consultar in consultas:
        with pytest.raises(CopiaLocalAusente) as erro:
            consultar()
        mensagem = str(erro.value)
        assert nome in mensagem
        assert str(vazio) in mensagem
        assert "scripts/baixar_referencias.py" in mensagem
    with pytest.raises(CopiaLocalAusente, match="inexistente"):
        ReferenciasLocais(tmp_path / "inexistente").existe(CBO, OCUPACAO_CBO)


def test_rn404_cada_sistema_le_so_a_propria_copia(tmp_path: Path) -> None:
    """Hoje nenhuma cópia está versionada (02.7 bloqueada): ter só a CBO não impede usá-la."""
    referencias = ReferenciasLocais(gerar_copias(tmp_path / "referencias", esco=False))
    assert referencias.existe(CBO, OCUPACAO_CBO)
    with pytest.raises(CopiaLocalAusente, match="ESCO"):
        referencias.existe(ESCO, OCUPACAO_ESCO)
    with pytest.raises(CopiaLocalAusente, match="ESCO"):
        referencias.habilidade_esco_existe(HABILIDADE_ESCO)


ARQUIVOS_DA_COPIA = (
    "cbo/ocupacoes.csv",
    "esco/ocupacoes_pt.csv",
    "esco/ocupacoes_en.csv",
    "esco/habilidades_pt.csv",
    "esco/habilidades_en.csv",
)


def _consultar_pelo_arquivo(referencias: ReferenciasLocais, relativo: str) -> bool:
    if relativo.startswith("cbo/"):
        return referencias.existe(CBO, OCUPACAO_CBO)
    if "/ocupacoes_" in relativo:
        return referencias.existe(ESCO, OCUPACAO_ESCO)
    return referencias.habilidade_esco_existe(HABILIDADE_ESCO)


@pytest.mark.parametrize("relativo", ARQUIVOS_DA_COPIA)
@pytest.mark.parametrize("defeito", ["arquivo-faltando", "sem-a-coluna", "vazio"])
def test_rn404_copia_local_incompleta_falha_com_o_nome_do_arquivo(
    copias: Path, relativo: str, defeito: str
) -> None:
    caminho = copias / relativo
    if defeito == "arquivo-faltando":
        caminho.unlink()
    elif defeito == "sem-a-coluna":
        caminho.write_text("titulo\nx\n", encoding="utf-8")
    else:
        caminho.write_text("", encoding="utf-8")
    with pytest.raises(CopiaLocalAusente, match=relativo.split("/")[1]):
        _consultar_pelo_arquivo(ReferenciasLocais(copias), relativo)


def test_rn404_linha_sem_codigo_na_copia_nao_vira_codigo_vazio(copias: Path) -> None:
    """O script não grava linha sem código; se uma aparecer, "" continua inexistente."""
    _acrescentar_linha(copias / "cbo" / "ocupacoes.csv", codigo="", titulo="Sem código")
    referencias = ReferenciasLocais(copias)
    assert not referencias.existe(CBO, "")
    assert referencias.existe(CBO, OCUPACAO_CBO)


# ---------------------------------------------------------------- mecânica do adaptador


def test_adaptador_le_cada_copia_uma_vez_so(copias: Path) -> None:
    referencias = ReferenciasLocais(copias)
    assert referencias.existe(CBO, OCUPACAO_CBO)
    assert referencias.existe(ESCO, OCUPACAO_ESCO)
    assert referencias.habilidade_esco_existe(HABILIDADE_ESCO)
    shutil.rmtree(copias)
    assert referencias.existe(CBO, "999902")
    assert referencias.existe(ESCO, "http://exemplo.invalid/esco/ocupacao/ficticia-1")
    assert referencias.habilidade_esco_existe("http://exemplo.invalid/esco/habilidade/ficticia-a")


def test_adaptador_converte_o_sistema_e_exige_identificador_em_texto(copias: Path) -> None:
    referencias = ReferenciasLocais(copias)
    assert referencias.existe("CBO", OCUPACAO_CBO)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="OUTRO"):
        referencias.existe("OUTRO", OCUPACAO_CBO)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="identificador"):
        referencias.existe(CBO, 999901)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="identificador"):
        referencias.habilidade_esco_existe(None)  # type: ignore[arg-type]


def test_adaptador_implementa_a_porta() -> None:
    """Herda da porta, para o mypy de `src` conferir as assinaturas contra ela."""
    assert Referencias in ReferenciasLocais.__mro__
