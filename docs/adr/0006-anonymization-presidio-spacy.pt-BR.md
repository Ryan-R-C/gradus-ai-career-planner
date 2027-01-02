# ADR 0006 — Anonimização com Presidio e spaCy

[English](0006-anonymization-presidio-spacy.md)

- Status: proposta. Vale com o merge deste ADR.
- Data: 31/12/2026
- Tarefa: 04.7 (`docs/plan/stage-04-reading-and-anonymization.md`)

## Contexto

A RN-204 diz que nenhum texto do currículo chega ao LLM sem passar por um anonimizador que roda no
código, com padrões e reconhecimento de entidades e sem LLM. A RN-205 diz que, se ele falhar, nada
é enviado. O ADR 0001 escolheu Presidio com spaCy (pt e en) e reconhecedores próprios. A etapa 4,
decisões 6 a 9, acrescenta: um motor para cada idioma detectado, URL e email substituídos
primeiro, o trecho mais longo vence na sobreposição, uma verificação final da saída por expressão
regular, e a mesma entrada dá sempre a mesma saída. Este ADR registra como a tarefa 04.7 os instala
e usa. A seção de riscos da etapa diz que os modelos do spaCy não vêm do PyPI, então a instalação
deles tem de ser travada como qualquer outra dependência.

## Decisão

### Pacotes

- `presidio-analyzer` 2.2.366 e `spacy` 3.8.21, do PyPI, travados em `backend/uv.lock`.
- `presidio-anonymizer` foi aprovado e **não** foi instalado: a substituição tem umas quinze
  linhas no adaptador, e a resolução de conflitos dele mantém o trecho de maior pontuação, enquanto
  a decisão 7 mantém o mais longo. Sem ele, `cryptography`, `cffi` e `pycparser` ficam fora do
  lock.
- Dependências transitivas que merecem nota: `numpy`, `thinc`, `blis`, `srsly`, `weasel` (com
  `httpx2`, `typer`, `smart-open` e `cloudpathlib`), `requests`, `jinja2`, `setuptools`; do
  Presidio, `phonenumbers`, `regex` e `tldextract`. Nenhuma é usada diretamente.

### Modelos

| Idioma | Modelo | Versão | Tamanho do download | Pipeline | Rótulo de pessoa |
| --- | --- | --- | --- | --- | --- |
| pt | `pt_core_news_sm` | 3.8.0 | 12 MB (wheel de 12.985.007 bytes) | tok2vec, morphologizer, parser, lemmatizer, attribute_ruler, ner; sem vetores de palavras | `PER` (rótulos LOC, MISC, ORG, PER) |
| en | `en_core_web_sm` | 3.8.0 | 12 MB (wheel de 12.806.118 bytes) | tok2vec, tagger, parser, attribute_ruler, lemmatizer, ner; sem vetores de palavras | `PERSON` (18 rótulos do OntoNotes) |

