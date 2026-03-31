import streamlit as st
import os
import sys
import io
import contextlib
from pathlib import Path
from datetime import datetime

# Ajusta o caminho para o Python encontrar os módulos dentro da pasta MVP
current_dir = os.path.dirname(os.path.abspath(__file__))
mvp_dir = os.path.join(current_dir, "MVP")
if mvp_dir not in sys.path:
    sys.path.insert(0, mvp_dir)

# Carrega .env (chaves de API) antes de importar o motor
from dotenv import load_dotenv
load_dotenv(Path(mvp_dir) / ".env")

try:
    import main as engine
except ImportError as e:
    st.error(f"Erro ao carregar o motor do MVP: {e}")
    st.stop()

# ── CONFIGURAÇÃO DA PÁGINA ──────────────────────────────────────────────────
st.set_page_config(
    page_title="IPC-MS | Automação de Laudos",
    page_icon="⚖️",
    layout="wide"
)

# ── LOGO E TÍTULO ─────────────────────────────────────────────────────────────
logo_path = os.path.join(current_dir, "Templates", "logo_ipcms.png")
col1, col2 = st.columns([1, 4])
with col1:
    if os.path.exists(logo_path):
        st.image(logo_path, width=150)
with col2:
    st.title("IPC-MS — Gerador de Laudo Pericial")
    st.subheader("Automação de Perícias Contábeis Judiciais")
st.markdown("---")

# ── BARRA LATERAL (CONFIGURAÇÕES) ────────────────────────────────────────────
st.sidebar.header("Configurações de API")

anthropic_key = st.sidebar.text_input(
    "Anthropic API Key (Claude Opus)",
    type="password",
    value=os.getenv("ANTHROPIC_API_KEY", ""),
    help="Chave sk-ant-... para extração e análise dos PDFs."
)
if anthropic_key:
    os.environ["ANTHROPIC_API_KEY"] = anthropic_key

gemini_key = st.sidebar.text_input(
    "Gemini API Key (Flash — seleção de páginas)",
    type="password",
    value=os.getenv("GEMINI_API_KEY", ""),
    help="Chave AIzaSy... para processos com muitas páginas."
)
if gemini_key:
    os.environ["GEMINI_API_KEY"] = gemini_key

templates_dir = st.sidebar.text_input(
    "Pasta de Templates",
    value=os.getenv("TEMPLATES_DIR", str(Path(current_dir) / "Templates")),
    help="Caminho da pasta com os arquivos TEMPLATE_M*.docx"
)
if templates_dir:
    os.environ["TEMPLATES_DIR"] = templates_dir

st.sidebar.markdown("---")

# Status das chaves
if anthropic_key:
    st.sidebar.success("Claude: configurado")
else:
    st.sidebar.error("Claude: chave ausente")

if gemini_key:
    st.sidebar.success("Gemini: configurado")
else:
    st.sidebar.warning("Gemini: ausente (opcional para processos pequenos)")

st.sidebar.markdown("---")
st.sidebar.caption(f"IPC-MS v2.0 | {datetime.now().strftime('%d/%m/%Y %H:%M')}")

# ── ÁREA PRINCIPAL ────────────────────────────────────────────────────────────
col_input, col_info = st.columns([3, 2])

with col_input:
    st.markdown("### Seleção de Processo")
    pasta_input = st.text_input(
        "Caminho da Pasta do Processo:",
        placeholder="Ex: C:/Processos/L2024.151",
        help="Pasta que contém os PDFs do processo judicial."
    )

    so_parametros = st.checkbox(
        "Parar após Documento de Parâmetros",
        help="Gera apenas o _parametros_periciais.docx para o perito revisar antes de continuar."
    )

    iniciar = st.button("INICIAR PROCESSAMENTO", use_container_width=True, type="primary")

    if iniciar:
        if not pasta_input:
            st.warning("Por favor, insira o caminho da pasta.")
        elif not os.path.isdir(pasta_input):
            st.error(f"Pasta não encontrada: {pasta_input}")
        elif not anthropic_key:
            st.error("API Key da Anthropic não configurada. Insira na barra lateral.")
        else:
            log_output = io.StringIO()
            with st.status("Processando Laudo...", expanded=True) as status:
                st.write("Iniciando pipeline IPC-MS...")
                try:
                    with contextlib.redirect_stdout(log_output):
                        resultado_path = engine.processar(
                            pasta_processo=pasta_input,
                            so_parametros=so_parametros,
                        )

                    status.update(label="Concluído!", state="complete", expanded=False)

                    st.success("Laudo gerado com sucesso!")
                    if resultado_path:
                        st.markdown(f"**Arquivo gerado:** `{resultado_path}`")
                        st.info("Abra o arquivo na pasta do processo para revisar.")

                    with st.expander("Ver log completo"):
                        st.code(log_output.getvalue())

                except Exception as e:
                    status.update(label="Falha no Processamento", state="error")
                    st.error(f"Erro: {e}")
                    with st.expander("Log e traceback"):
                        import traceback
                        st.code(log_output.getvalue() + "\n\n" + traceback.format_exc())

with col_info:
    st.markdown("### Fluxo do Pipeline")
    st.info("""
**Etapas executadas automaticamente:**

1. **Extração** — Claude Opus lê os PDFs e extrai dados estruturados
2. **Classificação** — identifica o modelo M1 a M8
3. **Parâmetros** — gera Word de revisão para o perito
4. **Cálculos** — executa lógica financeira do modelo
5. **Planilha** — gera Excel com ANEXOS
6. **Laudo** — preenche o template Word com os dados
    """)

    st.markdown("### Modelos disponíveis")
    modelos = {
        "M1": "Poupança / Plano Verão",
        "M2": "PASEP",
        "M3": "Cédula Rural / Collor",
        "M4": "Cédula Rural / Revisão",
        "M5": "Securitização PESA/RECOOP",
        "M6a": "Contrato / Auditoria",
        "M6b": "Contrato / Mora",
        "M6c": "Contrato / Revisão",
        "M8": "Exigir Contas",
    }
    for cod, nome in modelos.items():
        st.markdown(f"- **{cod}** — {nome}")

    st.markdown("---")
    st.markdown("### Processos de Teste")
    testes_dir = Path(current_dir) / "TESTES"
    if testes_dir.exists():
        processos = sorted([p.name for p in testes_dir.iterdir() if p.is_dir()])
        for proc in processos:
            if st.button(f"Carregar {proc}", key=proc):
                st.session_state["pasta_selecionada"] = str(testes_dir / proc)
                st.rerun()
    else:
        st.caption("Pasta TESTES/ não encontrada.")
