# Conformidade — rascunhos técnicos (Fase 12)

Estes documentos são **rascunhos técnicos**. Descrevem o que o código faz hoje e o que falta, para orientar o advogado de saúde digital, o encarregado de dados (DPO) e a área regulatória. Não são parecer jurídico. Também não substituem o relatório de impacto, o dossiê nem o protocolo de pesquisa assinados por quem responde por eles (Seção 9 do roteiro-mestre).

| Documento | Para quê |
|---|---|
| [ripd.md](ripd.md) | Relatório de impacto à proteção de dados (LGPD): dados tratados, fluxos, bases legais a decidir, riscos e medidas |
| [eca-digital.md](eca-digital.md) | Checagem de proteção de crianças e adolescentes em ambiente digital (Lei 15.211/2025) e LGPD art. 14 |
| [anvisa-dossie.md](anvisa-dossie.md) | Esqueleto do dossiê de software como dispositivo médico, com a matriz de riscos ligada aos testes |

## Como manter

- Cada afirmação sobre o sistema aponta para o arquivo de código ou o teste que a sustenta. Quando o código mudar, o documento muda no mesmo commit.
- O que estiver marcado **[decidir]** depende de quem oferece o serviço (prefeitura, consórcio ou instituição de pesquisa) e do advogado.
- O que estiver marcado **[conferir]** é referência legal ou normativa citada de memória técnica. Precisa ser conferida no texto oficial vigente antes de qualquer uso.
