# Preservar o áudio original e sinalizar falhas — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Só apagar o áudio baixado quando todas as faixas forem salvas e `-k` não tiver sido usado, e sair com código 1 quando faltar alguma faixa.

**Architecture:** `download_audio` passa a devolver também o título do vídeo, e `split_audio`, quantas faixas não foram salvas. Uma função nova, `keep_original`, renomeia o temporário sem sobrescrever nada. `main` baixa para a pasta de saída e decide entre apagar e guardar.

**Tech Stack:** Python 3.10–3.14, yt-dlp, pydub, FFmpeg, pytest 9.2.0, ruff 0.17.8.

**Spec:** `docs/superpowers/specs/2026-12-23-preservar-audio-original-design.md`

## Global Constraints

- O áudio baixado só é apagado se todas as faixas forem salvas **e** `-k` não tiver sido usado.
- Nome do original guardado: `<saída>/<título> (original).mp3`; se existir, `<título> (original) (2).mp3`, `(3)` etc.
- Temporário: `<saída>/audio_temp.mp3`. Nada na pasta atual é apagado.
- Faixa pulada conta como não salva. Uma falha não interrompe as faixas seguintes.
- Mensagens do script em inglês; avisos e erros de resultado em stderr.
- Os 3 testes `xfail(strict=True)` existentes continuam `xfail`.
- Nenhum teste acessa a rede. Ruff com a configuração atual.
- Não commitar nada de `backlog/`.
- Commits em inglês, terminados com `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

1. **Perda de áudio:** nenhum caminho com faixa faltando pode chegar ao `os.remove` (Task 4).
2. **`%` na pasta de saída:** `outtmpl` é um template do yt-dlp, e agora inclui a pasta escolhida pelo usuário. O `%` precisa virar `%%` (Task 1).
3. **Título longo:** títulos com muitos caracteres multibyte passam do limite de 255 bytes por nome no Linux. O título é cortado em 200 bytes (Task 3).
4. **Falha ao renomear:** o arquivo temporário continua existindo, e o usuário é avisado de que a próxima execução o apagará (Task 4).

## Estrutura de arquivos

| Arquivo | Mudança |
|---|---|
| `youtube_audio_splitter.py` | `download_audio`, `split_audio`, `main`; nova `keep_original` |
| `tests/test_download.py` | retorno com título, limpeza, `%` |
| `tests/test_split.py` | contagem de faixas não salvas |
| `tests/test_keep_original.py` (novo) | nome, colisão, título longo |
| `tests/test_cli.py` | tabela de resultados da spec |
| `README.md` | `-k`, nome do original, código de saída |

Comandos rodam na raiz da worktree, com o venv ativo (`.venv\Scripts\activate` no Windows).

---

### Task 1: `download_audio` devolve o título e limpa só os seus temporários

**Files:** Modify `youtube_audio_splitter.py` (`download_audio` e a chamada em `main`), `tests/test_download.py`, `tests/test_cli.py`

**Interfaces:**
- Produces: `download_audio(url: str, output_path: str = "audio_temp", quality: str = "320") -> tuple[str, str]`, que devolve `(caminho_do_mp3, título)`.

- [ ] **Step 1: Criar a branch e commitar os documentos**

```bash
git fetch origin
git switch -c fix/preserve-original-audio origin/main
git add docs/superpowers/specs/2026-12-23-preservar-audio-original-design.md docs/superpowers/plans/2026-12-23-preservar-audio-original.md
git commit -m "docs: add spec and plan for preserving the original audio"
```

- [ ] **Step 2: Escrever os testes**

Em `tests/test_download.py`, na `FakeYDL`, adicionar o atributo `title: str | None = "Fake"` e trocar as duas últimas linhas de `extract_info` por:

```python
            path = self.opts["outtmpl"] % {"ext": "mp3"}
            Path(path).write_bytes(b"fake mp3")
        return {"title": FakeYDL.title}
