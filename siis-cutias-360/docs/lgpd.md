# Guia de LGPD do SIIS Cutias 360

> Este guia descreve como o sistema trata dados pessoais. **Não substitui a análise da assessoria jurídica do município.** Os artigos citados devem ser conferidos por ela antes da virada para dados reais.

## Para que os dados são usados
Gestão da saúde pública municipal:
- planejar;
- acompanhar a cobertura e a qualidade do cuidado;
- encontrar quem precisa de busca ativa (gestantes, crianças com vacina atrasada, crônicos sem acompanhamento);
- prestar contas.

O sistema não vende, não publica e não compartilha dados pessoais.

## Base legal (a conferir com a assessoria jurídica)
- Lei 13.709/2018 (LGPD), art. 7º, III, e art. 11, II, "b": execução de políticas públicas pela administração pública.
- LGPD, art. 11, II, "f": tutela da saúde, por profissionais e serviços de saúde ou autoridade sanitária.
- LGPD, art. 23: tratamento pelo poder público para atender sua finalidade pública.

## Como o sistema protege os dados

| Proteção | Onde está no sistema |
|---|---|
| **Perfis.** Cada perfil vê só o necessário. O Conselho de Saúde vê totais; a equipe vê só os seus pacientes; Farmácia, Planejamento e TI não veem nomes | `backend/app/seguranca.py`, tela *Sistema › Acessos e cargas* |
| **Registro de acesso.** Toda abertura de lista com nomes grava quem, quando, qual lista e o motivo informado ("não informado" quando a pessoa não diz) | Tabela `governanca_log_acesso` |
| **Nomes mascarados** (só iniciais) na conferência de possíveis cadastros duplicados | Tela *Qualidade dos dados* |
| **CPF e CNS pseudonimizados** no cadastro único (hash com sal guardado no `.env`) | `SAL_CPF` |
| **Importação apaga dados pessoais.** Colunas de nome, CPF, CNS, endereço, telefone e nome da mãe são removidas na leitura e não chegam ao banco nem à prévia | `parametros/layouts_importacao.yaml` (`identificacao_padroes`) |
| **IA externa só com dados agregados.** Sem nome, CPF, CNS ou endereço. Todo uso é registrado. Sem chave configurada, a IA externa fica desligada | `backend/inteligencia/textos.py`, tabela `governanca_log_ia` |
| **Somente leitura nos sistemas de origem.** Nenhum login automatizado, captcha ou raspagem | Regra do projeto |
| **Dados fictícios separados.** O banco de demonstração e o de produção são arquivos diferentes | `MODO_DEMO` |
| **Backups diários** com teste de restauração e retenção limitada | Serviço `rotina` |

## Encarregado de dados
O município designa o encarregado (art. 41 da LGPD) e publica o contato. Cabe a ele:
- receber pedidos de titulares (acesso, correção);
- acompanhar o registro de acessos;
- autorizar a virada para dados reais ([checklist](checklist_virada.md)).

## Retenção
- Arquivos importados ficam em `entrada/processados/`. Esses originais podem conter dados pessoais.
- Defina, com o encarregado, por quanto tempo guardar os originais e quem apaga.
- O SIIS não apaga esses arquivos sozinho.
