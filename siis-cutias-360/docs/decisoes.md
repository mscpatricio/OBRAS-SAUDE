# Decisões técnicas

Registro curto do que foi decidido no MVP, por quê e o que muda na implantação. Formato: decisão · motivo · consequência.

## 1. SQLite no MVP; PostgreSQL + PostGIS na produção
- **Decisão:** o MVP usa SQLite, um arquivo único. As camadas do roteiro (`bronze`, `prata`, `ouro`, `governanca`) viraram prefixos de tabela (`bronze_import_*`, `demo_*`, `governanca_*`).
- **Motivo:** roda em qualquer notebook, sem instalar servidor de banco, o que facilita a apresentação. O volume de Cutias (cerca de 4,5 mil habitantes) cabe com folga.
- **Consequência:** na implantação o mesmo modelo passa para PostgreSQL 16 + PostGIS, como prevê o roteiro (`DATABASE_URL` já está reservado no `.env.example`). O acesso ao banco está concentrado em `backend/app/db.py`.

## 2. Um contêiner para API e telas, outro para a rotina
- **Decisão:** o `docker-compose.yml` tem dois serviços, `api` (FastAPI servindo também as telas compiladas) e `rotina` (pasta de entrada e backup). O roteiro pede quatro (db, api, worker, web).
- **Motivo:** sem PostgreSQL no MVP, o serviço `db` não existe. As telas compiladas são arquivos estáticos e não precisam de servidor próprio.
- **Consequência:** a separação em `web` e `db` entra junto com o PostgreSQL. A imagem já roda com usuário sem privilégio e tem verificação de saúde (`/api/saude`).

## 3. Toda regra de negócio em YAML
- **Decisão:** ficam em `parametros/`:
  - fichas de indicadores;
  - cruzamentos (alertas);
  - layouts de importação;
  - limites dos diagramas de controle;
  - preços e custos de exemplo.
- **Motivo:** "um número, uma fórmula". A Secretaria confere e ajusta sem programar, e as telas não calculam nada por conta própria.
- **Consequência:** o que depende de norma e não foi conferido fica marcado `CONFERIR_NORMA`. Layouts não conferidos com arquivo real ficam `CONFERIR_LAYOUT`.

## 4. Dados reais públicos + dados fictícios marcados, em bancos separados
- **Decisão:**
  - indicadores populacionais, de rede, de vigilância e financeiros vêm de arquivos públicos reais (`dados/reais/`);
  - o que exige acesso ao PEC ou a sistemas internos é fictício, marcado "DEMONSTRAÇÃO", e fica no banco de demonstração: listas nominais, estoque, frota, TFD, folha e planos.
- **Motivo:** mostrar ao comprador o sistema funcionando com a realidade de Cutias, sem inventar dado de saúde de pessoas reais.
- **Consequência:** `MODO_DEMO` escolhe o arquivo do banco (`demo.sqlite` ou `producao.sqlite`). O gerador recusa escrever no banco de produção.

## 5. Importação por arquivo, nunca por robô
- **Decisão:** onde não há API aberta, o gestor exporta o arquivo no sistema de origem e entrega ao SIIS, pela tela ou pela pasta `entrada/`.
- **Motivo:** regra do roteiro. Proibido automatizar login, captcha ou raspagem.
- **Consequência:** os layouts ficam em YAML, com sinônimos de coluna, porque cada versão de relatório muda um título. Colunas que identificam pessoas são apagadas na leitura. O SHA-256 de cada arquivo impede carga duplicada e fica gravado em cada linha.

## 6. Versão de apresentação sem servidor
- **Decisão:** `exportar_snapshot.py` grava as respostas da API em JSON, e `npm run build:estatico` gera telas que leem esses arquivos.
- **Motivo:** apresentar por link, sem instalar nada.
- **Consequência:**
  - nessa versão não há gravação: planos e decisões ficam no navegador, e a importação roda no navegador (CSV e DBF);
  - os perfis são simulados a partir de cópias da API já filtradas por perfil.

## 7. Diagramas de controle com janela móvel
- **Decisão:** cada período é comparado com os anteriores a ele, com limite = média + 2 desvios-padrão.
  - Agravos: 7 anos.
  - Combustível: 12 meses.
  - Há um mínimo de casos para séries pequenas.
- **Motivo:** o roteiro pede "média ± 2 DP ou quartis". A janela móvel deixa o histórico legível: cada ponto fora do limite estava fora no seu próprio tempo.
- **Consequência:** com contagens pequenas, o método é indicativo. O ano ou mês corrente, ainda parcial, não é avaliado.

## 8. "Funcionou / não funcionou" pelo indicador, não por opinião
- **Decisão:** ao criar o plano, o sistema guarda o valor e o período do indicador. Quando sai um período novo, compara os valores no sentido do indicador (maior é melhor ou menor é melhor).
- **Motivo:** o roteiro pede que o sistema acompanhe e marque.
- **Consequência:** "funcionou" quer dizer que o indicador melhorou depois do plano, e a tela diz que isso não prova causa. Sem período novo, o plano fica "aguardando dado novo".

## 9. IA opcional e só com dados agregados
- **Decisão:** os textos (resumo da semana, recomendações, minutas) saem de modelos de texto com regras. Um provedor externo só melhora a redação, se houver chave e modelo no `.env`, e recebe apenas números agregados.
- **Motivo:** custo zero, LGPD e funcionamento sem internet.
- **Consequência:** todo envio fica em `governanca_log_ia`. Sem chave, nada sai do servidor.

## 10. Licença por módulo assinada (HMAC)
- **Decisão:** cada módulo ativo tem uma licença assinada com a chave do fornecedor. Módulo inativo some do menu, do painel, da API (403) e do motor de alertas.
- **Motivo:** venda modular (Parte D do roteiro) sem ativação indevida editando o banco.
- **Consequência:** a chave (`LICENCA_CHAVE`) fica com o fornecedor. Os testes cobrem licença adulterada e módulo desligado.

## 11. Interface
- **Decisão:**
  - tipografia Atkinson Hyperlegible Next, feita para baixa visão;
  - cores tiradas da bandeira do município, sem usar brasão nem logotipo oficial;
  - menus agrupados pela tarefa de quem usa;
  - funciona instalada como aplicativo (PWA), com cópia local para uso sem internet.
- **Motivo:** quem usa o sistema são gestores e equipes, muitas vezes no celular e com internet instável no interior.
- **Consequência:** todas as telas passam no axe (WCAG 2 AA) e funcionam com 320 px de largura.

## 12. Gráficos animam quando entram na tela
- **Decisão:** cada gráfico só é montado (e anima) quando aparece na tela. A linha se desenha em 700 ms e as barras crescem em 500 ms. Linhas de meta, média e limite chegam depois do dado. Um ponto fora do padrão abre um anel duas vezes.
- **Motivo:** animar ao abrir a página fazia a animação acabar antes de alguém rolar até o gráfico. Movimento só tem valor se mostra a ordem da leitura: primeiro o dado, depois a régua, por fim o que foge do padrão.
- **Consequência:** com "reduzir movimento" ligado no aparelho, tudo aparece pronto, sem animação. Na impressão, todos os gráficos são montados.
