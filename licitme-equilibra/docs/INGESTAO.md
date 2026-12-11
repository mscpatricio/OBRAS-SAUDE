# INGESTÃO — documentos do caso (M1) e LGPD

Como o sistema recebe, lê, classifica e extrai os documentos do cliente, e o que faz para
cumprir a regra inegociável 7 (LGPD). Especificação: seção 5 · M1 do [roteiro](ROTEIRO-MESTRE.md).

## O caminho de um documento

```
termo de confidencialidade registrado
        │
upload (PDF, PNG, JPEG) ── formato conferido pelo conteúdo ── SHA-256 ── cifra Fernet ── banco
        │                                                                 (status: na fila)
fila (local ou Redis/RQ)
        │
leitura: camada de texto do PDF; página sem texto → OCR (Tesseract, português)
        │
CPF trocado por [CPF] ── texto por página guardado cifrado
        │
classificador (Haiku) ── confiança < 0,85 → "Confirmar tipo" (espera o analista)
        │
tipo sem schema (aditivo, escala, edital, outro) → "Guardado, sem extração"
        │
extrator (Sonnet) ── JSON validado por Pydantic ── inválido → 1 nova tentativa com o erro ── falhou de novo → "Falhou"
        │
conferência do trecho: o trecho citado existe na página citada?
        │
campo aceito sozinho (valor + confiança ≥ 0,85 + trecho localizado)  ou  pendente → tela de validação
```

O caso acompanha: registrar o termo leva `RASCUNHO → AGUARDANDO_DOCUMENTOS`; o primeiro upload,
`→ EXTRAINDO`; fila vazia, `→ VALIDACAO_CAMPOS` (passagem automática, sem usuário no log);
"Concluir validação", `→ CALCULANDO`, e só quando não resta pendência.

## Situações do documento

| Situação | Significa | O que o analista faz |
|---|---|---|
| Na fila / Processando | aguardando ou em leitura/extração | espera (a tela se atualiza); depois de 10 min parado, pode reprocessar |
| Confirmar tipo | a IA classificou com confiança < 85% | confirma ou corrige o tipo; a extração começa |
| Validação pendente | há campo esperando uma pessoa | confirma, corrige ou marca "Não consta" |
| Validado | nenhum campo pendente | — (na folha, falta mascarar) |
| Guardado, sem extração | tipo ainda sem schema | — |
| Falhou | leitura, IA ou fila falharam; a mensagem diz o quê | reprocessa, preenche à mão ou remove |

Pendências que impedem concluir a validação: documento em processamento, aguardando tipo ou com
falha; campo pendente; folha validada e ainda não mascarada; nenhum documento enviado.

## O que a IA faz e o que ela não faz

- **Extrai, não calcula** (regra 1). Todo valor é texto copiado do documento, em formato canônico
  (data `AAAA-MM-DD`, número com ponto). O schema recusa campo que não esteja previsto. A confiança
  média do documento é conta do Python.
- **Não é ela quem decide o que é aceito.** A IA declara a confiança; o Python confere se o
  `trecho_origem` está de fato na página indicada (sem diferenciar caixa nem espaços). Confiança
  alta com trecho que não existe na página vai para a validação humana. Campo sem valor sempre vai.
- **Rastreabilidade** (regra 4): cada campo guarda documento, página, trecho, confiança, valor
  original da IA, valor final, quem validou e quando.
- **Texto do documento é dado, não instrução.** O prompt manda ignorar instruções escritas dentro
  do documento, e a saída é presa ao schema.
- Modelos: classificação `claude-haiku-5-5`, extração `claude-sonnet-5-5` (configuráveis no `.env`).
  A chamada usa saída estruturada (JSON Schema gerado do Pydantic) e streaming.

Schemas com extração: contrato (13 campos), planilha da proposta (postos, rubricas, tributos),
CCT (pisos, adicionais, benefícios, cláusulas de jornada e escala), folha (empregados) e nota fiscal.

## LGPD — o que foi implementado