```

A formatação com `%` reproduz o tratamento de `%%` do yt-dlp. Em `fake_ydl`, adicionar `FakeYDL.title = "Fake"`. Substituir `test_returns_mp3_path` e adicionar os demais:

```python
def test_returns_mp3_path_and_title(fake_ydl, base):
    audio_file, title = yas.download_audio("u", output_path=base)

    assert audio_file == base + ".mp3"
    assert Path(audio_file).exists()
    assert title == "Fake"


def test_missing_title_falls_back_to_unknown(fake_ydl, base):
    fake_ydl.title = None

    assert yas.download_audio("u", output_path=base)[1] == "Unknown"


def test_percent_sign_in_output_dir(fake_ydl, tmp_path):
    folder = tmp_path / "100% Hits"
    folder.mkdir()

    audio_file, _ = yas.download_audio("u", output_path=str(folder / "audio_temp"))

    assert Path(audio_file) == folder / "audio_temp.mp3"
    assert Path(audio_file).exists()


def test_cleanup_only_touches_temp_files(fake_ydl, base, tmp_path):
    partial = tmp_path / "audio_temp.webm.part"
    partial.write_bytes(b"old")
    kept = tmp_path / "Fake (original).mp3"
    kept.write_bytes(b"kept")

    yas.download_audio("u", output_path=base)

    assert not partial.exists()
    assert kept.read_bytes() == b"kept"
```

Em `tests/test_cli.py`, `fake_download` passa a terminar com `return str(temp_file), "Video"`.

- [ ] **Step 3: Rodar e ver falhar**

Run: `pytest tests/test_download.py tests/test_cli.py -q`
Expected: FAIL nos testes novos e nos testes da CLI que passam pelo download.

- [ ] **Step 4: Implementar**

Em `download_audio`, trocar a assinatura, a limpeza, o template, o título e o retorno:

```python
def download_audio(
    url: str, output_path: str = "audio_temp", quality: str = "320"
) -> tuple[str, str]:
    """
    Downloads audio from YouTube using yt-dlp (ONLY ONCE)
    Returns the path of the downloaded file and the video title
    """
```

```python
    # Clean up temporary files left by an interrupted run
    temp_base = Path(output_path)
    for temp_file in temp_base.parent.glob(f"{temp_base.name}.*"):
        print(f"Removing existing temporary file: {temp_file}")
        temp_file.unlink()
```

```python
        # "%" is special in yt-dlp templates, and the path includes the user's folder
        "outtmpl": f"{output_path.replace('%', '%%')}.%(ext)s",
```

```python
            video_title = info.get("title") or "Unknown"
```

```python
    return audio_file, video_title
```

Em `main`, por enquanto: `audio_file, _ = download_audio(args.url, quality=args.quality)`.

- [ ] **Step 5: Rodar e ver passar**

Run: `pytest -q && ruff check . && ruff format --check .`
Expected: tudo passa, 3 `xfailed`.

- [ ] **Step 6: Commit**

```bash
git add youtube_audio_splitter.py tests/test_download.py tests/test_cli.py
git commit -m "refactor: return video title from download_audio and escape output path"
```

---

### Task 2: `split_audio` informa quantas faixas não foram salvas

**Files:** Modify `youtube_audio_splitter.py` (`split_audio`), `tests/test_split.py`

**Interfaces:**
- Produces: `split_audio(audio_file, tracks, output_dir="output", bitrate="320k") -> int`, o número de faixas **não** salvas (0 = sucesso). Continua levantando exceção se o áudio não puder ser lido.

- [ ] **Step 1: Escrever os testes**

Adicionar a `tests/test_split.py`:

```python
def test_returns_zero_when_all_tracks_are_saved(sine_mp3, out):
    assert yas.split_audio(str(sine_mp3), [(0, "A"), (3000, "B")], str(out), "128k") == 0


def test_counts_track_past_end_as_missing(sine_mp3, out):
    assert yas.split_audio(str(sine_mp3), [(0, "A"), (20_000, "Late")], str(out), "128k") == 1


