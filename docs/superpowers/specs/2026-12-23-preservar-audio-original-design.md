# Preservar o áudio original e sinalizar falhas — Design

- **Data:** 2026-12-23
- **Status:** aprovada pelo mantenedor em 2026-12-23
- **Tamanho:** mudança pequena, um PR
- **Subprojeto:** parte do 2 de 5 (correção de bugs)

## Intenção

O script pode apagar um áudio de que o usuário ainda precisa:

1. Se salvar as faixas falhar, ele apaga o download, mostra "All done!" e sai com código 0.
2. O original guardado com `-k` é apagado no início da execução seguinte, porque tem o mesmo
   nome do arquivo temporário.

## Objetivos

- **Regra central:** o áudio baixado só é apagado se todas as faixas forem salvas e `-k` não
  tiver sido usado.
- Uma execução incompleta é visível na mensagem e no código de saída.

**Fora de escopo:** reaproveitar um original guardado para não baixar de novo; opção para
escolher outro local; os demais bugs do subprojeto 2.

**Não pode acontecer:** sobrescrever ou apagar um original já guardado.

## Abordagens

| Abordagem | Prós e contras |
|---|---|
| **A. Pasta das faixas, com o título do vídeo (escolhida pelo mantenedor)** | Original junto das faixas e com nome reconhecível. Quem toca a pasta inteira ouve também o áudio completo. |
| B. Pasta atual, com o título do vídeo | Muda menos e deixa a pasta das faixas limpa, mas acumula arquivos soltos e mantém o conflito entre execuções simultâneas. |
| C. Manter `audio_temp.mp3` e recusar a execução se existir | Menor mudança, mas exige mover o arquivo à mão e quebra o uso em lote. |

## Comportamento

### Arquivos

- A pasta de saída é criada antes do download, que passa a usar `<saída>/audio_temp.mp3`.
- No início, só os temporários `audio_temp.*` dessa pasta são limpos. Um `audio_temp.mp3`
  deixado na pasta atual por versões antigas não é tocado.
- Original guardado: `<saída>/<título do vídeo> (original).mp3`, com o título limpo pelas mesmas
  regras dos nomes de faixa. Se o nome já existir, usa `(original) (2)`, `(original) (3)` etc.

### Resultado da execução

| Situação | Áudio baixado | Código |
|---|---|---|
| Todas as faixas salvas, sem `-k` | apagado | 0 |
| Todas as faixas salvas, com `-k` | guardado | 0 |
| Alguma faixa não salva, com ou sem `-k` | guardado | 1 |
| Áudio baixado não pode ser lido | guardado | 1 |
| Download falhou | nada a guardar | 1 |

- "Não salva" inclui erro ao exportar e faixa pulada: início depois do fim do áudio ou duração
  zero, como em timestamps duplicados.
- As demais faixas continuam sendo processadas depois de uma falha, como hoje.
- Em execução incompleta, a mensagem final informa quantas faixas faltaram e o caminho do áudio
  guardado, e "All done!" não aparece.
- Se renomear o original falhar, ele fica com o nome temporário. O script mostra o caminho, avisa
  que a próxima execução nessa pasta o apagará e sai com código 1.
- Ctrl+C mantém o comportamento atual: o temporário fica e é limpo na próxima execução.

## Testes

Um teste de regressão para cada linha da tabela, e também para: falha parcial e total, segunda
execução que preserva o original (com download bem-sucedido e com falha), nome já existente e
limpeza de temporários antigos. Sem rede, como na suíte atual.

O README passa a descrever `-k`, o nome do original e o código de saída.

## A critério de quem implementar

Como o título do vídeo e o resultado do corte chegam ao fluxo principal, e o texto exato das
mensagens (em inglês, como as atuais).
