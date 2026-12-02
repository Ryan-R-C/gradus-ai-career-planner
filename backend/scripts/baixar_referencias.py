"""Gera as cópias locais da CBO e da ESCO em dados/referencias/ (RN-405; tarefa 02.4).

As fontes e os formatos estão no ADR 0003 (docs/adr/0003-fontes-esco-e-cbo.md):

- CBO 2002: CSVs do MTE no gov.br, separados por ";", com cabeçalho `CODIGO;TITULO`, em
  UTF-8 ou Latin-1. O script baixa os arquivos ou lê de um diretório local.
- ESCO: pacote CSV oficial, baixado pelo autor no portal (opção A da Q-02-1, issue #3). As
  colunas literais do pacote ainda não foram confirmadas; por isso o leitor recebe um
  mapeamento em JSON (`--esco-mapeamento`) e não adivinha nomes.

O processamento tem quatro passos separados: obter, ler, recortar e gravar. Tudo é validado
em memória antes de gravar. Cada fonte é gravada num diretório temporário e só então troca de
lugar com o diretório anterior (`cbo/` ou `esco/`) inteiro: se algo falhar, a cópia anterior
fica intacta, e arquivos de coletas antigas não sobram. Cada fonte ganha um `metadados.json`
com fonte, versão, data de coleta, codificação e sha256 dos arquivos de origem e dos gerados,
e a indicação de que a cópia é um recorte. A ESCO sai sempre em pt e en. Só biblioteca padrão.

Com arquivos locais, a data de coleta padrão é a do dia em que o script roda; passe a data do
download com `--data-coleta`.

Uso:
    uv run python scripts/baixar_referencias.py --cbo-origem URL_OU_DIRETORIO \\
        --esco-dir DIRETORIO_DO_PACOTE --esco-versao v1.2.1 --esco-mapeamento colunas.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[2]
SAIDA_PADRAO = RAIZ / "dados" / "referencias"

LIMITE_BYTES_POR_ARQUIVO = 10 * 1024 * 1024
"""Proposta do ADR 0003 (decisão 5): nenhum arquivo recortado passa de 10 MB."""

CBO_URL_BASE = "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/"
"""Página de downloads da CBO lida em 02/12/2026 (ADR 0003)."""

CBO_FONTE = "CBO 2002, Ministério do Trabalho e Emprego (gov.br)"
CBO_VERSAO_PADRAO = "CBO 2002"

# (arquivo de origem, arquivo gerado, dígitos do código, código único?). Endereço e cabeçalho
# de ocupação e sinônimo foram abertos no ADR 0003. O arquivo de família está na lista de
# downloads, mas o endereço completo e o cabeçalho dele não foram abertos: são conferidos na
# primeira coleta real (tarefa 02.7), e o script falha com mensagem clara se diferirem.
CBO_ARQUIVOS = (
    ("cbo2002-ocupacao.csv", "ocupacoes.csv", 6, True),
    ("cbo2002-sinonimo.csv", "sinonimos.csv", 6, False),
    ("cbo2002-familia.csv", "familias.csv", 4, True),
)
CBO_CABECALHO = ["CODIGO", "TITULO"]

ESCO_FONTE = "ESCO, Comissão Europeia (pacote CSV oficial)"
ESCO_PAGINA = "https://esco.ec.europa.eu/en/use-esco/download"
"""Página de download do pacote, lida em 02/12/2026 (ADR 0003)."""
ESCO_CAMPOS = {
    "ocupacoes": ["uri", "codigo_isco", "rotulo", "rotulos_alternativos", "definicao"],
    "habilidades": ["uri", "rotulo", "rotulos_alternativos", "definicao"],
    "ocupacao_habilidade": ["uri_ocupacao", "uri_habilidade", "tipo_relacao"],
}
ESCO_CAMPOS_OPCIONAIS = {"rotulos_alternativos", "tipo_relacao"}
IDIOMAS = ("pt", "en")
"""RN-405: a cópia da ESCO tem sempre os dois idiomas."""
AVISO_RECORTE = (
    "Recorte (versão modificada) da fonte: só os campos usados pelo Gradus, ordenados por "
    "identificador. Gerado por backend/scripts/baixar_referencias.py; não edite à mão (RN-405)."
)

Obter = Callable[[str], bytes]
DATA_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class ErroReferencias(Exception):
    """Falha ao obter, ler ou recortar uma fonte. Nada foi gravado."""


# ------------------------------------------------------------------------------------ obter


def _obter_por_http(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as resposta:  # URL base fixa do ADR 0003
        conteudo: bytes = resposta.read()
        return conteudo


def obter_cbo(origem: str | Path, *, obter_url: Obter = _obter_por_http) -> dict[str, bytes]:
    """Passo 1 da CBO: bytes de cada arquivo, de um diretório local ou de uma URL base."""
    arquivos: dict[str, bytes] = {}
    for nome, *_ in CBO_ARQUIVOS:
        if isinstance(origem, Path) or not str(origem).startswith(("http://", "https://")):
            caminho = Path(origem) / nome
            if not caminho.is_file():
                raise ErroReferencias(f"RN-405: arquivo da CBO não encontrado: {caminho}")
            arquivos[nome] = caminho.read_bytes()
        else:
            base = str(origem) if str(origem).endswith("/") else f"{origem}/"
            try:
                arquivos[nome] = obter_url(base + nome)
            except OSError as erro:
                raise ErroReferencias(
                    f"RN-405: não consegui baixar {base + nome}: {erro}"
                ) from erro
    return arquivos


def obter_esco(diretorio: Path, mapeamento: Mapping[str, Any]) -> dict[str, bytes]:
    """Passo 1 da ESCO: lê os arquivos do pacote baixado pelo autor (opção A da Q-02-1)."""
    arquivos: dict[str, bytes] = {}
    for modelo in _arquivos_do_mapeamento(mapeamento).values():
        for idioma in IDIOMAS:
            nome = modelo.format(idioma=idioma)
            caminho = diretorio / nome
            if not caminho.is_file():
                raise ErroReferencias(f"RN-405: arquivo da ESCO não encontrado: {caminho}")
            arquivos[nome] = caminho.read_bytes()
    return arquivos


# ------------------------------------------------------------------------------------- ler


def _decodificar_cbo(nome: str, conteudo: bytes) -> tuple[str, str]:
    """A CBO mistura codificações (ADR 0003): tenta UTF-8 e cai para Windows-1252 estrito.

    Windows-1252 cobre o Latin-1 dos textos em português e também travessões e aspas curvas.
    Texto com caractere de controle C1 (U+0080 a U+009F) é recusado: é sinal de codificação
    errada. Devolve o texto e a codificação usada, que vai para os metadados.
    """
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            texto = conteudo.decode(codificacao)
        except UnicodeDecodeError:
            continue
        if any("\x80" <= caractere <= "\x9f" for caractere in texto):
            break
        return texto, "utf-8" if codificacao == "utf-8-sig" else codificacao
    raise ErroReferencias(f"RN-405: {nome} não está em UTF-8 nem em Windows-1252")


def ler_csv(
    nome: str, texto: str, *, separador: str, colunas: Iterable[str]
) -> list[dict[str, str]]:
    """Passo 2: lê o CSV e confere que as colunas pedidas existem no cabeçalho."""
    leitor = csv.DictReader(io.StringIO(texto, newline=""), delimiter=separador)
    cabecalho = [coluna.strip() for coluna in (leitor.fieldnames or [])]
    faltando = [coluna for coluna in colunas if coluna not in cabecalho]
    if faltando:
        raise ErroReferencias(
            f"RN-405: {nome} não tem as colunas {faltando}; cabeçalho encontrado: {cabecalho}"
        )
    linhas = []
    for numero, linha in enumerate(leitor, start=2):
        if None in linha:
            raise ErroReferencias(f"RN-405: {nome}, linha {numero}: mais campos que o cabeçalho")
        if None in linha.values():
            raise ErroReferencias(f"RN-405: {nome}, linha {numero}: menos campos que o cabeçalho")
        linhas.append({chave.strip(): valor for chave, valor in linha.items()})
    return linhas


# --------------------------------------------------------------------------------- recortar


def _sem_duplicados(nome: str, registros: Iterable[Sequence[str]]) -> None:
    vistos: set[str] = set()
    for registro in registros:
        if registro[0] in vistos:
            raise ErroReferencias(f"RN-405: {nome} repete o identificador {registro[0]!r}")
        vistos.add(registro[0])


def recortar_cbo(
    arquivos: Mapping[str, bytes],
) -> tuple[dict[str, list[list[str]]], dict[str, str]]:
    """Passo 3 da CBO: código e título, com o número de dígitos de cada nível conferido.

    Ocupação e família não podem repetir código; sinônimos podem (vários por ocupação), e
    linhas idênticas viram uma só. Devolve as tabelas e a codificação de cada arquivo.
    """
    tabelas: dict[str, list[list[str]]] = {}
    codificacoes: dict[str, str] = {}
    for nome, gerado, digitos, codigo_unico in CBO_ARQUIVOS:
        texto, codificacoes[nome] = _decodificar_cbo(nome, arquivos[nome])
        primeira = texto.splitlines()[0].strip() if texto.strip() else ""
        if primeira.split(";") != CBO_CABECALHO:
            raise ErroReferencias(
                f"RN-405: {nome} deveria começar com o cabeçalho "
                f"{';'.join(CBO_CABECALHO)} (ADR 0003); encontrado: {primeira!r}"
            )
        registros: set[tuple[str, str]] = set()
        for linha in ler_csv(nome, texto, separador=";", colunas=CBO_CABECALHO):
            codigo, titulo = linha["CODIGO"].strip(), linha["TITULO"].strip()
            if not (codigo.isascii() and codigo.isdigit() and len(codigo) == digitos):
                raise ErroReferencias(
                    f"RN-405: {nome} tem código {codigo!r}; esperado {digitos} dígitos"
                )
            if not titulo:
                raise ErroReferencias(f"RN-405: {nome} tem o código {codigo} sem título")
            registros.add((codigo, titulo))
        ordenados = sorted(registros)
        if not ordenados:
            raise ErroReferencias(f"RN-405: {nome} não tem nenhum registro")
        if codigo_unico:
            _sem_duplicados(nome, ordenados)
        tabelas[gerado] = [["codigo", "titulo"], *map(list, ordenados)]
    return tabelas, codificacoes


def _arquivos_do_mapeamento(mapeamento: Mapping[str, Any]) -> Mapping[str, str]:
    arquivos = mapeamento.get("arquivos")
    if not isinstance(arquivos, Mapping) or set(arquivos) != set(ESCO_CAMPOS):
        raise ErroReferencias(
            f"RN-405: o mapeamento da ESCO precisa de 'arquivos' com {sorted(ESCO_CAMPOS)}"
        )
    return arquivos


def recortar_esco(
    arquivos: Mapping[str, bytes], mapeamento: Mapping[str, Any]
) -> dict[str, list[list[str]]]:
    """Passo 3 da ESCO: ocupações e habilidades por idioma, e a ligação ocupação–habilidade.

    URIs vazias ou repetidas são recusadas. A ligação ocupação–habilidade precisa ser igual
    nos dois idiomas (as colunas dela não foram confirmadas no ADR 0003; se o tipo da relação
    vier traduzido, o script falha em vez de duplicar), e cada par aparece uma vez só.
    """
    separador = mapeamento.get("separador")
    codificacao = mapeamento.get("codificacao")
    colunas = mapeamento.get("colunas")
    if not isinstance(separador, str) or not isinstance(codificacao, str):
        raise ErroReferencias("RN-405: o mapeamento da ESCO precisa de 'separador' e 'codificacao'")
    if not isinstance(colunas, Mapping) or set(colunas) != set(ESCO_CAMPOS):
        raise ErroReferencias(
            f"RN-405: o mapeamento da ESCO precisa de 'colunas' com {sorted(ESCO_CAMPOS)}"
        )
    modelos = _arquivos_do_mapeamento(mapeamento)
    tabelas: dict[str, list[list[str]]] = {}
    relacoes_por_idioma: dict[str, set[tuple[str, ...]]] = {}
    for tipo, campos in ESCO_CAMPOS.items():
        de_para = colunas[tipo]
        obrigatorios = [c for c in campos if c not in ESCO_CAMPOS_OPCIONAIS]
        if not isinstance(de_para, Mapping) or any(c not in de_para for c in obrigatorios):
            raise ErroReferencias(
                f"RN-405: o mapeamento da ESCO, em 'colunas.{tipo}', precisa de {obrigatorios}"
            )
        desconhecidas = sorted(set(de_para) - set(campos))
        if desconhecidas:
            raise ErroReferencias(
                f"RN-405: o mapeamento da ESCO, em 'colunas.{tipo}', tem chaves desconhecidas "
                f"{desconhecidas}; as aceitas são {campos}"
            )
        for idioma in IDIOMAS:
            nome = modelos[tipo].format(idioma=idioma)
            try:
                texto = arquivos[nome].decode(codificacao)
            except UnicodeDecodeError as erro:
                raise ErroReferencias(f"RN-405: {nome} não está em {codificacao}") from erro
            presentes = [de_para[c] for c in campos if c in de_para]
            registros = sorted(
                {
                    tuple(linha[de_para[c]].strip() if c in de_para else "" for c in campos)
                    for linha in ler_csv(nome, texto, separador=separador, colunas=presentes)
                }
            )
            if not registros:
                raise ErroReferencias(f"RN-405: {nome} não tem nenhum registro")
            if any(
                not registro[0] or (tipo == "ocupacao_habilidade" and not registro[1])
                for registro in registros
            ):
                raise ErroReferencias(f"RN-405: {nome} tem linha sem URI")
            if tipo == "ocupacao_habilidade":
                relacoes_por_idioma[idioma] = set(registros)
                pares = [registro[:2] for registro in registros]
                if len(pares) != len(set(pares)):
                    raise ErroReferencias(f"RN-405: {nome} repete um par ocupação–habilidade")
            else:
                _sem_duplicados(nome, registros)
                tabelas[f"{tipo}_{idioma}.csv"] = [campos, *map(list, registros)]
    primeira, *outras = (relacoes_por_idioma[idioma] for idioma in IDIOMAS)
    if any(outra != primeira for outra in outras):
        raise ErroReferencias(
            "RN-405: a ligação ocupação–habilidade difere entre os idiomas do pacote da ESCO"
        )
    tabelas["ocupacao_habilidade.csv"] = [
        ESCO_CAMPOS["ocupacao_habilidade"],
        *map(list, sorted(primeira)),
    ]
    return tabelas


# ----------------------------------------------------------------------------------- gravar


def _csv_em_bytes(linhas: Sequence[Sequence[str]]) -> bytes:
    saida = io.StringIO(newline="")
    csv.writer(saida, lineterminator="\n").writerows(linhas)
    return saida.getvalue().encode("utf-8")


def _sha256(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()


def _montar_fonte(
    *,
    fonte: str,
    versao: str,
    data_coleta: str,
    origem: str,
    arquivos_origem: Mapping[str, bytes],
    codificacoes: Mapping[str, str],
    tabelas: Mapping[str, Sequence[Sequence[str]]],
) -> dict[str, bytes]:
    gerados = {nome: _csv_em_bytes(linhas) for nome, linhas in sorted(tabelas.items())}
    metadados = {
        "fonte": fonte,
        "versao": versao,
        "data_coleta": data_coleta,
        "origem": origem,
        "recorte": True,
        "aviso": AVISO_RECORTE,
        "arquivos_origem": [
            {"nome": nome, "sha256": _sha256(conteudo), "codificacao": codificacoes[nome]}
            for nome, conteudo in sorted(arquivos_origem.items())
        ],
        "arquivos_gerados": [
            {"nome": nome, "sha256": _sha256(conteudo), "linhas": len(tabelas[nome]) - 1}
            for nome, conteudo in gerados.items()
        ],
    }
    texto = json.dumps(metadados, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return {**gerados, "metadados.json": texto.encode("utf-8")}


def _trocar_diretorio(novo: Path, destino: Path) -> None:
    """Põe `novo` no lugar de `destino`; se a troca falhar, devolve o anterior ao lugar."""
    antigo = None
    if destino.exists():
        antigo = Path(tempfile.mkdtemp(dir=destino.parent, prefix=f".antigo-{destino.name}-"))
        antigo.rmdir()
        os.replace(destino, antigo)
    try:
        os.replace(novo, destino)
    except BaseException:
        if antigo is not None:
            os.replace(antigo, destino)
        raise
    if antigo is not None:
        shutil.rmtree(antigo)


def gravar(saida: Path, fontes: Mapping[str, Mapping[str, bytes]], *, limite_bytes: int) -> None:
    """Passo 4: confere o limite de tamanho e troca o diretório de cada fonte inteiro.

    Cada fonte (`cbo/`, `esco/`) é escrita num diretório temporário dentro de `saida` e só
    então troca de lugar com o anterior. Uma falha deixa a cópia anterior intacta, e o
    temporário é apagado. Arquivos de coletas antigas não sobram, porque o diretório inteiro
    é trocado.
    """
    grandes = [
        f"{fonte}/{nome}"
        for fonte, arquivos in fontes.items()
        for nome, conteudo in arquivos.items()
        if len(conteudo) > limite_bytes
    ]
    if grandes:
        raise ErroReferencias(
            f"RN-405: {grandes} passam do limite de {limite_bytes} bytes por arquivo (ADR 0003)"
        )
    saida.mkdir(parents=True, exist_ok=True)
    for fonte, arquivos in sorted(fontes.items()):
        temporario = Path(tempfile.mkdtemp(dir=saida, prefix=f".tmp-{fonte}-"))
        try:
            for nome, conteudo in sorted(arquivos.items()):
                (temporario / nome).write_bytes(conteudo)
            _trocar_diretorio(temporario, saida / fonte)
        finally:
            shutil.rmtree(temporario, ignore_errors=True)


def _normalizar_data(data_coleta: str) -> str:
    if not DATA_ISO.fullmatch(data_coleta):
        raise ErroReferencias(f"RN-405: data de coleta {data_coleta!r} fora do formato AAAA-MM-DD")
    try:
        return date.fromisoformat(data_coleta).isoformat()
    except ValueError as erro:
        raise ErroReferencias(f"RN-405: data de coleta {data_coleta!r} inválida") from erro


def _origem_cbo(cbo_origem: str | Path) -> str:
    """URL usada, ou a página oficial com a nota de arquivos locais (sem caminho da máquina)."""
    texto = str(cbo_origem)
    if texto.startswith(("http://", "https://")) and not isinstance(cbo_origem, Path):
        return texto
    return f"arquivos locais baixados de {CBO_URL_BASE}"


def gerar_referencias(
    *,
    saida: Path,
    data_coleta: str,
    cbo_origem: str | Path | None = None,
    cbo_versao: str = CBO_VERSAO_PADRAO,
    esco_dir: Path | None = None,
    esco_versao: str | None = None,
    esco_mapeamento: Mapping[str, Any] | None = None,
    limite_bytes: int = LIMITE_BYTES_POR_ARQUIVO,
    obter_url: Obter = _obter_por_http,
) -> dict[str, bytes]:
    """RN-405: obtém, lê, recorta e grava as fontes pedidas. Devolve os arquivos gravados.

    Todas as fontes são processadas e validadas em memória antes de qualquer gravação.
    """
    data_coleta = _normalizar_data(data_coleta)
    fontes: dict[str, dict[str, bytes]] = {}
    if cbo_origem is not None:
        brutos = obter_cbo(cbo_origem, obter_url=obter_url)
        tabelas, codificacoes = recortar_cbo(brutos)
        fontes["cbo"] = _montar_fonte(
            fonte=CBO_FONTE,
            versao=cbo_versao,
            data_coleta=data_coleta,
            origem=_origem_cbo(cbo_origem),
            arquivos_origem=brutos,
            codificacoes=codificacoes,
            tabelas=tabelas,
        )
    if esco_dir is not None:
        if esco_mapeamento is None:
            raise ErroReferencias(
                "RN-405: as colunas do pacote da ESCO ainda não foram confirmadas (ADR 0003); "
                "passe o mapeamento com --esco-mapeamento"
            )
        if not esco_versao:
            raise ErroReferencias("RN-405: informe a versão do pacote da ESCO (--esco-versao)")
        brutos = obter_esco(esco_dir, esco_mapeamento)
        codificacao = str(esco_mapeamento.get("codificacao"))
        fontes["esco"] = _montar_fonte(
            fonte=ESCO_FONTE,
            versao=esco_versao,
            data_coleta=data_coleta,
            origem=f"pacote CSV baixado pelo autor em {ESCO_PAGINA}",
            arquivos_origem=brutos,
            codificacoes=dict.fromkeys(brutos, codificacao),
            tabelas=recortar_esco(brutos, esco_mapeamento),
        )
    if not fontes:
        raise ErroReferencias("RN-405: nenhuma fonte pedida (use --cbo-origem e/ou --esco-dir)")
    gravar(saida, fontes, limite_bytes=limite_bytes)
    return {
        f"{fonte}/{nome}": conteudo
        for fonte, arquivos in fontes.items()
        for nome, conteudo in arquivos.items()
    }


def _argumentos(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gera as cópias locais da CBO e da ESCO em dados/referencias/ (RN-405).",
    )
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO, help="diretório de saída")
    parser.add_argument(
        "--data-coleta",
        default=None,
        help="data do download, AAAA-MM-DD (padrão: hoje, em UTC)",
    )
    parser.add_argument(
        "--cbo-origem",
        default=None,
        help=f"URL base ou diretório com os CSVs da CBO (URL oficial: {CBO_URL_BASE})",
    )
    parser.add_argument("--cbo-versao", default=CBO_VERSAO_PADRAO, help="versão da CBO")
    parser.add_argument(
        "--esco-dir", type=Path, default=None, help="diretório do pacote CSV da ESCO baixado"
    )
    parser.add_argument("--esco-versao", default=None, help="versão do pacote da ESCO")
    parser.add_argument(
        "--esco-mapeamento",
        type=Path,
        default=None,
        help="JSON com separador, codificação, arquivos e colunas do pacote da ESCO",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _argumentos(argv)
    try:
        mapeamento = (
            json.loads(args.esco_mapeamento.read_text(encoding="utf-8"))
            if args.esco_mapeamento
            else None
        )
        gerados = gerar_referencias(
            saida=args.saida,
            data_coleta=args.data_coleta or datetime.now(UTC).date().isoformat(),
            cbo_origem=args.cbo_origem,
            cbo_versao=args.cbo_versao,
            esco_dir=args.esco_dir,
            esco_versao=args.esco_versao,
            esco_mapeamento=mapeamento,
        )
    except (ErroReferencias, ValueError, OSError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    for nome in sorted(gerados):
        print(f"gravado: {args.saida / nome}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