def test_counts_duplicate_timestamp_as_missing(sine_mp3, out):
    tracks = [(0, "A"), (3000, "B"), (3000, "C")]

    assert yas.split_audio(str(sine_mp3), tracks, str(out), "128k") == 1
    assert sorted(os.listdir(out)) == ["01 - A.mp3", "03 - C.mp3"]


def test_export_failure_is_counted_and_does_not_stop(sine_mp3, out, monkeypatch):
    real_export = AudioSegment.export

    def flaky_export(self, path, *args, **kwargs):
        if "01 - A" in str(path):
            raise OSError("disk full")
        return real_export(self, path, *args, **kwargs)

    monkeypatch.setattr(AudioSegment, "export", flaky_export)

    assert yas.split_audio(str(sine_mp3), [(0, "A"), (3000, "B")], str(out), "128k") == 1
    assert "02 - B.mp3" in os.listdir(out)
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_split.py -q`
Expected: 4 FAIL, porque a função devolve `None`.

- [ ] **Step 3: Implementar**

Anotar o retorno (`) -> int:`), acrescentar `Returns the number of tracks that were NOT saved` à docstring e terminar a função com:

```python
    return len(tracks) - successful_tracks
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest -q && ruff check . && ruff format --check .`
Expected: tudo passa, 3 `xfailed`.

- [ ] **Step 5: Commit**

```bash
git add youtube_audio_splitter.py tests/test_split.py
git commit -m "feat: report how many tracks could not be saved"
```

---

### Task 3: `keep_original`

**Files:** Modify `youtube_audio_splitter.py` (nova função antes de `main`); Create `tests/test_keep_original.py`

**Interfaces:**
- Produces: `keep_original(audio_file: str, title: str) -> str`, que renomeia o arquivo na mesma pasta e devolve o novo caminho. Propaga `OSError` se não conseguir renomear.

- [ ] **Step 1: Escrever os testes**

```python
from pathlib import Path

import pytest

import youtube_audio_splitter as yas


@pytest.fixture
def audio(tmp_path) -> Path:
    path = tmp_path / "audio_temp.mp3"
    path.write_bytes(b"new")
    return path


def test_renames_with_video_title(audio, tmp_path):
    result = yas.keep_original(str(audio), "My: Album?")

    assert Path(result) == tmp_path / "My Album (original).mp3"
    assert Path(result).read_bytes() == b"new"
    assert not audio.exists()


def test_never_overwrites_an_existing_original(audio, tmp_path):
    first = tmp_path / "Album (original).mp3"
    second = tmp_path / "Album (original) (2).mp3"
    first.write_bytes(b"first")
    second.write_bytes(b"second")

    result = yas.keep_original(str(audio), "Album")

    assert Path(result) == tmp_path / "Album (original) (3).mp3"
    assert first.read_bytes() == b"first"
    assert second.read_bytes() == b"second"


