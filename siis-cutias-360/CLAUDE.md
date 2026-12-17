# Convenções do SIIS Cutias 360

Leia o `ROTEIRO.md` antes de mudar regra de negócio. Este arquivo resume o que não pode ser esquecido.

## Idioma
Todo texto deve estar em português do Brasil: telas, mensagens de erro, comentários, nomes de funções novas, documentos e mensagens de commit. Escreva em linguagem simples, para quem é gestor e não da área de TI.

## Regras que não se negociam
- **Os sistemas de origem vêm primeiro.** O SIIS só lê. O acesso ao PEC é somente leitura. Não se burla captcha, não se raspa tela protegida e não se contorna o acesso aos sistemas do MS: quando não há API, o caminho é **Importar dados** (`parametros/layouts_importacao.yaml`).
- **Um número, uma fórmula.** Todo indicador tem uma ficha em `parametros/indicadores/*.yaml` e é calculado em `backend/inteligencia/indicadores.py`. Nenhuma tela calcula indicador por conta própria.
- **Todo número tem rastro**: fonte, arquivo de origem, data da extração e hash. Para dados públicos, use `etl/reais.py` (`fonte()`). Para arquivos importados, as colunas `_arquivo_origem`, `_hash` e `_data_extracao` de cada linha, mais o registro em `governanca_execucao_etl`.
- **Não se inventa norma.** Meta, valor ou fórmula oficial do Ministério que não foi conferida fica marcada como `CONFERIR_NORMA`. Layout de arquivo não conferido fica como `CONFERIR_LAYOUT`. Não presuma nomes de tabelas do PEC.
- **Dado fictício nunca se mistura com dado real.** Ele mora no banco de demonstração (`demo.sqlite`, tabelas `demo_*`) e aparece sempre com o selo "DEMONSTRAÇÃO". Os dados reais públicos ficam em `dados/reais/` e têm a fonte citada.
- **LGPD.** A IA externa recebe só dados agregados ou pseudonimizados, nunca nome, CPF, CNS ou endereço. A importação descarta colunas que identificam pessoas. Não grave no repositório dados de pessoas reais.
- **A IA sugere e uma pessoa decide.** Texto gerado é rascunho.
- **Custo zero** de licença: só software livre e serviços gratuitos.
- **Parâmetros, não valores fixos.** Limites, janelas e gatilhos ficam em `parametros/*.yaml`, nunca no código.
- Não coloque identificador de modelo de IA no código, em configuração padrão ou em mensagens de commit.
- Não exiba o brasão nem o logotipo da Prefeitura. Use apenas as cores da bandeira (tokens em `frontend/src/index.css`).

## Estrutura
- `backend/app`: API FastAPI (`main.py`), configuração, segurança e licenças.
- `backend/inteligencia`: indicadores, alertas (cruzamentos), vigilância, planos e textos.
- `backend/etl`: importação de arquivos e a rotina (pasta de entrada e backup).
- `backend/sintetico`: gera o banco de demonstração e os arquivos de exemplo.
- `parametros/`: fichas, cruzamentos, layouts e parâmetros.
- `frontend/src/paginas`: uma tela por arquivo. Os componentes comuns estão em `componentes/ui.tsx` (`Pagina`, `Secao`, `Kpi`, `NotaFonte`, `SeloDemo`, `GraficoSerie`…).

## Como trabalhar
- Testes: `cd backend && python -m pytest -q`. Toda regra nova ganha um teste em `backend/tests`.
- Tipos e build: `cd frontend && npm run build`.
- Versão estática (o link de demonstração):
  1. `cd backend && python exportar_snapshot.py`
  2. `rm -f ../frontend/public/snapshot/*.docx`
  3. `cd ../frontend && npm run build:estatico`
- Tela nova: crie uma rota preguiçosa em `App.tsx`, um item em `componentes/navegacao.tsx` e, se ela pertencer a um módulo, o endpoint em `/api/m/<modulo>/...` e o mapeamento no modo estático de `servicos/api.ts` e em `exportar_snapshot.py`.
- Gráfico novo: envolva em `AoAparecer` (anima quando entra na tela) e use `ANIM` / `ANIM_BARRA`. Barras em CSS (`.barra-cresce-x`) ficam dentro de `Revelar`. Ponto fora do padrão leva o anel `.pulso-fora`. Nada disso roda com "reduzir movimento".
- Confira cada tela em 1280 px e 320 px: sem rolagem lateral e sem erros no console.
- Não altere os arquivos da raiz do repositório (`../`); eles são de outro projeto.
