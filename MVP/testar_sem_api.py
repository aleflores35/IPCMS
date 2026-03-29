"""
testar_sem_api.py — Teste do pipeline completo sem chamar a API Claude.

Usa dados simulados para verificar que classificação e preenchimento funcionam.
Rode com: python testar_sem_api.py
"""

import sys
import os
import json
sys.path.insert(0, os.path.dirname(__file__))

import classificador
import preenchedor

TEMPLATES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "Templates")
)

# Casos de teste com dados simulados
CASOS = [
    {
        "nome": "Poupanca Plano Verao (M1)",
        "pasta": "L2024.001",
        "template_esperado": "M1",
        "dados": {
            "numero_processo": "0801234-56.2020.8.12.0001",
            "tipo_acao": "Procedimento Comum",
            "vara_comarca": "1a Vara Civel de Campo Grande / MS",
            "fls_decisao": "fls. 95/97",
            "fls_nomeacao": "fls. 99",
            "juiz_nome": "Dra. Maria Silva",
            "juiz_qualificacao": "Excelentissima Senhora Doutora Juiza de Direito da 1a Vara Civel",
            "requerente_nome": "CAIXA ECONOMICA FEDERAL",
            "requerente_cpf_cnpj": "00.360.305/0001-04",
            "requerido_nome": "ANTONIO FERREIRA",
            "requerido_cpf_cnpj": "111.222.333-44",
            "dia_nomeacao": "5",
            "mes_nomeacao": "maio",
            "ano_nomeacao": "2024",
            "dia_nomeacao_extenso": "cinco",
            "objeto_pericia": "Apuracao das diferencas de correcao monetaria na caderneta de poupanca - jan/fev 1989",
            "objeto_pericia_detalhado": "Pericia para apurar as diferencas de correcao monetaria na caderneta de poupanca nos meses de janeiro e fevereiro de 1989 (Plano Verao), quando o banco aplicou 22,36% em vez do correto 42,72%.",
            "decisao_judicial_texto": "Defiro a producao de prova pericial para apurar as diferencas decorrentes da aplicacao incorreta do indice de correcao monetaria da caderneta de poupanca em janeiro e fevereiro de 1989.",
            "produto_financeiro": "caderneta de poupanca plano verao 1989",
            "numero_conta": "10001-1",
            "agencia_banco": "0013 - Campo Grande/MS",
            "titular_conta": "ANTONIO FERREIRA",
            "mes_referencia": "janeiro e fevereiro de 1989",
            "indice_correto": "INPC/IBGE: 42,72%",
            "indice_aplicado": "22,36%",
            "juros_remuneratorios": "0,50% a.m. capitalizados mensalmente",
            "juros_moratorios": "1,00% a.m. simples desde a citacao",
            "data_base": "Janeiro de 1989",
            "data_citacao": "15 de marco de 2020",
            "texto_quesitos": "1. Qual o valor correto da correcao monetaria?\n2. Qual a diferenca apurada?\n3. Qual o valor atualizado ate a data do laudo?",
            "mora_descaracterizada": False,
            "acordao_existe": False,
            "acordao_modifica_sentenca": False,
            "palavras_chave": ["poupanca", "plano verao", "42,72", "janeiro de 1989"],
        },
    },
    {
        "nome": "Contrato Bancario Mora Descaracterizada (M6b)",
        "pasta": "L2024.002",
        "template_esperado": "M6b",
        "dados": {
            "numero_processo": "0809876-11.2019.8.12.0017",
            "tipo_acao": "Execucao de Titulo Extrajudicial",
            "vara_comarca": "2a Vara Civel de Dourados / MS",
            "fls_decisao": "fls. 210",
            "fls_nomeacao": "fls. 213",
            "juiz_nome": "Dr. Carlos Eduardo",
            "juiz_qualificacao": "Excelentissimo Senhor Doutor Juiz da 2a Vara Civel de Dourados/MS",
            "requerente_nome": "BANCO ITAU S/A",
            "requerente_cpf_cnpj": "60.701.190/0001-04",
            "requerido_nome": "COMERCIO RAPIDO LTDA",
            "requerido_cpf_cnpj": "12.345.678/0001-90",
            "dia_nomeacao": "10",
            "mes_nomeacao": "junho",
            "ano_nomeacao": "2023",
            "dia_nomeacao_extenso": "dez",
            "objeto_pericia": "Recalculo do saldo devedor com mora descaracterizada",
            "objeto_pericia_detalhado": "Recalculo do saldo devedor do contrato de credito em conta corrente aplicando a taxa media de mercado BACEN, sem aplicacao de encargos moratórios por ser mora descaracterizada.",
            "decisao_judicial_texto": "Reconheco a mora descaracterizada e determino o recalculo do saldo devedor aplicando apenas a taxa media de mercado BACEN vigente na data da contratacao, sem incidencia de juros moratórios, multa ou comissao de permanencia.",
            "produto_financeiro": "contrato bancario conta corrente",
            "numero_conta": None,
            "agencia_banco": None,
            "titular_conta": None,
            "mes_referencia": None,
            "indice_correto": "Taxa media de mercado BACEN",
            "indice_aplicado": "Taxa contratual",
            "juros_remuneratorios": "Taxa media de mercado BACEN",
            "juros_moratorios": "Nenhum (mora descaracterizada)",
            "data_base": "Data da contratacao",
            "data_citacao": None,
            "texto_quesitos": "1. Qual o saldo devedor recalculado?\n2. Houve excesso na cobranca?\n3. Qual o valor excedente apurado?",
            "mora_descaracterizada": True,
            "acordao_existe": True,
            "acordao_modifica_sentenca": True,
            "palavras_chave": ["mora descaracterizada", "contrato bancario", "taxa media bacen"],
        },
    },
    {
        "nome": "PASEP (M2)",
        "pasta": "L2024.003",
        "template_esperado": "M2",
        "dados": {
            "numero_processo": "0005678-90.2021.8.12.0006",
            "tipo_acao": "Procedimento Comum",
            "vara_comarca": "1a Vara Federal de Campo Grande / MS",
            "fls_decisao": "fls. 44",
            "fls_nomeacao": "fls. 46",
            "juiz_nome": "Dr. Felipe Santos",
            "juiz_qualificacao": "Excelentissimo Senhor Doutor Juiz Federal da 1a Vara Federal",
            "requerente_nome": "JOSE PEREIRA",
            "requerente_cpf_cnpj": "222.333.444-55",
            "requerido_nome": "CAIXA ECONOMICA FEDERAL",
            "requerido_cpf_cnpj": "00.360.305/0001-04",
            "dia_nomeacao": "20",
            "mes_nomeacao": "janeiro",
            "ano_nomeacao": "2024",
            "dia_nomeacao_extenso": "vinte",
            "objeto_pericia": "Apuracao da valorizacao correta da conta PASEP",
            "objeto_pericia_detalhado": "Pericia para verificar a valorizacao da conta PASEP aplicando os indices oficiais da STN e comparar com o efetivamente creditado.",
            "decisao_judicial_texto": "Defiro a producao de prova pericial contabil para apurar a correta valorizacao da conta PASEP do autor, com aplicacao dos indices e percentuais oficiais fixados pela Secretaria do Tesouro Nacional.",
            "produto_financeiro": "PASEP conta PIS-PASEP",
            "numero_conta": "PASEP 001234567",
            "agencia_banco": "CEF - Agencia Campo Grande",
            "titular_conta": "JOSE PEREIRA",
            "mes_referencia": None,
            "indice_correto": "Tabela oficial STN",
            "indice_aplicado": "Indices aplicados pela CEF",
            "juros_remuneratorios": "3% a.a.",
            "juros_moratorios": None,
            "data_base": "Data de abertura da conta",
            "data_citacao": None,
            "texto_quesitos": "1. Qual o saldo correto da conta PASEP?\n2. Qual a diferenca entre o saldo correto e o creditorado?\n3. Qual o valor atualizado?",
            "mora_descaracterizada": False,
            "acordao_existe": False,
            "acordao_modifica_sentenca": False,
            "palavras_chave": ["PASEP", "PIS-PASEP", "conta pasep"],
        },
    },
]


