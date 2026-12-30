# ADR 0005 — Cliente HTTP do verificador de links

[English](0005-link-checker-http-client.md)

- Status: proposta. Vale com o merge deste ADR.
- Data: 30/12/2026
- Tarefa: 07.23 (`docs/plan/stage-07-plan.md`)

## Contexto

A RN-607, passo 3, diz que, antes de mostrar um link, o código verifica que a página responde com
sucesso, seguindo redirecionamentos só dentro de domínios permitidos. O verificador de links
(`backend/src/gradus/ports/link_checker.py`) precisa, portanto, de um cliente HTTP. A tarefa 07.23
diz para usar o cliente HTTP da etapa 5, se houver, e senão `urllib.request`, com um ADR.

O backend não tem cliente HTTP entre as dependências (`backend/pyproject.toml` lista só
`pydantic` e `pyyaml` em tempo de execução), e o verificador precisa de muito pouco: um GET por
endereço, com tempo limite, leitura limitada, nenhum redirecionamento automático e verificação de
TLS. Os endereços vêm de resultados de busca, então o cliente nunca pode chegar a um host fora da
lista de domínios permitidos (`data/allowed_domains.yaml`) nem usar um esquema que não seja
`https`.

## Decisão

- **Cliente.** A biblioteca padrão: `urllib.request` para a requisição e `html.parser` para o
  `<title>` e o texto visível. Nenhuma dependência nova.
- **Transporte atrás de um protocolo.** `HttpTransport`
  (`get(url, *, headers, max_bytes, timeout, deadline, monotonic)`) em
  `backend/src/gradus/adapters/web_search/http_checker.py`, injetado no `HttpChecker`.
  `UrllibTransport` é o real; os testes usam um falso e não abrem conexão. O verificador passa o
  próprio relógio monotônico em cada chamada, então o verificador e o transporte nunca medem o
  prazo em relógios diferentes.
- **Opener restrito.** `UrllibTransport` monta o próprio `OpenerDirector` só com os handlers de
  proxy, HTTPS e erro, e um handler de redirecionamento que não segue nada. Não há handler de
  `http`, `ftp`, `file` nem `data`, e o transporte também recusa qualquer URL que não seja
  `https`. O TLS usa `ssl.create_default_context()`, que verifica o certificado e o nome do host.
- **Redirecionamentos um a um.** O verificador segue cada 301, 302, 303, 307 ou 308 por conta
  própria: resolve o `Location` em relação ao endereço atual e o verifica (só `https`, porta
  padrão, sem usuário nem senha, host aceito por `domain_allowed` para a área e o idioma do
  plano) antes de requisitá-lo. O primeiro endereço passa pela mesma verificação.
- **Limites** são argumentos do construtor de `HttpChecker`, com padrões conservadores:
  - `max_redirects = 5`;
  - `max_bytes = 262144`: no máximo 256 KiB lidos por resposta, com `read1` em blocos de até
    16 KiB;
  - `timeout_seconds = 10`: o tempo limite de cada operação de socket, nunca mais do que o que
    resta do total;
  - `total_timeout_seconds = 30`: a verificação inteira, redirecionamentos incluídos, num relógio
    monotônico que os testes substituem. Um prazo vencido dá a recusa `TIMEOUT`.

  Não são parâmetros da seção 13, porque as regras não os citam; se o autor os quiser como
  parâmetros de regra, a regra muda primeiro.
- **O que o prazo total limita.** O verificador olha o prazo antes de cada salto, depois de cada
  resposta e entre os blocos do corpo. O `read1` volta assim que chegam alguns bytes, então um
  servidor que pinga um byte por vez não consegue segurar um bloco aberto: os saltos e a leitura
  do corpo passam do prazo em no máximo `timeout_seconds` por operação. A conexão, o handshake
  TLS e a leitura da linha de status e dos cabeçalhos são limitados só por operação de socket
  (`timeout_seconds` cada, o que um servidor que pinga os cabeçalhos pode repetir). A resolução
  de DNS não é limitada: ela ignora o tempo limite do socket.
- **Requisições.** Um `User-Agent` genérico (`Mozilla/5.0 (compatible; link-checker/1.0)`), sem
  dados da pessoa e sem nome ou endereço do autor; `Accept` para HTML; `Accept-Language` no idioma
  do plano. Nenhum cookie é enviado, nem cabeçalho além desses e dos que o próprio `urllib`
  acrescenta (`Host`, `Connection: close` e `Accept-Encoding: identity`). Atrás de um proxy
  (`HTTPS_PROXY`), uma requisição `CONNECT` ao host e à porta vai antes para o proxy, mais
  `Proxy-Authorization` no `CONNECT` quando a URL do proxy tem credenciais.
- **Resultado.** Só um status 2xx no fim, com `Content-Type` HTML (ou nenhum), dá uma página.
  Qualquer outro desfecho da rede ou da página é uma `Refusal` com um `RefusalReason`, e nada vai
  para o log. Um charset que não é codificação de texto para páginas (`base64`, `zlib`, `idna` e
  semelhantes) volta para UTF-8. Um erro inesperado ao tratar o que a página enviou (busca de
  cabeçalhos, tipo de mídia, decodificação, análise) vira `UNREADABLE_PAGE`, sem a mensagem; um
  erro de programação em qualquer outro ponto (um idioma faltando, um transporte quebrado) ainda
  é lançado. Até a tarefa 07.24 acrescentar as verificações de idioma e de termo-chave, `check`
  recusa toda página com `INCOMPLETE_CHECK`.

## Consequências

- Nenhuma dependência nova para manter atualizada ou revisar. Se uma etapa futura acrescentar um
  cliente HTTP, o verificador pode passar a usá-lo escrevendo outro `HttpTransport`, sem mudar o
  `HttpChecker`.
- O prazo total não é um muro: uma verificação ainda pode durar mais do que
  `total_timeout_seconds` enquanto resolve um nome, conecta, faz o handshake TLS ou lê cabeçalhos
  lentos. Limitar isso também exigiria uma thread ou um processo por requisição, ou outro
  cliente; por ora, o autor decide se isso basta.
- Não há reaproveitamento de conexão nem requisição assíncrona: um link por vez. Basta para
  `MAX_LINKS_PER_TOPIC` links por tópico com o cache da busca (RN-607, passo 6); se a latência
  virar problema, a geração assíncrona da etapa 9 é onde resolver.
- O host é verificado pelo nome contra a lista, não pelo endereço IP. Um domínio listado que
  resolva para um endereço interno ainda seria requisitado; a lista é mantida à mão, com uma
  justificativa por entrada, o que mantém esse risco baixo.
- Páginas que montam o conteúdo só com JavaScript não têm título nem texto no HTML e vão falhar
  na verificação de conteúdo da 07.24, como o plano da etapa já aceita.
