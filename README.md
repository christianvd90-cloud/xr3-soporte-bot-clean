# 🛠️ XR3 Soporte Bot

Bot de Telegram de asistencia en terreno para técnicos de telecomunicaciones multi-skill (redes HFC / FTTH / Red Neutra). Centraliza soporte técnico, gestión de materiales de bodega y control de producción personal en un solo asistente móvil.

## ✨ Funcionalidades

- **Soporte Técnico:** niveles óptimos de referencia (FTTH, HFC, decos IPTV), guía de plataformas operativas y programación paso a paso de controles remotos.
- **Solicitud a Bodega:** formulario tipo carrito (varios ítems en un pedido) que envía un ticket formateado a un grupo de Telegram.
- **Calculadora de Producción:** registro diario acumulativo y personal por técnico (identificado por su ID de Telegram), con cálculo de productividad promedio contra metas.
- **Accesos rápidos:** formularios de AST y registro vehicular, gestión de contraseña y contactos de emergencia.

## 🧱 Arquitectura

- **Lenguaje:** Python 3.9+
- **Framework:** [python-telegram-bot](https://python-telegram-bot.org/) 20.7
- **Persistencia:** SQLite (registro de producción por usuario)
- **Navegación:** menús y submenús con teclados personalizados; flujos conversacionales con `ConversationHandler`.

## 🚀 Instalación

```bash
# 1. Clonar el repositorio
git clone https://github.com/TU_USUARIO/xr3-soporte-bot.git
cd xr3-soporte-bot

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno
cp .env.example .env
# Edita .env con tu token de @BotFather y tus valores reales

# 4. Cargar variables y ejecutar
export $(grep -v '^#' .env | xargs)
python3 xr3_soporte_bot.py
```

## 🔐 Seguridad

- Todas las credenciales (token, chat IDs, links) se leen desde variables de entorno.
- El archivo `.env` y la base de datos `xr3_datos.db` están excluidos del repositorio vía `.gitignore`.
- Ningún dato personal de técnicos reales se incluye en el código.

## 📄 Licencia

Proyecto personal de portafolio. Uso educativo y demostrativo.