def test_long_multibyte_title_fits_file_name_limit(audio):
    result = Path(yas.keep_original(str(audio), "音" * 100))

    assert result.exists()
    assert len(result.name.encode("utf-8")) <= 255
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_keep_original.py -q`
Expected: 3 FAIL com `AttributeError: ... has no attribute 'keep_original'`.

- [ ] **Step 3: Implementar**

```python
def keep_original(audio_file: str, title: str) -> str:
    """
    Renames the downloaded audio after the video title, never overwriting a file
    Returns the new path
    """
    # Linux limits file names to 255 bytes; leave room for the suffix
    short_title = title.encode("utf-8")[:200].decode("utf-8", errors="ignore")
    name = f"{sanitize_filename(short_title)} (original)"

    source = Path(audio_file)
    target = source.with_name(f"{name}.mp3")
    copy_number = 2
    while target.exists():
        target = source.with_name(f"{name} ({copy_number}).mp3")
        copy_number += 1

    source.rename(target)
    return str(target)
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest -q && ruff check . && ruff format --check .`
Expected: tudo passa, 3 `xfailed`.

- [ ] **Step 5: Commit**

```bash
git add youtube_audio_splitter.py tests/test_keep_original.py
git commit -m "feat: add keep_original to store the audio under the video title"
```

---

### Task 4: `main` decide entre apagar e guardar

**Files:** Modify `youtube_audio_splitter.py` (`main`), `tests/test_cli.py`

**Interfaces:**
- Consumes: `download_audio(...) -> tuple[str, str]`, `split_audio(...) -> int`, `keep_original(audio_file, title) -> str`.

- [ ] **Step 1: Escrever os testes**

Em `tests/test_cli.py`, adicionar `from pathlib import Path` e substituir a fixture `fakes`, para que o download falso respeite `output_path`:

```python
@pytest.fixture
def fakes(monkeypatch, tmp_path):
    """Replace download_audio and split_audio with recorders."""
    state = SimpleNamespace(
        download_calls=[], split_calls=[], download_error=None, split_error=None, missing=0
    )
    out = tmp_path / "output"

    def fake_download(*args, **kwargs):
        state.download_calls.append((args, kwargs))
        if state.download_error is not None:
            raise state.download_error
        temp_file = Path(kwargs["output_path"] + ".mp3")
        temp_file.write_bytes(b"fake mp3")
        return str(temp_file), "Video"

    def fake_split(*args, **kwargs):
        state.split_calls.append((args, kwargs))
        if state.split_error is not None:
            raise state.split_error
        return state.missing

    monkeypatch.setattr(yas, "download_audio", fake_download)
    monkeypatch.setattr(yas, "split_audio", fake_split)
    state.temp_file = out / "audio_temp.mp3"
    state.original = out / "Video (original).mp3"
    return state
```

Substituir `test_removes_temp_file_by_default` e `test_keep_original_flag`, e adicionar os demais:

```python
def test_removes_audio_when_all_tracks_are_saved(fakes, run, tracklist, capsys):
    run("u", tracklist)

    assert not fakes.temp_file.exists()
    assert not fakes.original.exists()
    assert "All done" in capsys.readouterr().out


def test_keep_original_flag(fakes, run, tracklist, capsys):
    run("u", tracklist, "-k")

    assert not fakes.temp_file.exists()
    assert fakes.original.exists()
    assert fakes.original.name in capsys.readouterr().out


@pytest.mark.parametrize("flags", [[], ["-k"]])
@pytest.mark.parametrize("missing", [1, 2])
def test_missing_tracks_keep_audio_and_exit_1(fakes, run, tracklist, capsys, flags, missing):
    fakes.missing = missing

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist, *flags)

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert fakes.original.exists()
    assert "All done" not in captured.out
    assert f"{missing} of 2 tracks were not saved" in captured.err
    assert fakes.original.name in captured.out


def test_unreadable_audio_is_kept(fakes, run, tracklist, capsys):
    fakes.split_error = Exception("Failed to load audio file: bad")

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist)

    assert excinfo.value.code == 1
    assert fakes.original.exists()
    assert "Failed to load audio file" in capsys.readouterr().err


def test_second_run_preserves_kept_original(fakes, run, tracklist):
    run("u", tracklist, "-k")
    fakes.original.write_bytes(b"first")

    run("u", tracklist, "-k")

    assert fakes.original.read_bytes() == b"first"
    assert fakes.original.with_name("Video (original) (2).mp3").exists()


def test_failed_download_preserves_kept_original(fakes, run, tracklist):
    run("u", tracklist, "-k")
    fakes.download_error = RuntimeError("boom")

    with pytest.raises(SystemExit):
        run("u", tracklist)

    assert fakes.original.exists()


def test_rename_failure_warns_and_exits_1(fakes, run, tracklist, capsys, monkeypatch):
    def fail(*args):
        raise OSError("locked")

    monkeypatch.setattr(yas, "keep_original", fail)

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist, "-k")

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert fakes.temp_file.exists()
    assert fakes.temp_file.name in captured.err
    assert "next run" in captured.err
    assert "All done" not in captured.out


