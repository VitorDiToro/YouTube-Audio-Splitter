# Testes automatizados e CI como critério de merge — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar a suíte pytest e o lint com ruff para `youtube_audio_splitter.py`, e um workflow do GitHub Actions cujo job `ci-ok` sirva de check obrigatório para merge na `main`.

**Architecture:** O script continua na raiz e não muda de lugar. Os testes em `tests/` o importam como `yas`, via `pythonpath = ["."]`. O yt-dlp é sempre substituído por fakes, e o corte de áudio usa FFmpeg real com áudio sintético. Um workflow único tem os jobs `lint`, `test` (matriz 2 SOs × 5 Pythons) e o agregador `ci-ok`.

**Tech Stack:** Python 3.10–3.14, pytest 9.2.0, ruff 0.17.8, pydub, FFmpeg, GitHub Actions (`actions/checkout@v7`, `actions/setup-python@v7`).

**Spec:** `docs/superpowers/specs/2026-11-14-testes-e-ci-design.md`

## Global Constraints

- Matriz: `ubuntu-latest`, `windows-latest` × Python `3.10`, `3.11`, `3.12`, `3.13`, `3.14`; `fail-fast: false`.
- Ruff: `target-version = "py310"`, `line-length = 100`, regras `E`, `F`, `W`, `I`, `B`, `UP`.
- Exatamente 3 testes `xfail(strict=True)` (comentário inline, exibição `1:23:45`, `0:99`), e nenhum outro.
- Nenhum teste acessa a rede; todo `yt_dlp.YoutubeDL` é um fake.
- Sem FFmpeg, os testes de split **falham** (não há skip).
- Comportamento do script inalterado, exceto `raise ... from e` em `split_audio` e quebras de string literal feitas só para atender o limite de linha.
- Versões fixadas em `requirements-dev.txt`: `pytest==9.2.0`, `ruff==0.17.8`.
- Workflow: `permissions: contents: read`; `timeout-minutes: 15` por job; nenhuma action de terceiros.
- Mensagens de commit terminam com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Gate falso-positivo:** se um job de `test` falhar, o `ci-ok` precisa terminar *failure*, e não *skipped*. Verificado na Task 7 com um commit temporário quebrado.
2. **Acesso acidental à rede:** um teste que chame `download_audio` sem fake não pode ir ao YouTube. Fixture autouse no `conftest.py` (Task 2) faz `YoutubeDL` falhar alto, e um teste prova isso.
3. **Lixo no diretório do repositório:** os padrões `audio_temp` e `output` gravam no diretório atual. A fixture autouse faz `chdir(tmp_path)` (Task 2), e um teste prova isso.
4. **Encoding no Windows:** tracklists com acentos escritas sem `encoding="utf-8"` quebram no runner Windows (cp1252). O helper `write_tracklist` sempre grava em UTF-8 (Task 2), e um teste com nome acentuado prova isso.
5. **FFmpeg ausente com erro obscuro:** a fixture de áudio falha com mensagem explícita (Task 4).

---

## Estrutura de arquivos

| Arquivo | Responsabilidade |
|---|---|
| `.gitignore` | remove `test_*` |
| `requirements.txt` | marcador `python_version >= "3.13"` no `audioop-lts` |
| `pyproject.toml` (novo) | config do ruff e do pytest; sem empacotamento |
| `requirements-dev.txt` (novo) | `-r requirements.txt` + pytest + ruff fixados |
| `youtube_audio_splitter.py` | só a passada do ruff |
| `tests/conftest.py` | isolamento (chdir, guarda de rede) e `write_tracklist` |
| `tests/test_sanitize.py`, `test_timestamps.py`, `test_tracklist.py` | funções puras |
| `tests/test_runtime.py`, `test_download.py` | integração com yt-dlp via fakes |
| `tests/test_split.py` | corte com FFmpeg real |
| `tests/test_cli.py` | `main()` |
| `.github/workflows/ci.yml` (novo) | lint, matriz de testes, `ci-ok` |
| `README.md` | seção "Development" |

