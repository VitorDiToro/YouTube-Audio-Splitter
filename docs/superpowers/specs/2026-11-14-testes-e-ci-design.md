# Testes automatizados e CI como critério de merge — Design

- **Data:** 2026-11-14
- **Status:** aprovado em conversa; aguardando revisão da spec escrita
- **Subprojeto:** 1 de 5 do plano de melhorias (ver "Contexto")

## Contexto

O YouTube Audio Splitter é um script único (`youtube_audio_splitter.py`) sem testes, sem lint
e sem CI. O plano de melhorias foi decomposto em cinco subprojetos, nesta ordem:

1. **Fundação de testes + CI (este documento)**
2. Correção de bugs conhecidos, cada um com teste de regressão
3. `CONTRIBUTING.md` + templates de issue/PR
4. Revisão da documentação
5. Opcionais: Dependabot, empacotamento (`pyproject`/pipx), releases, features

## Objetivo

Todo PR para `main` só pode ser mergeado se **testes e lint** passarem na CI, em Linux e
Windows, em todas as versões de Python suportadas.

## Decisões tomadas

| Tema | Decisão |
|---|---|
| Checks obrigatórios | pytest + ruff (lint e format check). Sem cobertura mínima. |
| `split_audio` | Testado com FFmpeg real e áudio sintético. Download do YouTube sempre mockado. |
| Matriz | `ubuntu-latest` e `windows-latest` × Python 3.10, 3.11, 3.12, 3.13, 3.14 |
| Bugs conhecidos | Testes do comportamento correto marcados `xfail(strict=True)` |
| Configuração | `pyproject.toml` apenas com config de ferramentas + `requirements-dev.txt`. Sem empacotamento. |

## Fora de escopo

- Corrigir os bugs conhecidos (subprojeto 2), **exceto** o marcador do `audioop-lts`, sem o qual
  a CI não instala em Python 3.10–3.12.
- `CONTRIBUTING.md`, templates, revisão do README além da seção "Development".
- Empacotamento, Dependabot, pre-commit, cobertura mínima, macOS.
- Configurar a regra da `main` no GitHub sem autorização explícita do mantenedor.

## Seção 1 — Suíte de testes e lint

### Arquivos novos

```
pyproject.toml          # somente [tool.ruff] e [tool.pytest.ini_options]
requirements-dev.txt    # -r requirements.txt + pytest + ruff (versões fixadas)
tests/
  conftest.py           # fixtures compartilhadas
  test_sanitize.py      # sanitize_filename
  test_timestamps.py    # parse_timestamp
  test_tracklist.py     # parse_tracklist
  test_runtime.py       # youtube_runtime_options
  test_download.py      # download_audio (yt-dlp mockado)
  test_split.py         # split_audio (FFmpeg real)
  test_cli.py           # main()
```

### Importação

O script permanece na raiz. `pyproject.toml` define `pythonpath = ["."]` e `testpaths = ["tests"]`
para o pytest. Nenhum código de produção muda de lugar.

### Cobertura por módulo de teste

- **`test_sanitize.py`:** remove `<>:"/\|?*`; remove pontos/espaços nas pontas; string vazia
  ou só inválidos vira `Untitled`; preserva Unicode.
- **`test_timestamps.py`:** `MM:SS` e `HH:MM:SS` convertem para ms; espaços nas pontas são
  ignorados; formatos com 1 ou 4 partes levantam `ValueError`.
- **`test_tracklist.py`** (arquivos criados em `tmp_path`): separadores `-`, `–`, `—`, `|`, `:`;
  ignora linhas vazias e comentários `#`; ordena por timestamp; avisa sobre linhas inválidas e
  timestamps duplicados (via `capsys`); arquivo inexistente levanta `FileNotFoundError`;
  arquivo sem faixas válidas levanta `ValueError`; nomes passam por `sanitize_filename`;
  lê UTF-8.
- **`test_runtime.py`** (`find_spec` e `shutil.which` via `monkeypatch`): sem `yt_dlp_ejs` →
  `RuntimeError`; sem Deno nem Node → `RuntimeError`; só Node → só `node` no dict; Deno e Node →
  ambos.
- **`test_download.py`:** fixture substitui `yt_dlp.YoutubeDL` por um falso (context manager)
  que cria `<output_path>.mp3` e registra as opções recebidas. Casos: caminho feliz retorna o
  caminho do `.mp3`; opções incluem `noplaylist`, `preferredquality` e `js_runtimes`;
  temporários antigos (`.mp3`, `.webm`, `.m4a`) são removidos antes; `DownloadError` vira
  `RuntimeError` com a mensagem de ajuda; arquivo ausente após o download levanta
  `FileNotFoundError`. `youtube_runtime_options` é mockado. Todos os caminhos ficam em
  `tmp_path`.
- **`test_split.py`:** fixture de sessão gera ~10 s de senoide com pydub e exporta MP3.
  Casos: nomes `NN - Nome.mp3` no diretório de saída; duração de cada faixa igual à esperada
  com tolerância de 100 ms; última faixa vai até o fim do áudio; faixa que começa após o fim é
  pulada com aviso; diretório de saída aninhado é criado.
- **`test_cli.py`:** `sys.argv` via `monkeypatch`; `download_audio` e `split_audio` mockados.
  Casos: tracklist inválida falha com código 1 **sem** chamar o download; sem `-k` o arquivo
  temporário é apagado; com `-k` é mantido; `-q 192` repassa `quality="192"` e
  `bitrate="192k"`; exceção no download sai com código 1 e mensagem em stderr.

