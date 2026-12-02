"""Script baixar_referencias.py: recorte e gravação das cópias locais (RN-405; tarefa 02.4).

Os formatos seguem o ADR 0003 (PR da tarefa 02.3). CBO: CSV com `;` e cabeçalho
`CODIGO;TITULO`, em UTF-8 ou Windows-1252. ESCO: as colunas literais não foram confirmadas,
então o leitor recebe um mapeamento; o das fixtures é fictício. Todos os identificadores das
fixtures são visivelmente fictícios (códigos 9999xx, domínio .invalid). Nada aqui usa rede, e
o conftest garante que nada grava em dados/referencias/.
"""

import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import scripts.baixar_referencias as script
from scripts.baixar_referencias import ErroReferencias, gerar_referencias, main

FIXTURES = Path(__file__).parent / "fixtures"
CBO = FIXTURES / "cbo"
ESCO = FIXTURES / "esco"
ARQUIVO_MAPEAMENTO = FIXTURES / "mapeamento_esco_ficticio.json"
MAPEAMENTO = json.loads(ARQUIVO_MAPEAMENTO.read_text(encoding="utf-8"))
SCRIPT = Path(__file__).parents[2] / "scripts" / "baixar_referencias.py"
DATA = "2026-12-02"
U = "http://exemplo.invalid/esco"


def _gerar(saida: Path, **extra: object) -> dict[str, bytes]:
    argumentos: dict[str, object] = {
        "saida": saida,
        "data_coleta": DATA,
        "cbo_origem": CBO,
        "esco_dir": ESCO,
        "esco_versao": "v0.0.0-ficticia",
        "esco_mapeamento": MAPEAMENTO,
    }
    argumentos.update(extra)
    return gerar_referencias(**argumentos)  # type: ignore[arg-type]


def _linhas(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def _cabecalho(caminho: Path) -> list[str]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return next(csv.reader(arquivo))


def _arquivos(diretorio: Path) -> dict[str, bytes]:
    if not diretorio.exists():
        return {}
    return {
        str(p.relative_to(diretorio)): p.read_bytes()
        for p in sorted(diretorio.rglob("*"))
        if p.is_file()
    }


def _copiar(origem: Path, destino: Path) -> Path:
    shutil.copytree(origem, destino)
    return destino


def _mapeamento(**mudancas: object) -> dict[str, object]:
    mapeamento = json.loads(json.dumps(MAPEAMENTO))
    for caminho, valor in mudancas.items():
        alvo = mapeamento
        *pais, chave = caminho.split("__")
        for pai in pais:
            alvo = alvo[pai]
        alvo[chave] = valor
    return mapeamento


def _trocar_texto(caminho: Path, de: str, para: str) -> None:
    caminho.write_text(caminho.read_text(encoding="utf-8").replace(de, para, 1), encoding="utf-8")


# ------------------------------------------------------------------------- recorte e ordem


def test_rn405_recorta_so_os_campos_previstos(tmp_path: Path) -> None:
    _gerar(tmp_path)
    for nome in ("ocupacoes", "sinonimos", "familias"):
        assert _cabecalho(tmp_path / "cbo" / f"{nome}.csv") == ["codigo", "titulo"]
    for idioma in ("pt", "en"):
        assert _cabecalho(tmp_path / "esco" / f"ocupacoes_{idioma}.csv") == [
            "uri",
            "codigo_isco",
            "rotulo",
            "rotulos_alternativos",
            "definicao",
        ]
        assert _cabecalho(tmp_path / "esco" / f"habilidades_{idioma}.csv") == [
            "uri",
            "rotulo",
            "rotulos_alternativos",
            "definicao",
        ]
    assert _cabecalho(tmp_path / "esco" / "ocupacao_habilidade.csv") == [
        "uri_ocupacao",
        "uri_habilidade",
        "tipo_relacao",
    ]
    tudo = b"".join(_arquivos(tmp_path).values()).decode("utf-8")
    assert "não deve ir para a cópia" not in tudo  # coluna fora do recorte
    assert "Ocupacao" not in tudo


def test_rn405_saida_ordenada_por_identificador(tmp_path: Path) -> None:
    _gerar(tmp_path)
    ocupacoes = _linhas(tmp_path / "cbo" / "ocupacoes.csv")
    assert [o["codigo"] for o in ocupacoes] == ["999901", "999902", "999903"]
    sinonimos = _linhas(tmp_path / "cbo" / "sinonimos.csv")
    assert [(s["codigo"], s["titulo"]) for s in sinonimos] == [
        ("999901", "Sinônimo fictício A1"),
        ("999901", "Sinônimo fictício A2"),
        ("999902", "Sinônimo fictício B1"),
    ]
    for idioma in ("pt", "en"):
        esco = _linhas(tmp_path / "esco" / f"ocupacoes_{idioma}.csv")
        assert [o["uri"] for o in esco] == [f"{U}/ocupacao/ficticia-{n}" for n in (1, 2, 3)]
        habilidades = _linhas(tmp_path / "esco" / f"habilidades_{idioma}.csv")
        assert [h["uri"] for h in habilidades] == [f"{U}/habilidade/ficticia-{x}" for x in "abc"]
    relacoes = _linhas(tmp_path / "esco" / "ocupacao_habilidade.csv")
    assert [(r["uri_ocupacao"][-1], r["uri_habilidade"][-1]) for r in relacoes] == [
        ("1", "a"),
        ("1", "b"),
        ("2", "b"),
        ("3", "c"),
    ]


def test_rn405_saida_deterministica_entre_processos(tmp_path: Path) -> None:
    """Duas execuções com sementes de hash diferentes geram bytes idênticos."""
    for semente in ("1", "2"):
        subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--saida",
                str(tmp_path / semente),
                "--data-coleta",
                DATA,
                "--cbo-origem",
                str(CBO),
                "--esco-dir",
                str(ESCO),
                "--esco-versao",
                "v0",
                "--esco-mapeamento",
                str(ARQUIVO_MAPEAMENTO),
            ],
            check=True,
            capture_output=True,
            env={**os.environ, "PYTHONHASHSEED": semente},
        )
    assert _arquivos(tmp_path / "1") == _arquivos(tmp_path / "2")
    bruto = (tmp_path / "1" / "cbo" / "ocupacoes.csv").read_bytes()
    assert not bruto.startswith(b"\xef\xbb\xbf")  # UTF-8 sem BOM
    assert b"\r\n" not in bruto


