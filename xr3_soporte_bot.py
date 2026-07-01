# -*- coding: utf-8 -*-
"""
Bot de Soporte Tecnico XR3 Antofagasta
@XR3_Soporte_Bot  -  Version 3
- Soporte Tecnico (con Controles Remotos dentro)
- Solicitud a Bodega tipo carrito (multi-item -> 1 ticket al grupo)
- Calculadora de puntos personal y acumulativa (SQLite por user_id)
- AST / Registro Vehicular / Cambio Contrasena / Emergencias / Limpiar Chat
"""

import os
import sqlite3
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)

# ============================================================
# CONFIG
# ============================================================
TOKEN = os.environ.get("XR3_BOT_TOKEN")
if not TOKEN:
    raise SystemExit("Falta la variable de entorno XR3_BOT_TOKEN. Copia .env.example a .env y complétala.")
GRUPO_BODEGA = int(os.environ.get("XR3_GRUPO_BODEGA", "0"))
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xr3_datos.db")

URL_AST = os.environ.get("XR3_URL_AST", "https://docs.google.com/forms/TU_FORM_AST")
URL_VEHICULAR = os.environ.get("XR3_URL_VEHICULAR", "https://docs.google.com/forms/TU_FORM_VEHICULAR")
URL_PORTAL_CLAVE = "https://portalautoservicio.vtr.cl/"

META_PRODUCTIVIDAD = 4.3
META_CALIDAD = 5.70

# Tabla de puntos (HFC = FTTH = NFTT)
PUNTOS = {
    "3 Play (Alta/Migración)": 3.00,
    "2 Play (Alta/Migración)": 2.00,
    "1 Play (Alta/Migración)": 1.00,
    "Servicio Técnico (SSTT)": 1.00,
    "Modificación / Extensor Cableado": 0.75,
    "Alta Premium Adicional": 0.50,
    "Extensor Inalámbrico": 0.15,
}

# Catalogo de bodega
CATALOGO = {
    "Seriados": [
        "ONT (Fibra)", "MTA", "Extensor MTA (HFC)", "Extensor Inalámbrico (Kaon)",
        "Deco HD VTR", "IPTV VTR (Stick)", "Control HD", "Transformador",
    ],
    "Ferretería": [
        "Fibra Drop", "Cable UTP", "Coaxial RG6", "Conector RJ45", "Conector RG6",
        "Grampa blanca RG6", "Grampa negra RG6", "Grampa UTP", "Amarras plásticas",
        "Roseta óptica", "Jumper", "Abrazadera / Tensor", "Adaptador Stick IPTV",
    ],
}

# Estados conversaciones
(B_NOMBRE, B_RUT, B_ITEM, B_CANT) = range(4)
(C_TIPO, C_CANT) = range(4, 6)

