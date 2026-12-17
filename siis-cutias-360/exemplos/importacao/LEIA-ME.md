# Arquivos de exemplo para a importação

**DEMONSTRAÇÃO.** Todos os valores são inventados. Servem para testar a tela *Importar dados* e os testes automáticos.

- Um arquivo por fonte, com as colunas descritas em `parametros/layouts_importacao.yaml`.
- `sinan_faltando_coluna.csv` e `layout_desconhecido.csv` mostram como o sistema trata erro de layout.
- Colunas de nome, CPF e CNS aparecem só com valores fictícios para mostrar que são apagadas na leitura.

Para gerar de novo: `cd backend && python -m sintetico.exemplos_importacao`.