def test_rn405_csv_gerado_le_de_volta_igual(tmp_path: Path) -> None:
    _gerar(tmp_path)
    [ocupacao] = [
        o
        for o in _linhas(tmp_path / "esco" / "ocupacoes_pt.csv")
        if o["uri"].endswith("ficticia-2")
    ]
    assert ocupacao["rotulos_alternativos"] == "fictícia 2\nsegunda ocupação"
    texto = (tmp_path / "esco" / "ocupacoes_pt.csv").read_text(encoding="utf-8")
    assert next(csv.reader(io.StringIO(texto)))[0] == "uri"


def test_rn405_cbo_em_windows_1252_e_lida_com_acentos(tmp_path: Path) -> None:
    _gerar(tmp_path)
    [familia] = _linhas(tmp_path / "cbo" / "familias.csv")
    assert familia == {"codigo": "9999", "titulo": "Família fictícia de teste"}
    metadados = json.loads((tmp_path / "cbo" / "metadados.json").read_text(encoding="utf-8"))
    codificacoes = {a["nome"]: a["codificacao"] for a in metadados["arquivos_origem"]}
    assert codificacoes == {
        "cbo2002-familia.csv": "cp1252",
        "cbo2002-ocupacao.csv": "utf-8",
        "cbo2002-sinonimo.csv": "utf-8",
    }


# ------------------------------------------------------------------------------- metadados


def test_rn405_metadados_registram_fonte_versao_data_de_coleta_e_checksum(tmp_path: Path) -> None:
    _gerar(tmp_path)
    for fonte, origem in (("cbo", CBO), ("esco", ESCO)):
        metadados = json.loads((tmp_path / fonte / "metadados.json").read_text(encoding="utf-8"))
        assert metadados["fonte"]
        assert metadados["versao"]
        assert metadados["data_coleta"] == DATA
        assert metadados["recorte"] is True  # versão modificada, indicada como tal (ADR 0003)
        assert "não edite" in metadados["aviso"]
        nomes_origem = {item["nome"] for item in metadados["arquivos_origem"]}
        assert nomes_origem == {p.name for p in origem.iterdir()}
        for item in metadados["arquivos_origem"]:
            conteudo = (origem / item["nome"]).read_bytes()
            assert item["sha256"] == hashlib.sha256(conteudo).hexdigest()
        gerados = {item["nome"]: item for item in metadados["arquivos_gerados"]}
        no_diretorio = {p.name for p in (tmp_path / fonte).iterdir()} - {"metadados.json"}
        assert set(gerados) == no_diretorio
        for nome, item in gerados.items():
            conteudo = (tmp_path / fonte / nome).read_bytes()
            assert item["sha256"] == hashlib.sha256(conteudo).hexdigest()
            assert item["linhas"] == len(_linhas(tmp_path / fonte / nome))
    esco = json.loads((tmp_path / "esco" / "metadados.json").read_text(encoding="utf-8"))
    assert esco["versao"] == "v0.0.0-ficticia"
    assert esco["origem"] == f"pacote CSV baixado pelo autor em {script.ESCO_PAGINA}"