| Exigência do roteiro | Como está |
|---|---|
| Termo de confidencialidade antes do upload | Sem o termo registrado no caso, o upload é recusado (tela e serviço). Guarda-se a identificação do termo, a data de assinatura, quem registrou e quando |
| Criptografia em repouso, chave fora do banco | Arquivo e texto lido são cifrados com Fernet; a chave vem de `FERNET_KEY`. Sem chave, nada é gravado. Troca de chave: `FERNET_KEY=nova,antiga` |
| Acesso por perfil | Só `admin` e `analista` enviam, veem, baixam e validam documentos. Comercial e financeiro veem a lista (nome, tipo, situação), sem acesso ao conteúdo |
| Folha já mascarada | O original só é baixado pelo `admin` (tentativa negada fica no log). A folha não pode ser reprocessada nem mudar de tipo: se estiver errada, remove-se e envia-se outra |
| Caso sem protocolo | "Encerrar o caso sem protocolo" (admin ou analista, com motivo) dá início aos 12 meses da exclusão dos brutos |
| Log imutável de quem viu, baixou, aprovou | `DOCUMENTO_VISUALIZADO`, `DOCUMENTO_BAIXADO`, `CAMPO_VALIDADO`, `FOLHA_MASCARADA` e os demais eventos, com usuário, data e IP. Valor de campo pessoal não entra no log |
| Mascaramento de CPF e nome depois do vínculo empregado → posto | O **CPF é retirado do texto antes de ser guardado ou enviado à IA** — nunca é extraído. O nome é extraído para o analista conferir o posto de cada empregado; "Concluir vínculo e mascarar" troca os nomes pelas iniciais nos campos, nos trechos e no JSON da extração, de forma definitiva, e a imagem da página deixa de ser exibida |
| Exclusão automática 12 meses após o encerramento | `python -m app.cli lgpd-excluir`, todo dia: apaga o arquivo bruto e o texto lido; ficam os campos extraídos e o hash. Folha que chegou ao fim sem mascarar é mascarada (se validada) ou perde os campos |
| IA sem retenção para treino | API comercial da Anthropic; CPF não é enviado. Retenção zero é configuração da organização da chave — **a confirmar** |

## Fila de processamento

- `FILA_MODO=local`: o servidor processa o documento logo depois de responder ao navegador.
  Serve para desenvolvimento e demonstração.
- `FILA_MODO=rq`: o upload só coloca o número do documento na fila `equilibra` do Redis; o worker
  (`rq worker equilibra --url $REDIS_URL`) lê a configuração do mesmo `.env`. Redis fora do ar →
  o documento fica em "Falhou" com a explicação, e o arquivo permanece guardado para reprocessar.

## Critério de aceite da Fase 3

> Com os documentos de exemplo, 90% dos campos extraídos com confiança ≥ 0,85 e os demais
> corrigíveis na tela.

`tests/test_aceite_fase3.py` percorre o fluxo pelas telas com os documentos fictícios de
`tests/fixtures/` (contrato, planilha da proposta, CCT, folha e uma nota fiscal digitalizada):

| Medida | Resultado |
|---|---|
| Campos extraídos dos quatro documentos com texto | 100 |
| Com confiança ≥ 0,85 (medida literal do roteiro) | 93 (93%) |
| Aceitos automaticamente (confiança + valor + trecho conferido) | 92 (92%) |
| Pendentes, todos resolvidos na tela | 8 |
| Nota fiscal digitalizada (OCR real, tipo confirmado pelo analista) | 8 de 8 aceitos |

**Estes números não medem um modelo de verdade.** A IA dos testes é simulada: devolve respostas
fixas, escritas à mão, com imperfeições propositais (confiança baixa, valor errado, campo ausente,
página errada com confiança alta). O teste prova que o sistema lê, valida, confere, encaminha e
deixa corrigir. Para medir o critério de fato: configurar `ANTHROPIC_API_KEY`, enviar documentos
reais (com o termo do cliente) e ler o indicador "% aceitos automaticamente" na tela do caso.

## Decisões de interpretação

- **CPF nunca é extraído.** O roteiro fala em mascarar CPF depois do vínculo; como nenhum cálculo
  nem texto do dossiê usa CPF, o sistema é mais restritivo e nem o guarda nem o envia à IA.
- **Mascaramento é uma ação explícita e definitiva** do analista, exigida antes de concluir a
  validação. O vínculo, nesta fase, é o campo "Posto" de cada empregado, conferido pelo analista.
- **"Aceito automaticamente" exige o trecho conferido**, além da confiança ≥ 0,85 do roteiro.
- **Campo ausente** (a IA não achou) sempre pede confirmação de uma pessoa ("Não consta").
- **Reprocessar ou trocar o tipo apaga as validações** daquele documento (a tela avisa).
- **Documento repetido** (mesmo SHA-256) no mesmo caso é recusado.
- **Depois de "Concluir validação"** os documentos e campos do caso não mudam mais.
