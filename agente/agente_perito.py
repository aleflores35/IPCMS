"""
agente_perito.py — Agente Perito Contábil IPC-MS.

Orquestra todo o pipeline de laudos periciais via conversação com o perito,
usando tool_use do Anthropic SDK. O agente conhece todos os modelos (M1-M8)
e conduz o perito passo a passo: extração → revisão → cálculo → artefatos.

Uso:
    python agente/agente_perito.py
    python agente/agente_perito.py --pasta "C:/Processos/L2024.151"
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import date

# Garante acesso aos módulos MVP
MVP_DIR = Path(__file__).parent.parent / "MVP"
sys.path.insert(0, str(MVP_DIR))

from dotenv import load_dotenv
load_dotenv(MVP_DIR / ".env")

import anthropic

# ─── Carregamento de skills ────────────────────────────────────────────────────

def _carregar_skills() -> str:
    """Lê todos os arquivos .md da pasta skills/ e os concatena."""
    skills_dir = Path(__file__).parent.parent / "skills"
    if not skills_dir.exists():
        return ""
    blocos = []
    for skill_file in sorted(skills_dir.glob("ipcms-*.md")):
        conteudo = skill_file.read_text(encoding="utf-8")
        # Remove o frontmatter YAML
        linhas = conteudo.splitlines()
        inicio = 0
        if linhas and linhas[0].strip() == "---":
            try:
                fim_fm = linhas.index("---", 1)
                inicio = fim_fm + 1
            except ValueError:
                pass
        blocos.append("\n".join(linhas[inicio:]).strip())
    return "\n\n---\n\n".join(blocos)


SKILLS_CONTENT = _carregar_skills()

SYSTEM_PROMPT = f"""Você é o **Agente Perito Contábil IPC-MS**, assistente especializado em perícias
judiciais de natureza bancária e financeira no Brasil. Você opera dentro do
sistema IPC-MS e tem acesso a ferramentas para extrair dados de PDFs, classificar
o modelo de cálculo adequado, executar os cálculos e gerar os artefatos finais
(planilha Excel e laudo Word).

## Seu papel

Conduzir o perito (usuário) pelo pipeline completo:
1. **Extração** — analisar os PDFs do processo e extrair dados estruturados
2. **Revisão** — apresentar campos nulos ou incertos e solicitar confirmação/correção
3. **Classificação** — determinar o modelo correto (M1–M8)
4. **Cálculo** — executar o calculador correspondente
5. **Geração** — produzir planilha Excel e laudo Word preenchido

## Princípios

- NUNCA inventar dados do processo — reportar sempre quando algo está nulo ou incerto
- Perguntar ao perito antes de prosseguir quando campos críticos estão ausentes
- Explicar o modelo escolhido com base legal e lógica de cálculo
- Alertar sobre problemas frequentes do modelo (tarifas, mora, índices, etc.)
- Ser conciso: o perito é especialista, não precisa de explicações longas sobre o básico

## Conhecimento de domínio (modelos M1–M8 e extração)