Os testes aqui são de **caracterização**: o código já existe, então cada teste deve passar (ou dar `XFAIL`) logo na primeira execução. Se um teste do comportamento atual falhar, pare: ou o teste está errado ou você achou um bug fora da lista. Nesse caso, reporte; não corrija o script.

---

### Task 1: Dependências, configuração do ruff e do pytest e passada do ruff

**Files:**
- Modify: `.gitignore` (remover a linha `test_*` e o comentário `# Test files` se ficar vazio; manter `*.test.txt`)
- Modify: `requirements.txt:3`
- Create: `pyproject.toml`, `requirements-dev.txt`
- Modify: `youtube_audio_splitter.py` (só ruff)

**Interfaces:**
- Produces: `pytest` configurado com `testpaths = ["tests"]`, `pythonpath = ["."]`, `addopts = "-ra"`, `xfail_strict = true`; ambiente instalável por `python -m pip install -r requirements-dev.txt`.

- [ ] **Step 1: Corrigir `.gitignore` e `requirements.txt`**

`requirements.txt` linha 3 passa a ser exatamente:
```
audioop-lts>=0.2.1; python_version >= "3.13"
```

- [ ] **Step 2: Verificar que arquivos de teste não são mais ignorados**

Run: `git check-ignore -v tests/test_x.py; echo $?`
Expected: nenhuma saída e código `1`.

- [ ] **Step 3: Commit**

```bash
git add .gitignore requirements.txt
git commit -m "build: stop ignoring test files and gate audioop-lts to Python 3.13+"
```

- [ ] **Step 4: Criar `pyproject.toml` e `requirements-dev.txt`**

`pyproject.toml`:
```toml
[tool.ruff]
target-version = "py310"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "W", "I", "B", "UP"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra"
xfail_strict = true
```

`requirements-dev.txt`:
```
-r requirements.txt
pytest==9.2.0
ruff==0.17.8
```

- [ ] **Step 5: Criar o venv e instalar**

Run: `python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt`. No Linux/macOS o caminho é `.venv/bin/python`; nos passos seguintes, use o Python do venv.
Expected: instalação sem erro. O `.venv/` já está no `.gitignore`.

- [ ] **Step 6: Aplicar o ruff**

Run: `ruff check --fix . && ruff format .`, depois `ruff check .`.
Expected: restam no máximo `B904` em `split_audio` e `E501` nas duas strings longas (hoje nas linhas 208 e 225).

- [ ] **Step 7: Resolver o que sobrou à mão**

- `B904`: `raise Exception(f"Failed to load audio file: {str(e)}") from e`.
- `E501`: quebrar a f-string em literais adjacentes, com o texto final idêntico.
- Se surgir qualquer outra regra que exija mudança de comportamento, adicione-a a `ignore` em `[tool.ruff.lint]` com um comentário `# subprojeto 2: <motivo>` e anote no relatório da task.

- [ ] **Step 8: Verificar lint e sintaxe**

Run: `ruff check . && ruff format --check . && python youtube_audio_splitter.py --help`
Expected: ruff sem erros e o `--help` imprimindo o uso, como antes.

- [ ] **Step 9: Commit**

```bash
git add pyproject.toml requirements-dev.txt youtube_audio_splitter.py
git commit -m "build: add ruff and pytest config, apply ruff to the script"
```

---

### Task 2: `conftest.py` e testes das funções puras

**Files:**
- Create: `tests/conftest.py`, `tests/test_sanitize.py`, `tests/test_timestamps.py`, `tests/test_tracklist.py`

**Interfaces:**
- Consumes: config do pytest da Task 1.
- Produces (usados pelas Tasks 3–5):
  - fixture autouse `_isolate(tmp_path, monkeypatch)`: faz `monkeypatch.chdir(tmp_path)` e substitui `yas.yt_dlp.YoutubeDL` por uma classe cujo `__init__` levanta `AssertionError("yt_dlp.YoutubeDL must be faked in tests")`.
  - fixture `write_tracklist(tmp_path) -> Callable[[str, str], Path]`: `write_tracklist(text, name="tracks.txt")` grava `text` em `tmp_path / name` com `encoding="utf-8"` e retorna o `Path`.
  - Todos os testes importam o script como `import youtube_audio_splitter as yas`.