def test_old_temp_file_in_current_dir_is_untouched(fakes, run, tracklist, tmp_path):
    old = tmp_path / "audio_temp.mp3"
    old.write_bytes(b"old")

    run("u", tracklist)

    assert old.read_bytes() == b"old"
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_cli.py -q`
Expected: FAIL (`KeyError: 'output_path'` em quase todos).

- [ ] **Step 3: Implementar**

Em `main`, substituir das etapas 2 a 4 até a mensagem "All done":

```python
        # 2. Download the audio ONCE, into the output directory
        print("\nStep 2: Downloading audio from YouTube (this happens only once)...")
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        audio_file, title = download_audio(
            args.url, output_path=str(output_dir / "audio_temp"), quality=args.quality
        )
        print("✓ Download completed!")

        # 3. Split the audio into tracks
        print("\nStep 3: Splitting audio into individual tracks...")
        failed = False
        try:
            missing = split_audio(audio_file, tracks, args.output_dir, bitrate=f"{args.quality}k")
            if missing:
                failed = True
                print(
                    f"\n✗ {missing} of {len(tracks)} tracks were not saved.", file=sys.stderr
                )
        except Exception as e:
            failed = True
            print(f"\n✗ Error: {e}", file=sys.stderr)

        # 4. Delete the audio only if nothing is missing and the user didn't ask to keep it
        if failed or args.keep_original:
            try:
                print(f"\nOriginal audio kept at: {keep_original(audio_file, title)}")
            except OSError as e:
                failed = True
                print(
                    f"\n✗ Could not rename the original audio: {e}\n"
                    f"It is still at {audio_file}, but the next run using this "
                    "output directory will delete it. Move it if you need it.",
                    file=sys.stderr,
                )
        else:
            print(f"\nRemoving temporary file: {audio_file}")
            os.remove(audio_file)
            print("✓ Cleanup completed!")

        if failed:
            sys.exit(1)

        print("\n✓ All done! Enjoy your music! 🎵")
```

Trocar o texto de ajuda de `-k` por `"Keep the original audio in the output directory after splitting"`.

- [ ] **Step 4: Rodar e ver passar**

Run: `ruff format . && ruff check . && pytest -q`
Expected: tudo passa, 3 `xfailed`.

- [ ] **Step 5: Commit**

```bash
git add youtube_audio_splitter.py tests/test_cli.py
git commit -m "fix: keep the downloaded audio when tracks are missing or -k is used"
```

---

### Task 5: README e verificação final

**Files:** Modify `README.md`

- [ ] **Step 1: Atualizar o README**

Na tabela de opções, a linha de `-k` passa a ser:

```markdown
| `-k, --keep-original` | Keep the complete audio as `<video title> (original).mp3` in the output directory | `False` |
```

Depois da tabela, adicionar:

```markdown
If any track can't be saved, the complete audio is kept in the output directory even
without `-k`, and the script exits with code 1. This includes tracks that start after the
end of the audio and tracks with duplicate timestamps. An existing original is never overwritten.
```

- [ ] **Step 2: Verificar tudo**

Run: `ruff check . && ruff format --check . && pytest`
Expected: tudo limpo, exatamente 3 `xfailed`, nenhum `xpassed`.

- [ ] **Step 3: Testar com um vídeo real**

Pedir ao mantenedor a URL de um vídeo curto que ele possa baixar e rodar, com uma tracklist em que a última faixa comece depois do fim do vídeo:

Run: `python youtube_audio_splitter.py "<URL>" <tracklist> -o "<pasta temporária>/100% Test"`
Expected: a primeira faixa e `<título> (original).mp3` na pasta, `1 of 2 tracks were not saved` e código 1. Este passo cobre o `%` no caminho com o yt-dlp real.

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: describe when the original audio is kept"
```

- [ ] **Step 5: Entregar**

Conferir que `git log origin/main..HEAD --name-only` não lista `backlog/`. Push e PR em inglês só com autorização do mantenedor. As tasks do backlog passam a `Done` depois do merge.
