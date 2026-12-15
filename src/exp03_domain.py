"""Closed fictional domain for EXP-03 (Aetheris-V).

Every component, error code, protocol, sector, unit and numeric threshold in this
module is invented for the experiment. No real-world product, company, protocol
or error catalogue is referenced.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# 10 closed fictional components
# ---------------------------------------------------------------------------

COMPONENTS = [
    {
        "id": "KRYO9-VI",
        "name": "Válvula Inversora Kryo-9",
        "sector": "Anillo Frío Borealis",
        "bay": "Bahía Norte-2",
        "slot": "Riel A-17",
        "function": "invierte el flujo de fase cristalina entre el conducto primario y el conducto espejo",
        "nominal_pressure": "14.2 Vt",
        "critical_threshold": "37.4 Vt",
        "operating_temp": "112 grados Vex",
        "startup_sequence": "KRYO9-ARR-04",
        "coupling_id": "SIGB-RF",
        "coupling_name": "Reactor de Flujo Sigma-B",
        "maintenance_interval": "cada 420 ciclos K",
    },
    {
        "id": "SIGB-RF",
        "name": "Reactor de Flujo Sigma-B",
        "sector": "Cámara Sigma",
        "bay": "Bahía Central-1",
        "slot": "Riel B-08",
        "function": "estabiliza los pulsos de fase y regula el retorno hacia la bóveda Theta",
        "nominal_pressure": "22.8 Vt",
        "critical_threshold": "58.1 Vt",
        "operating_temp": "204 grados Vex",
        "startup_sequence": "SIGB-ARR-07",
        "coupling_id": "THT4-BC",
        "coupling_name": "Bóveda de Confinamiento Theta-4",
        "maintenance_interval": "cada 310 ciclos K",
    },
    {
        "id": "THT4-BC",
        "name": "Bóveda de Confinamiento Theta-4",
        "sector": "Bóveda Theta",
        "bay": "Bahía Profunda-3",
        "slot": "Riel C-22",
        "function": "contiene el residuo armónico y aísla la cámara de retorno",
        "nominal_pressure": "31.5 Vt",
        "critical_threshold": "64.9 Vt",
        "operating_temp": "88 grados Vex",
        "startup_sequence": "THT4-ARR-02",
        "coupling_id": "KRYO9-VI",
        "coupling_name": "Válvula Inversora Kryo-9",
        "maintenance_interval": "cada 540 ciclos K",
    },
    {
        "id": "VHS3-EE",
        "name": "Espiral de Enfriamiento Vhess-3",
        "sector": "Galería Vhess",
        "bay": "Bahía Térmica-4",
        "slot": "Riel D-05",
        "function": "disipa la carga térmica del bucle de fase y enfría el plasma templado",
        "nominal_pressure": "9.7 Vt",
        "critical_threshold": "41.3 Vt",
        "operating_temp": "76 grados Vex",
        "startup_sequence": "VHS3-ARR-11",
        "coupling_id": "ORN5-CP",
        "coupling_name": "Conducto de Plasma Orun-5",
        "maintenance_interval": "cada 260 ciclos K",
    },
    {
        "id": "LMN7-NS",
        "name": "Núcleo de Sincronía Lumen-7",
        "sector": "Núcleo Lumen",
        "bay": "Bahía de Reloj-6",
        "slot": "Riel E-31",
        "function": "sincroniza los relojes de fase de todas las bahías activas",
        "nominal_pressure": "18.3 Vt",
        "critical_threshold": "29.6 Vt",
        "operating_temp": "134 grados Vex",
        "startup_sequence": "LMN7-ARR-05",
        "coupling_id": "TLS6-RA",
        "coupling_name": "Resonador Armónico Talos-6",
        "maintenance_interval": "cada 700 ciclos K",
    },
    {
        "id": "ORN5-CP",
        "name": "Conducto de Plasma Orun-5",
        "sector": "Conducto Orun",
        "bay": "Bahía de Flujo-7",
        "slot": "Riel F-12",
        "function": "transporta plasma templado desde la galería Vhess hasta la cámara Sigma",
        "nominal_pressure": "12.6 Vt",
        "critical_threshold": "33.8 Vt",
        "operating_temp": "149 grados Vex",
        "startup_sequence": "ORN5-ARR-09",
        "coupling_id": "VHS3-EE",
        "coupling_name": "Espiral de Enfriamiento Vhess-3",
        "maintenance_interval": "cada 390 ciclos K",
    },
    {
        "id": "ZPH2-MA",
        "name": "Matriz de Aislamiento Zephyr-2",
        "sector": "Manto Zephyr",
        "bay": "Bahía de Aislamiento-8",
        "slot": "Riel G-19",
        "function": "aísla la vibración de retorno entre el filtro Nyx y el conducto Orun",
        "nominal_pressure": "7.4 Vt",
        "critical_threshold": "25.2 Vt",
        "operating_temp": "61 grados Vex",
        "startup_sequence": "ZPH2-ARR-03",
        "coupling_id": "NYX8-FI",
        "coupling_name": "Filtro de Impurezas Nyx-8",
        "maintenance_interval": "cada 480 ciclos K",
    },
    {
        "id": "TLS6-RA",
        "name": "Resonador Armónico Talos-6",
        "sector": "Torre Talos",
        "bay": "Bahía de Resonancia-9",
        "slot": "Riel H-27",
        "function": "amplifica el armónico estable que alimenta al núcleo de sincronía Lumen",
        "nominal_pressure": "26.9 Vt",
        "critical_threshold": "52.7 Vt",
        "operating_temp": "176 grados Vex",
        "startup_sequence": "TLS6-ARR-06",
        "coupling_id": "LMN7-NS",
        "coupling_name": "Núcleo de Sincronía Lumen-7",
        "maintenance_interval": "cada 610 ciclos K",
    },
    {
        "id": "NYX8-FI",
        "name": "Filtro de Impurezas Nyx-8",
        "sector": "Filtro Nyx",
        "bay": "Bahía de Sedimento-10",
        "slot": "Riel I-14",
        "function": "separa sedimentos de fase y depura el retorno antes de la matriz Zephyr",
        "nominal_pressure": "5.8 Vt",
        "critical_threshold": "21.9 Vt",
        "operating_temp": "54 grados Vex",
        "startup_sequence": "NYX8-ARR-08",
        "coupling_id": "ZPH2-MA",
        "coupling_name": "Matriz de Aislamiento Zephyr-2",
        "maintenance_interval": "cada 330 ciclos K",
    },
    {
        "id": "VNT1-GP",
        "name": "Gobernador de Presión Vantis-1",
        "sector": "Gobernación Vantis",
        "bay": "Bahía de Presión-11",
        "slot": "Riel J-09",
        "function": "regula la presión de retorno y autoriza el cierre seguro de las bahías",
        "nominal_pressure": "16.1 Vt",
        "critical_threshold": "44.5 Vt",
        "operating_temp": "97 grados Vex",
        "startup_sequence": "VNT1-ARR-01",
        "coupling_id": "VHS3-EE",
        "coupling_name": "Espiral de Enfriamiento Vhess-3",
        "maintenance_interval": "cada 450 ciclos K",
    },
]

COMPONENT_IDS = [c["id"] for c in COMPONENTS]
COMPONENT_NAMES = [c["name"] for c in COMPONENTS]
COMPONENT_BY_ID = {c["id"]: c for c in COMPONENTS}

# ---------------------------------------------------------------------------
# 15 closed fictional error codes with mandatory mitigations
# ---------------------------------------------------------------------------

ERRORS = [
    {
        "code": "ERR-AETH-9042",
        "name": "Ruptura de Fase Covalente",
        "component_id": "KRYO9-VI",
        "severity": "Alfa",
        "priority": "P1",
        "symptom": "fisura luminosa en la junta de fase de la válvula Kryo-9",
        "max_ticks": 18,
        "mitigations": [
            "MIT-9042-A: cerrar la Válvula Inversora Kryo-9 y abrir el bypass espejo.",
            "MIT-9042-B: inyectar gel de contención Orun en el conducto primario.",
            "MIT-9042-C: verificar el acoplamiento con el Reactor de Flujo Sigma-B antes de rearmar.",
        ],
    },
    {
        "code": "ERR-AETH-8317",
        "name": "Derivación de Flujo Sigma",
        "component_id": "SIGB-RF",
        "severity": "Beta",
        "priority": "P2",
        "symptom": "pulso de retorno asimétrico en la cámara Sigma",
        "max_ticks": 24,
        "mitigations": [
            "MIT-8317-A: reducir el flujo del Reactor de Flujo Sigma-B al 40 por ciento.",
            "MIT-8317-B: purgar la línea de retorno con ciclo Vhess durante 6 tics.",
            "MIT-8317-C: confirmar la lectura del Gobernador de Presión Vantis-1 antes de reanudar.",
        ],
    },
    {
        "code": "ERR-AETH-7721",
        "name": "Desalineación Theta",
        "component_id": "THT4-BC",
        "severity": "Alfa",
        "priority": "P1",
        "symptom": "deriva angular de 3.5 grados Vex en la bóveda Theta",
        "max_ticks": 12,
        "mitigations": [
            "MIT-7721-A: sellar la Bóveda de Confinamiento Theta-4 con el anillo de bloqueo.",
            "MIT-7721-B: recentrar el riel C-22 con el calibrador Orun-77.",
            "MIT-7721-C: notificar al operador de bahía profunda antes de liberar presión.",
        ],
    },
    {
        "code": "ERR-AETH-6154",
        "name": "Sobrecalentamiento de Espiral",
        "component_id": "VHS3-EE",
        "severity": "Beta",
        "priority": "P2",
        "symptom": "ascenso térmico sostenido por encima de 96 grados Vex en la espiral",
        "max_ticks": 30,
        "mitigations": [
            "MIT-6154-A: abrir el lazo auxiliar de la Espiral de Enfriamiento Vhess-3.",
            "MIT-6154-B: suspender la inyección de plasma desde el Conducto de Plasma Orun-5.",
            "MIT-6154-C: registrar la curva térmica en el libro de turno Aeth-9.",
        ],
    },
    {
        "code": "ERR-AETH-5903",
        "name": "Desincronización Lumen",
        "component_id": "LMN7-NS",
        "severity": "Gamma",
        "priority": "P3",
        "symptom": "desfase de 5 tics entre los relojes de las bahías activas",
        "max_ticks": 42,
        "mitigations": [
            "MIT-5903-A: aislar el Núcleo de Sincronía Lumen-7 del bus armónico.",
            "MIT-5903-B: ejecutar la resincronía escalonada LMN7-RES-12.",
            "MIT-5903-C: comparar el pulso con el Resonador Armónico Talos-6 y documentar el sesgo.",
        ],
    },
    {
        "code": "ERR-AETH-4486",
        "name": "Obstrucción de Conducto Orun",
        "component_id": "ORN5-CP",
        "severity": "Beta",
        "priority": "P2",
        "symptom": "caída del flujo a 2.1 Orbes por segundo en el conducto Orun",
        "max_ticks": 26,
        "mitigations": [
            "MIT-4486-A: cerrar la compuerta de entrada del Conducto de Plasma Orun-5.",
            "MIT-4486-B: aplicar contrapresión inversa de 13.5 Vt durante 4 tics.",
            "MIT-4486-C: inspeccionar el filtro Nyx-8 antes de restaurar el flujo.",
        ],
    },
    {
        "code": "ERR-AETH-3372",
        "name": "Fuga de Aislamiento Zephyr",
        "component_id": "ZPH2-MA",
        "severity": "Alfa",
        "priority": "P1",
        "symptom": "vibración residual filtrada hacia la matriz de aislamiento",
        "max_ticks": 15,
        "mitigations": [
            "MIT-3372-A: activar los amortiguadores gemelos de la Matriz de Aislamiento Zephyr-2.",
            "MIT-3372-B: desacoplar temporalmente el Filtro de Impurezas Nyx-8 del manto.",
            "MIT-3372-C: verificar que la vibración medida no supere 0.8 unidades Kael.",
        ],
    },
    {
        "code": "ERR-AETH-2849",
        "name": "Resonancia Parásita Talos",
        "component_id": "TLS6-RA",
        "severity": "Gamma",
        "priority": "P3",
        "symptom": "armónico espurio de 47 hertzios Blake en la torre Talos",
        "max_ticks": 48,
        "mitigations": [
            "MIT-2849-A: desintonizar el Resonador Armónico Talos-6 con el mando Talos-3.",
            "MIT-2849-B: acoplar la carga ficticia de 6.2 Vt en la torre.",
            "MIT-2849-C: revisar el intervalo de mantenimiento de 610 ciclos K.",
        ],
    },
    {
        "code": "ERR-AETH-1935",
        "name": "Saturación de Filtro Nyx",
        "component_id": "NYX8-FI",
        "severity": "Delta",
        "priority": "P4",
        "symptom": "sedimento compactado que reduce el paso del filtro Nyx al 18 por ciento",
        "max_ticks": 65,
        "mitigations": [
            "MIT-1935-A: cerrar el bypass del Filtro de Impurezas Nyx-8.",
            "MIT-1935-B: ejecutar el ciclo de retrolavado Nyx-4 dos veces.",
            "MIT-1935-C: sustituir el cartucho de sedimento si la lectura sigue bajo 60 por ciento.",
        ],
    },
    {
        "code": "ERR-AETH-1207",
        "name": "Deriva de Presión Vantis",
        "component_id": "VNT1-GP",
        "severity": "Beta",
        "priority": "P2",
        "symptom": "oscilación de la presión de retorno entre 15.0 y 19.5 Vt",
        "max_ticks": 22,
        "mitigations": [
            "MIT-1207-A: fijar el Gobernador de Presión Vantis-1 en modo manual.",
            "MIT-1207-B: ajustar el regulador espejo a 16.1 Vt.",
            "MIT-1207-C: vigilar la lectura durante 12 tics antes de volver a automático.",
        ],
    },
    {
        "code": "ERR-AETH-9660",
        "name": "Inversión de Polaridad Kryo",
        "component_id": "KRYO9-VI",
        "severity": "Gamma",
        "priority": "P3",
        "symptom": "polaridad invertida en el bobinado interno de la válvula Kryo-9",
        "max_ticks": 36,
        "mitigations": [
            "MIT-9660-A: conmutar el puente de polaridad KRYO9-POL-2.",
            "MIT-9660-B: bloquear la secuencia de arranque KRYO9-ARR-04.",
            "MIT-9660-C: medir la corriente de fuga y confirmar que sea menor a 0.3 amperios Sef.",
        ],
    },
    {
        "code": "ERR-AETH-7058",
        "name": "Colapso de Armónico Sigma",
        "component_id": "SIGB-RF",
        "severity": "Alfa",
        "priority": "P1",
        "symptom": "caída súbita del armónico Sigma por debajo de 2.4 unidades Kael",
        "max_ticks": 14,
        "mitigations": [
            "MIT-7058-A: disparar el pulso de rescate SIGB-RES-5.",
            "MIT-7058-B: aislar la cámara Sigma del resto del anillo.",
            "MIT-7058-C: evacuar la Bahía Central-1 si el armónico no se recupera en 6 tics.",
        ],
    },
    {
        "code": "ERR-AETH-6129",
        "name": "Contención Theta Inestable",
        "component_id": "THT4-BC",
        "severity": "Beta",
        "priority": "P2",
        "symptom": "oscilación del manto de contención con amplitud de 4.7 grados Vex",
        "max_ticks": 28,
        "mitigations": [
            "MIT-6129-A: reforzar el campo de la Bóveda de Confinamiento Theta-4.",
            "MIT-6129-B: reducir el flujo de entrada desde el Reactor de Flujo Sigma-B.",
            "MIT-6129-C: solicitar autorización de dos operadores antes de abrir la bóveda.",
        ],
    },
    {
        "code": "ERR-AETH-5234",
        "name": "Condensación Vhess",
        "component_id": "VHS3-EE",
        "severity": "Delta",
        "priority": "P4",
        "symptom": "gotas de fase fría adheridas a la Espiral de Enfriamiento Vhess-3",
        "max_ticks": 55,
        "mitigations": [
            "MIT-5234-A: elevar la temperatura de la espiral a 82 grados Vex.",
            "MIT-5234-B: abrir el drenaje Orun-2 durante 8 tics.",
            "MIT-5234-C: inspeccionar el retorno con la cámara Nyx-1 tras el drenaje.",
        ],
    },
    {
        "code": "ERR-AETH-8801",
        "name": "Bloqueo de Sincronía Lumen",
        "component_id": "LMN7-NS",
        "severity": "Gamma",
        "priority": "P3",
        "symptom": "bloqueo del reloj maestro Lumen sin respuesta a pulsos externos",
        "max_ticks": 40,
        "mitigations": [
            "MIT-8801-A: reiniciar el Núcleo de Sincronía Lumen-7 con la llave LMN7-KEY-9.",
            "MIT-8801-B: conmutar al reloj espejo Talos durante 10 tics.",
            "MIT-8801-C: revisar el historial de desfase de los últimos 30 ciclos K.",
        ],
    },
]

ERROR_CODES = [e["code"] for e in ERRORS]
ERROR_BY_CODE = {e["code"]: e for e in ERRORS}
SEVERITIES = ["Alfa", "Beta", "Gamma", "Delta"]
PRIORITIES = ["P1", "P2", "P3", "P4"]
IMMEDIATE_ACTIONS = ["AISLAR", "PURGAR", "RECALIBRAR", "ESCALAR", "MONITOREAR", "REEMPLAZAR"]
DECISIONS = ["MITIGAR", "EVACUAR", "OBSERVAR", "ESCALAR"]

# ---------------------------------------------------------------------------
# 10 closed operational directives
# ---------------------------------------------------------------------------

DIRECTIVES = [
    {
        "code": "PROTO-AV-01",
        "title": "Evacuación por doble falla Alfa",
        "rule": "Si ocurren dos fallas de severidad Alfa en el mismo anillo, evacuar la Galería Vhess y cerrar la Válvula Inversora Kryo-9 antes de aplicar cualquier otra mitigación.",
    },
    {
        "code": "PROTO-AV-02",
        "title": "Bloqueo de rearme Sigma",
        "rule": "Tras ERR-AETH-9042 queda prohibido reiniciar el Reactor de Flujo Sigma-B durante 18 tics completos y sin confirmación del Gobernador de Presión Vantis-1.",
    },
    {
        "code": "PROTO-AV-03",
        "title": "Inspección adelantada de Talos",
        "rule": "Si aparece ERR-AETH-2849, la inspección del Resonador Armónico Talos-6 se adelanta al siguiente ciclo K y se registra el armónico espurio en la bitácora Talos-6.",
    },
    {
        "code": "PROTO-AV-04",
        "title": "Secuencia de arranque maestro",
        "rule": "La secuencia de arranque maestro es VNT1-GP primero, KRYO9-VI después, SIGB-RF en tercer lugar y THT4-BC al final; ningún componente puede adelantar su turno.",
    },
    {
        "code": "PROTO-AV-05",
        "title": "Prioridad Zephyr sobre Vhess",
        "rule": "Cuando ERR-AETH-3372 coincida con ERR-AETH-5234, se prioriza la Matriz de Aislamiento Zephyr-2 y se pospone el drenaje de la Espiral de Enfriamiento Vhess-3.",
    },
    {
        "code": "PROTO-AV-06",
        "title": "Alarma de presión de retorno",
        "rule": "El umbral global de presión de retorno es 44.5 Vt; si la lectura supera 47.0 Vt se activa la alarma Vantis y se cierra el conducto Orun en 5 tics.",
    },
    {
        "code": "PROTO-AV-07",
        "title": "Apertura restringida de la bóveda",
        "rule": "Está prohibido abrir la Bóveda de Confinamiento Theta-4 con severidad Beta sin la autorización escrita de dos operadores de bahía profunda.",
    },
    {
        "code": "PROTO-AV-08",
        "title": "Respuesta global para severidad Alfa",
        "rule": "El tiempo máximo de respuesta global para cualquier severidad Alfa es 18 tics; pasado ese plazo se escala el incidente al operador de turno principal.",
    },
    {
        "code": "PROTO-AV-09",
        "title": "Doble inspección del filtro Nyx",
        "rule": "El Filtro de Impurezas Nyx-8 se revisa cada 330 ciclos K; si aparece ERR-AETH-1935 se duplica la inspección y se verifica el retrolavado Nyx-4.",
    },
    {
        "code": "PROTO-AV-10",
        "title": "Cierre de incidente Aeth",
        "rule": "El código de cierre de incidente AETH-CIERRE-77 solo puede emitirse después de verificar el acoplamiento entre THT4-BC y KRYO9-VI y de registrar la hora de cierre.",
    },
]

DIRECTIVE_CODES = [d["code"] for d in DIRECTIVES]
DIRECTIVE_BY_CODE = {d["code"]: d for d in DIRECTIVES}

# ---------------------------------------------------------------------------
# Closed Pydantic schemas for Eje B (strict, extra fields forbidden)
# ---------------------------------------------------------------------------

ComponentLiteral = Literal[
    "KRYO9-VI", "SIGB-RF", "THT4-BC", "VHS3-EE", "LMN7-NS",
    "ORN5-CP", "ZPH2-MA", "TLS6-RA", "NYX8-FI", "VNT1-GP",
]
ErrorLiteral = Literal[
    "ERR-AETH-9042", "ERR-AETH-8317", "ERR-AETH-7721", "ERR-AETH-6154",
    "ERR-AETH-5903", "ERR-AETH-4486", "ERR-AETH-3372", "ERR-AETH-2849",
    "ERR-AETH-1935", "ERR-AETH-1207", "ERR-AETH-9660", "ERR-AETH-7058",
    "ERR-AETH-6129", "ERR-AETH-5234", "ERR-AETH-8801",
]
SeverityLiteral = Literal["Alfa", "Beta", "Gamma", "Delta"]
ActionLiteral = Literal["AISLAR", "PURGAR", "RECALIBRAR", "ESCALAR", "MONITOREAR", "REEMPLAZAR"]
PriorityLiteral = Literal["P1", "P2", "P3", "P4"]
DecisionLiteral = Literal["MITIGAR", "EVACUAR", "OBSERVAR", "ESCALAR"]
SectorLiteral = Literal[
    "Anillo Frío Borealis", "Cámara Sigma", "Bóveda Theta", "Galería Vhess",
    "Núcleo Lumen", "Conducto Orun", "Manto Zephyr", "Torre Talos",
    "Filtro Nyx", "Gobernación Vantis",
]


class ReporteDiagnostico(BaseModel):
    model_config = ConfigDict(extra="forbid")

    componente: ComponentLiteral
    codigo_error: ErrorLiteral
    severidad: SeverityLiteral
    requiere_escalamiento: bool
    accion_inmediata: ActionLiteral


class PlanMitigacion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    codigo_error: ErrorLiteral
    componente: ComponentLiteral
    pasos: list[str] = Field(min_length=1, max_length=5)
    tiempo_maximo_tics: int = Field(ge=1, le=120)
    prioridad: PriorityLiteral


class FichaComponente(BaseModel):
    model_config = ConfigDict(extra="forbid")

    componente_id: ComponentLiteral
    nombre: str = Field(min_length=3, max_length=80)
    sector: SectorLiteral
    umbral_critico_vt: float = Field(gt=0.0, le=120.0)
    acoplamiento: ComponentLiteral


class TicketIncidente(BaseModel):
    model_config = ConfigDict(extra="forbid")

    folio: str = Field(pattern=r"^AETH-\d{4}$")
    componente: ComponentLiteral
    severidad: SeverityLiteral
    codigos: list[ErrorLiteral] = Field(min_length=1, max_length=3)
    decision: DecisionLiteral
    resumen: str = Field(min_length=10, max_length=200)


SCHEMA_MODELS = {
    "ReporteDiagnostico": ReporteDiagnostico,
    "PlanMitigacion": PlanMitigacion,
    "FichaComponente": FichaComponente,
    "TicketIncidente": TicketIncidente,
}

SCHEMA_FIELDS = {
    "ReporteDiagnostico": {
        "componente": COMPONENT_IDS,
        "codigo_error": ERROR_CODES,
        "severidad": SEVERITIES,
        "requiere_escalamiento": "bool",
        "accion_inmediata": IMMEDIATE_ACTIONS,
    },
    "PlanMitigacion": {
        "codigo_error": ERROR_CODES,
        "componente": COMPONENT_IDS,
        "pasos": "lista de 1 a 5 strings",
        "tiempo_maximo_tics": "entero 1..120",
        "prioridad": PRIORITIES,
    },
    "FichaComponente": {
        "componente_id": COMPONENT_IDS,
        "nombre": "string",
        "sector": [c["sector"] for c in COMPONENTS],
        "umbral_critico_vt": "número > 0",
        "acoplamiento": COMPONENT_IDS,
    },
    "TicketIncidente": {
        "folio": "formato AETH-0000",
        "componente": COMPONENT_IDS,
        "severidad": SEVERITIES,
        "codigos": "lista de 1 a 3 códigos ERR-AETH",
        "decision": DECISIONS,
        "resumen": "string de 10 a 200 caracteres",
    },
}
