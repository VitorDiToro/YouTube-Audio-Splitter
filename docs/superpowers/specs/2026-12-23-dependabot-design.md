# Dependabot: design

**Data:** 2026-12-23

## Objetivo

Receber as atualizações de dependências como PRs. O yt-dlp é o caso principal: ele precisa acompanhar as mudanças do YouTube, e hoje a versão mínima é atualizada à mão.

## Decisões

| O que atualiza | Frequência | PRs |
|---|---|---|
| yt-dlp, pydub e audioop-lts | Semanal | Um para cada |
| pytest e ruff | Semanal | Agrupados |
| GitHub Actions | Mensal | Agrupados |

- `versioning-strategy: increase`: sobe o mínimo do `>=` a cada versão nova.
- Espera de 3 dias após a publicação: padrão do Dependabot, sem configuração própria.
- O merge é manual, depois da CI obrigatória.

## Alternativas consideradas

- **Tudo mensal:** menos PRs, mas o yt-dlp pode ficar semanas atrasado.
- **Tudo em um PR:** uma falha do ruff travaria a atualização do yt-dlp.

## Limites e fora do escopo

- Os testes simulam o yt-dlp: a CI não comprova que o download do YouTube funciona com a versão nova.
- Merge automático e alertas de segurança do Dependabot ficam de fora.