# ============================================================
# BASE DE DATOS (SQLite)
# ============================================================
def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS produccion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            actividad TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            puntos REAL NOT NULL,
            creado TEXT NOT NULL
        )
    """)
    con.commit()
    con.close()


def guardar_produccion(user_id, actividad, cantidad, puntos):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    hoy = datetime.now().strftime("%Y-%m-%d")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "INSERT INTO produccion (user_id, fecha, actividad, cantidad, puntos, creado) VALUES (?,?,?,?,?,?)",
        (user_id, hoy, actividad, cantidad, puntos, ahora),
    )
    con.commit()
    con.close()


def resumen_dia(user_id):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    hoy = datetime.now().strftime("%Y-%m-%d")
    cur.execute(
        "SELECT COALESCE(SUM(puntos),0) FROM produccion WHERE user_id=? AND fecha=?",
        (user_id, hoy),
    )
    total = cur.fetchone()[0]
    con.close()
    return total


def resumen_mes(user_id):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    mes = datetime.now().strftime("%Y-%m")
    cur.execute(
        "SELECT COALESCE(SUM(puntos),0), COUNT(DISTINCT fecha) FROM produccion WHERE user_id=? AND fecha LIKE ?",
        (user_id, mes + "%"),
    )
    total, dias = cur.fetchone()
    con.close()
    prom = (total / dias) if dias else 0.0
    return total, dias, prom


# ============================================================
# TECLADOS
# ============================================================
MENU_PRINCIPAL = ReplyKeyboardMarkup(
    [
        [KeyboardButton("🛠️ Soporte Técnico")],
        [KeyboardButton("🧰 Solicitud a Bodega")],
        [KeyboardButton("💰 Producción y Bonos")],
        [KeyboardButton("📋 Iniciar AST"), KeyboardButton("🚗 Registro Vehicular")],
        [KeyboardButton("🔑 Cambio de Contraseña App Técnicos")],
        [KeyboardButton("🧹 Limpiar Chat")],
        [KeyboardButton("🚨 Emergencias")],
    ],
    resize_keyboard=True,
)

MENU_SOPORTE = ReplyKeyboardMarkup(
    [
        [KeyboardButton("📶 Niveles FTTH"), KeyboardButton("📡 Niveles HFC")],
        [KeyboardButton("📺 Decos IPTV"), KeyboardButton("🌐 Plataformas")],
        [KeyboardButton("🔌 Consulta Alarma CTO")],
        [KeyboardButton("📺 Controles Remotos")],
        [KeyboardButton("🔙 Volver al Menú Principal")],
    ],
    resize_keyboard=True,
)

MENU_CONTROLES = ReplyKeyboardMarkup(
    [
        [KeyboardButton("📺 VTR NextGen (IPTV)")],
        [KeyboardButton("📺 VTR Clásico (RC4074801)")],
        [KeyboardButton("📺 Claro Universal")],
        [KeyboardButton("🔙 Volver a Soporte")],
    ],
    resize_keyboard=True,
)

MENU_PRODUCCION = ReplyKeyboardMarkup(
    [
        [KeyboardButton("🧮 Registrar Puntos del Día")],
        [KeyboardButton("📊 Mi Acumulado del Mes")],
        [KeyboardButton("📋 Tabla de Puntos"), KeyboardButton("🎯 Mis Metas")],
        [KeyboardButton("🛞 Bono Responsabilidad (ASR)")],
        [KeyboardButton("🔙 Volver al Menú Principal")],
    ],
    resize_keyboard=True,
)

# ============================================================
# MENSAJES ESTATICOS
# ============================================================
MSG_BIENVENIDA = (
    "👷 *Bot Oficial de XR3 Antofagasta*\n\n"
    "Selecciona una opción del menú para continuar:"
)

MSG_SOPORTE = (
    "🛠️ *SOPORTE TÉCNICO HFC / FTTH*\n\n"
    "Selecciona la opción que necesitas:"
)

MSG_FTTH = (
    "📶 *NIVELES ÓPTIMOS FTTH (Fibra Óptica)*\n\n"
    "Potencia óptica de recepción:\n"
    "✅ Hasta *-24 dBm* (límite crítico)\n\n"
    "Si supera -24 dBm (ej: -26 dBm), habrá intermitencia o pérdida de servicio. "
    "Limpia conectores, revisa el radio de curvatura de la fibra y, si viene mal "
    "desde la CTO, reporta el número de caja y el nivel medido."
)

MSG_HFC = (
    "📡 *NIVELES ÓPTIMOS HFC (RF)*\n\n"
    "Forward (Downstream): *-12 a +12 dBmV*\n"
    "Return (Upstream TX): *28 a 51*\n"
    "SNR: *superior a 33*\n\n"
    "Si los valores están fuera de rango, revisa conectores, splitters y "
    "atenuadores antes de escalar."
)

MSG_IPTV = (
    "📺 *DECOS IPTV*\n\n"
    "RSSI mínimo del deco: *-55 dBm*\n\n"
    "Si la señal WiFi que llega al deco es más débil que -55 dBm, habrá buffering "
    "o caídas. Acerca el deco al router, usa cable de red o evalúa un extensor."
)

MSG_PLATAFORMAS = (
    "🌐 *¿CUÁNDO USAR CADA PLATAFORMA?*\n\n"
    "🔵 *GSA*\nProblemas de aprovisionamiento de equipos.\n\n"
    "🟢 *SOPTEC*\nRequerimientos que necesiten validación del cliente.\n\n"
    "🟠 *REDES*\nRevisión de niveles en CTO, TAP, MTA y equipos en general."
)

MSG_ALARMA_CTO = (
    "🔌 *CONSULTA ALARMA CTO*\n\n"
    "🚧 Función *próximamente* disponible.\n\n"
    "Estamos trabajando para integrar la consulta de alarmas de CTO "
    "directamente en el bot."
)

MSG_CONTROLES = (
    "📺 *PROGRAMACIÓN DE CONTROLES REMOTOS*\n\n"
    "Selecciona el modelo que necesitas configurar:"
)

MSG_NEXTGEN = (
    "📺 *VTR NEXTGEN (IPTV - Bluetooth)*\n\n"
    "*Paso 1: Forzar modo vinculación*\n"
    "Presiona el botón físico del DECO durante 5 segundos. En pantalla aparecerán "
    "las instrucciones de emparejamiento.\n\n"
    "*Paso 2: Secuencia del control*\n"
    "Presiona simultáneamente FLECHA ATRÁS y el botón con la imagen del MARCIANO "
    "(ícono de Android). Mantén hasta que el LED quede rojo fijo y suelta.\n\n"
    "⚠️ Si no enlaza, desconecta el deco, reconéctalo y repite desde el Paso 1.\n\n"
    "*Paso 3: Desactivar HDMI-CEC (Obligatorio)*\n"
    "Ajustes > Preferencias del dispositivo > Pantalla y sonido > Control HDMI (CEC)\n"
    "🛑 DESACTIVA todas las opciones para evitar fallas de sincronización."
)

MSG_CLASICO = (
    "📺 *VTR CLÁSICO (RC4074801)*\n\n"
    "*MÉTODO 1: Por código de marca*\n"
    "1. Enciende la TV manualmente.\n"
    "2. Mantén TV y OK hasta que la luz parpadee dos veces y quede fija.\n"
    "3. Digita: Samsung 1014 | LG 1004 | Sony 1001\n"
    "4. Si es correcto, la luz parpadea dos veces y se apaga.\n"
    "5. Presiona POWER. Si la TV se apaga, quedó guardado.\n\n"
    "─────────────\n\n"
    "*MÉTODO 2: Búsqueda automática*\n"
    "1. Enciende la TV manualmente.\n"
    "2. Mantén PAUSE y OK hasta que la luz del botón TV parpadee.\n"
    "3. Presiona TV una vez (luz roja fija).\n"
    "4. Apunta a la TV y presiona FLECHA ARRIBA una vez por segundo.\n"
    "5. Cuando la TV se apague, detente.\n"
    "6. Presiona OK de inmediato. La luz parpadea dos veces confirmando."
)

MSG_CLARO = (
    "📺 *CLARO UNIVERSAL (Motorola/Arris)*\n\n"
    "1. Presiona y sostén la tecla VERDE (D) durante 5 segundos.\n"
    "2. La luz queda fija: modo programación.\n"
    "3. Digita el código:\n\n"
    "   5000 ──► Motorola / Arris\n\n"
    "💡 Si el deco no responde, reset de energía y repite."
)

MSG_CLAVE = (
    "🔑 *CAMBIO / RECUPERACIÓN DE CONTRASEÑA - APP TÉCNICOS*\n\n"
    "1️⃣ Primera vía: ingresa al portal de autoservicio:\n" + URL_PORTAL_CLAVE + "\n\n"
    "2️⃣ Si la recuperación por el portal falla, la vía alternativa es por *Call Center*.\n\n"
    "👤 En ese caso, *Miguel A. Oróstica* actúa como intermediario:\n"
    "encargado@ejemplo.cl"
)

MSG_EMERGENCIAS = (
    "🚨 *EMERGENCIAS Y CONTACTOS XR3 ANTOFAGASTA*\n\n"
    "🚑 Urgencias ACHS (Ambulancia): *1404*\n\n"
    "👤 Claudio Rodríguez (Supervisor): +56 9 XXXX XXXX\n"
    "⛑️ José (Prevención de Riesgos): +56 9 XXXX XXXX\n\n"
    "En caso de accidente laboral o de trayecto: informa a tu supervisor y "
    "prevención, dirígete al centro ACHS más cercano y solicita el documento DIAT."
)

MSG_AST = (
    "📋 ANÁLISIS SEGURO DE TRABAJO (AST)\n\n"
    "Recuerda: la AST se realiza por cada orden ejecutada antes de iniciar.\n\n"
    "🔗 Abre el formulario aquí:\n" + URL_AST
)

MSG_VEHICULAR = (
    "🚗 REGISTRO VEHICULAR (Kilometraje)\n\n"
    "📅 Recuerda completarlo los lunes al inicio de la semana.\n\n"
    "🔗 Abre el formulario aquí:\n" + URL_VEHICULAR
)

MSG_PRODUCCION = (
    "💰 *PRODUCCIÓN Y BONOS*\n\n"
    "Registra tu producción diaria y revisa tu acumulado, metas y bonos."
)

MSG_METAS = (
    "🎯 *METAS VIGENTES (25 jun - 24 jul 2026)*\n\n"
    "📈 Productividad Promedio Día: *" + str(META_PRODUCTIVIDAD) + " pts*\n"
    "✅ Calidad a 30 días: *máx " + str(META_CALIDAD) + "%*\n\n"
    "La productividad se calcula: suma de puntos ÷ días trabajados.\n"
    "La calidad mide el % de tus órdenes con SSTT de reincidencia en 30 días "
    "(mientras más bajo, mejor)."
)

MSG_ASR = (
    "🛞 *BONO ASIGNACIÓN DE RESPONSABILIDAD (ASR)*\n\n"
    "Se paga proporcional a tus días trabajados. Suma 1 punto por cada ítem:\n\n"
    "🛞 Cuidado del móvil: 1 punto\n"
    "🧰 Cuidado de herramientas y material seriado: 1 punto\n"
    "📊 Variable operacional (pauta bimensual): 1 punto\n\n"
    "💰 *Tabla de pago:*\n"
    "3 puntos → $110.000\n"
    "2 puntos → $60.000\n"
    "1 punto → $30.000\n"
    "0 puntos → $0"
)


def texto_tabla_puntos():
    lineas = ["📋 *TABLA DE PUNTOS POR ACTIVIDAD*", "(HFC = FTTH = NFTT)", ""]
    for act, pts in PUNTOS.items():
        lineas.append("• " + act + ": *" + ("%.2f" % pts) + "*")
    return "\n".join(lineas)


# ============================================================
# NAVEGACION PRINCIPAL
# ============================================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(MSG_BIENVENIDA, parse_mode="Markdown", reply_markup=MENU_PRINCIPAL)


async def limpiar_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Borra los ultimos mensajes del chat del usuario (los que el bot pueda borrar)."""
    chat_id = update.message.chat_id
    ultimo = update.message.message_id
    borrados = 0
    # Intenta borrar hacia atras (Telegram permite borrar mensajes recientes)
    for mid in range(ultimo, max(ultimo - 100, 0), -1):
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=mid)
            borrados += 1
        except Exception:
            pass
    await context.bot.send_message(
        chat_id=chat_id,
        text="🧹 Chat limpiado (" + str(borrados) + " mensajes).",
        reply_markup=MENU_PRINCIPAL,
    )