def test_rn405_origem_local_nao_grava_caminho_da_maquina(tmp_path: Path) -> None:
    _gerar(tmp_path)
    cbo = (tmp_path / "cbo" / "metadados.json").read_text(encoding="utf-8")
    esco = (tmp_path / "esco" / "metadados.json").read_text(encoding="utf-8")
    assert str(FIXTURES) not in cbo
    assert str(FIXTURES) not in esco
    assert json.loads(cbo)["origem"] == f"arquivos locais baixados de {script.CBO_URL_BASE}"


def test_rn405_origem_por_url_e_registrada(tmp_path: Path) -> None:
    pedidas: list[str] = []

    def obter_falso(url: str) -> bytes:
        pedidas.append(url)
        return (CBO / url.rsplit("/", 1)[1]).read_bytes()

    _gerar(tmp_path, esco_dir=None, cbo_origem=script.CBO_URL_BASE, obter_url=obter_falso)
    assert pedidas == [script.CBO_URL_BASE + nome for nome, *_ in script.CBO_ARQUIVOS]
    metadados = json.loads((tmp_path / "cbo" / "metadados.json").read_text(encoding="utf-8"))
    assert metadados["origem"] == script.CBO_URL_BASE


@pytest.mark.parametrize(
    "data", ["20261202", "2026-W49-3", "2026-13-01", "02/12/2026", "2026-12-2", "ontem"]
)
def test_rn405_data_de_coleta_fora_do_formato_falha(tmp_path: Path, data: str) -> None:
    with pytest.raises(ErroReferencias, match="RN-405"):
        _gerar(tmp_path / "saida", data_coleta=data)
    assert not (tmp_path / "saida").exists()


# --------------------------------------------------------------- falha sem gravar nada


@pytest.mark.parametrize(
    ("arquivo", "conteudo"),
    [
        ("cbo2002-ocupacao.csv", "CODIGO;NOME\n999901;Ocupação fictícia\n"),  # outro cabeçalho
        ("cbo2002-sinonimo.csv", "CODIGO\n999901\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n999901\n"),  # linha sem o título
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n999901;Título;a mais\n"),
    ],
)
def test_rn405_entrada_com_coluna_faltando_falha_sem_gravar_nada(
    tmp_path: Path, arquivo: str, conteudo: str
) -> None:
    cbo = _copiar(CBO, tmp_path / "cbo_entrada")
    (cbo / arquivo).write_text(conteudo, encoding="utf-8")
    saida = tmp_path / "saida"
    with pytest.raises(ErroReferencias, match="RN-405"):
        _gerar(saida, cbo_origem=cbo)
    assert _arquivos(saida) == {}  # nem a ESCO, que estava certa


@pytest.mark.parametrize(
    ("arquivo", "conteudo"),
    [
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n99990;Código com 5 dígitos\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n9999011;Código com 7 dígitos\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n99990\N{ARABIC-INDIC DIGIT ONE};Não ASCII\n"),
        ("cbo2002-familia.csv", "CODIGO;TITULO\n999;Família com 3 dígitos\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n999901;A\n999901;B\n"),  # código repetido
        ("cbo2002-familia.csv", "CODIGO;TITULO\n9999;\n"),  # sem título
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n"),  # sem registros
    ],
)
def test_rn405_codigo_invalido_ou_repetido_falha_sem_gravar_nada(
    tmp_path: Path, arquivo: str, conteudo: str
) -> None:
    cbo = _copiar(CBO, tmp_path / "cbo_entrada")
    (cbo / arquivo).write_text(conteudo, encoding="utf-8")
    with pytest.raises(ErroReferencias, match="RN-405"):
        _gerar(tmp_path / "saida", cbo_origem=cbo)
    assert _arquivos(tmp_path / "saida") == {}


def test_rn405_sinonimo_pode_repetir_o_codigo(tmp_path: Path) -> None:
    _gerar(tmp_path, esco_dir=None)
    codigos = [s["codigo"] for s in _linhas(tmp_path / "cbo" / "sinonimos.csv")]
    assert codigos.count("999901") == 2