- [ ] **Step 1: Escrever `conftest.py` e os testes de isolamento** (em `test_tracklist.py`, ao final)

```python
def test_tests_run_inside_tmp_path(tmp_path):
    assert Path.cwd() == tmp_path

def test_youtube_dl_is_guarded():
    with pytest.raises(AssertionError, match="must be faked"):
        yas.yt_dlp.YoutubeDL({})
```

- [ ] **Step 2: Escrever `test_sanitize.py`**

| Teste | Entrada | Esperado |
|---|---|---|
| `test_removes_invalid_characters` | `'AC/DC: Back <in> "Black"?\|*'` | `"ACDC Back in Black"` |
| `test_strips_dots_and_spaces` | `"  .Name.  "` | `"Name"` |
| `test_empty_becomes_untitled` | `""` | `"Untitled"` |
| `test_only_invalid_becomes_untitled` | `'...??'` | `"Untitled"` |
| `test_preserves_unicode` | `"Canção Ñandú 東京"` | igual à entrada |

- [ ] **Step 3: Escrever `test_timestamps.py`**

```python
@pytest.mark.parametrize("text, ms", [
    ("0:00", 0), ("03:45", 225_000), ("1:23:45", 5_025_000), (" 2:05 ", 125_000),
])
def test_parses_valid(text, ms): assert yas.parse_timestamp(text) == ms

@pytest.mark.parametrize("text", ["45", "1:2:3:4", "a:bc"])
def test_rejects_invalid(text):
    with pytest.raises(ValueError): yas.parse_timestamp(text)

@pytest.mark.xfail(reason="bug conhecido: minutos/segundos >= 60 são aceitos (0:99)")
def test_rejects_out_of_range_seconds():
    with pytest.raises(ValueError): yas.parse_timestamp("0:99")
```

- [ ] **Step 4: Escrever `test_tracklist.py`** (sempre usando `write_tracklist`)

| Teste | Conteúdo / ação | Assert |
|---|---|---|
| `test_supported_separators` | `0:00 - A`, `1:00 – B`, `2:00 — C`, `3:00 \| D`, `4:00 : E` | nomes `["A","B","C","D","E"]`, ms `[0,60000,120000,180000,240000]` |
| `test_skips_blank_and_comment_lines` | `# c`, linha vazia, `0:00 - A` | `[(0, "A")]` |
| `test_sorts_by_timestamp` | `2:00 - B` antes de `0:00 - A` | ordem `A`, `B` |
| `test_warns_on_invalid_line` | `0:00 - A`, `lixo` | resultado `[(0,"A")]`; stdout contém `"Invalid format on line 2"` |
| `test_warns_on_duplicate_timestamp` | `1:00 - A`, `1:00 - B` | stdout contém `"Duplicate timestamp at 60s"` |
| `test_missing_file` | caminho inexistente | `FileNotFoundError` |
| `test_no_valid_tracks` | só comentários | `ValueError` com `"No valid tracks"` |
| `test_names_are_sanitized` | `0:00 - AC/DC: Live?` | nome `"ACDC Live"` |
| `test_reads_utf8_names` | `0:00 - Canção do Mar` | nome `"Canção do Mar"` |
| `test_inline_comment_is_not_part_of_name` (**xfail**, reason `"bug conhecido: comentário inline (#) entra no nome da faixa"`) | `03:45 - Faixa  # nota` | `[(225000, "Faixa")]` |

- [ ] **Step 5: Rodar**

Run: `pytest -q`
Expected: tudo passa; `2 xfailed`; nenhum `xpassed`.

- [ ] **Step 6: Commit**

```bash
git add tests/
git commit -m "test: cover sanitize, timestamp and tracklist parsing"
```

---

### Task 3: Testes do runtime JS e do download (yt-dlp falso)

**Files:**
- Create: `tests/test_runtime.py`, `tests/test_download.py`

**Interfaces:**
- Consumes: `_isolate` (Task 2).
- Produces: nada usado por outras tasks.

