import streamlit as st
import os
import sys
import json
from pathlib import Path
from datetime import datetime
import contextlib
import io

# Ajusta o caminho para o Python encontrar os módulos dentro da pasta MVP
current_dir = os.path.dirname(os.path.abspath(__file__))
mvp_dir = os.path.join(current_dir, "MVP")
if mvp_dir not in sys.path:
    sys.path.append(mvp_dir)

# Importa o motor principal do seu projeto
try:
    import main as engine
except ImportError as e:
    st.error(f"Erro ao carregar o motor do MVP: {e}")

# ── CONFIGURAÇÃO DA PÁGINA ──────────────────────────────────────────────────
st.set_page_config(
    page_title="IPC-MS | Automação de Laudos",
    page_icon="⚖️",
    layout="wide"
)

# ── LOGO E TÍTULO ────────────────────────────────────────────────────────────
logo_path = os.path.join(current_dir, "Templates", "logo_ipcms.png")
col1, col2 = st.columns([1, 4])
with col1:
    if os.path.exists(logo_path):
        st.image(logo_path, width=150)
with col2:
    st.title("IPC-MS — Gerador de Laudo Pericial")
    st.subheader("Ambiente de Desenvolvimento Local")

st.markdown("---")

# ── BARRA LATERAL (CONFIGURAÇÕES) ───────────────────────────────────────────
st.sidebar.header("⚙️ Configurações")

# Gerenciamento da API Key do Claude (não salva no código, apenas na sessão)
api_key = st.sidebar.text_input(
    "Sua Anthropic API Key (Claude)", 
    type="password", 
    value=os.getenv("ANTHROPIC_API_KEY", ""),
    help="Cole aqui sua chave sk-ant-... para rodar com a API real."
)

if api_key:
    os.environ["ANTHROPIC_API_KEY"] = api_key

st.sidebar.info(
    "💡 **Nota**: Em produção (Render/Cloudflare), esta chave será configurada "
    "nas variáveis de ambiente do servidor, garantindo segurança total."
)

st.sidebar.markdown("---")
st.sidebar.caption(f"Versão MVP 1.0 (Git Sync: ✅)")

# ── ÁREA PRINCIPAL ───────────────────────────────────────────────────────────
col_input, col_info = st.columns([3, 2])

with col_input:
    st.markdown("### 📁 Seleção de Processo")
    pasta_input = st.text_input(
        "Caminho da Pasta do Processo (Local):",
        placeholder="Ex: C:/Drive/Processos/L2024.151",
        help="Insira o caminho completo da pasta que contém os PDFs do processo."
    )

    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        so_parametros = st.checkbox("Só Parâmetros (Etapa 3)", help="Para após gerar o documento de parâmetros para revisão.")
    with col_btn2:
        simular = st.checkbox("Simular (Sem gastar API)", help="Usa dados fictícios para testar a estrutura.")

    if st.button("🚀 INICIAR PROCESSAMENTO", use_container_width=True):
        if not pasta_input:
            st.warning("⚠️ Por favor, insira o caminho da pasta.")
        elif not os.path.isdir(pasta_input):
            st.error(f"❌ Pasta não encontrada: {pasta_input}")
        elif not api_key and not simular:
            st.error("❌ API Key da Anthropic não configurada.")
        else:
            with st.status("🏗️ Processando Laudo...", expanded=True) as status:
                st.write("🔍 Iniciando motor IPC-MS...")
                
                # Prepara os argumentos
                # O main.py original usa sys.argv e flags. Vamos emular isso.
                sys.argv = ["main.py", pasta_input]
                if so_parametros: sys.argv.append("--so-parametros")
                if simular: sys.argv.append("--sem-api")

                # Capturamos a saída do terminal (print) para mostrar no site
                f = io.StringIO()
                with contextlib.redirect_stdout(f):
                    try:
                        # Roda o processamento chamando a função main do engine
                        # Ajustamos o engine para não dar sys.exit no streamlit
                        resultado_path = engine.processar(pasta_input, so_parametros=so_parametros, simular=simular)
                        
                        st.subheader("📝 Logs do Processo:")
                        st.code(f.getvalue())
                        
                        status.update(label="✅ Concluído!", state="complete", expanded=False)
                        st.success(f"🎊 Laudo gerado com sucesso!")
                        
                        if resultado_path:
                            st.markdown(f"**📂 Local do arquivo:** `{resultado_path}`")
                            st.info("💡 Você já pode revisar o arquivo na sua pasta local.")
                
                    except Exception as e:
                        st.subheader("❌ Erro Detalhado:")
                        st.code(f.getvalue())
                        status.update(label="❌ Falha no Processamento", state="error")
                        st.error(f"Ocorreu um erro: {str(e)}")

with col_info:
    st.markdown("### 📒 Status do Fluxo")
    st.info("""
    **Etapas Automáticas:**
    1. **PDF → JSON**: Extração via Claude.
    2. **Classificação**: Identifica M1 a M8.
    3. **Parâmetros**: Gera Word de revisão.
    4. **Cálculos**: Executa lógica financeira.
    5. **Anexos**: Gera Planilha Excel .xlsx.
    6. **Laudo Final**: Preenche Template Word.
    """)
    
    st.write("**Metas de Desenvolvimento:**")
    st.checkbox("GitHub Repo Inicializado", value=True)
    st.checkbox("Configuração Cloudflare/Render", value=False)
    st.checkbox("Integração Google Drive API", value=False)
    
    st.markdown("---")
    st.caption(f"IPC-MS v1.0 | {datetime.now().strftime('%d/%m/%Y %H:%M')}")