def testar_caso(caso: dict):
    print(f"\n{'='*55}")
    print(f"  CASO: {caso['nome']}")
    print(f"{'='*55}")

    dados = caso["dados"]
    pasta = caso["pasta"]

    # Classificacao
    print("\n[1] Classificando...")
    modelo, template_nome = classificador.classificar(dados)
    esperado = caso["template_esperado"]
    status = "OK" if modelo == esperado else f"ERRO (esperado {esperado})"
    print(f"  -> {modelo} [{status}]")

    # Verifica se template existe
    template_path = os.path.join(TEMPLATES_DIR, template_nome)
    if not os.path.exists(template_path):
        # Fallback para M6 generico
        fallback = os.path.join(TEMPLATES_DIR, "TEMPLATE_M6_CONTRATO.docx")
        if os.path.exists(fallback):
            template_path = fallback
            template_nome = "TEMPLATE_M6_CONTRATO.docx"
            print(f"  AVISO Template {template_nome} nao existe, usando M6 como fallback")
        else:
            print(f"  AVISO Template nao encontrado: {template_path}")
            print(f"  Pulando preenchimento para este caso.")
            return

    # Preenchimento
    print("\n[2] Preenchendo template...")
    saida = os.path.join(
        os.path.dirname(__file__),
        f"teste_{pasta.replace('.', '_')}.docx"
    )
    preenchedor.preencher_template(template_path, dados, pasta, saida)
    print(f"  Arquivo: {saida}")


def main():
    print("\nIPC-MS — Teste do Pipeline (sem API)\n")
    print(f"Templates em: {TEMPLATES_DIR}")

    for caso in CASOS:
        testar_caso(caso)

    print(f"\n{'='*55}")
    print("  Teste concluido!")
    print(f"{'='*55}\n")


if __name__ == "__main__":
    main()
