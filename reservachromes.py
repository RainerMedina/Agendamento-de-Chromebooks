import streamlit as st
from datetime import datetime, date, time, timedelta
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
import base64
import os

st.set_page_config(
    page_title="Portal de Reservas - GDV",
    page_icon="🏫",
    layout="wide"
)

def agora_brasilia():
    return datetime.utcnow() - timedelta(hours=3)

def aplicar_imagem_fundo(caminho):
    bg = ""
    if os.path.exists(caminho):
        with open(caminho, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        bg = (
            '.stApp {'
            f'background-image: url("data:image/jpeg;base64,{b64}");'
            'background-size: cover;'
            'background-position: center top;'
            'background-repeat: no-repeat;'
            'background-attachment: fixed;'
            '}'
            '.block-container {'
            'background-color: rgba(255, 255, 255, 0.78) !important;'
            'backdrop-filter: blur(8px);'
            'border-radius: 16px;'
            'padding: 1.8rem 2.2rem;'
            'margin-top: 8.5rem;'
            'margin-bottom: 1.5rem;'
            'max-width: 1100px;'
            'box-shadow: 0 4px 20px rgba(0, 0, 0, 0.12);'
            '}'
            '[data-testid="stForm"] {'
            'background-color: rgba(255, 255, 255, 0.55);'
            'border: 1px solid rgba(0, 51, 102, 0.15);'
            'border-radius: 12px;'
            'padding: 1.2rem 1.5rem;'
            '}'
            '[data-testid="stDataFrame"] {'
            'background-color: rgba(255, 255, 255, 0.96);'
            'border-radius: 12px;'
            'padding: 0.5rem;'
            '}'
            '[data-testid="stAlert"] {'
            'background-color: #fff3cd !important;'
            'border: 1px solid #ffc107 !important;'
            'border-radius: 10px !important;'
            'opacity: 1 !important;'
            '}'
            '[data-testid="stAlert"] p {'
            'color: #856404 !important;'
            'font-weight: 600 !important;'
            'text-shadow: none !important;'
            '}'
            'label, p, [data-testid="stCaptionContainer"], '
            'button[data-baseweb="tab"] p {'
            'color: #0a2540 !important;'
            'font-weight: 600 !important;'
            'text-shadow: none !important;'
            '}'
            '[data-testid="stFormSubmitButton"] button, '
            '[data-testid="baseButton-primary"], '
            '[data-testid="baseButton-secondary"] {'
            'background-color: #003366 !important;'
            'color: #ffffff !important;'
            'border: 2px solid #ffffff !important;'
            'border-radius: 8px !important;'
            'padding: 0.5rem 1.2rem !important;'
            'box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25) !important;'
            '}'
            '[data-testid="stFormSubmitButton"] button p, '
            '[data-testid="baseButton-primary"] p, '
            '[data-testid="baseButton-secondary"] p {'
            'color: #ffffff !important;'
            'font-weight: 700 !important;'
            '}'
            '[data-testid="stFormSubmitButton"] button:hover, '
            '[data-testid="baseButton-primary"]:hover, '
            '[data-testid="baseButton-secondary"]:hover {'
            'background-color: #00509e !important;'
            'border-color: #ffc107 !important;'
            '}'
        )
    css = (
        "<style>"
        "#MainMenu {visibility: hidden;}"
        "footer {visibility: hidden;}"
        "header {visibility: hidden;}"
        f"{bg}"
        "</style>"
    )
    st.markdown(css, unsafe_allow_html=True)

aplicar_imagem_fundo("fundo_pag.jpeg")

if "msg_sucesso" in st.session_state:
    msg = st.session_state["msg_sucesso"]
    st.success(msg, icon="✅")
    st.toast(msg, icon="✅")
    del st.session_state["msg_sucesso"]

@st.cache_resource
def conectar_gsheets():
    try:
        creds = st.secrets["connections"]["gsheets"]
        scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        cred_obj = Credentials.from_service_account_info(
            creds, scopes=scope
        )
        client = gspread.authorize(cred_obj)
        url = creds.get("spreadsheet", "")
        if url:
            return client.open_by_url(url).sheet1
        return client.openall()[0].sheet1
    except Exception as e:
        st.warning(f"Erro ao conectar ao Google Sheets: {e}", icon="⚠️")
        return None

sheet = conectar_gsheets()

@st.cache_data(ttl=10)
def carregar_dados_planilha():
    if sheet is None:
        return pd.DataFrame()
    try:
        return pd.DataFrame(sheet.get_all_records())
    except Exception:
        return pd.DataFrame()

MAX_POR_CARRINHO = 30
UNIDADES_CHR = [
    "Unidade Play",
    "Bloco 2",
    "Bloco 3",
    "Bloco 7"
]
DOMINIOS = ("@gdv.com.br", "@gdv.pro.br")
COLUNAS = [
    "id", "professor", "email", "email_copia",
    "unidade", "data", "inicio", "fim",
    "quantidade", "obs"
]

def validar_email_gdv(email_str):
    e = email_str.strip().lower()
    if "@" not in e or e.startswith("@"):
        return False
    return e.endswith(DOMINIOS)

def normalizar_data(valor):
    s = str(valor).strip()
    formatos = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y/%m/%d")
    for fmt in formatos:
        try:
            return datetime.strptime(s, fmt).strftime("%d/%m/%Y")
        except ValueError:
            pass
    return s

def verificar_conflito(nova, tipo):
    try:
        df = pd.DataFrame(sheet.get_all_records())
    except Exception:
        df = carregar_dados_planilha()

    if df.empty:
        return False, ""

    df["d_norm"] = df["data"].apply(normalizar_data)
    df["ini"] = df["inicio"].astype(str).str.strip()
    df["fim"] = df["fim"].astype(str).str.strip()
    df["em"] = df["email"].astype(str).str.strip().str.lower()
    df["un"] = df["unidade"].astype(str).str.strip()
    df["ob"] = df["obs"].astype(str)

    alvo = normalizar_data(nova["data"])
    dia = df[df["d_norm"] == alvo]
    if dia.empty:
        return False, ""

    if tipo == "CHROMEBOOK":
        if nova["quantidade"] > MAX_POR_CARRINHO:
            return True, (
                f"Cada carrinho comporta no maximo "
                f"{MAX_POR_CARRINHO} Chromebooks. "
                f"Para mais unidades, faca outra reserva "
                f"no mesmo horario escolhendo outra Unidade/Bloco."
            )

        filtro = (
            dia["ob"].str.contains("[CHROMEBOOK]", regex=False) &
            (dia["un"] == nova["unidade"])
        )
        for _, r in dia[filtro].iterrows():
            if nova["inicio"] < r["fim"] and nova["fim"] > r["ini"]:
                return True, (
                    f"O carrinho de {nova['unidade']} ja esta "
                    f"reservado das {r['ini']} as {r['fim']} por "
                    f"{r['professor']}. Escolha outra Unidade/Bloco "
                    f"disponivel para este horario."
                )

    if tipo == "AUDITORIO":
        for _, r in dia[dia["un"] == "Auditório GDV"].iterrows():
            if nova["inicio"] < r["fim"] and nova["fim"] > r["ini"]:
                return True, (
                    f"O Auditorio ja esta reservado das "
                    f"{r['ini']} as {r['fim']} por {r['professor']}."
                )

    return False, ""

def salvar_reserva(nova):
    if sheet is None:
        return False
    try:
        linha = [nova.get(h, "") for h in COLUNAS]
        sheet.append_row(linha)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.warning(f"Erro ao salvar reserva: {e}", icon="⚠️")
        return False

def remover_reserva_por_id(id_reserva):
    if sheet is None:
        return False
    try:
        data = sheet.get_all_values()
        if not data or len(data) <= 1 or "id" not in data[0]:
            return False
        col_id = data[0].index("id")
        alvo = str(id_reserva).strip()
        for idx, row in enumerate(data[1:], start=2):
            if len(row) > col_id:
                if str(row[col_id]).strip() == alvo:
                    sheet.delete_rows(idx)
                    st.cache_data.clear()
                    return True
        return False
    except Exception as e:
        st.warning(f"Erro ao remover reserva: {e}", icon="⚠️")
        return False

st.markdown(
    '<h1 style="color: #003366; margin-bottom: 0;">'
    'Portal de Reservas - GDV'
    '</h1>',
    unsafe_allow_html=True
)
st.caption(
    "Gerenciamento integrado de Chromebooks e Auditório "
    "para professores e colaboradores."
)

aba_chr, aba_aud, aba_painel, aba_canc = st.tabs([
    "💻 Reservar Chromebooks",
    "🎭 Reservar Auditório",
    "📋 Painel de Reservas",
    "❌ Cancelar Reserva"
])

agora_sp = agora_brasilia()
hoje_sp = agora_sp.date()
hora_atual_sp = agora_sp.time().replace(second=0, microsecond=0)

with aba_chr:
    st.markdown(
        '<h3 style="color: #003366; margin-top: 0;">'
        '💻 Agendamento de Carrinho de Chromebooks'
        '</h3>',
        unsafe_allow_html=True
    )
    st.caption(
        "Cada carrinho (Unidade/Bloco) possui no maximo 30 Chromebooks. "
        "Precisa de mais? Faca uma nova reserva no mesmo horario "
        "escolhendo outra Unidade/Bloco."
    )
    with st.form("form_chromebook", clear_on_submit=False):
        c1, c2 = st.columns(2)
        with c1:
            prof_c = st.text_input(
                "Nome do Professor / Solicitante*",
                key="c_prof"
            )
            email_c = st.text_input(
                "E-mail principal (@gdv.com.br ou @gdv.pro.br)*",
                key="c_email"
            )
            copia_c = st.text_input(
                "E-mail em copia (Opcional)",
                key="c_copia"
            )
            unid_c = st.selectbox(
                "Unidade / Bloco (Max. 30 Chromebooks por carrinho)*",
                UNIDADES_CHR,
                key="c_unid"
            )
        with c2:
            data_c = st.date_input(
                "Data do uso*",
                value=hoje_sp,
                min_value=hoje_sp,
                format="DD/MM/YYYY",
                key="c_data"
            )
            ch1, ch2 = st.columns(2)
            ini_c = ch1.time_input(
                "Horario Inicio*",
                value=time(7, 50),