- **De onde vêm os números.** As páginas <https://spacy.io/models/pt> e
  <https://spacy.io/models/en> listam os pipelines `sm`, `md` e `lg` dos dois idiomas (e `trf`
  para inglês), mas não carregaram os detalhes em 31/12/2026 ("Unable to load model details from
  GitHub"). Elas apontam para os releases de `explosion/spacy-models`, então a versão, o tamanho,
  os rótulos, o pipeline, as pontuações e a licença acima vêm dos arquivos que a página lê:
  `compatibility.json` (spaCy 3.8 → modelos 3.8.0) e `meta/<modelo>-3.8.0.json` nesse
  repositório. pt: CC BY-SA 4.0, treinado em UD Portuguese Bosque v2.8 e WikiNER, F de entidades
  0,881. en: MIT, treinado em OntoNotes 5, F de entidades 0,843 (PERSON 0,880).
- **Por que `sm`.** O plano pede os modelos pequenos, salvo motivo em contrário, e a medição desta
  tarefa não mostrou o `md` melhor. O `md` tem 40 MB (pt) e 31 MB (en), vetores de palavras, e
  numa execução local ocupou cerca de 250 MiB a mais de memória por idioma que o `sm`. Em 100
  currículos sintéticos por idioma (o formato dos testes; gerador da tarefa 03.1): com `sm`, uma
  parte do nome sobrou em 2 currículos pt e em 15 en, e nenhuma empresa, cidade, cargo ou data se
  perdeu; com `md`, 0 pt e 9 en, mas um dos trechos que devem ficar se perdeu em todos os 100
  currículos pt. O `lg` (541 MB para pt) não foi considerado. O nome aprendido do currículo
  (tarefa 04.12) e a métrica com bloqueio (tarefas 04.15 e 04.16) são as mitigações que a etapa 4
  já prevê; a escolha pode ser revista com a métrica, num novo ADR.
- **Instalação.** Cada modelo é uma dependência de `backend/pyproject.toml` fixada em `==3.8.0`,
  com uma URL em `[tool.uv.sources]` para o wheel nos releases do GitHub de
  `explosion/spacy-models` (`.../releases/download/<modelo>-3.8.0/<modelo>-3.8.0-py3-none-any.whl`).
  O `uv.lock` registra a URL e o sha256, então `uv sync --locked` instala os mesmos bytes, do
  zero, em qualquer máquina e na CI. Os modelos declaram `spacy>=3.8.0,<3.9.0`, o que mantém o
  spaCy na 3.8. Atualizar um modelo é trocar a URL e a versão fixada e rodar `uv lock`.
- **Nunca em tempo de execução.** O motor spaCy do Presidio baixa um modelo que falta. O adaptador
  troca esse carregador por um que só chama `spacy.load` num pacote instalado; modelo ausente é
  `AnonymizationFailure` (RN-205), sem rede nem disco.

### Uso (`backend/src/gradus/adapters/anonymization/presidio_anonymizer.py`)

- **Motor por idioma.** Um `AnalyzerEngine` do Presidio para cada modelo do spaCy, construído no
  primeiro texto daquele idioma, uma vez por processo, sob um lock; uma carga que falha não fica
  em cache. Medido no contêiner de desenvolvimento: importar Presidio e spaCy leva cerca de 1 s e
  100 MiB; construir o motor pt leva cerca de 0,26 s e mais 63 MiB, e o en cerca de 0,30 s e mais
  37 MiB (cerca de 213 MiB de memória residente com os dois, sem o lingua); depois, cerca de 30 ms
  por currículo de 450 caracteres.
- **Duas passadas.** Primeiro URL e email, por expressão regular, inteiros (decisão 7): uma URL
  (com esquema, começando com `www.`, ou na forma `host.tld` seguida de `/`, porta, `?` ou `#`;
  ver `links.py`) vira `[LINK_n]` com a numeração da sessão (a URL que o
  contexto já tem mantém o número), um email vira `[EMAIL]`; na sobreposição, o trecho mais longo
  vence. Depois, as entidades de pessoa do spaCy, pelo Presidio, no texto da primeira passada,
  linha a linha: no texto inteiro o modelo junta uma linha com a seguinte ("nome, quebra de linha,
  cidade") numa só pessoa, o que transformou a cidade em `[NOME]` em 62 de 100 currículos
  sintéticos pt. Cada entidade é cortada nos marcadores da primeira passada e vira `[NOME]`; todo
  outro rótulo (organização, lugar, data etc.) é ignorado, porque a RN-204 os mantém.
- **Verificação final** (decisão 8): na saída, independente das passadas e mais ampla que elas:
  qualquer `@` ou `＠` de largura total entre dois caracteres que não são espaço (então
  `nome@localhost` e `nome@[192.168.0.1]` também falham); uma URL com esquema, começando com
  `www.` ou escrita como `host.tld/caminho` (`github.com/nome`, que a primeira passada substitui a
  partir da tarefa 04.10);
  e qualquer sequência de dígitos com espaços, pontos, parênteses, sinais de mais ou hífens entre
  eles, numa linha, com nove dígitos ou mais (um CPF tem 11, um telefone com código do país e DDD
  de 9 a 13; uma sequência mais longa pode esconder um). Períodos, datas e versões ("2019-2022",
  "01/2020 a 03/2023", "Python 3.12.1") têm menos dígitos seguidos, e palavras com pontos
  ("Node.js", "ASP.NET") não casam. Qualquer ocorrência é `AnonymizationFailure`. A partir da
  tarefa 04.8, telefones e documentos são substituídos antes da verificação (abaixo), então ela
  só falha com um que os reconhecedores deixaram passar. Não pego aqui: um número local de 8
  dígitos sem DDD ("9876-5432", substituído pela tarefa 04.8 só depois de uma palavra de
  telefone) e um email por extenso ("nome (at) domínio"). Falsos positivos do lado seguro: nome de tecnologia seguido de
  barra ("Node.js/React"), um identificador entre parênteses ("(@nome)") e identificadores longos
  como um ORCID.
- **Documentos e telefones** (tarefa 04.8; `recognizers.py`). Entre a passada de URL e email e
  a de nome (decisão 7), reconhecedores próprios do Gradus, guardados no registro do motor ao
  lado do spaCy e chamados diretamente (não precisam de uma passada do spaCy): CPF, RG e telefone
  pelo formato, e CNH, passaporte e registro profissional só depois de uma palavra que os nomeia.
  Uma palavra antes de um CPF, RG ou telefone só aumenta a pontuação, que decide entre dois
  reconhecedores no mesmo trecho; os dígitos verificadores do CPF só aumentam a pontuação de 11
  dígitos soltos (um CPF digitado errado continua sendo dado pessoal). O registro profissional
  não tem lista de conselhos (a RN-204 não nomeia nenhum): é reconhecido depois de uma palavra de
  registro ("registro" ou "registration" sozinhos inclusive) ou de um token "SIGLA-UF",
  "SIGLA/UF", "SIGLA UF" ou "SIGLA NN/", e só o número vira `[DOCUMENTO]`; um ano sozinho ou um
  intervalo de anos depois deles não é registro. A palavra de contexto pode estar na linha antes
  do número, só com espaços entre eles; "mobile" e "cell" só contam com dois-pontos ou sinal de
  número depois, porque também são palavras de tecnologia. Períodos (dois anos com qualquer
  separador), um DDD seguido de um intervalo de anos e números de 8 dígitos sem palavra de
  telefone ficam, então os números da experiência permanecem.
- **Endereço, data de nascimento e idade** (tarefa 04.9; `AddressRecognizer` e
  `BirthRecognizer` em `recognizers.py`, na mesma passada e com a mesma regra de sobreposição de
  documentos e telefones). Logradouro, número e CEP viram `[ENDERECO]`: um logradouro precisa do
  tipo antes do nome ("Rua", "Av.", "Travessa", "Alameda", "Rodovia", "Estrada", "Praça"... com
  inicial maiúscula ou todo em maiúsculas, já que "rua" é palavra comum; "R", "Al", "Tv", "Trav"
  sem ponto só antes de um nome com inicial maiúscula) ou de um sufixo em inglês depois
  ("Street", "Ave", "Road", "Lane", "Drive", "Way"...), e de um número ("123", "12A", "1.234") ou
  "s/n" seguido de um separador ou do fim da linha (então "Av. Brasil, 500 leitos" fica). O nome
  pode continuar na linha seguinte depois de um conector ("Rua das\nFlores") e o número pode
  estar na linha seguinte; "123, Rua das Flores" vale no começo de uma linha ou item. Depois de
  um rótulo de endereço ("Endereço", "Residência", "Endereço residencial", "Address", "Home
  address"), até a próxima linha não vazia, o tipo pode estar em qualquer caixa e sem ponto e um
  hífen pode separar o número. Um número com forma de ano sozinho precisa de outro sinal de
  endereço (rótulo, complemento, "nº", UF ou CEP na linha), então "Projeto Rua Segura, 2019" e
  "Saks Fifth Avenue, 2019" ficam. O complemento depois do número ("apto 12", "bloco B", "casa
  2", "12º andar", "Apt 4B", "Suite 210") vai junto. **O bairro fica**, como a cidade e o
  estado: a RN-204 lista só logradouro, número e CEP, e trocar mais seria uma regra nossa. O CEP
  é reconhecido pelo formato 5-3 ("01310-100", "01.310-100"), em qualquer formato depois de
  "CEP", "código postal", "postal code" ou "ZIP", como oito dígitos soltos numa linha com
  logradouro ou UF ("Campinas/SP - 01310100", "São Paulo, SP, 01310100"), como ZIP americano
  depois de ", XX" (ganha de um telefone do mesmo formato pela pontuação) e como "PO Box" ou
  "Caixa Postal" com o número. Data de nascimento e idade viram `[NASCIMENTO]` só por contexto:
  uma data completa (numérica, com ou sem espaços em volta dos separadores, ISO, "12-mar-1990",
  "12 de março de 1990", "March 12, 1990") depois de uma palavra de nascimento ("nascimento",
  "nascido/a em", "DN", "born", "date of birth", "birth year", "DOB"...) na mesma linha, a até
  40 caracteres não brancos e sem dígito no meio, ou na linha não vazia anterior; a primeira
  data completa de um bloco de dados pessoais ("Dados pessoais", "Informações pessoais",
  "Personal information", "Personal details") até o próximo título de seção; mês e ano, oito
  dígitos ("DN 12031990") ou um ano sozinho logo depois da palavra ou depois de um lugar ("Born:
  Campinas, Brazil, 1990"). A idade: com as próprias palavras ("32 anos de idade", "32 years
  old"); depois de um rótulo de idade, mas não numa faixa ("Faixa de idade: 25 a 35 anos" fica);
  dita de si mesmo no fim de uma frase ou item ("tenho 32 anos."); entre parênteses depois da
  data de nascimento; como item inteiro de uma linha ("Campinas, 32 anos") a partir de 14
  (escolha técnica: abaixo disso o item é uma duração, "Rua do Hospital, 2 anos"); e como número
  solto numa lista com palavra de nacionalidade ou estado civil ("32, Brazilian, married"). Essas
  palavras são só contexto e ficam (retirá-las é a #116). Os rótulos ficam. "5 anos de
  experiência", "há 3 anos", "5 years of experience" e as datas de experiência e formação ficam
  (RN-210: a idade é retirada, nunca usada). A verificação final não muda (a decisão 8 cobre só
  email, URL, CPF e telefone), então para endereço, CEP, data de nascimento e idade os
  reconhecedores são a única camada.
- **Limites de endereço e nascimento** (o que os reconhecedores ainda deixam passar). (1) Um
  logradouro em minúsculas sem rótulo de endereço ("rua das flores, 12", "123 maple street"),
  um logradouro com complemento mas sem número ("Rua A, casa 3"), um número escrito por extenso
  ("One Maple Street") e um logradouro sem tipo nem sufixo ("123 Main"). (2) Um logradouro cujo
  número é um ano sozinho sem outro sinal de endereço na linha ("Rua das Acácias, 2015"). (3)
  Oito dígitos soltos sem logradouro, UF ou palavra de CEP na linha. (4) Uma data completa sem
  palavra de nascimento fora de um bloco de dados pessoais ("12/03/1990" sozinha no cabeçalho).
  (5) Uma idade por extenso ("Idade: trinta e dois anos") e um item "N anos" abaixo de 14 sem
  palavra de nacionalidade ou estado civil. Do lado seguro, um tipo ou sufixo de logradouro com
  nome e número seguido de separador ainda é tomado como endereço quando não é, e um item
  inteiro "N anos" a partir de 14 (uma duração de 15 anos) é tomado como idade.
- **Unicode.** Os reconhecedores e a verificação final rodam numa cópia normalizada do texto,
  um caractere por um caractere para os deslocamentos valerem: travessões e hifens Unicode
  (U+2010 a U+2015, U+2212) viram "-", espaços Unicode (U+00A0, U+2009, U+202F e os outros
  espaços tipográficos) viram " ", formas de largura total viram o caractere ASCII e qualquer
  outro dígito decimal vira o dígito ASCII.
- **Limites de documentos e telefones.** (1) Uma sigla de conselho seguida direto do número, sem
  UF nem região ("XXX 123456", "XXX 123.456"), não é reconhecida: é a questão de regra #134; um
  teste espera por ela, pulado. A verificação final só a recusa a partir de nove dígitos.
  (2) Telefones sem código do país fora dos formatos brasileiros, como números dos EUA, não são
  reconhecidos: um de 10 dígitos ("(555) 010-1234") é recusado pela verificação final, um de 7
  dígitos ("555-0101") passa. O escopo é números brasileiros e números escritos com "+" e código
  do país. (3) O `pt_core_news_sm` marca uma sigla de conselho sozinha na linha ("COREN-SP") como
  pessoa, como os cargos da issue #131 (teste marcado `xfail` estrito). (4) Vírgulas, barras e
  sublinhados não são separadores de uma sequência de dígitos na verificação final, então
  valores ("R$ 1.200.000,00"), números de lei ("13.709/2018") e normas passam; um padrão à parte
  no formato de CPF ("123,456,789-09", "123/456/789-09", "123_456_789_09") continua falhando. Do
  lado seguro, um endereço IP (pontos) continua falhando.
- **Sem logs, sem disco.** O realçador de contexto do Presidio, que registra em DEBUG as palavras
  em volta de uma entidade, é trocado por um que não muda nada; o reconhecedor de email do
  Presidio, que usa `tldextract` (que pode buscar uma lista de sufixos na rede e guardá-la em
  disco), não é usado; o rastreador de decisões fica desligado. Testes com caplog em DEBUG e com
  uma guarda em `open` conferem isso.
- **Determinismo** (decisão 9): o spaCy na CPU dá as mesmas entidades para o mesmo texto, e as
  substituições seguem uma ordem fixa.

### O nome da pessoa em qualquer lugar do texto (tarefa 04.12, `name.py`)

- **Aprendido no cabeçalho.** Antes das passadas 1 a 3, o nome é aprendido nas linhas antes do
  primeiro título de seção (no máximo 8 linhas não vazias). Cada linha perde um rótulo inicial
  ("Nome:", "Nome completo:", "Name:", "Full name:") e é cortada em colunas (um tab ou três
  espaços ou mais); duas linhas curtas seguidas de palavras de nome no mesmo estilo, uma delas com
  uma só palavra, também são lidas juntas ("SÉRGIO" / "GONÇALVES ASSUNÇÃO"). Um candidato é uma
  unidade com forma de nome (duas a seis palavras com inicial maiúscula ou todas em maiúsculas,
  sem dígitos) ou uma entidade de pessoa do spaCy nela (palavras em maiúsculas também são lidas
  com iniciais maiúsculas, porque os modelos pequenos deixam passar nomes em maiúsculas). Uma
  unidade com título de documento ("Currículo"), título de seção ou palavra de cargo (uma lista
  fixa de radicais: "engenheir", "developer"...) nunca é candidata. O e-mail desempata: o
  primeiro candidato que a parte local de um e-mail confirma (uma parte de três letras ou mais
  dentro dela, ignorando maiúsculas e acentos) é o nome. Sem e-mail que confirme ("contato@..."
  ou nenhum), o nome é a união das unidades com forma de nome que uma entidade de pessoa cobre ou,
  se o spaCy não cobre nenhuma, de todas as unidades com forma de nome (trocar demais é o lado
  seguro; a primeira parte da primeira unidade continua sendo o primeiro nome); sem nenhuma das
  duas, a primeira entidade de pessoa com duas partes ou mais. Um nome precisa de duas partes ou
  mais, então uma palavra sozinha que o spaCy toma por pessoa ("CPF") nunca é aprendida.
  Partículas ("de", "da", "dos") não são partes do nome; um sufixo ("Neto", "Filho", "Júnior") é
  parte só quando é a única outra palavra ("Caio Neto"). Quando o contexto já tem partes do nome
  (uma mensagem, RN-207), elas são usadas e nada é aprendido.
- **Substituído em todo o texto** (resposta do autor à Q-04-2, opção (c), issue #5), depois da
  passada 2 e antes da passada do spaCy, numa cópia normalizada (NFKD, então letras de largura
  total e ligaduras; minúsculas; sem acentos, inclusive decompostos; espaços Unicode, apóstrofos e
  traços em ASCII): duas ou mais partes seguidas, com partículas entre elas, também quebradas em
  duas linhas (o pedaço de cada linha vira seu próprio marcador, então as quebras de linha
  ficam); o primeiro nome sozinho, e cada metade de um primeiro nome com hífen; a forma invertida
  das citações ("ASSUNÇÃO, S. G.", "Assunção, Sérgio Gonçalves") quando as iniciais são as das
  partes; handles e formas coladas derivadas das partes ("@joaoaraujo", "JoaoDeAraujo",
  "joao.araujo", "jaraujo", com "@" opcional e dígitos no fim). Outra parte sozinha fica com o
  spaCy (um sobrenome que também é cidade fica, a menos que o spaCy marque pessoa). Um possessivo
  inglês fica depois do marcador ("[NOME]'s"). Toda entidade de pessoa que o spaCy reconhece,
  inclusive de terceiros, vira `[NOME]` (Q-04-1, opção (b)); as partes do nome no contexto são só
  as da própria pessoa.
- **Rede de segurança na verificação final:** se o primeiro nome aprendido, uma sequência de
  partes, uma citação invertida ou uma forma colada sobra na saída (fora dos marcadores), a
  anonimização falha (RN-205). Uma parte isolada não conta (Q-04-2, opção (c)).
- **Medido** em 100 currículos sintéticos por idioma (o formato dos testes): nenhuma parte do nome
  sobrou em pt ou en (antes: 2 pt e 15 en), e nenhuma empresa, cidade, cargo ou data se perdeu.
- **Limites.** Um primeiro nome que também é palavra comum ("Grace", "Miles") é substituído onde a
  palavra aparecer, como a opção (c) pede. Um cabeçalho só com o primeiro nome não é aprendido
  (mínimo de duas partes). Iniciais antes de um sobrenome ("F. de Tal") ficam com o spaCy. Sem
  e-mail que confirme nem entidade de pessoa, toda linha do cabeçalho com forma de nome é
  aprendida, então uma linha de cidade com iniciais maiúsculas e sem vírgula ("Belo Horizonte")
  pode virar parte do nome. Um cargo que o spaCy marca como pessoa ainda é trocado pela passada 3
  (#131), embora nunca seja aprendido. Um nome de pessoa dentro do nome de uma instituição só é
  substituído se o spaCy marcar pessoa ali; o `pt_core_news_sm` marca "Escola Estadual" seguido de
  um nome como lugar (teste marcado `xfail` estrito; tarefa de continuação 04.18). Uma mensagem
  anonimizada com contexto vazio pode aprender um nome nas primeiras linhas, então a tarefa 04.14
  sempre passa o contexto do currículo e nunca adota as partes do nome de uma mensagem.

### Para as próximas tarefas

Os links estão feitos (tarefa 04.10, `links.py`): uma URL com esquema, começando com `www.` ou
escrita como `host.tld` seguido de caminho, consulta, fragmento ou porta (rótulos com acentos e
`_` incluídos; a verificação final usa a mesma forma; um domínio sozinho espera a #133) vira
`[LINK_n]`, numerada em ordem de aparição e continuando os links do contexto; a mesma URL mantém
o número ignorando só maiúsculas no esquema e no host e uma barra final. O tipo vem do host e de
`data/proof_domains.yaml` (`proof_domains.py`) pela função pura `domain/proofs.classify_url`; a
tabela é preenchida na tarefa 04.11.
Endereço, data de nascimento e idade estão feitos (tarefa 04.9, acima), assim como o nome
aprendido do currículo (tarefa 04.12, acima).

## Consequências

- **O spaCy guarda toda string que viu.** O `StringStore` do vocabulário de cada modelo carregado
  ganha todo token novo de todo texto processado (conferido aqui: um sobrenome sintético está em
  `nlp.vocab.strings` depois de um texto), então os nomes de todo currículo e mensagem ficam na
  memória do processo enquanto o motor viver. Nunca é gravado nem registrado em log, mas é dado
  pessoal em memória além da sessão (RN-803). Próximo passo: reconstruir o motor a cada N textos ou
  depois de algum tempo, com N ou o tempo a escolher com as medições da tarefa 04.16 (tempo de
  carga contra memória); registrado como nota na tarefa 04.15 do plano da etapa 4.
- **Tracebacks guardam o texto.** Os frames de uma `AnonymizationFailure` mantêm o texto bruto nas
  variáveis locais, embora o erro em si não carregue nenhum. O registro de erros da etapa 8 (e
  qualquer rastreador de erros) não pode capturar as variáveis locais do traceback.
- O ambiente do backend cresce cerca de 220 MiB instalados (numpy, blis, spaCy, thinc, setuptools
  e os dois modelos são a maior parte) e o processo cerca de 200 MiB com os dois motores
  carregados.
- A CI e qualquer máquina precisam de acesso a `github.com` (os arquivos dos releases) no primeiro
  `uv sync`; o hash no `uv.lock` garante os bytes.
- Limite conhecido, pergunta para o autor (issue #131): o `pt_core_news_sm` marca como pessoa alguns cargos
  com iniciais maiúsculas numa linha própria ("Desenvolvedora Pleno" nos testes, marcado `xfail`
  estrito), então o cargo vira `[NOME]`, contra a RN-204 ("cargos ficam"). A opção (b) da Q-04-1
  (substituir todo nome de pessoa reconhecido) já aceita perder algum contexto; se essa perda
  também é aceita, ou se precisa de um filtro, cabe ao autor decidir.
- Limite conhecido: o `en_core_web_sm` deixa passar alguns nomes sozinhos numa linha (15 de 100
  currículos sintéticos en mantiveram uma parte do nome). A tarefa 04.12 aprende o nome no
  cabeçalho e o substitui em todo o texto (nenhuma sobrou nos mesmos 100 currículos), e a métrica
  das tarefas 04.15 e 04.16 conta o que sobrar.