async def manejar_botones(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text

    # ---- Menu principal ----
    if t == "🛠️ Soporte Técnico":
        await update.message.reply_text(MSG_SOPORTE, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "💰 Producción y Bonos":
        await update.message.reply_text(MSG_PRODUCCION, parse_mode="Markdown", reply_markup=MENU_PRODUCCION)
    elif t == "📋 Iniciar AST":
        await update.message.reply_text(MSG_AST, reply_markup=MENU_PRINCIPAL, disable_web_page_preview=True)
    elif t == "🚗 Registro Vehicular":
        await update.message.reply_text(MSG_VEHICULAR, reply_markup=MENU_PRINCIPAL, disable_web_page_preview=True)
    elif t == "🔑 Cambio de Contraseña App Técnicos":
        await update.message.reply_text(MSG_CLAVE, parse_mode="Markdown", reply_markup=MENU_PRINCIPAL, disable_web_page_preview=True)
    elif t == "🧹 Limpiar Chat":
        await limpiar_chat(update, context)
    elif t == "🚨 Emergencias":
        await update.message.reply_text(MSG_EMERGENCIAS, parse_mode="Markdown", reply_markup=MENU_PRINCIPAL)

    # ---- Submenu Soporte ----
    elif t == "📶 Niveles FTTH":
        await update.message.reply_text(MSG_FTTH, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "📡 Niveles HFC":
        await update.message.reply_text(MSG_HFC, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "📺 Decos IPTV":
        await update.message.reply_text(MSG_IPTV, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "🌐 Plataformas":
        await update.message.reply_text(MSG_PLATAFORMAS, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "🔌 Consulta Alarma CTO":
        await update.message.reply_text(MSG_ALARMA_CTO, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "📺 Controles Remotos":
        await update.message.reply_text(MSG_CONTROLES, parse_mode="Markdown", reply_markup=MENU_CONTROLES)

    # ---- Submenu Controles ----
    elif t == "📺 VTR NextGen (IPTV)":
        await update.message.reply_text(MSG_NEXTGEN, parse_mode="Markdown", reply_markup=MENU_CONTROLES)
    elif t == "📺 VTR Clásico (RC4074801)":
        await update.message.reply_text(MSG_CLASICO, parse_mode="Markdown", reply_markup=MENU_CONTROLES)
    elif t == "📺 Claro Universal":
        await update.message.reply_text(MSG_CLARO, parse_mode="Markdown", reply_markup=MENU_CONTROLES)

    # ---- Submenu Produccion ----
    elif t == "📊 Mi Acumulado del Mes":
        total, dias, prom = resumen_mes(update.effective_user.id)
        estado = "✅ Sobre la meta" if prom >= META_PRODUCTIVIDAD else "⚠️ Bajo la meta"
        msg = (
            "📊 *MI ACUMULADO DEL MES*\n\n"
            "Puntos totales: *" + ("%.2f" % total) + "*\n"
            "Días con producción: *" + str(dias) + "*\n"
            "Productividad promedio: *" + ("%.2f" % prom) + "* / " + str(META_PRODUCTIVIDAD) + "\n\n"
            + estado
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MENU_PRODUCCION)
    elif t == "📋 Tabla de Puntos":
        await update.message.reply_text(texto_tabla_puntos(), parse_mode="Markdown", reply_markup=MENU_PRODUCCION)
    elif t == "🎯 Mis Metas":
        await update.message.reply_text(MSG_METAS, parse_mode="Markdown", reply_markup=MENU_PRODUCCION)
    elif t == "🛞 Bono Responsabilidad (ASR)":
        await update.message.reply_text(MSG_ASR, parse_mode="Markdown", reply_markup=MENU_PRODUCCION)

    # ---- Volver ----
    elif t == "🔙 Volver a Soporte":
        await update.message.reply_text(MSG_SOPORTE, parse_mode="Markdown", reply_markup=MENU_SOPORTE)
    elif t == "🔙 Volver al Menú Principal":
        await update.message.reply_text(MSG_BIENVENIDA, parse_mode="Markdown", reply_markup=MENU_PRINCIPAL)

    else:
        await update.message.reply_text("Usa los botones del menú 👇", reply_markup=MENU_PRINCIPAL)


# ============================================================
# CALCULADORA DE PUNTOS (conversacion)
# ============================================================
def teclado_tipos():
    filas = [[KeyboardButton(k)] for k in PUNTOS.keys()]
    filas.append([KeyboardButton("✅ Finalizar Registro"), KeyboardButton("❌ Cancelar")])
    return ReplyKeyboardMarkup(filas, resize_keyboard=True)


async def calc_inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["calc_items"] = []
    await update.message.reply_text(
        "🧮 *REGISTRAR PUNTOS DEL DÍA*\n\n"
        "Selecciona el tipo de actividad que realizaste. Puedes ir agregando "
        "varias. Al terminar presiona *Finalizar Registro*.",
        parse_mode="Markdown",
        reply_markup=teclado_tipos(),
    )
    return C_TIPO


async def calc_tipo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text
    if t == "✅ Finalizar Registro":
        return await calc_finalizar(update, context)
    if t == "❌ Cancelar":
        return await calc_cancelar(update, context)
    if t not in PUNTOS:
        await update.message.reply_text("Selecciona una actividad de la lista.", reply_markup=teclado_tipos())
        return C_TIPO
    context.user_data["calc_tipo_actual"] = t
    await update.message.reply_text(
        "¿Cuántas *" + t + "* realizaste? Escribe un número:",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )
    return C_CANT


async def calc_cantidad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text.strip()
    if not txt.isdigit() or int(txt) <= 0:
        await update.message.reply_text("Escribe un número válido (ej: 2):")
        return C_CANT
    cant = int(txt)
    tipo = context.user_data["calc_tipo_actual"]
    pts = PUNTOS[tipo] * cant
    context.user_data["calc_items"].append((tipo, cant, pts))
    await update.message.reply_text(
        "Agregado: " + str(cant) + " x " + tipo + " = " + ("%.2f" % pts) + " pts\n\n"
        "Selecciona otra actividad o presiona *Finalizar Registro*.",
        parse_mode="Markdown",
        reply_markup=teclado_tipos(),
    )
    return C_TIPO


async def calc_finalizar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = context.user_data.get("calc_items", [])
    if not items:
        await update.message.reply_text("No registraste actividades.", reply_markup=MENU_PRODUCCION)
        return ConversationHandler.END
    user_id = update.effective_user.id
    total_nuevo = 0.0
    detalle = []
    for tipo, cant, pts in items:
        guardar_produccion(user_id, tipo, cant, pts)
        total_nuevo += pts
        detalle.append("• " + str(cant) + " x " + tipo + " = " + ("%.2f" % pts))
    total_hoy = resumen_dia(user_id)
    _, _, prom = resumen_mes(user_id)
    estado = "✅ Sobre la meta" if prom >= META_PRODUCTIVIDAD else "⚠️ Bajo la meta"
    msg = (
        "✅ *REGISTRO GUARDADO*\n\n"
        + "\n".join(detalle) + "\n\n"
        "Puntos agregados: *" + ("%.2f" % total_nuevo) + "*\n"
        "Total acumulado hoy: *" + ("%.2f" % total_hoy) + "*\n"
        "Productividad promedio mes: *" + ("%.2f" % prom) + "* / " + str(META_PRODUCTIVIDAD) + "\n\n"
        + estado
    )
    context.user_data.clear()
    await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MENU_PRODUCCION)
    return ConversationHandler.END


async def calc_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Registro cancelado.", reply_markup=MENU_PRODUCCION)
    return ConversationHandler.END


# ============================================================
# SOLICITUD A BODEGA tipo carrito (conversacion)
# ============================================================
def teclado_catalogo():
    filas = []
    for cat, items in CATALOGO.items():
        for it in items:
            filas.append([KeyboardButton(it)])
    filas.append([KeyboardButton("✅ Enviar Solicitud"), KeyboardButton("❌ Cancelar")])
    return ReplyKeyboardMarkup(filas, resize_keyboard=True)


async def bodega_inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["bod_items"] = []
    await update.message.reply_text(
        "🧰 *SOLICITUD A BODEGA*\n\nEscribe tu *nombre completo*:",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )
    return B_NOMBRE


async def bodega_nombre(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["bod_nombre"] = update.message.text
    await update.message.reply_text("Escribe tu *RUT* (ej: 12.345.678-9):", parse_mode="Markdown")
    return B_RUT


async def bodega_rut(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["bod_rut"] = update.message.text
    await update.message.reply_text(
        "Selecciona los materiales que necesitas (uno por uno). "
        "Al terminar presiona *Enviar Solicitud*.",
        parse_mode="Markdown",
        reply_markup=teclado_catalogo(),
    )
    return B_ITEM


async def bodega_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text
    if t == "✅ Enviar Solicitud":
        return await bodega_enviar(update, context)
    if t == "❌ Cancelar":
        return await bodega_cancelar(update, context)
    # validar que el item exista en catalogo
    todos = [it for items in CATALOGO.values() for it in items]
    if t not in todos:
        await update.message.reply_text("Selecciona un material de la lista.", reply_markup=teclado_catalogo())
        return B_ITEM
    context.user_data["bod_item_actual"] = t
    await update.message.reply_text(
        "¿Qué *cantidad* de " + t + " necesitas? Escribe un número:",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )
    return B_CANT


async def bodega_cantidad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text.strip()
    if not txt.isdigit() or int(txt) <= 0:
        await update.message.reply_text("Escribe un número válido (ej: 5):")
        return B_CANT
    item = context.user_data["bod_item_actual"]
    context.user_data["bod_items"].append((item, int(txt)))
    await update.message.reply_text(
        "Agregado: " + txt + " x " + item + "\n\n"
        "Selecciona otro material o presiona *Enviar Solicitud*.",
        parse_mode="Markdown",
        reply_markup=teclado_catalogo(),
    )
    return B_ITEM


async def bodega_enviar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = context.user_data.get("bod_items", [])
    if not items:
        await update.message.reply_text("No agregaste materiales.", reply_markup=MENU_PRINCIPAL)
        return ConversationHandler.END
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    detalle = "\n".join(["• " + it + ": " + str(c) for it, c in items])
    msg = (
        "🚨 *NUEVA SOLICITUD DE MATERIALES*\n\n"
        "👤 Técnico: " + context.user_data["bod_nombre"] + "\n"
        "📋 RUT: " + context.user_data["bod_rut"] + "\n"
        "📅 Fecha: " + fecha + "\n\n"
        "📦 *Detalle del pedido:*\n" + detalle
    )
    await context.bot.send_message(chat_id=GRUPO_BODEGA, text=msg, parse_mode="Markdown")
    await update.message.reply_text(
        "✅ *Solicitud enviada a bodega exitosamente.*",
        parse_mode="Markdown",
        reply_markup=MENU_PRINCIPAL,
    )
    context.user_data.clear()
    return ConversationHandler.END


async def bodega_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Solicitud cancelada.", reply_markup=MENU_PRINCIPAL)
    return ConversationHandler.END


# ============================================================
# MAIN
# ============================================================
def main():
    init_db()
    app = Application.builder().token(TOKEN).build()

    conv_bodega = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🧰 Solicitud a Bodega$"), bodega_inicio)],
        states={
            B_NOMBRE: [MessageHandler(filters.TEXT & ~filters.COMMAND, bodega_nombre)],
            B_RUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, bodega_rut)],
            B_ITEM: [MessageHandler(filters.TEXT & ~filters.COMMAND, bodega_item)],
            B_CANT: [MessageHandler(filters.TEXT & ~filters.COMMAND, bodega_cantidad)],
        },
        fallbacks=[CommandHandler("cancelar", bodega_cancelar)],
    )

    conv_calc = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🧮 Registrar Puntos del Día$"), calc_inicio)],
        states={
            C_TIPO: [MessageHandler(filters.TEXT & ~filters.COMMAND, calc_tipo)],
            C_CANT: [MessageHandler(filters.TEXT & ~filters.COMMAND, calc_cantidad)],
        },
        fallbacks=[CommandHandler("cancelar", calc_cancelar)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv_bodega)
    app.add_handler(conv_calc)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, manejar_botones))

    print("Bot XR3 v3 iniciado. Ctrl+C para detener.")
    app.run_polling()


if __name__ == "__main__":
    main()
