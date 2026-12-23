# Leitura confiável da tracklist — Plano de implementação

**Goal:** Ler a tracklist sem perder nem alterar faixas em silêncio.

**Architecture:** As mudanças ficam em `parse_timestamp`, `parse_tracklist` e na listagem de `main`, com uma função nova, `format_time`. `parse_tracklist` acumula as linhas inválidas e levanta um único `ValueError`; `main` já o transforma em código 1 antes do download.

**Spec:** `docs/superpowers/specs/2026-12-23-leitura-tracklist-design.md`

## Global Constraints

- Mensagens do script em inglês. Commits em inglês, com a linha `Co-Authored-By`.
- Testes escritos e vistos falhar antes do código. Nenhum acesso à rede.
- Remover os 3 marcadores `xfail`; nenhum novo.
- Não commitar nada de `backlog/`.

## Review Focus

1. **`#` legítimo no nome:** `Track #1` e `Symphony #5 # live` preservam o `#` do nome.
2. **Backtracking da regex:** `1:23:4` não pode voltar a casar como `1:23` com separador `:`.
3. **Todas as linhas inválidas de uma vez:** o erro não pode parar na primeira.
4. **Nada baixado:** com linha inválida, `download_audio` não é chamada.

### Task 1: Intervalos do timestamp e exibição com horas

- [ ] Testes: `0:99` e `1:75:00` levantam `ValueError`; `90:00` vale 5.400.000 ms; `format_time` para `0:00`, `59:59`, `1:00:00` e `1:23:45`; remover o `xfail` de `test_timestamps.py` e de `test_cli.py`
- [ ] Implementar em `parse_timestamp`, `format_time` e `main`
- [ ] Commit: `fix: validate timestamp ranges and show hours in the track list`

### Task 2: BOM, comentários e linhas inválidas

- [ ] Testes: BOM; comentário na linha; `#` no nome; nome vazio; `1:23:4`; todas as linhas inválidas listadas com número; CLI sai com 1 sem baixar; exemplo do README; remover o `xfail` de `test_tracklist.py`
- [ ] Implementar em `parse_tracklist`
- [ ] Commit: `fix: read BOM files and inline comments, and reject invalid lines`

### Task 3: README e verificação

- [ ] Explicar o uso do `#` e as linhas inválidas em "Tracklist Format"
- [ ] `ruff check .`, `ruff format --check .` e `pytest` sem `xfail`; execução completa com yt-dlp e servidor local
- [ ] Commit: `docs: explain comments and invalid lines in tracklists`
