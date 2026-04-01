"""
app.py — Interface Streamlit IPC-MS
Fluxo em 3 etapas:
  1. Seleção da pasta do processo
  2. Revisão e correção dos dados extraídos
  3. Geração do laudo (cálculos + planilha + Word)
"""

import streamlit as st
import os
import sys
import json
import io
import contextlib
from pathlib import Path
from datetime import datetime

# ── Paths ─────────────────────────────────────────────────────────────────────
current_dir = os.path.dirname(os.path.abspath(__file__))
mvp_dir = os.path.join(current_dir, "MVP")
if mvp_dir not in sys.path:
    sys.path.insert(0, mvp_dir)

from dotenv import load_dotenv
load_dotenv(Path(mvp_dir) / ".env")

try:
    import main as engine
    import extrator
    import classificador
    import parametros
    import preenchedor
    import gerador_excel
    from calculador_m1 import calcular_m1
    from calculador_m6 import calcular_m6, calcular_m6a
    from calculador_m8 import calcular_m8
except ImportError as e:
    st.error(f"Erro ao carregar módulos do MVP: {e}")
    st.stop()

# ── Página ────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="IPC-MS | Gerador de Laudos",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS mínimo ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.campo-alerta  { background:#fff3cd; border-left:4px solid #ffc107; padding:12px; border-radius:8px; margin-bottom:10px; color:#856404; }
.campo-erro    { background:#f8d7da; border-left:4px solid #dc3545; padding:12px; border-radius:8px; margin-bottom:10px; color:#721c24; }
.campo-ok      { background:#d4edda; border-left:4px solid #28a745; padding:12px; border-radius:8px; margin-bottom:10px; color:#155724; }
.sovereign-card { 
    background: rgba(255, 255, 255, 0.05); 
    backdrop-filter: blur(10px); 
    border-radius: 15px; 
    padding: 20px; 
    border: 1px solid rgba(255, 255, 255, 0.1);
    margin-bottom: 20px;
}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    logo_path = os.path.join(current_dir, "Templates", "logo_ipcms.png")
    if os.path.exists(logo_path):
        st.image(logo_path, width=130)
    st.markdown("## IPC-MS")
    st.caption("Automação de Laudos Periciais")
    st.markdown("---")
    
    st.markdown("**Configurações de API**")
    anthropic_key = st.text_input("Chave Claude (Anthropic)", type="password",
                                   value=os.getenv("ANTHROPIC_API_KEY", ""),
                                   key="api_key_anthropic")
    gemini_key    = st.text_input("Chave Gemini (Google)", type="password",
                                   value=os.getenv("GEMINI_API_KEY", ""),
                                   key="api_key_gemini")
    
    if anthropic_key:
        os.environ["ANTHROPIC_API_KEY"] = anthropic_key
    if gemini_key:
        os.environ["GEMINI_API_KEY"] = gemini_key

    st.markdown("---")
    st.caption(f"v2.5 | {datetime.now().strftime('%d/%m/%Y')}")


# ── Estado da sessão ──────────────────────────────────────────────────────────
if "etapa" not in st.session_state:
    st.session_state.etapa = 1
if "dados" not in st.session_state:
    st.session_state.dados = {}
if "modelo" not in st.session_state:
    st.session_state.modelo = ""
if "template" not in st.session_state:
    st.session_state.template = ""
if "pasta" not in st.session_state:
    st.session_state.pasta = ""

# ── ROTEAMENTO DE MÓDULOS ─────────────────────────────────────────────────────
# ── MÓDULO OPERACIONAL: Gerador de Laudos ─────────────────────────────────
# ── Barra de progresso visual ──────────────────────────────────────────────
etapas = ["1 — Seleção", "2 — Revisão", "3 — Geração"]
cols_prog = st.columns(3)
for i, (col, label) in enumerate(zip(cols_prog, etapas), start=1):
    with col:
        if i == st.session_state.etapa:
            st.markdown(f"<div class='campo-ok'><b>{label}</b></div>", unsafe_allow_html=True)
        elif i < st.session_state.etapa:
            st.markdown(f"<div class='campo-ok'>{label} ✓</div>", unsafe_allow_html=True)
        else:
            st.markdown(f"<div style='color:#aaa;padding:8px'>{label}</div>", unsafe_allow_html=True)

st.markdown("---")


# ══════════════════════════════════════════════════════════════════════════════
# ETAPA 1 — Seleção da pasta e extração
# ══════════════════════════════════════════════════════════════════════════════
if st.session_state.etapa == 1:
    st.markdown("### Etapa 1 — Selecione a pasta do processo")

    pasta_input = st.text_input(
        "Caminho da pasta do processo:",
        value=st.session_state.pasta,
        placeholder="Ex: C:/Processos/L2024.151",
        key="pasta_input_operacional"
    )

    col_btn1, col_btn2 = st.columns([2, 3])
    with col_btn1:
        iniciar = st.button("EXTRAIR DADOS DO PROCESSO", type="primary", use_container_width=True)

    if iniciar:
        if not pasta_input or not os.path.isdir(pasta_input):
            st.error("Pasta não encontrada. Verifique o caminho.")
        elif not anthropic_key:
            st.error("Configure a chave da Anthropic na barra lateral.")
        else:
            st.session_state.pasta = pasta_input
            log_buf = io.StringIO()

            with st.status("Extraindo dados do processo...", expanded=True) as status:
                st.write("Lendo PDFs e classificando páginas...")
                try:
                    with contextlib.redirect_stdout(log_buf):
                        dados = extrator.extrair_dados(pasta_input)
                        modelo, template = classificador.classificar(dados)

                    st.session_state.dados   = dados
                    st.session_state.modelo  = modelo
                    st.session_state.template = template
                    st.session_state.etapa   = 2
                    status.update(label="Extração concluída!", state="complete")
                    st.rerun()

                except Exception as e:
                    status.update(label="Erro na extração", state="error")
                    st.error(f"Erro: {e}")
                    with st.expander("Log"):
                        st.code(log_buf.getvalue())

    # Info lateral
    with st.expander("Como usar"):
        st.markdown("""
1. Certifique-se que a pasta contém **apenas os PDFs do processo judicial** (sem laudos anteriores)
2. Insira o caminho completo da pasta
3. Clique em **Extrair Dados**
4. Na próxima tela, revise e corrija os dados antes de gerar o laudo
        """)


# ══════════════════════════════════════════════════════════════════════════════
# ETAPA 2 — Revisão e correção dos dados
# ══════════════════════════════════════════════════════════════════════════════
elif st.session_state.etapa == 2:
    dados = st.session_state.dados
    incertezas_lista = dados.get("incertezas") or []
    campos_com_incerteza = {i.get("campo"): i.get("problema") for i in incertezas_lista if isinstance(i, dict)}
    campos_nulos = dados.get("_campos_ainda_nulos") or []

    st.markdown("### Etapa 2 — Revisão dos dados extraídos")
    st.caption(f"Processo: {dados.get('numero_processo', '—')} | Pasta: {st.session_state.pasta}")

    # Alertas globais
    if campos_nulos:
        st.warning(f"⚠️ {len(campos_nulos)} campo(s) crítico(s) não foram encontrados automaticamente: "
                   f"**{', '.join(campos_nulos)}** — preencha abaixo.")
    if campos_com_incerteza:
        st.info(f"ℹ️ {len(campos_com_incerteza)} campo(s) com dúvida identificada — verifique os destaques abaixo.")

    # ── Modelo classificado ───────────────────────────────────────────────────
    st.markdown("#### Modelo de Cálculo")
    MODELOS_OPCOES = {
        "M1":  "M1 — Poupança / Plano Verão",
        "M2":  "M2 — PASEP",
        "M3":  "M3 — Cédula Rural / Collor",
        "M4":  "M4 — Cédula Rural / Revisão",
        "M5":  "M5 — Securitização PESA/RECOOP",
        "M6a": "M6a — Contrato Bancário / Auditoria",
        "M6b": "M6b — Contrato Bancário / Mora",
        "M6c": "M6c — Contrato Bancário / Revisão",
        "M8":  "M8 — Exigir Contas",
    }
    modelo_selecionado = st.selectbox(
        "Modelo identificado automaticamente (altere se necessário):",
        options=list(MODELOS_OPCOES.keys()),
        format_func=lambda x: MODELOS_OPCOES[x],
        index=list(MODELOS_OPCOES.keys()).index(st.session_state.modelo)
               if st.session_state.modelo in MODELOS_OPCOES else 0,
    )

    st.markdown("---")

    # ── Função auxiliar para renderizar campo editável ────────────────────────
    def campo(label: str, chave: str, multiline: bool = False, altura: int = 80) -> str:
        valor_atual = dados.get(chave) or ""
        tem_incerteza = chave in campos_com_incerteza
        eh_nulo = chave in campos_nulos or not valor_atual

        if tem_incerteza:
            st.markdown(f"<div class='campo-alerta'>⚠️ <b>{label}</b>: {campos_com_incerteza[chave]}</div>",
                        unsafe_allow_html=True)
        elif eh_nulo:
            st.markdown(f"<div class='campo-erro'>❌ <b>{label}</b>: não encontrado — preencha manualmente</div>",
                        unsafe_allow_html=True)

        key_widget = f"campo_{chave}"
        if multiline:
            return st.text_area(label, value=str(valor_atual), height=altura, key=key_widget, label_visibility="collapsed")
        else:
            return st.text_input(label, value=str(valor_atual), key=key_widget, label_visibility="collapsed")

    # ── Grupos de campos ──────────────────────────────────────────────────────
    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown("#### Identificação do Processo")
        dados["numero_processo"]  = campo("Número CNJ", "numero_processo")
        dados["tipo_acao"]        = campo("Tipo de Ação", "tipo_acao")
        dados["vara_comarca"]     = campo("Vara / Comarca", "vara_comarca")
        dados["juiz_nome"]        = campo("Nome do Juiz(a)", "juiz_nome")
        dados["juiz_qualificacao"]= campo("Qualificação do Juiz(a)", "juiz_qualificacao")

        st.markdown("#### Partes")
        dados["requerente_nome"]  = campo("Requerente (Autor)", "requerente_nome")
        dados["requerido_nome"]   = campo("Requerido (Réu)", "requerido_nome")

        st.markdown("#### Nomeação do Perito")
        c1, c2, c3 = st.columns(3)
        with c1:
            dados["dia_nomeacao"]  = campo("Dia", "dia_nomeacao")
        with c2:
            dados["mes_nomeacao"]  = campo("Mês", "mes_nomeacao")
        with c3:
            dados["ano_nomeacao"]  = campo("Ano", "ano_nomeacao")
        dados["dia_nomeacao_extenso"] = campo("Dia por extenso", "dia_nomeacao_extenso")
        dados["fls_nomeacao"]     = campo("Fls. da Nomeação", "fls_nomeacao")

    with col_b:
        st.markdown("#### Objeto e Decisão Judicial")
        dados["objeto_pericia"]           = campo("Objeto (resumo)", "objeto_pericia")
        dados["objeto_pericia_detalhado"] = campo("Objeto (detalhado)", "objeto_pericia_detalhado", multiline=True, altura=80)
        dados["fls_decisao"]              = campo("Fls. da Decisão", "fls_decisao")
        dados["decisao_judicial_texto"]   = campo("Texto da Decisão (literal)", "decisao_judicial_texto", multiline=True, altura=150)

    st.markdown("---")
    st.markdown("#### Parâmetros Financeiros")
    col_c, col_d = st.columns(2)

    with col_c:
        dados["produto_financeiro"]    = campo("Produto Financeiro", "produto_financeiro")
        dados["numero_conta"]          = campo("Número da Conta / Contrato", "numero_conta")
        dados["agencia_banco"]         = campo("Agência / Banco", "agencia_banco")
        dados["mes_referencia"]        = campo("Mês de Referência", "mes_referencia")
        dados["indice_correto"]        = campo("Índice Correto (deveria ser aplicado)", "indice_correto")
        dados["indice_aplicado"]       = campo("Índice Aplicado (banco aplicou)", "indice_aplicado")

    with col_d:
        dados["juros_remuneratorios"]  = campo("Juros Remuneratórios", "juros_remuneratorios")
        dados["juros_moratorios"]      = campo("Juros Moratórios", "juros_moratorios")
        dados["capitalizacao"]         = campo("Capitalização", "capitalizacao")
        dados["data_base"]             = campo("Data Base dos Cálculos", "data_base")
        dados["data_citacao"]          = campo("Data da Citação", "data_citacao")

    # Campos M6a (mostra se modelo for M6a)
    if modelo_selecionado == "M6a":
        st.markdown("#### Parâmetros do Contrato (M6a)")
        col_e, col_f = st.columns(2)
        with col_e:
            dados["numero_contrato"]       = campo("Número do Contrato", "numero_contrato")
            dados["tipo_contrato"]         = campo("Tipo do Contrato", "tipo_contrato")
            dados["data_emissao_contrato"] = campo("Data de Emissão", "data_emissao_contrato")
            dados["limite_credito"]        = campo("Limite de Crédito", "limite_credito")
        with col_f:
            dados["comissao_permanencia"]  = campo("Comissão de Permanência", "comissao_permanencia")
            dados["multa_contratual"]      = campo("Multa Contratual", "multa_contratual")
            dados["saldo_devedor"]         = campo("Saldo Devedor (banco)", "saldo_devedor")
            dados["data_saldo"]            = campo("Data do Saldo", "data_saldo")

    st.markdown("---")
    st.markdown("#### Quesitos")
    dados["quesitos_requerente"] = campo("Quesitos do Requerente", "quesitos_requerente", multiline=True, altura=80)
    dados["texto_quesitos"]      = campo("Quesitos do Requerido", "texto_quesitos", multiline=True, altura=200)

    # Incertezas e campos ausentes (apenas para visualização)
    if campos_com_incerteza or campos_nulos:
        with st.expander("Ver relatório de dúvidas e campos ausentes"):
            if campos_com_incerteza:
                st.markdown("**Dúvidas identificadas pela IA:**")
                for campo_nome, problema in campos_com_incerteza.items():
                    st.markdown(f"- **{campo_nome}**: {problema}")
            if campos_nulos:
                st.markdown("**Campos não encontrados:**")
                for c in campos_nulos:
                    st.markdown(f"- {c}")
            ausentes = dados.get("paginas_criticas_ausentes")
            if ausentes:
                st.markdown(f"**Páginas possivelmente ausentes:** {ausentes}")

    st.markdown("---")
    col_v1, col_v2, col_v3 = st.columns([1, 2, 1])
    with col_v1:
        if st.button("← Voltar", use_container_width=True):
            st.session_state.etapa = 1
            st.rerun()
    with col_v2:
        confirmar = st.button("CONFIRMAR E GERAR LAUDO ▶", type="primary", use_container_width=True)
    with col_v3:
        st.empty()

    if confirmar:
        st.session_state.dados   = dados
        st.session_state.modelo  = modelo_selecionado
        st.session_state.template = classificador.TEMPLATES.get(modelo_selecionado, "TEMPLATE_M6_CONTRATO.docx")
        st.session_state.etapa   = 3
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# ETAPA 3 — Geração do laudo
# ══════════════════════════════════════════════════════════════════════════════
elif st.session_state.etapa == 3:
    st.markdown("### Etapa 3 — Gerando o Laudo")

    dados     = st.session_state.dados
    modelo    = st.session_state.modelo
    template  = st.session_state.template
    pasta     = st.session_state.pasta
    log_buf   = io.StringIO()

    import re
    def _nome_laudo(p):
        m = re.search(r"(L\d{4}[.\-]\d+)", os.path.basename(p), re.IGNORECASE)
        return (m.group(1).replace(".", "-") + "-33") if m else "laudo-33"

    nome_ldo = _nome_laudo(pasta)
    templates_dir = os.environ.get("TEMPLATES_DIR", str(Path(current_dir) / "Templates"))

    with st.status("Gerando laudo pericial...", expanded=True) as status:
        try:
            # ── Salva JSON revisado ───────────────────────────────────────────
            st.write("Salvando parâmetros revisados...")
            from datetime import datetime as _dt
            ts = _dt.now().strftime("%Y%m%d_%H%M%S")
            dados_path = os.path.join(pasta, f"_dados_extraidos_revisado_{ts}.json")
            with open(dados_path, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False, indent=2, default=str)

            # ── Documento de parâmetros ───────────────────────────────────────
            st.write("Gerando documento de parâmetros...")
            pdfs = sorted([f for f in os.listdir(pasta) if f.lower().endswith(".pdf")])
            with contextlib.redirect_stdout(log_buf):
                params_path = parametros.gerar_documento_parametros(
                    dados=dados, modelo=modelo, pasta_processo=pasta, pdfs_analisados=pdfs)

            # ── Cálculos ──────────────────────────────────────────────────────
            st.write(f"Executando cálculos ({modelo})...")
            with contextlib.redirect_stdout(log_buf):
                resultado_calculo = engine.executar_calculo(modelo, dados)

            if resultado_calculo:
                calc_path = os.path.join(pasta, "_calculos.json")
                with open(calc_path, "w", encoding="utf-8") as f:
                    json.dump(resultado_calculo, f, ensure_ascii=False, indent=2, default=str)
                for aviso in resultado_calculo.get("avisos", []):
                    st.warning(f"Cálculo: {aviso}")

            # ── Planilha Excel ────────────────────────────────────────────────
            st.write("Gerando planilha Excel...")
            excel_path = None
            if resultado_calculo:
                with contextlib.redirect_stdout(log_buf):
                    excel_path = gerador_excel.gerar_excel(
                        resultado=resultado_calculo, dados=dados,
                        pasta_processo=pasta, nome_laudo=nome_ldo)
                preenchedor.injetar_resultados_calculo(dados, resultado_calculo)

            # ── Laudo Word ────────────────────────────────────────────────────
            st.write("Preenchendo template do laudo...")
            template_path = os.path.join(templates_dir, template)
            if not os.path.exists(template_path):
                template_path = os.path.join(templates_dir, "TEMPLATE_M6_CONTRATO.docx")
                st.warning(f"Template {template} não encontrado — usando fallback M6.")

            saida_path = os.path.join(pasta, f"{nome_ldo}.docx")
            with contextlib.redirect_stdout(log_buf):
                preenchedor.preencher_template(template_path, dados, pasta, saida_path)

            if resultado_calculo and resultado_calculo.get("planilha"):
                with contextlib.redirect_stdout(log_buf):
                    preenchedor.anexar_memoria_calculo(saida_path, resultado_calculo)

            status.update(label="Laudo gerado com sucesso!", state="complete")

            # ── Resultado ─────────────────────────────────────────────────────
            st.success("✅ Laudo gerado com sucesso!")
            st.markdown("#### Arquivos gerados")
            col_r1, col_r2 = st.columns(2)
            with col_r1:
                st.markdown(f"📄 **Laudo Word:** `{os.path.basename(saida_path)}`")
                if excel_path:
                    st.markdown(f"📊 **Planilha Excel:** `{os.path.basename(excel_path)}`")
                st.markdown(f"📋 **Parâmetros:** `{os.path.basename(params_path)}`")
                st.markdown(f"🗂️ **Dados JSON:** `{os.path.basename(dados_path)}`")
            with col_r2:
                st.info(f"**Pasta:** `{pasta}`")
                st.markdown(f"**Modelo:** {modelo}")
                campos_calc = [c for c in (resultado_calculo or {}).get("avisos", [])]
                if campos_calc:
                    st.warning("Confira os avisos do calculador acima.")

            with st.expander("Log do processamento"):
                st.code(log_buf.getvalue())

        except Exception as e:
            status.update(label="Erro na geração", state="error")
            st.error(f"Erro: {e}")
            with st.expander("Log e traceback"):
                import traceback
                st.code(log_buf.getvalue() + "\n\n" + traceback.format_exc())

    st.markdown("---")
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        if st.button("← Revisar novamente", use_container_width=True):
            st.session_state.etapa = 2
            st.rerun()
    with col_f2:
        if st.button("Novo processo ▶", type="primary", use_container_width=True):
            for k in ["etapa", "dados", "modelo", "template", "pasta"]:
                del st.session_state[k]
            st.rerun()
