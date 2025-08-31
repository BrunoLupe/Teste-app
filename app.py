import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from PIL import Image
import pytesseract
import re

# Configuração da página
st.set_page_config(page_title="Controle de Compras + OCR", layout="wide")

# Caminho do Tesseract (ajuste conforme seu sistema)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# Usuários e senhas
usuarios = {
    "bruno": "1234",
    "admin": "admin123"
}

def autenticar(usuario, senha):
    return usuarios.get(usuario) == senha

# Controle de sessão
if "logado" not in st.session_state:
    st.session_state.logado = False

if not st.session_state.logado:
    st.title("🔐 Login")
    usuario = st.text_input("Usuário")
    senha = st.text_input("Senha", type="password")
    if st.button("Entrar"):
        if autenticar(usuario, senha):
            st.session_state.logado = True
            st.success("Login realizado com sucesso!")
        else:
            st.error("Usuário ou senha inválidos.")
    st.stop()

# Função inteligente para extrair dados da nota fiscal
def parser_inteligente(texto):
    linhas = texto.split("\n")
    produtos = []
    padrao_valor = r"(R?\$?\s?\d+[,.]\d{2})"
    padrao_data = r"\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2}"

    data_encontrada = None
    for linha in linhas:
        linha = linha.strip()
        if not linha or any(palavra in linha.upper() for palavra in ["CNPJ", "CUPOM", "TOTAL", "SUBTOTAL"]):
            continue

        if not data_encontrada:
            match_data = re.search(padrao_data, linha)
            if match_data:
                data_encontrada = match_data.group()

        match_valor = re.search(padrao_valor, linha)
        if match_valor:
            valor_bruto = match_valor.group()
            valor_limpo = re.sub(r"[^\d,\.]", "", valor_bruto).replace(",", ".")
            try:
                valor_float = float(valor_limpo)
                nome = linha.replace(match_valor.group(), "").strip()
                produtos.append({
                    "Data": data_encontrada or "Data não encontrada",
                    "Produto": nome,
                    "Valor": valor_float,
                    "Categoria": "Nota Fiscal"
                })
            except:
                continue

    return pd.DataFrame(produtos)

# Abas principais
aba1, aba2 = st.tabs(["📊 Controle de Compras", "📸 Leitura de Nota Fiscal"])

# ========================= ABA 1 =========================
with aba1:
    st.title("📊 Controle de Compras Pessoais")

    with st.expander("📄 Ver exemplo de estrutura do CSV"):
        st.markdown("""
        O arquivo deve conter as seguintes colunas:

        - **Data** (formato: YYYY-MM-DD)
        - **Categoria** (ex: Supermercado, Farmácia)
        - **Produto** (ex: Arroz, Remédio)
        - **Valor** (ex: 25.90)

        Exemplo de conteúdo:

        ```
        Data,Categoria,Produto,Valor  
        2025-08-01,Supermercado,Arroz,25.90  
        2025-08-02,Farmácia,Remédio,32.00  
        2025-08-03,Lazer,Cinema,20.00  
        ```
        """)

    modelo_csv = """Data,Categoria,Produto,Valor
2025-08-01,Supermercado,Arroz,25.90
2025-08-02,Farmácia,Remédio,32.00
2025-08-03,Lazer,Cinema,20.00
"""
    st.download_button(
        label="📥 Baixar modelo de CSV",
        data=modelo_csv.encode("utf-8"),
        file_name="modelo_compras.csv",
        mime="text/csv"
    )

    st.sidebar.header("📁 Envie seu arquivo de compras")
    arquivo = st.sidebar.file_uploader("Escolha um arquivo CSV", type=["csv"], key="csv_compras")

    if arquivo is not None:
        df = pd.read_csv(arquivo, parse_dates=["Data"])

        st.sidebar.header("🔍 Filtros")
        data_inicio = st.sidebar.date_input("Data inicial", df["Data"].min())
        data_fim = st.sidebar.date_input("Data final", df["Data"].max())
        categorias = df["Categoria"].unique().tolist()
        categoria_selecionada = st.sidebar.multiselect("Categoria", categorias, default=categorias)

        df_filtrado = df[
            (df["Data"] >= pd.to_datetime(data_inicio)) &
            (df["Data"] <= pd.to_datetime(data_fim)) &
            (df["Categoria"].isin(categoria_selecionada))
        ]

        st.subheader("📋 Histórico de Compras Filtradas")
        st.dataframe(df_filtrado)

        st.subheader("📊 Gastos por Categoria")
        gastos_categoria = df_filtrado.groupby("Categoria")["Valor"].sum()
        fig, ax = plt.subplots()
        gastos_categoria.plot(kind="bar", ax=ax, color="skyblue")
        ax.set_ylabel("Valor (R$)")
        ax.set_title("Total por Categoria")
        st.pyplot(fig)

        st.subheader("💰 Total Gasto")
        st.metric(label="Total", value=f"R$ {df_filtrado['Valor'].sum():.2f}")

        st.sidebar.markdown("---")
        anos_disponiveis = df["Data"].dt.year.unique().tolist()
        ano_selecionado = st.sidebar.selectbox("Ano para análise mensal", sorted(anos_disponiveis))
        df_ano = df[df["Data"].dt.year == ano_selecionado].copy()
        df_ano["Mês"] = df_ano["Data"].dt.month
        gastos_mensais = df_ano.groupby("Mês")["Valor"].sum()

        st.subheader(f"📈 Tendência Mensal de Gastos ({ano_selecionado})")
        fig2, ax2 = plt.subplots()
        gastos_mensais.plot(kind="line", marker="o", ax=ax2, color="green")
        ax2.set_xticks(range(1, 13))
        ax2.set_xticklabels(["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"])
        ax2.set_ylabel("Valor (R$)")
        ax2.set_title("Gastos Mensais")
        st.pyplot(fig2)

        st.subheader("🏆 Produtos Mais Comprados")
        top_produtos = df_filtrado["Produto"].value_counts().head(5)
        st.table(top_produtos.rename("Quantidade"))

        st.subheader("📥 Exportar Dados Filtrados")
        csv_filtrado = df_filtrado.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Baixar CSV",
            data=csv_filtrado,
            file_name="compras_filtradas.csv",
            mime="text/csv"
        )

    else:
        st.info("👈 Envie um arquivo CSV na barra lateral para começar.")

# ========================= ABA 2 =========================
with aba2:
    st.title("📸 Leitura de Nota Fiscal via OCR")

    imagem = st.file_uploader("Envie uma imagem da nota fiscal", type=["png", "jpg", "jpeg"], key="nota_fiscal")

    if imagem is not None:
        img = Image.open(imagem)
        st.image(img, caption="Imagem enviada", use_column_width=True)

        texto_extraido = pytesseract.image_to_string(img, lang="por")
        st.subheader("📄 Texto extraído da nota:")
        st.text_area("Resultado OCR", texto_extraido, height=300)

        df_ocr = parser_inteligente(texto_extraido)

        if not df_ocr.empty:
            st.subheader("📋 Dados estruturados extraídos da nota")
            st.dataframe(df_ocr)

            csv_ocr = df_ocr.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Baixar dados da nota como CSV",
                data=csv_ocr,
                file_name="nota_fiscal.csv",
                mime="text/csv"
            )
        else:
            st.warning("Não foi possível extrair produtos da nota fiscal.")
    else:
        st.info("Envie uma imagem para processar a nota fiscal.")