def test_rn405_windows_1252_com_caractere_de_controle_e_recusado(tmp_path: Path) -> None:
    cbo = _copiar(CBO, tmp_path / "cbo_entrada")
    # 0x81 não existe em Windows-1252; em Latin-1 viraria um caractere de controle C1.
    (cbo / "cbo2002-familia.csv").write_bytes(b"CODIGO;TITULO\n9999;Fam\x81lia\n")
    with pytest.raises(ErroReferencias, match="Windows-1252"):
        _gerar(tmp_path / "saida", cbo_origem=cbo, esco_dir=None)


def test_rn405_windows_1252_com_travessao_e_aspas_curvas(tmp_path: Path) -> None:
    titulo = (
        "Família \N{EN DASH} \N{LEFT DOUBLE QUOTATION MARK}teste\N{RIGHT DOUBLE QUOTATION MARK}"
    )
    cbo = _copiar(CBO, tmp_path / "cbo_entrada")
    (cbo / "cbo2002-familia.csv").write_bytes(f"CODIGO;TITULO\n9999;{titulo}\n".encode("cp1252"))
    _gerar(tmp_path / "saida", cbo_origem=cbo, esco_dir=None)
    [familia] = _linhas(tmp_path / "saida" / "cbo" / "familias.csv")
    assert familia["titulo"] == titulo


@pytest.mark.parametrize(
    ("arquivos", "de", "para", "mensagem"),
    [
        (["habilidades_ficticias_pt.csv"], f"{U}/habilidade/ficticia-a", "", "sem URI"),
        (
            ["ocupacoes_ficticias_en.csv"],
            f"{U}/ocupacao/ficticia-2",
            f"{U}/ocupacao/ficticia-1",
            "repete",
        ),
        (
            ["relacoes_ficticias_en.csv"],
            "tipo-ficticio-2",
            "tipo-traduzido",
            "difere entre os idiomas",
        ),
        (
            ["relacoes_ficticias_pt.csv", "relacoes_ficticias_en.csv"],
            f"tipo-ficticio-2,{U}/habilidade/ficticia-a",  # (1, a) vira (1, b), que já existe
            f"tipo-ficticio-2,{U}/habilidade/ficticia-b",
            "par",
        ),
    ],
)
def test_rn405_esco_malformada_falha_sem_gravar_nada(
    tmp_path: Path, arquivos: list[str], de: str, para: str, mensagem: str
) -> None:
    esco = _copiar(ESCO, tmp_path / "esco_entrada")
    for arquivo in arquivos:
        _trocar_texto(esco / arquivo, de, para)
    with pytest.raises(ErroReferencias, match=mensagem):
        _gerar(tmp_path / "saida", esco_dir=esco)
    assert _arquivos(tmp_path / "saida") == {}


def test_rn405_coluna_da_esco_faltando_falha_sem_gravar_nada(tmp_path: Path) -> None:
    mapeamento = _mapeamento(colunas__habilidades__definicao="COL_QUE_NAO_EXISTE")
    with pytest.raises(ErroReferencias, match="COL_QUE_NAO_EXISTE"):
        _gerar(tmp_path / "saida", esco_mapeamento=mapeamento)
    assert _arquivos(tmp_path / "saida") == {}


def test_rn405_chave_desconhecida_no_mapeamento_da_esco_falha(tmp_path: Path) -> None:
    mapeamento = _mapeamento(colunas__ocupacoes__rotulos_alternativo="COL_ALTERNATIVOS")
    with pytest.raises(ErroReferencias, match="rotulos_alternativo"):
        _gerar(tmp_path / "saida", esco_mapeamento=mapeamento)


def test_rn405_esco_sem_mapeamento_de_colunas_falha(tmp_path: Path) -> None:
    with pytest.raises(ErroReferencias, match="não foram confirmadas"):
        _gerar(tmp_path, esco_mapeamento=None)


def test_rn405_esco_sem_um_dos_idiomas_falha(tmp_path: Path) -> None:
    esco = _copiar(ESCO, tmp_path / "esco_entrada")
    (esco / "habilidades_ficticias_pt.csv").unlink()
    with pytest.raises(ErroReferencias, match=re.escape("habilidades_ficticias_pt.csv")):
        _gerar(tmp_path / "saida", esco_dir=esco)


