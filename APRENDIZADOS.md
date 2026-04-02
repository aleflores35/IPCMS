# APRENDIZADOS — IPC-MS Pipeline

Documento vivo. Cada rodada de testes com processos reais gera entradas aqui.
Esses aprendizados são implementados no código e nas skills imediatamente.

---

## Como usar este documento

- Cada seção é um ciclo de teste (data + processos testados)
- **Problema** → o que foi observado no output
- **Causa** → por que aconteceu
- **Fix** → o que foi implementado e em quais arquivos
- **Status** → Implementado / Pendente / Parcial

---

## Ciclo 1 — 26/03/2026 (Testes iniciais Bruno)

**Processos:** L2019.277, L2020.029, L2020.062, L2023.183, L2024.151

### L2024.151 — PASEP mal classificado como M8
- **Problema:** Processo PASEP classificado como M8 (exigir contas) porque a ação era "prestação de contas"
- **Causa:** Classificador verificava "exigir contas" antes de verificar PASEP
- **Fix:** `MVP/classificador.py` — PASEP verificado antes de M8 na árvore de decisão
- **Status:** ✅ Implementado

### Modelos de API desatualizados
- **Problema:** `claude-3-5-sonnet-latest` e `gemini-1.5-flash` com erro 404
- **Causa:** Modelos descontinuados pela Anthropic e Google
- **Fix:** `MVP/extrator.py`, `MVP/selecionador_preciso.py` → `claude-sonnet-4-6`, `gemini-2.5-flash`
- **Status:** ✅ Implementado

### KeyError 'saldo_base' no preenchedor para M2
- **Problema:** Pipeline travava ao tentar anexar memória de cálculo em processos M2
- **Causa:** `anexar_memoria_calculo()` foi escrita para M1 e acessava campos inexistentes em M2
- **Fix:** `MVP/preenchedor.py` — early return quando `modo == "manual"`
- **Status:** ✅ Implementado

---

## Ciclo 2 — 02/04/2026 (Relatórios Técnicos Bruno — processos 0805602 e 0808845)

**Processos analisados:** 0805602-14.2019.8.12.0017 (Prestação de Contas), 0808845-77.2020.8.12.0001 (PASEP)
**Fonte:** Relatórios técnicos formais entregues pelo cliente

### Fix 1 — Escopo do objeto da perícia
- **Problema:** IA extraía `objeto_pericia` de petições das partes, incluindo termos não confirmados nas decisões
- **Causa:** Sem restrição de fonte para esse campo
- **Fix:** Regra 9 em `regras_absolutas` (extrator.py) + instrução no prompt: usar EXCLUSIVAMENTE decisões judiciais
- **Arquivo:** `MVP/extrator.py`, `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado — confirmado melhora no teste de 02/04

### Fix 2 — Acórdão: "negado provimento" interpretado como modificação
- **Problema:** `acordao_modifica_sentenca: true` quando acórdão apenas confirmou a sentença
- **Causa:** Sem distinção entre resultado do acórdão (provido vs. negado)
- **Fix:** Novo campo `acordao_resultado` (provido/parcialmente_provido/negado_provimento); Regra 11 em `regras_absolutas`
- **Arquivo:** `MVP/extrator.py` (SCHEMA + regras), `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado — novo campo extraído corretamente no teste

### Fix 3 — Decisão de saneamento ignorada
- **Problema:** IA focava só na nomeação, ignorando a decisão de saneamento com parâmetros técnicos (juros, índices, RLA)
- **Causa:** Prompt não instruía a buscar todas as decisões
- **Fix:** Novos campos `decisao_saneamento_texto` e `decisao_pontos_controvertidos`; prompt explícito para buscar todas as decisões
- **Arquivo:** `MVP/extrator.py`, `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado — campos extraídos corretamente no teste de 02/04

### Fix 4 — Alertas excessivos de ambiguidade
- **Problema:** Divergências naturais entre petições e documentos oficiais geravam incertezas para quase todos os campos
- **Causa:** Sem regra de precedência de fontes
- **Fix:** Regra 7 em `regras_absolutas` — Tribunal > petições; conflito entre níveis diferentes não gera alerta
- **Arquivo:** `MVP/extrator.py`, `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado — incertezas reduziram de 13 para 11 no teste