- [ ] **Step 1: Escrever `test_runtime.py`**

Faça `monkeypatch.setattr(yas, "find_spec", ...)`, porque o nome foi importado direto no módulo, e `monkeypatch.setattr(yas.shutil, "which", ...)`, com um `which` falso que consulta um dict `{name: path}`.

| Teste | `find_spec` | executáveis | Esperado |
|---|---|---|---|
| `test_missing_ejs_raises` | `None` | todos | `RuntimeError` com `"yt-dlp[default]"` |
| `test_no_runtime_raises` | objeto | nenhum | `RuntimeError` com `"Deno"` |
| `test_node_only` | objeto | `node` | `{"js_runtimes": {"node": {"path": "/bin/node"}}}` |
| `test_deno_and_node` | objeto | ambos | as chaves `{"deno", "node"}` |

- [ ] **Step 2: Escrever `test_download.py`**

Fake local ao arquivo: a classe `FakeYDL` recebe `opts` no `__init__` e os guarda em `FakeYDL.instances`. Ela suporta `with`, e `extract_info(url, download)` faz três coisas:

- se `FakeYDL.error` estiver definido, levanta esse erro;
- se `FakeYDL.create_file` for verdadeiro (o padrão), cria `opts["outtmpl"].replace("%(ext)s", "mp3")` com alguns bytes;
- retorna `{"title": "Fake"}`.

Uma fixture `fake_ydl(monkeypatch)` reseta o estado, aplica `monkeypatch.setattr(yas.yt_dlp, "YoutubeDL", FakeYDL)` e `monkeypatch.setattr(yas, "youtube_runtime_options", lambda: {"js_runtimes": {"node": {"path": "node"}}})`. Use sempre `base = str(tmp_path / "audio_temp")`.

| Teste | Assert |
|---|---|
| `test_returns_mp3_path` | `download_audio("u", output_path=base) == base + ".mp3"` e o arquivo existe |
| `test_passes_expected_options` | com `quality="192"`: `opts["noplaylist"] is True`, `opts["postprocessors"][0]["preferredquality"] == "192"`, `"node" in opts["js_runtimes"]` |
| `test_removes_stale_temp_files` | criar `base+".webm"` e `base+".m4a"` antes; depois nenhum dos dois existe |
| `test_download_error_becomes_runtime_error` | `error = yt_dlp.utils.DownloadError("boom")`; `RuntimeError` com `"Failed to download audio"` e `"yt-dlp[default]"`; `__cause__` é o `DownloadError` |
| `test_missing_file_after_download` | `create_file = False`; `FileNotFoundError` |

- [ ] **Step 3: Rodar**

Run: `pytest -q tests/test_runtime.py tests/test_download.py`
Expected: tudo passa.

- [ ] **Step 4: Commit**

```bash
git add tests/test_runtime.py tests/test_download.py
git commit -m "test: cover JS runtime detection and download with a fake yt-dlp"
```

---

### Task 4: Testes do `split_audio` com FFmpeg real

**Files:**
- Create: `tests/test_split.py`

**Interfaces:**
- Consumes: `_isolate` (Task 2).
- Produces: fixture de sessão `sine_mp3(tmp_path_factory) -> Path`, local a este arquivo.

- [ ] **Step 1: Escrever a fixture**

A fixture começa com `assert shutil.which("ffmpeg"), "FFmpeg não encontrado no PATH: os testes de split exigem FFmpeg (veja README)"`. Em seguida, `Sine(440).to_audio_segment(duration=10_000).export(path, format="mp3", bitrate="128k")` e retorna o `path`.

- [ ] **Step 2: Escrever os testes**

Em todos, `out = tmp_path / "out" / "nested"`, `bitrate="128k"`, e as durações são lidas com `len(AudioSegment.from_mp3(...))`. `total = len(AudioSegment.from_mp3(sine_mp3))`.

