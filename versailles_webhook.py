"""
Hotel Versailles — Webhook de disponibilidad para Vapi
======================================================
Este servidor responde consultas del agente de voz sobre
disponibilidad de habitaciones, cruzando stock propio con
las OTAs (Booking.com y Airbnb) — todo simulado para la demo.

Despliegue: Railway.app (gratis)
Autor: FMAL / Claude
"""

from flask import Flask, request, jsonify
from datetime import datetime, date
import json

app = Flask(__name__)

# ─────────────────────────────────────────────
# BASE DE DATOS SIMULADA DEL HOTEL
# En producción esto se reemplaza por llamadas
# al PMS real y a las APIs de las OTAs.
# ─────────────────────────────────────────────

HABITACIONES = {
    "doble_junior": {
        "nombre": "Doble Junior",
        "capacidad": 2,
        "cantidad_total": 4,
        "descripcion": "Baño con ducha, cafetera Dolce Gusto, vista contrafrente"
    },
    "doble_superior": {
        "nombre": "Doble Superior",
        "capacidad": 2,
        "cantidad_total": 4,
        "descripcion": "Baño con bañera, pava eléctrica, vistas frente o lateral"
    },
    "triple_junior": {
        "nombre": "Triple Junior",
        "capacidad": 3,
        "cantidad_total": 3,
        "descripcion": "Baño con ducha, cafetera Dolce Gusto, hasta 3 personas"
    },
    "triple_superior": {
        "nombre": "Triple Superior",
        "capacidad": 3,
        "cantidad_total": 3,
        "descripcion": "Baño con bañera, hasta 3 personas, vistas varias"
    },
    "cuadruple_junior": {
        "nombre": "Cuádruple Junior",
        "capacidad": 4,
        "cantidad_total": 2,
        "descripcion": "Baño con ducha, cafetera Dolce Gusto, hasta 4 personas"
    },
    "cuadruple_superior": {
        "nombre": "Cuádruple Superior",
        "capacidad": 4,
        "cantidad_total": 2,
        "descripcion": "Baño con bañera, hasta 4 personas, vistas varias"
    }
}

# Reservas ya tomadas (PMS propio del hotel)
# Formato: {tipo_habitacion: [(fecha_entrada, fecha_salida), ...]}
RESERVAS_PROPIAS = {
    "doble_superior": [
        ("2025-04-18", "2025-04-20"),  # Semana Santa
        ("2025-04-19", "2025-04-21"),
        ("2025-04-20", "2025-04-22"),
        ("2025-04-18", "2025-04-22"),
    ],
    "doble_junior": [
        ("2025-04-18", "2025-04-21"),
        ("2025-04-19", "2025-04-22"),
    ],
    "triple_superior": [
        ("2025-04-18", "2025-04-22"),
        ("2025-04-18", "2025-04-21"),
        ("2025-04-19", "2025-04-22"),
    ],
}

# Reservas desde OTAs (Booking.com y Airbnb simulados)
# En producción: se consultan via API o channel manager
RESERVAS_OTAS = {
    "booking": {
        "doble_junior": [
            ("2025-04-18", "2025-04-20"),
            ("2025-04-19", "2025-04-21"),
            ("2025-04-20", "2025-04-22"),
        ],
        "doble_superior": [
            ("2025-04-18", "2025-04-21"),
            ("2025-04-20", "2025-04-23"),
        ],
        "triple_junior": [
            ("2025-04-18", "2025-04-22"),
        ],
    },
    "airbnb": {
        "doble_junior": [
            ("2025-04-19", "2025-04-22"),
        ],
        "doble_superior": [
            ("2025-04-19", "2025-04-20"),
        ],
        "cuadruple_junior": [
            ("2025-04-18", "2025-04-21"),
        ],
    }
}


# ─────────────────────────────────────────────
# LÓGICA DE DISPONIBILIDAD
# ─────────────────────────────────────────────

def parsear_fecha(fecha_str):
    """Convierte string YYYY-MM-DD a date."""
    try:
        return datetime.strptime(fecha_str, "%Y-%m-%d").date()
    except:
        return None


def hay_solapamiento(entrada1, salida1, entrada2, salida2):
    """Verifica si dos períodos se solapan."""
    return entrada1 < salida2 and salida1 > entrada2


def contar_reservas_periodo(tipo, fecha_entrada, fecha_salida, fuente="todas"):
    """
    Cuenta cuántas habitaciones de un tipo están ocupadas
    en un período dado, considerando todas las fuentes.
    """
    count = 0

    # Reservas propias
    if fuente in ("todas", "propio"):
        for entrada_str, salida_str in RESERVAS_PROPIAS.get(tipo, []):
            e = parsear_fecha(entrada_str)
            s = parsear_fecha(salida_str)
            if e and s and hay_solapamiento(fecha_entrada, fecha_salida, e, s):
                count += 1

    # Reservas OTAs
    if fuente in ("todas", "otas"):
        for ota_nombre, ota_reservas in RESERVAS_OTAS.items():
            for entrada_str, salida_str in ota_reservas.get(tipo, []):
                e = parsear_fecha(entrada_str)
                s = parsear_fecha(salida_str)
                if e and s and hay_solapamiento(fecha_entrada, fecha_salida, e, s):
                    count += 1

    return count


