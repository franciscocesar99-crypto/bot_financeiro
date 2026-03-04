import os
import json
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes
from datetime import datetime

# ==============================
# VARIÁVEIS DO RAILWAY
# ==============================

TOKEN = os.getenv("TOKEN")
google_creds_json = os.getenv("GOOGLE_CREDENTIALS")

if not TOKEN:
    raise ValueError("TOKEN não encontrada nas variáveis do Railway")

if not google_creds_json:
    raise ValueError("GOOGLE_CREDENTIALS não encontrada nas variáveis do Railway")

google_creds_dict = json.loads(google_creds_json)

# ==============================
# CONEXÃO GOOGLE SHEETS
# ==============================

scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]

creds = ServiceAccountCredentials.from_json_keyfile_dict(
    google_creds_dict, scope
)

client = gspread.authorize(creds)

planilha = client.open("Controle de Gastos")
aba_gastos = planilha.worksheet("Gastos")
aba_metas = planilha.worksheet("Metas")

# ==============================
# CATEGORIAS AUTOMÁTICAS
# ==============================

CATEGORIAS = {
    "gasolina": "Transporte",
    "uber": "Transporte",
    "99": "Transporte",
    "mercado": "Alimentação",
    "ifood": "Alimentação",
    "almoço": "Alimentação",
    "jantar": "Alimentação",
    "academia": "Saúde",
    "farmacia": "Saúde"
}

def identificar_categoria(descricao):
    for palavra, categoria in CATEGORIAS.items():
        if palavra in descricao:
            return categoria
    return "Outros"

def mes_atual():
    return datetime.now().strftime("%m/%Y")

def buscar_meta(categoria):
    metas = aba_metas.get_all_records()
    for item in metas:
        if item["Mês"] == mes_atual() and item["Categoria"] == categoria:
            return float(item["Meta"])
    return None

# ==============================
# FUNÇÃO PRINCIPAL
# ==============================

async def responder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text.lower()

    # ==========================
    # DEFINIR META
    # ==========================
    if texto.startswith("meta"):
        try:
            _, categoria, valor = texto.split(" ")
            categoria = categoria.capitalize()

            aba_metas.append_row([
                mes_atual(),
                categoria,
                float(valor)
            ])

            await update.message.reply_text(
                f"Meta definida para {categoria}: R$ {float(valor):.2f}"
            )
        except:
            await update.message.reply_text(
                "Use: meta alimentação 800"
            )
        return

    # ==========================
    # RESUMO
    # ==========================
    if texto == "resumo":
        dados = aba_gastos.get_all_records()

        total = 0
        categorias = {}

        for item in dados:
            data_registro = datetime.strptime(item["Data"], "%d/%m/%Y %H:%M")
            if data_registro.strftime("%m/%Y") == mes_atual():
                valor = float(item["Valor"])
                cat = item["Categoria"]
                total += valor
                categorias[cat] = categorias.get(cat, 0) + valor

        resposta = f"Total do mês: R$ {total:.2f}\n\n"

        for cat, valor in categorias.items():
            meta = buscar_meta(cat)
            if meta:
                resposta += f"{cat}: R$ {valor:.2f} / Meta: R$ {meta:.2f}\n"
            else:
                resposta += f"{cat}: R$ {valor:.2f}\n"

        await update.message.reply_text(resposta)
        return

    # ==========================
    # REGISTRAR GASTO
    # ==========================
    try:
        partes = texto.split(" ", 1)
        valor = float(partes[0].replace(",", "."))
        descricao = partes[1]

        categoria = identificar_categoria(descricao)

        aba_gastos.append_row([
            datetime.now().strftime("%d/%m/%Y %H:%M"),
            valor,
            descricao,
            categoria
        ])

        # Calcular total da categoria no mês
        dados = aba_gastos.get_all_records()
        total_categoria = 0

        for item in dados:
            data_registro = datetime.strptime(item["Data"], "%d/%m/%Y %H:%M")
            if item["Categoria"] == categoria and data_registro.strftime("%m/%Y") == mes_atual():
                total_categoria += float(item["Valor"])

        resposta = f"Gasto salvo em {categoria}.\nTotal no mês: R$ {total_categoria:.2f}"

        meta = buscar_meta(categoria)

        if meta:
            if total_categoria > meta:
                resposta += "\n⚠️ Meta ultrapassada!"
            elif total_categoria >= meta * 0.8:
                resposta += "\n⚠️ Você já atingiu 80% da meta."

        await update.message.reply_text(resposta)

    except:
        await update.message.reply_text(
            "Formato inválido.\nUse: 45 mercado"
        )

# ==============================
# INICIAR BOT
# ==============================

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, responder))

app.run_polling()