def test_rn405_arquivo_acima_do_limite_falha_sem_gravar_nada(tmp_path: Path) -> None:
    gerados = _gerar(tmp_path / "medida")
    maior = max(len(conteudo) for conteudo in gerados.values())
    _gerar(tmp_path / "no_limite", limite_bytes=maior)  # exatamente no limite: passa
    with pytest.raises(ErroReferencias, match="limite"):
        _gerar(tmp_path / "saida", limite_bytes=maior - 1)
    assert not (tmp_path / "saida").exists()


def test_rn405_falha_no_recorte_nao_mexe_na_copia_anterior(tmp_path: Path) -> None:
    _gerar(tmp_path)
    antes = _arquivos(tmp_path)
    cbo = _copiar(CBO, tmp_path.parent / f"{tmp_path.name}_cbo_ruim")
    (cbo / "cbo2002-ocupacao.csv").write_text("CODIGO;NOME\n", encoding="utf-8")
    with pytest.raises(ErroReferencias):
        _gerar(tmp_path, cbo_origem=cbo, data_coleta="2027-01-01")
    assert _arquivos(tmp_path) == antes


def test_rn405_falha_na_gravacao_nao_mexe_na_copia_anterior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _gerar(tmp_path)
    antes = _arquivos(tmp_path)
    replace_original = os.replace
    chamadas = {"n": 0}

    def replace_que_falha(origem: str, destino: str) -> None:
        chamadas["n"] += 1
        if chamadas["n"] == 2:  # depois de afastar o diretório antigo, ao pôr o novo no lugar
            raise OSError("No space left on device")
        replace_original(origem, destino)

    monkeypatch.setattr(script.os, "replace", replace_que_falha)
    with pytest.raises(OSError, match="No space"):
        _gerar(tmp_path, data_coleta="2027-01-01")
    monkeypatch.undo()
    assert _arquivos(tmp_path) == antes
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []


def test_rn405_nova_coleta_nao_deixa_arquivos_antigos(tmp_path: Path) -> None:
    _gerar(tmp_path)
    (tmp_path / "esco" / "habilidades_xx.csv").write_text("sobra de coleta antiga\n")
    _gerar(tmp_path, esco_versao="v9")
    assert not (tmp_path / "esco" / "habilidades_xx.csv").exists()
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []


def test_rn405_pode_gerar_so_a_cbo(tmp_path: Path) -> None:
    _gerar(tmp_path, esco_dir=None, esco_versao=None, esco_mapeamento=None)
    assert (tmp_path / "cbo" / "metadados.json").is_file()
    assert not (tmp_path / "esco").exists()


# ------------------------------------------------------------------------------------- CLI


def test_rn405_testes_nao_gravam_em_dados_referencias(saida_padrao_temporaria: Path) -> None:
    """Sem --saida, o script grava na saída padrão, que o conftest troca por um temporário."""
    assert main(["--data-coleta", DATA, "--cbo-origem", str(CBO)]) == 0
    assert (saida_padrao_temporaria / "cbo" / "ocupacoes.csv").is_file()


def test_rn405_saida_padrao_e_dados_referencias() -> None:
    raiz_do_repositorio = Path(__file__).resolve().parents[3]
    assert raiz_do_repositorio == script.RAIZ
    assert (raiz_do_repositorio / "dados" / "referencias").is_dir()


def test_rn405_cli_com_erro_sai_com_codigo_1_e_mensagem(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    codigo = main(["--saida", str(tmp_path), "--esco-dir", str(ESCO), "--esco-versao", "v0"])
    assert codigo == 1
    assert "não foram confirmadas" in capsys.readouterr().err


def test_rn405_help_lista_as_opcoes() -> None:
    resultado = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=True
    )
    for opcao in ("--saida", "--data-coleta", "--cbo-origem", "--esco-dir", "--esco-mapeamento"):
        assert opcao in resultado.stdout
    assert "--idiomas" not in resultado.stdout  # a ESCO sai sempre em pt e en


def test_rn405_utf8_com_caractere_de_controle_c1_e_recusado(tmp_path: Path) -> None:
    """U+0096 em UTF-8 é o sinal típico de texto Windows-1252 convertido duas vezes."""
    cbo = _copiar(CBO, tmp_path / "cbo_entrada")
    (cbo / "cbo2002-familia.csv").write_bytes(b"CODIGO;TITULO\n9999;Fam\xc2\x96lia\n")
    with pytest.raises(ErroReferencias, match="Windows-1252"):
        _gerar(tmp_path / "saida", cbo_origem=cbo, esco_dir=None)