def calcular_disponibilidad(tipo, fecha_entrada_str, fecha_salida_str):
    """
    Calcula disponibilidad real de un tipo de habitación
    cruzando PMS propio + Booking + Airbnb.
    """
    fecha_entrada = parsear_fecha(fecha_entrada_str)
    fecha_salida = parsear_fecha(fecha_salida_str)

    if not fecha_entrada or not fecha_salida:
        return {"error": "Fechas inválidas"}

    if fecha_entrada >= fecha_salida:
        return {"error": "La fecha de entrada debe ser anterior a la de salida"}

    hab = HABITACIONES.get(tipo)
    if not hab:
        return {"error": f"Tipo de habitación '{tipo}' no existe"}

    total = hab["cantidad_total"]

    # Reservas propias
    reservadas_propio = contar_reservas_periodo(tipo, fecha_entrada, fecha_salida, "propio")

    # Reservas OTAs
    reservadas_booking = 0
    reservadas_airbnb = 0
    for entrada_str, salida_str in RESERVAS_OTAS.get("booking", {}).get(tipo, []):
        e = parsear_fecha(entrada_str)
        s = parsear_fecha(salida_str)
        if e and s and hay_solapamiento(fecha_entrada, fecha_salida, e, s):
            reservadas_booking += 1

    for entrada_str, salida_str in RESERVAS_OTAS.get("airbnb", {}).get(tipo, []):
        e = parsear_fecha(entrada_str)
        s = parsear_fecha(salida_str)
        if e and s and hay_solapamiento(fecha_entrada, fecha_salida, e, s):
            reservadas_airbnb += 1

    total_ocupadas = reservadas_propio + reservadas_booking + reservadas_airbnb
    disponibles = max(0, total - total_ocupadas)

    return {
        "tipo": tipo,
        "nombre": hab["nombre"],
        "descripcion": hab["descripcion"],
        "capacidad": hab["capacidad"],
        "fecha_entrada": fecha_entrada_str,
        "fecha_salida": fecha_salida_str,
        "noches": (fecha_salida - fecha_entrada).days,
        "habitaciones_totales": total,
        "ocupadas_hotel_propio": reservadas_propio,
        "ocupadas_booking": reservadas_booking,
        "ocupadas_airbnb": reservadas_airbnb,
        "disponibles": disponibles,
        "hay_disponibilidad": disponibles > 0
    }


def disponibilidad_todas(fecha_entrada_str, fecha_salida_str, personas=None):
    """
    Devuelve disponibilidad de todos los tipos,
    opcionalmente filtrado por cantidad de personas.
    """
    resultados = []
    for tipo in HABITACIONES:
        hab = HABITACIONES[tipo]
        # Filtrar por personas si se especificó
        if personas and hab["capacidad"] < personas:
            continue
        resultado = calcular_disponibilidad(tipo, fecha_entrada_str, fecha_salida_str)
        if "error" not in resultado:
            resultados.append(resultado)

    disponibles = [r for r in resultados if r["hay_disponibilidad"]]
    no_disponibles = [r for r in resultados if not r["hay_disponibilidad"]]

    return {
        "fecha_entrada": fecha_entrada_str,
        "fecha_salida": fecha_salida_str,
        "personas": personas,
        "hay_disponibilidad_general": len(disponibles) > 0,
        "opciones_disponibles": disponibles,
        "opciones_sin_disponibilidad": [r["nombre"] for r in no_disponibles],
        "total_tipos_disponibles": len(disponibles)
    }


# ─────────────────────────────────────────────
# ENDPOINTS
# ─────────────────────────────────────────────

@app.route("/", methods=["GET"])
def health():
    """Health check — para verificar que el servidor está vivo."""
    return jsonify({
        "status": "ok",
        "hotel": "Hotel Versailles",
        "sistema": "Agente de voz — webhook de disponibilidad",
        "version": "1.0"
    })


@app.route("/disponibilidad", methods=["POST"])
def disponibilidad():
    """
    Endpoint principal que llama Vapi cuando el agente
    necesita verificar disponibilidad.

    Body esperado (JSON):
    {
        "tipo": "doble_superior",        # opcional
        "fecha_entrada": "2025-04-18",
        "fecha_salida": "2025-04-20",
        "personas": 2                    # opcional
    }
    """
    data = request.get_json(silent=True) or {}

    # Extraer parámetros — Vapi puede enviarlos directo
    # o dentro de message.toolCallList[0].function.arguments
    if "message" in data:
        try:
            args = data["message"]["toolCallList"][0]["function"]["arguments"]
            if isinstance(args, str):
                args = json.loads(args)
            data = args
        except (KeyError, IndexError, json.JSONDecodeError):
            pass

    tipo = data.get("tipo")
    fecha_entrada = data.get("fecha_entrada")
    fecha_salida = data.get("fecha_salida")
    personas = data.get("personas")

    if personas:
        try:
            personas = int(personas)
        except:
            personas = None

    # Validar fechas mínimas
    if not fecha_entrada or not fecha_salida:
        return jsonify({
            "error": "Se requieren fecha_entrada y fecha_salida en formato YYYY-MM-DD",
            "ejemplo": {"fecha_entrada": "2025-04-18", "fecha_salida": "2025-04-20"}
        }), 400

    # Consulta de tipo específico o de todos
    if tipo:
        resultado = calcular_disponibilidad(tipo, fecha_entrada, fecha_salida)
    else:
        resultado = disponibilidad_todas(fecha_entrada, fecha_salida, personas)

    return jsonify(resultado)


@app.route("/habitaciones", methods=["GET"])
def listar_habitaciones():
    """Lista todos los tipos de habitaciones disponibles."""
    return jsonify({
        "hotel": "Hotel Versailles",
        "habitaciones": HABITACIONES
    })


# ─────────────────────────────────────────────
# INICIO
# ─────────────────────────────────────────────

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
