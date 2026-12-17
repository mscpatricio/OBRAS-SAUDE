# Checklist de virada: da demonstração para os dados reais

`MODO_DEMO=false` só depois de todos os itens marcados e do termo assinado. Os itens 1 a 7 vêm do roteiro (Parte C); os demais foram acrescentados na construção do MVP.

## Documentos e responsáveis
- [ ] 1. Ato da Secretaria autorizando o tratamento de dados para fins de gestão
- [ ] 2. Encarregado de dados (LGPD) designado, com nome publicado ([guia de LGPD](lgpd.md))
- [ ] 3. Usuário **somente leitura** criado no banco do PEC (e-SUS APS) pela TI municipal
- [ ] 4. Credenciais do gestor nos sistemas nacionais em posse da Secretaria (nunca no código nem no `.env` do SIIS)
- [ ] 5. Parâmetros do cofinanciamento conferidos com a norma vigente (`parametros/cofinanciamento_aps.yaml`; tudo marcado `CONFERIR_NORMA` resolvido)
- [ ] 6. Perfis de usuários criados e termos de confidencialidade assinados
- [ ] 7. Backup testado: cópia restaurada e aberta ([instalação, item 5](instalacao.md#5-restaurar-um-backup))
- [ ] 8. Dados sintéticos fora do ambiente de produção (o banco de produção é outro arquivo; conferir que `producao.sqlite` foi criado vazio)

## Configuração
- [ ] 9. `JWT_SECRET`, `SAL_CPF` e `LICENCA_CHAVE` trocados no `.env` (nenhum com o valor de exemplo)
- [ ] 10. Senhas `demo` substituídas; usuários de demonstração apagados
- [ ] 11. Licenças dos módulos contratados emitidas e assinadas pelo fornecedor
- [ ] 12. Acesso ao sistema só pela rede da Prefeitura ou por HTTPS (certificado instalado no servidor)
- [ ] 13. `IA_PROVEDOR=template`, ou, se usar IA externa, contrato e avaliação de impacto feitos; ela só recebe dados agregados

## Dados
- [ ] 14. Layouts de importação marcados `CONFERIR_LAYOUT` conferidos com um arquivo real exportado pelo município (`parametros/layouts_importacao.yaml`)
- [ ] 15. Primeira carga real feita e conferida contra o sistema de origem (total de cadastros, atendimentos do mês, estoque)
- [ ] 16. Esquema do banco do PEC levantado no próprio município (nunca presumido) e documentado

## Assinaturas

| Papel | Nome | Data | Assinatura |
|---|---|---|---|
| Secretário(a) Municipal de Saúde | | | |
| Encarregado de dados (LGPD) | | | |
| Responsável pela TI municipal | | | |
| Fornecedor | | | |