### Fix 5 — Extração de extratos bancários em imagem
- **Problema:** Extratos PASEP escaneados (imagem) não eram lidos, `operacoes_extrato` sempre vazio
- **Causa:** Pipeline só processava texto extraível do PDF
- **Fix:** Novo módulo `MVP/extrator_tabelas.py` com Claude Vision; ativado automaticamente na Etapa 5
- **Arquivo:** `MVP/extrator_tabelas.py`, `MVP/extrator.py`
- **Status:** ✅ Implementado — erro de encoding no primeiro teste (fix pendente abaixo)

### Fix 6 — Jurisprudências de outros processos extraídas como parâmetros
- **Problema:** Índices de acórdãos de outros processos juntados como jurisprudência eram extraídos como se fossem da lide atual
- **Causa:** Sem validação de pertinência do documento ao processo
- **Fix:** Regra 8 em `regras_absolutas` — validar número do processo no cabeçalho antes de extrair parâmetros
- **Arquivo:** `MVP/extrator.py`, `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado

---

## Ciclo 2 — Pendências identificadas no teste de 02/04/2026

### Pendência 1 — tipo_acao vindo de petição, não da capa do Tribunal
- **Problema:** `tipo_acao` extraído como "AÇÃO DE INDENIZAÇÃO POR DANOS MATERIAIS e MORAIS" (de petição) em vez de "Procedimento Comum Cível - PASEP" (capa do Tribunal)
- **Causa:** A capa do processo (autuação/distribuição) pode estar em página de tier baixo OU o prompt não instrui especificamente a buscar a classe processual na autuação
- **Fix aplicado:** Regra específica para `tipo_acao` no prompt + keywords "autuação", "distribuição", "classe" no tier heurístico
- **Arquivo:** `MVP/extrator.py`, `MVP/selecionador_inteligente.py`
- **Status:** ✅ Implementado em 02/04

### Pendência 2 — Erro de encoding no OCR de tabelas
- **Problema:** `'charmap' codec can't encode character` ao tentar fazer OCR das 256 páginas candidatas
- **Causa:** Print com caractere `→` (U+2192) incompatível com cp1252 no Windows
- **Fix aplicado:** Substituir `→` por `->` no extrator_tabelas.py
- **Arquivo:** `MVP/extrator_tabelas.py`
- **Status:** ✅ Implementado em 02/04

### Pendência 3 — 256 páginas candidatas a OCR (excessivo)
- **Problema:** 256 de 633 páginas marcadas como candidatas a OCR — threshold muito baixo
- **Causa:** Muitas páginas com pouco texto mas não são extratos (certidões, termos de juntada)
- **Fix aplicado:** Adicionar keywords mais específicas de tabela bancária e aumentar threshold de chars
- **Status:** ✅ Implementado em 02/04

### Pendência 4 — Contradição acordao_resultado vs acordao_modifica_sentenca
- **Problema:** `acordao_resultado: provido` mas `acordao_modifica_sentenca: false` no mesmo processo
- **Causa:** Possível confusão entre múltiplos acórdãos no processo ou interpretação incorreta
- **Fix:** Validação pós-extração — se `acordao_resultado = provido` e `acordao_modifica_sentenca = false`, registrar em incertezas automaticamente
- **Status:** ✅ Implementado (extrator.py — bloco "Validacao pos-extracao")

### Pendência 5 — Validação campo a campo com laudos reais
- **Problema:** dia_nomeacao (30/março vs 11/fevereiro), pasep_data_inicial (julho vs junho/1978)
- **Causa:** Processo com muitas folhas — data correta pode estar em página de tier baixo
- **Fix:** Aguardar validação manual do cliente com laudo real
- **Status:** ⏳ Aguardando feedback do cliente

---

## Ciclo 3 — 02/04/2026 (Devolutiva: tipos de decisão judicial)

**Fonte:** Documento "PRINCIPAIS TIPOS DE DECISÕES.docx" enviado pelo cliente (Bruno)
**Arquivos copiados para:** `Referências/PRINCIPAIS TIPOS DE DECISÕES.docx`

Este documento explica a hierarquia e função de cada tipo de decisão judicial no contexto da perícia.
Os aprendizados foram incorporados globalmente no pipeline.