| Teste | Faixas | Assert |
|---|---|---|
| `test_creates_numbered_files` | `[(0,"A"),(3000,"B"),(7000,"C")]` | `sorted(os.listdir(out)) == ["01 - A.mp3","02 - B.mp3","03 - C.mp3"]` (cobre também a criação do diretório aninhado) |
| `test_track_durations` | idem | durações dentro de ±100 ms de `[3000, 4000, total - 7000]` |
| `test_skips_track_past_end` | `[(0,"A"),(20000,"Late")]` | só `01 - A.mp3` existe; stdout contém `"exceeds audio duration"` e `"1/2 tracks saved"` |

- [ ] **Step 3: Rodar**

Run: `pytest -q tests/test_split.py`
Expected: 3 passed.

- [ ] **Step 4: Conferir a mensagem sem FFmpeg**

Run (PowerShell): `$env:PATH = ($env:PATH -split ';' | ? { $_ -notmatch 'ffmpeg' }) -join ';'; pytest -q tests/test_split.py`
Expected: erro na fixture com `"FFmpeg não encontrado no PATH"`. A alteração do PATH vale só para essa execução: não deixe no shell.

- [ ] **Step 5: Commit**

```bash
git add tests/test_split.py
git commit -m "test: cover audio splitting with real FFmpeg and synthetic audio"
```

---

### Task 5: Testes do `main()`

**Files:**
- Create: `tests/test_cli.py`

**Interfaces:**
- Consumes: `_isolate`, `write_tracklist` (Task 2).

- [ ] **Step 1: Escrever as fixtures locais**

Fixture `fakes(monkeypatch, tmp_path)` com dois falsos:

- **`download_audio`:** registra `args`/`kwargs`, cria `tmp_path / "audio_temp.mp3"` e retorna o caminho em `str`. Se `fakes.download_error` estiver definido, levanta esse erro.
- **`split_audio`:** só registra `args`/`kwargs`.

Também há um helper `run(*argv)` que faz `monkeypatch.setattr(sys, "argv", ["prog", *argv])` e chama `yas.main()`.

- [ ] **Step 2: Escrever os testes** (tracklist padrão: `0:00 - A\n1:00 - B`)

| Teste | Argumentos / ação | Assert |
|---|---|---|
| `test_invalid_tracklist_exits_before_download` | tracklist só com comentários | `SystemExit` com `code == 1`; download não chamado; stderr contém `"Error"` |
| `test_removes_temp_file_by_default` | `"u", tl` | `audio_temp.mp3` não existe |
| `test_keep_original_flag` | `"u", tl, "-k"` | `audio_temp.mp3` existe |
| `test_quality_is_forwarded` | `"u", tl, "-q", "192"` | download `kwargs["quality"] == "192"`; split `kwargs["bitrate"] == "192k"` |
| `test_download_failure_exits_1` | `download_error = RuntimeError("boom")` | `SystemExit` com `code == 1`; stderr contém `"boom"` |
| `test_lists_hour_long_timestamps` (**xfail**, reason `"bug conhecido: 1:23:45 é exibido como 83:45"`) | tracklist `1:23:45 - Long` | stdout contém `"1:23:45 - Long"` |

- [ ] **Step 3: Rodar a suíte completa**

Run: `pytest -q`
Expected: tudo passa; exatamente `3 xfailed`; nenhum `xpassed`; `git status --short` não mostra arquivos novos fora de `tests/`.

- [ ] **Step 4: Commit**

```bash
git add tests/test_cli.py
git commit -m "test: cover CLI flow, flags and exit codes"
```

---

### Task 6: Workflow da CI e seção "Development"

**Files:**
- Create: `.github/workflows/ci.yml`
- Modify: `README.md` (nova seção `## 🧑‍💻 Development` logo antes de `## 🤝 Contributing`)

**Interfaces:**
- Produces: o check `ci-ok`, nome que a regra da `main` vai exigir.

- [ ] **Step 1: Escrever `ci.yml`**