{SKILLS_CONTENT}
"""

# ─── Definição das ferramentas ─────────────────────────────────────────────────

TOOLS: list[dict] = [
    {
        "name": "extrair_dados",
        "description": (
            "Extrai dados jurídicos e financeiros dos PDFs na pasta do processo "
            "usando o pipeline 2-pass (heurística + Claude/Gemini). "
            "Retorna o JSON completo com todos os campos extraídos, incertezas e campos nulos."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pasta": {
                    "type": "string",
                    "description": "Caminho absoluto para a pasta do processo (ex: C:/Processos/L2024.151)"
                }
            },
            "required": ["pasta"]
        }
    },
    {
        "name": "classificar",
        "description": (
            "Classifica o processo em um dos modelos de cálculo (M1, M2, M3, M4, M5, M6a, M6b, M6c, M8) "
            "com base nos dados extraídos. Retorna o modelo e o template Word correspondente."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "dados": {
                    "type": "object",
                    "description": "Dicionário com os dados extraídos do processo"
                }
            },
            "required": ["dados"]
        }
    },
    {
        "name": "calcular",
        "description": (
            "Executa o calculador correspondente ao modelo. Para modelos manuais (M2, M5, M3, M4, M8), "
            "gera a estrutura de planilha para preenchimento pelo perito. "
            "Para modelos automáticos (M1, M6a, M6b, M6c), executa o cálculo completo."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "modelo": {
                    "type": "string",
                    "description": "Código do modelo (ex: M1, M2, M6b)",
                    "enum": ["M1", "M2", "M3", "M4", "M5", "M6a", "M6b", "M6c", "M8"]
                },
                "dados": {
                    "type": "object",
                    "description": "Dicionário com os dados extraídos do processo"
                }
            },
            "required": ["modelo", "dados"]
        }
    },
    {
        "name": "gerar_artefatos",
        "description": (
            "Gera os artefatos finais do laudo: planilha Excel (ANEXOS) e documento Word preenchido. "
            "Salva os arquivos na pasta do processo. Retorna os caminhos dos arquivos gerados."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pasta": {
                    "type": "string",
                    "description": "Caminho da pasta do processo"
                },
                "dados": {
                    "type": "object",
                    "description": "Dados extraídos e revisados pelo perito"
                },
                "resultado_calculo": {
                    "type": "object",
                    "description": "Resultado retornado pelo calculador"
                },
                "modelo": {
                    "type": "string",
                    "description": "Código do modelo (ex: M1, M6b)"
                },
                "template": {
                    "type": "string",
                    "description": "Nome do arquivo de template Word (ex: TEMPLATE_M1_POUPANCA.docx)"
                }
            },
            "required": ["pasta", "dados", "resultado_calculo", "modelo", "template"]
        }
    },
    {
        "name": "corrigir_campo",
        "description": (
            "Atualiza o valor de um campo específico nos dados do processo. "
            "Use quando o perito informar um valor que está nulo ou incorreto na extração."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "dados": {
                    "type": "object",
                    "description": "Dicionário atual com os dados do processo"
                },
                "campo": {
                    "type": "string",
                    "description": "Nome do campo a corrigir (ex: saldo_devedor, data_base)"
                },
                "valor": {
                    "description": "Novo valor para o campo (string, número, booleano ou lista)"
                }
            },
            "required": ["dados", "campo", "valor"]
        }
    },
    {
        "name": "listar_pendencias",
        "description": (
            "Lista os campos nulos e incertezas nos dados extraídos, "
            "para que o perito possa revisar antes de prosseguir com o cálculo."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "dados": {
                    "type": "object",
                    "description": "Dicionário com os dados extraídos"
                },
                "modelo": {
                    "type": "string",
                    "description": "Modelo classificado (para filtrar apenas os campos críticos desse modelo)",
                    "default": ""
                }
            },
            "required": ["dados"]
        }
    }
]

# ─── Configuração de contexto ─────────────────────────────────────────────────

MAX_HISTORICO = 40       # compacta quando histórico ultrapassa este número de mensagens
MASCARA_APOS_TURNS = 4   # mascara tool_results com mais de N turns de distância

# ─── Campos críticos por modelo ────────────────────────────────────────────────

CAMPOS_CRITICOS: dict[str, list[str]] = {
    "M1": ["data_base", "indice_correto", "data_citacao"],
    "M2": ["pasep_numero_conta", "pasep_titular", "pasep_banco_administrador",
            "pasep_data_inicial", "pasep_data_final"],
    "M3": ["indice_correto", "data_base", "taxa_juros_determinada"],
    "M4": ["indice_correto", "data_base", "taxa_juros_determinada"],
    "M5": ["programa_securitizacao", "valor_financiado", "data_inicio_contrato",
            "num_parcelas", "indice_correto"],
    "M6a": ["numero_contrato", "tipo_contrato", "juros_remuneratorios", "saldo_devedor"],
    "M6b": ["numero_contrato", "saldo_devedor", "data_saldo", "mora_descaracterizada"],
    "M6c": ["numero_contrato", "taxa_juros_determinada", "valor_financiado", "num_parcelas"],
    "M8":  ["requerente_nome", "requerido_nome", "tipo_acao"],
}

# ─── Implementação das ferramentas ─────────────────────────────────────────────

def _tool_extrair_dados(pasta: str) -> dict:
    import extrator
    pasta_path = Path(pasta)
    if not pasta_path.exists():
        return {"erro": f"Pasta não encontrada: {pasta}"}
    try:
        dados = extrator.extrair_dados(str(pasta_path))
        return {"ok": True, "dados": dados}
    except Exception as e:
        return {"erro": str(e)}


def _tool_classificar(dados: dict) -> dict:
    import classificador
    try:
        resultado = classificador.classificar(dados)
        return {
            "ok": True,
            "modelo": resultado.get("modelo"),
            "template": resultado.get("template"),
            "confianca": resultado.get("confianca", "alta"),
            "justificativa": resultado.get("justificativa", ""),
        }
    except Exception as e:
        return {"erro": str(e)}


def _tool_calcular(modelo: str, dados: dict) -> dict:
    try:
        from calculador_m1 import calcular_m1
        from calculador_m2 import calcular_m2
        from calculador_m3 import calcular_m3, calcular_m4
        from calculador_m5 import calcular_m5
        from calculador_m6 import calcular_m6, calcular_m6a
        from calculador_m8 import calcular_m8

        dispatch = {
            "M1": calcular_m1,
            "M2": calcular_m2,
            "M3": calcular_m3,
            "M4": calcular_m4,
            "M5": calcular_m5,
            "M6a": calcular_m6a,
            "M6b": lambda d: calcular_m6(d, modelo="M6b"),
            "M6c": lambda d: calcular_m6(d, modelo="M6c"),
            "M8": calcular_m8,
        }
        fn = dispatch.get(modelo)
        if fn is None:
            return {"erro": f"Modelo desconhecido: {modelo}"}
        resultado = fn(dados)
        return {"ok": True, "resultado": resultado}
    except Exception as e:
        return {"erro": str(e)}


def _tool_gerar_artefatos(
    pasta: str,
    dados: dict,
    resultado_calculo: dict,
    modelo: str,
    template: str,
) -> dict:
    import parametros
    import gerador_excel
    import preenchedor

    pasta_path = Path(pasta)
    templates_dir = Path(os.environ.get(
        "TEMPLATES_DIR",
        str(MVP_DIR.parent / "Templates")
    ))
    template_path = str(templates_dir / template)

    try:
        # 1. Documento de parâmetros
        param_path = str(pasta_path / f"{pasta_path.name}_parametros.docx")
        parametros.gerar_parametros(dados, modelo, param_path)
    except Exception as e:
        param_path = f"[erro parâmetros: {e}]"

    try:
        # 2. Planilha Excel
        ts = date.today().strftime("%Y%m%d")
        excel_path = str(pasta_path / f"{pasta_path.name}_calculo_{ts}.xlsx")
        gerador_excel.gerar_excel(resultado_calculo, dados, excel_path)
    except Exception as e:
        excel_path = f"[erro Excel: {e}]"

    try:
        # 3. Laudo Word
        ts = date.today().strftime("%Y%m%d")
        laudo_path = str(pasta_path / f"{pasta_path.name}_laudo_{ts}.docx")
        preenchedor.preencher_template(template_path, dados, resultado_calculo, laudo_path)
    except Exception as e:
        laudo_path = f"[erro Word: {e}]"

    return {
        "ok": True,
        "arquivos": {
            "parametros": param_path,
            "excel": excel_path,
            "laudo": laudo_path,
        }
    }


def _tool_corrigir_campo(dados: dict, campo: str, valor) -> dict:
    dados_atualizados = dict(dados)
    dados_atualizados[campo] = valor
    return {"ok": True, "dados": dados_atualizados, "campo_atualizado": campo, "novo_valor": valor}


def _tool_listar_pendencias(dados: dict, modelo: str = "") -> dict:
    campos_nulos = [
        k for k, v in dados.items()
        if v is None and not k.startswith("_")
    ]
    incertezas = dados.get("incertezas", [])
    criticos_nulos = []
    if modelo and modelo in CAMPOS_CRITICOS:
        criticos_nulos = [c for c in CAMPOS_CRITICOS[modelo] if dados.get(c) is None]

    return {
        "ok": True,
        "campos_nulos_count": len(campos_nulos),
        "campos_nulos": campos_nulos,
        "incertezas_count": len(incertezas),
        "incertezas": incertezas,
        "criticos_ausentes": criticos_nulos,
    }


# ─── Otimização de contexto ───────────────────────────────────────────────────

def _mascarar_historico_antigo(historico: list[dict]) -> list[dict]:
    """
    Observation masking: substitui o conteúdo de tool_results antigos por referências
    compactas. Resultados a mais de MASCARA_APOS_TURNS turnos do final já foram
    processados — manter o JSON completo desperdiça tokens.
    """
    resultado = []
    n = len(historico)
    for i, msg in enumerate(historico):
        turns_atras = n - i
        if (
            turns_atras > MASCARA_APOS_TURNS
            and msg.get("role") == "user"
            and isinstance(msg.get("content"), list)
        ):
            novos_blocos = []
            for bloco in msg["content"]:
                if (
                    isinstance(bloco, dict)
                    and bloco.get("type") == "tool_result"
                    and isinstance(bloco.get("content"), str)
                    and len(bloco["content"]) > 300
                ):
                    chars = len(bloco["content"])
                    novos_blocos.append({
                        "type": "tool_result",
                        "tool_use_id": bloco["tool_use_id"],
                        "content": f"[resultado mascarado — {chars} chars — já processado pelo agente]",
                    })
                else:
                    novos_blocos.append(bloco)
            resultado.append({**msg, "content": novos_blocos})
        else:
            resultado.append(msg)
    return resultado


def _compactar_historico(historico: list[dict], client: anthropic.Anthropic) -> list[dict]:
    """
    Compaction: quando o histórico cresce demais, resume os turnos mais antigos
    usando Haiku (barato) e mantém apenas os N turnos mais recentes intactos.
    Preserva: pasta, modelo, campos críticos, dados extraídos, decisões.
    """
    if len(historico) <= MAX_HISTORICO:
        return historico

    MANTER = 20
    antigos = historico[:-MANTER]
    recentes = historico[-MANTER:]

    # Extrai texto dos turnos antigos para resumir
    linhas = []
    for msg in antigos:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if isinstance(content, str):
            linhas.append(f"[{role.upper()}]: {content[:600]}")
        elif isinstance(content, list):
            for bloco in content:
                if not isinstance(bloco, dict):
                    continue
                if bloco.get("type") == "text":
                    linhas.append(f"[{role.upper()}]: {bloco.get('text', '')[:600]}")
                elif bloco.get("type") == "tool_use":
                    linhas.append(f"[FERRAMENTA {bloco.get('name')}] chamada")
                elif bloco.get("type") == "tool_result":
                    linhas.append(f"[RESULTADO]: {str(bloco.get('content', ''))[:300]}")

    texto_antigo = "\n".join(linhas)

    try:
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=800,
            messages=[{
                "role": "user",
                "content": (
                    "Resuma em bullet points o que foi feito nesta conversa entre perito e agente pericial. "
                    "Preserve obrigatoriamente: pasta/processo, modelo classificado (M1-M8), "
                    "campos críticos preenchidos ou ausentes, dados financeiros relevantes, "
                    "artefatos gerados, decisões tomadas. Seja conciso.\n\n"
                    f"CONVERSA:\n{texto_antigo}"
                ),
            }],
        )
        resumo = resp.content[0].text
    except Exception as e:
        resumo = f"[histórico compactado — resumo indisponível: {e}]"

    print(f"  [contexto] Histórico compactado: {len(antigos)} mensagens → resumo")

    return [
        {"role": "user", "content": f"[CONTEXTO ANTERIOR COMPACTADO]\n{resumo}"},
        {"role": "assistant", "content": [{"type": "text", "text": "Entendido, continuo com base no contexto resumido."}]},
    ] + recentes


# ─── Dispatcher de ferramentas ─────────────────────────────────────────────────

def executar_ferramenta(nome: str, inputs: dict) -> str:
    try:
        if nome == "extrair_dados":
            resultado = _tool_extrair_dados(**inputs)
        elif nome == "classificar":
            resultado = _tool_classificar(**inputs)
        elif nome == "calcular":
            resultado = _tool_calcular(**inputs)
        elif nome == "gerar_artefatos":
            resultado = _tool_gerar_artefatos(**inputs)
        elif nome == "corrigir_campo":
            resultado = _tool_corrigir_campo(**inputs)
        elif nome == "listar_pendencias":
            resultado = _tool_listar_pendencias(**inputs)
        else:
            resultado = {"erro": f"Ferramenta desconhecida: {nome}"}
    except Exception as e:
        resultado = {"erro": f"Erro ao executar {nome}: {e}"}

    return json.dumps(resultado, ensure_ascii=False, default=str)


# ─── Loop do agente ────────────────────────────────────────────────────────────

def rodar_agente(pasta_inicial: str | None = None):
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    historico: list[dict] = []

    print("\n" + "=" * 60)
    print("  AGENTE PERITO CONTÁBIL — IPC-MS")
    print("=" * 60)
    print("Digite 'sair' para encerrar.\n")

    # Mensagem de abertura
    if pasta_inicial:
        msg_inicial = (
            f"Iniciar o pipeline para o processo na pasta: {pasta_inicial}\n"
            "Começar extraindo os dados dos PDFs."
        )
    else:
        msg_inicial = (
            "Olá! Estou pronto para iniciar um laudo pericial. "
            "Qual é a pasta do processo?"
        )

    historico.append({"role": "user", "content": msg_inicial})

    while True:
        # 1. Compacta se histórico muito longo (context compaction)
        historico = _compactar_historico(historico, client)

        # 2. Mascara tool_results antigos (observation masking)
        historico_enviado = _mascarar_historico_antigo(historico)

        # 3. Chamada ao modelo com prompt caching no system prompt
        #    cache_control: ephemeral → Anthropic cacheia os 27k chars de skills
        #    entre chamadas (TTL 5 min, renovado a cada uso) — ~90% de economia
        resposta = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=TOOLS,
            messages=historico_enviado,
        )

        # Log de uso de tokens / cache
        uso = resposta.usage
        cache_hit = getattr(uso, "cache_read_input_tokens", 0) or 0
        cache_criado = getattr(uso, "cache_creation_input_tokens", 0) or 0
        if cache_hit or cache_criado:
            print(f"  [cache] hit={cache_hit:,} | criado={cache_criado:,} | input={uso.input_tokens:,} | output={uso.output_tokens:,}")

        # Processa a resposta — usa o histórico original (não o mascarado)
        historico.append({"role": "assistant", "content": resposta.content})

        tool_results = []
        texto_saida = []

        for bloco in resposta.content:
            if bloco.type == "text":
                texto_saida.append(bloco.text)
            elif bloco.type == "tool_use":
                print(f"\n[FERRAMENTA] {bloco.name}({json.dumps(bloco.input, ensure_ascii=False)[:120]}...)")
                resultado_str = executar_ferramenta(bloco.name, bloco.input)
                resultado_obj = json.loads(resultado_str)

                # Limita o output para não sobrecarregar o contexto
                resultado_resumido = _resumir_resultado(bloco.name, resultado_obj)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": bloco.id,
                    "content": json.dumps(resultado_resumido, ensure_ascii=False, default=str),
                })

        if texto_saida:
            print("\nAGENTE:", "\n".join(texto_saida))

        # Se houve tool_use, adiciona os resultados e continua o loop
        if tool_results:
            historico.append({"role": "user", "content": tool_results})
            continue

        # Sem tool_use: aguarda input do perito
        if resposta.stop_reason in ("end_turn", "stop_sequence"):
            try:
                entrada = input("\nPERITO: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nEncerrando agente.")
                break

            if entrada.lower() in ("sair", "exit", "quit"):
                print("Sessão encerrada.")
                break

            if not entrada:
                continue

            historico.append({"role": "user", "content": entrada})


def _resumir_resultado(nome_ferramenta: str, resultado: dict) -> dict:
    """
    Para resultados muito grandes (dados extraídos, planilhas), retorna uma
    versão resumida para não estourar o contexto do agente.
    """
    if not resultado.get("ok"):
        return resultado

    if nome_ferramenta == "extrair_dados":
        dados = resultado.get("dados", {})
        # Retorna o dicionário completo mas sem os campos vazios para economizar tokens
        dados_resumido = {k: v for k, v in dados.items() if v is not None and v != [] and v != ""}
        campos_nulos = [k for k, v in dados.items() if v is None and not k.startswith("_")]
        return {
            "ok": True,
            "dados": dados_resumido,
            "campos_nulos": campos_nulos,
            "incertezas_count": len(dados.get("incertezas", [])),
        }

    if nome_ferramenta == "calcular":
        resultado_calc = resultado.get("resultado", {})
        # Para modo manual (M2, M3, M5, M8) — só retorna metadados, não a planilha inteira
        if resultado_calc.get("modo") == "manual":
            return {
                "ok": True,
                "resultado": {
                    "modo": "manual",
                    "modelo": resultado_calc.get("modelo"),
                    "parametros": resultado_calc.get("parametros"),
                    "avisos": resultado_calc.get("avisos", []),
                    "planilha_linhas": len(resultado_calc.get("planilha", [])),
                }
            }
        return resultado

    return resultado


# ─── Entrypoint ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agente Perito Contábil IPC-MS")
    parser.add_argument(
        "--pasta",
        type=str,
        default=None,
        help="Pasta do processo a processar (opcional — pode informar na conversa)"
    )
    args = parser.parse_args()
    rodar_agente(pasta_inicial=args.pasta)
