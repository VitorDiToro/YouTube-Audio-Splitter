# Leitura confiável da tracklist — Design

- **Data:** 2026-12-23
- **Status:** regras aprovadas pelo mantenedor em conversa (2026-12-23)
- **Tamanho:** mudança pequena, um PR
- **Subprojeto:** parte do 2 de 5 (correção de bugs)

## Intenção

Erros de leitura da tracklist produzem faixas erradas com aparência de sucesso: a primeira faixa
some, comentários entram no nome e uma linha inválida é só ignorada, o que joga o trecho dela no
fim da faixa anterior.

## Regras

| Linha ou arquivo | Resultado |
|---|---|
| Arquivo UTF-8 com BOM | lido igual ao mesmo arquivo sem BOM |
| `3:45 - Faixa  # nota` | nome `Faixa` |
| `3:45 - Track #1`, `3:45 - Faixa #nota` | o `#` faz parte do nome |
| `3:45 - # nota` | inválida (sem nome) |
| `90:00` | válida: 1h30 |
| `0:99`, `1:75:00` | inválidas |
| `1:23:4 - Faixa` | inválida (hoje vira `1:23` com nome `4 - Faixa`) |
| `Lado B` | inválida; como comentário, `# Lado B` |

- **Comentário na linha:** começa em um `#` com espaço antes e depois. Linhas iniciadas por `#`
  continuam sendo ignoradas inteiras.
- **Linhas inválidas:** o script lista todas, com número e motivo, lembra que comentários precisam
  de `#`, e sai com código 1 antes de baixar.
- **Listagem:** a partir de 1 hora, o tempo aparece como `H:MM:SS`; abaixo disso, `M:SS`.
- **README:** explica quando o `#` é necessário e o que acontece com linhas inválidas.

**Fora de escopo:** novos separadores; timestamps com mais de dois dígitos em minutos; timestamps
duplicados, que continuam gerando aviso.

## Abordagens para linhas inválidas

| Abordagem | Prós e contras |
|---|---|
| **A. Parar antes de baixar (escolhida pelo mantenedor)** | Erro visível e barato de corrigir. Texto solto precisa ser apagado ou comentado. |
| B. Só avisar, como antes | Aceita texto solto, mas esconde erros de digitação. |

## Critério de pronto

Um teste para cada regra, nenhum `xfail` restante na suíte e o exemplo do README lido sem erro.