### Bugs conhecidos como `xfail(strict=True)`

Cada teste verifica o comportamento **correto** e traz no `reason` a descrição do bug:

1. Comentário inline (`03:45 - Faixa  # nota`) não deve entrar no nome da faixa.
2. Faixa em `1:23:45` deve ser exibida como `1:23:45` na listagem do `main()`, não `83:45`.
3. `parse_timestamp("0:99")` deve levantar `ValueError`.

Com `strict=True`, quando o subprojeto 2 corrigir um bug, o teste passa a falhar como
`XPASS(strict)` até o `xfail` ser removido.

### FFmpeg ausente

Os testes de `test_split.py` (e a fixture que gera o áudio) **falham** se o FFmpeg não estiver
instalado. Não há skip automático: a ferramenta exige FFmpeg, e um skip silencioso poderia
deixar a CI verde sem testar o corte.

### Rede

Nenhum teste acessa a rede. Todo uso de `yt_dlp.YoutubeDL` é substituído por um falso.

### Lint (ruff)

- `target-version = "py310"`, `line-length = 100`.
- Regras: `E`, `F`, `W`, `I`, `B`, `UP`.
- O PR aplica `ruff check --fix` e `ruff format` no script uma única vez. Mudanças esperadas:
  formatação, ordem de imports, `typing.List`/`Tuple` → `list`/`tuple`, e `raise ... from e`
  em `split_audio` (B904). Nenhuma outra mudança de comportamento.
- Se alguma regra exigir mudança de comportamento além do B904, ela é ignorada na config com
  comentário explicando, e o ajuste vai para o subprojeto 2.

### Mudanças em arquivos existentes

- `.gitignore`: remover a regra `test_*` (que ignoraria `tests/test_*.py`).
- `requirements.txt`: `audioop-lts>=0.2.1; python_version >= "3.13"`.

## Seção 2 — Workflow da CI (`.github/workflows/ci.yml`)

### Gatilhos e permissões

- `pull_request` para `main`, `push` em `main` e `workflow_dispatch`.
- `concurrency` por workflow + ref com `cancel-in-progress: true`.
- `permissions: contents: read`.

### Jobs

| Job | Runner | Passos |
|---|---|---|
| `lint` | `ubuntu-latest`, Python 3.14 | checkout → setup-python (cache pip) → `pip install -r requirements-dev.txt` → `ruff check .` → `ruff format --check .` |
| `test` | matriz `os` × `python-version`, `fail-fast: false` | checkout → setup-python (cache pip) → instalar FFmpeg → `ffmpeg -version` → `pip install -r requirements-dev.txt` → `pytest -ra` |
| `ci-ok` | `ubuntu-latest` | `needs: [lint, test]`, `if: always()`; falha se `needs.lint.result` ou `needs.test.result` for diferente de `success` |

- **`if: always()` no `ci-ok` é obrigatório:** sem ele, uma falha anterior deixa o `ci-ok` como
  *skipped*, e o GitHub considera check obrigatório *skipped* como aprovado.
- **FFmpeg:** `sudo apt-get update && sudo apt-get install -y ffmpeg` no Linux;
  `choco install ffmpeg -y` no Windows. Durante a implementação, verificar se a imagem do runner
  Windows já inclui FFmpeg; se incluir, o passo é condicionado a `ffmpeg` não estar no PATH.
  Nenhuma action de terceiros.
- **Versões das actions:** `actions/checkout` e `actions/setup-python` fixadas na major atual,
  conferida na implementação.
- `cache-dependency-path` cobre `requirements*.txt`. `timeout-minutes: 15` por job.

## Seção 3 — Critério de merge, setup local e entrega

### Regra na `main` (ruleset do GitHub)

- Exigir pull request antes do merge; aprovações obrigatórias: **0** (mantenedor único não
  consegue aprovar o próprio PR).
- Exigir o status check **`ci-ok`**. Não exigir "branch atualizada antes do merge".
- Bloquear force push e exclusão.
- Sem lista de bypass: a regra vale também para o mantenedor.
- **Aplicação:** o passo a passo pela interface do GitHub vai na descrição do PR. Depois que a
  CI rodar uma vez (o check `ci-ok` passa a existir), a regra pode ser aplicada via `gh api`
  somente com autorização explícita do mantenedor naquele momento.

### Setup local

Seção curta "Development" no README:

```bash
python -m venv .venv
# ativar o venv
python -m pip install -r requirements-dev.txt
ruff check .
ruff format .
pytest
```

A seção será movida para `CONTRIBUTING.md` no subprojeto 3.

### Entrega

Um único PR a partir de `claude/project-improvements-786d58`, com commits nesta ordem:

1. `.gitignore` sem `test_*` + marcador do `audioop-lts`.
2. `pyproject.toml` + `requirements-dev.txt` + passada única do ruff no script.
3. Testes.
4. Workflow + seção "Development" no README.

Antes do push: `ruff check .`, `ruff format --check .` e `pytest` passando localmente
(Windows).

## Critérios de pronto

- No PR, os 10 jobs de `test`, o `lint` e o `ci-ok` terminam em `success`.
- O resumo do pytest mostra exatamente 3 `xfailed` e nenhum `xpassed`.
- Nenhum teste faz acesso à rede.
- O comportamento do script é idêntico ao anterior, exceto o encadeamento `raise ... from e`.
- Descrição do PR contém o passo a passo do ruleset da `main`.