### Fix 7 — Hierarquia de decisões era genérica ("documentos oficiais do Tribunal")
- **Problema:** Rule 7 tratava todos os documentos do Tribunal no mesmo nível, sem distinguir Acórdão de Despacho
- **Causa:** Falta de conhecimento detalhado da hierarquia processual
- **Aprendizado do cliente:** Acórdão > Sentença > Embargos de Declaração > Decisão de Saneamento > Decisão Interlocutória > Despacho
- **Fix:** Rule 7 em `regras_absolutas` reescrita com 8 níveis explícitos. Se acórdão alterou parâmetro, prevalece sobre sentença.
- **Arquivo:** `MVP/extrator.py`, `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado

### Fix 8 — Embargos de Declaração não eram extraídos
- **Problema:** Pipeline ignorava Embargos de Declaração — perdia parâmetros complementados por eles
- **Causa:** Não havia regra nem campo para esse tipo de decisão
- **Aprendizado do cliente:** Embargos frequentemente esclarecem omissões críticas (ex: "juros moratórios desde quando?")
- **Fix:** Rule 12 adicionada + novo campo `embargos_declaracao_texto` no SCHEMA
- **Arquivo:** `MVP/extrator.py`
- **Status:** ✅ Implementado

### Fix 9 — Sentença não tinha campo dedicado para parâmetros técnicos
- **Problema:** Parâmetros da sentença eram capturados em campos dispersos; não havia campo para transcrição da sentença
- **Causa:** Pipeline focava na decisão de nomeação, não na sentença como "manual de diretrizes"
- **Aprendizado do cliente:** A sentença é o documento primário de parâmetros quando não há acórdão
- **Fix:** Novo campo `sentenca_texto` no SCHEMA para capturar os trechos de parâmetros da sentença
- **Arquivo:** `MVP/extrator.py`
- **Status:** ✅ Implementado

### Fix 10 — Selecionador não reconhecia Sentença, Acórdão e Embargos como páginas críticas
- **Problema:** Páginas com sentença/acórdão/embargos podiam ter score baixo e cair em tier BAIXA
- **Causa:** `PALAVRAS_CHAVE_DECISAO` listava só variações de "nomeação do perito"
- **Fix:** Expandido para incluir: "julgo procedente/improcedente", "acórdão", "dou/nego provimento", "embargos de declaração", "saneamento", "pontos controvertidos", "decisão monocrática"
- **Arquivo:** `MVP/selecionador_inteligente.py`
- **Status:** ✅ Implementado

---

## Ciclo 4 — 02/04/2026 (Devolutiva: hierarquia das decisões — instâncias)

**Fonte:** Documento "A HIERARQUIA DAS DECISÕES.docx" enviado pelo cliente (Bruno)
**Arquivos copiados para:** `Referências/A HIERARQUIA DAS DECISÕES.docx`

Aprofunda o Ciclo 3 com a estrutura piramidal de instâncias e o conceito correto de Acórdão.

### Fix 11 — Acórdão tratado como tipo de recurso, não como output
- **Problema:** Pipeline buscava o termo "acórdão" sem entender que é o resultado de QUALQUER julgamento de Tribunal
- **Causa:** Falta de conhecimento da estrutura processual — Apelação, Agravo, REsp e RE todos resultam em Acórdão
- **Aprendizado do cliente:** "Não trate Acórdão como tipo de recurso, mas como o Objeto de Saída (Output) de qualquer julgamento feito por um Tribunal"
- **Fix:** Rule 11 reescrita enfatizando que Acórdão é output; `acordao_instancia` novo campo (TJ/TRF/STJ/STF)
- **Arquivo:** `MVP/extrator.py`
- **Status:** ✅ Implementado

### Fix 12 — Sem tratamento de acórdão que ANULA a sentença
- **Problema:** `acordao_resultado` não tinha o valor "anulado" — sentença anulada era tratada como "modificada"
- **Causa:** Schema não previa o caso de anulação completa (diferente de reforma parcial)
- **Aprendizado do cliente:** "Se o Acórdão anular a Sentença, em termos práticos ela deixa de ter valor para a Perícia"
- **Fix:** Novo valor `"anulado"` em `acordao_resultado`; validação pós-extração emite AVISO quando detectado
- **Arquivo:** `MVP/extrator.py`
- **Status:** ✅ Implementado

### Fix 13 — Múltiplos acórdãos sem hierarquia definida
- **Problema:** Se há acórdão do TJ e do STJ no mesmo processo, pipeline não sabia qual usar
- **Causa:** Sem regra de hierarquia entre instâncias de acórdão
- **Aprendizado do cliente:** "O que vale é sempre a decisão da instância mais alta" — STF > STJ > TRF > TJ
- **Fix:** Rule 11 e ATENCAO do prompt instruem: se múltiplos acórdãos, usar o de instância superior
- **Arquivo:** `MVP/extrator.py`, `skills/ipcms-extrair.md`
- **Status:** ✅ Implementado

### Fix 14 — Selecionador não reconhecia tipos de recurso que geram acórdão
- **Problema:** Páginas com "Apelação", "Agravo", "REsp" podiam ter score baixo — perder o acórdão que originou
- **Causa:** `PALAVRAS_CHAVE_DECISAO` não incluía os recursos que originam acórdãos
- **Fix:** Adicionado: apelação, agravo de instrumento, agravo interno, recurso especial, recurso extraordinário, REsp
- **Arquivo:** `MVP/selecionador_inteligente.py`
- **Status:** ✅ Implementado

### Fix 15 — Nome pessoal do perito não reconhecido como IPC-MS
- **Problema:** Em processos mais antigos, o IPC-MS aparece como "HELDER PEREIRA DE FIGUEIREDO" em vez de "Instituto de Perícias Científicas de MS". Pipeline não reconhecia a nomeação.
- **Causa:** Falta de sinônimos para o perito — identificação era só por nome do instituto
- **Aprendizado do cliente:** "HELDER PEREIRA DE FIGUEIREDO também pode ser considerado um sinônimo para IPC"
- **Fix:** Rule 9 adicionada em `regras_absolutas` com todos os sinônimos do IPC-MS; keywords adicionadas ao selecionador
- **Arquivo:** `MVP/extrator.py`, `MVP/selecionador_inteligente.py`
- **Status:** ✅ Implementado

---

## Ciclo 5 — 02/04/2026 (Devolutiva: motor de cálculo e tabela CNJ)

**Fonte:**
- `A SINTAXE DA CORREÇÃO MONETARIA - EXEMPLO REAL.docx`
- `TABELA CNJ COM_API.xlsx`

### Fix 16 — Pipeline não tinha motor de correção monetária
- **Problema:** Extração captura índices e valores dos processos, mas o sistema não calculava a correção — o perito precisava fazer manualmente na planilha
- **Aprendizado do cliente:** Fórmula exata definida: `Fator_hoje = Fator_ontem × (1 + índice_mês / dias_no_mês)`. Resultado = `Valor × (Fator_DataFinal / Fator_DataOrigem)`. Fonte: BCB SGS API (JSON). Base histórica: 01/01/1985.
- **Teste de referência:** R$ 1.500,00 em 13/07/2016 → R$ 2.346,00 em 28/02/2026 (IPCA)
- **Fix:** Criado `MVP/calculadora_monetaria.py` com: busca BCB API, cache local, fator diário, `corrigir_valor()`
- **Status:** ✅ Implementado

> **⚠️ Trap de implementação — Passo 4 do docx é ambíguo:**
> O documento diz "Resultado = Valor × Variação do Índice", mas "Variação" no contexto deles
> significa **F2/F1** (o fator absoluto, ex: 1.5497), não a variação percentual pura (ex: 0.5497).
> A implementação correta é `Valor × (Fator_Final / Fator_Origem)`.
> Se implementado como `Valor × (1 + 0.5497)` o resultado coincide, mas se implementado como
> `Valor × 0.5497` o resultado seria errado (deflação). Cuidado ao ler a planilha CNJ:
> a coluna G ("Variação") armazena `F2/F1 - 1`, não `F2/F1`.

> **⚠️ Trap de implementação — BCB API campo `valor`:**
> A API SGS do BCB retorna o campo `valor` como string percentual (ex: `"3.45"` = 3,45%).
> Para usar no cálculo como decimal: `float(valor) / 100 = 0.0345`.
> A planilha IPCA_api do xlsx armazena o valor multiplicado por 100 (345), o que pode confundir
> na leitura direta da planilha. Sempre usar a API diretamente, não importar da planilha.

### Fix 17 — Pipeline não calculava honorários periciais (Res. CNJ 232/2016)
- **Problema:** Tabela de honorários do CNJ não estava integrada — valores ficavam desatualizados ou eram calculados manualmente
- **Aprendizado do cliente:** Tabela base em 13/07/2016, indexada pelo IPCA-E anualmente em janeiro. Juiz pode multiplicar por até 5×.
- **Fix:** Criado `MVP/honorarios_cnj.py` com: tabela base Contábil (1.1–1.5), inferência do código CNJ por tipo_acao/objeto_pericia, `calcular_honorarios()`
- **Status:** ✅ Implementado

---

## Template para novos ciclos

```
## Ciclo N — DD/MM/AAAA (descrição do teste)

**Processos:** LXXXX.XXX, ...
**Fonte:** [relatório técnico / validação manual / teste automatizado]

### Problema N
- **Problema:**
- **Causa:**
- **Fix:**
- **Arquivo:**
- **Status:** ✅ Implementado / 🔄 Pendente / ⏳ Aguardando
```