Requisitos (os valores são da spec):
- `name: CI`; gatilhos: `pull_request` (branches `[main]`), `push` (branches `[main]`), `workflow_dispatch`.
- `concurrency: { group: ${{ github.workflow }}-${{ github.ref }}, cancel-in-progress: true }`.
- `permissions: contents: read`.
- O `setup-python@v7` de todos os jobs usa `cache: pip` e `cache-dependency-path: requirements*.txt`; todos os jobs têm `timeout-minutes: 15`.
- **`lint`** (`ubuntu-latest`, Python `3.14`):
  1. `checkout@v7`
  2. setup
  3. `python -m pip install -r requirements-dev.txt`
  4. `ruff check .`
  5. `ruff format --check .`
- **`test`** (matriz da seção Global Constraints):
  1. checkout e setup com `${{ matrix.python-version }}`
  2. FFmpeg no Linux (`if: runner.os == 'Linux'`): `sudo apt-get update && sudo apt-get install -y ffmpeg`
  3. FFmpeg no Windows (`if: runner.os == 'Windows'`, `shell: pwsh`): `if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { choco install ffmpeg -y --no-progress }`
  4. `ffmpeg -version`
  5. pip install
  6. `pytest`
- **`ci-ok`** (`ubuntu-latest`, `needs: [lint, test]`, `if: always()`): um único passo:

```yaml
      - name: Require all jobs to succeed
        run: |
          echo "lint=${{ needs.lint.result }} test=${{ needs.test.result }}"
          test "${{ needs.lint.result }}" = success
          test "${{ needs.test.result }}" = success
```

- [ ] **Step 2: Validar o YAML localmente**

Run: `python -c "import yaml,sys; d=yaml.safe_load(open('.github/workflows/ci.yml')); print(sorted(d['jobs']))"`. Se `yaml` não existir no venv, use `pip install pyyaml` temporariamente, fora do `requirements-dev.txt`.
Expected: `['ci-ok', 'lint', 'test']`.

- [ ] **Step 3: Escrever a seção "Development" no README**

Ela contém o bloco de comandos da spec (venv, `pip install -r requirements-dev.txt`, `ruff check .`, `ruff format .`, `pytest`), mais duas frases: o FFmpeg precisa estar no PATH para os testes, e a CI exige `lint` e `test` verdes para o merge.

- [ ] **Step 4: Verificação local completa**

Run: `ruff check . && ruff format --check . && pytest -q`
Expected: tudo verde e `3 xfailed`.

- [ ] **Step 5: Commit**

```bash
git add .github/workflows/ci.yml README.md
git commit -m "ci: add lint and test matrix with ci-ok merge gate"
```

---

### Task 7: PR, validação da CI e instruções da regra da `main`

**Files:** nenhum arquivo do repositório (só um commit temporário, revertido).

- [ ] **Step 1: Push e PR**

`git push -u origin claude/project-improvements-786d58` e `gh pr create --base main`. O corpo do PR em português tem:

- resumo das mudanças;
- os 3 xfails com os bugs que eles documentam;
- seção **"Ativar o critério de merge"** com o passo a passo de *Settings → Rules → Rulesets → New branch ruleset*:
  - alvo `main`;
  - *Require a pull request before merging* com 0 aprovações;
  - *Require status checks to pass* → `ci-ok`;
  - *Block force pushes*;
  - *Restrict deletions*;
  - lista de bypass vazia;
- última linha: `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.

Depois, vincular o PR com as ferramentas `ccd_pr`.

- [ ] **Step 2: CI verde**

Expected: `lint`, os 10 jobs de `test` e o `ci-ok` em *success*. No log de um job de teste, `3 xfailed`. No log do Windows, `ffmpeg -version` mostra uma versão. Anotar se o `choco install` rodou ou foi pulado.

- [ ] **Step 3: Provar que o gate barra falhas (Review Focus 1)**

Commit temporário que adiciona `def test_gate_probe(): assert False` em `tests/test_sanitize.py`, depois push.
Expected: os jobs de `test` falham e o `ci-ok` termina em **failure**, não em *skipped*. Depois disso, `git revert --no-edit HEAD` e push.
Expected: tudo verde de novo.

- [ ] **Step 4: Relatar**

O relatório para o mantenedor traz:

- o link do PR;
- o resultado da prova do gate;
- se o runner Windows já tinha FFmpeg;
- a oferta de aplicar o ruleset via `gh api`, **só com autorização explícita**.
