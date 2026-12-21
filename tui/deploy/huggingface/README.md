---
title: TUÍ (versão de teste)
emoji: 🗣️
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
license: other
short_description: Assistente de fala para jovens de 10 a 17 anos (pesquisa)
---

# TUÍ, versão de teste

Protótipo de pesquisa. **Não use com dados reais de jovens.** O acesso pede a senha da equipe.

Abra pelo endereço direto (`https://<usuario>-<space>.hf.space`), não pela página do Hugging Face: dentro dela o microfone e a senha podem não funcionar.

Configuração em *Settings → Variables and secrets*:

| Nome | Tipo | Para quê |
|---|---|---|
| `TUI_SENHA_ACESSO` | Secret | Senha do site (obrigatória) |
| `ANTHROPIC_API_KEY` | Secret | Liga a conversa com a IA (cobrada por uso). Sem ela, falas fixas |
| `TUI_PAINEL_TOKEN` | Secret | Código do painel do gestor (`/painel.html`) |
| `TUI_RETAGUARDA_TOKEN` | Secret | Código da tela de sinais de perigo (`/retaguarda.html`) |

Os dados ficam só na memória do servidor e somem quando o Space reinicia ou dorme (48 h sem uso).
