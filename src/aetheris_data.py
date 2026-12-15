"""Deterministic Aetheris-V manual + EXP-03 split generators and replay loader."""

from __future__ import annotations

import json
import random
import re
import urllib.request
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional, Tuple

from exp03_common import (
    WORKSPACE_ROOT,
    approx_token_count,
    normalize_text,
    word_tokens,
    write_json,
    write_jsonl,
)
from exp03_domain import (
    COMPONENTS,
    COMPONENT_BY_ID,
    DIRECTIVES,
    ERRORS,
    ERROR_BY_CODE,
    IMMEDIATE_ACTIONS,
    DECISIONS,
    SCHEMA_FIELDS,
)


# ---------------------------------------------------------------------------
# Manual (closed fictional corpus, ~15 pages equivalent)
# ---------------------------------------------------------------------------

def render_manual() -> str:
    lines: List[str] = []
    lines.append("# Manual Técnico Cerrado — Sistema de Almacenamiento Cuántico Sintético Aetheris-V")
    lines.append("")
    lines.append("**Clasificación:** Uso interno ficticio · **Edición:** 7.4 · **Código de manual:** MAN-AETH-074")
    lines.append("")
    lines.append(
        "Este manual describe las reglas operativas del Sistema de Almacenamiento Cuántico Sintético Aetheris-V. "
        "Todos los componentes, códigos de falla, unidades, sectores y protocolos aquí consignados pertenecen a un "
        "dominio técnico cerrado creado exclusivamente para este documento. Las operaciones del sistema se rigen por "
        "la lectura conjunta de la ficha de cada componente, el catálogo de fallas y las directivas operativas."
    )
    lines.append("")
    lines.append("## 1. Arquitectura general y unidades internas")
    lines.append("")
    lines.append(
        "El sistema Aetheris-V se organiza en once bahías distribuidas alrededor de un anillo de fase cristalina. "
        "La presión se expresa en Vantios (Vt), la temperatura en grados Vex, el tiempo de respuesta en tics y la "
        "vibración en unidades Kael. El flujo de plasma templado se mide en Orbes por segundo (Ob/s) y la corriente "
        "de fuga en amperios Sef. Ninguna de estas unidades coincide con escalas externas al manual; por lo tanto, "
        "los valores deben citarse siempre con su unidad completa."
    )
    lines.append("")
    lines.append(
        "La operación normal exige verificar primero la presión de retorno en el Gobernador de Presión Vantis-1, "
        "confirmar la sincronía del Núcleo de Sincronía Lumen-7 y revisar que la Matriz de Aislamiento Zephyr-2 no "
        "registre vibración por encima de 0.8 unidades Kael. Cualquier desviación debe contrastarse contra la tabla "
        "maestra de componentes y el catálogo de fallas antes de ejecutar una mitigación."
    )
    lines.append("")
    lines.append("### 1.1 Tabla maestra de componentes")
    lines.append("")
    lines.append("| ID | Componente | Sector | Presión nominal | Umbral crítico | Secuencia de arranque |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for c in COMPONENTS:
        lines.append(
            f"| {c['id']} | {c['name']} | {c['sector']} | {c['nominal_pressure']} | "
            f"{c['critical_threshold']} | {c['startup_sequence']} |"
        )
    lines.append("")
    lines.append("### 1.2 Tabla maestra de códigos de falla")
    lines.append("")
    lines.append("| Código | Falla | Componente | Severidad | Prioridad | Tiempo máximo |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for e in ERRORS:
        lines.append(
            f"| {e['code']} | {e['name']} | {e['component_id']} | {e['severity']} | "
            f"{e['priority']} | {e['max_ticks']} tics |"
        )
    lines.append("")

    lines.append("## 2. Fichas detalladas de los diez componentes")
    lines.append("")
    for idx, c in enumerate(COMPONENTS, 1):
        lines.append(f"### 2.{idx} Componente {c['id']} — {c['name']}")
        lines.append("")
        lines.append(f"- **Identificador operativo:** {c['id']}")
        lines.append(f"- **Nombre oficial:** {c['name']}")
        lines.append(f"- **Sector:** {c['sector']}")
        lines.append(f"- **Ubicación física:** {c['bay']}, {c['slot']}")
        lines.append(f"- **Función principal:** {c['function']}.")
        lines.append(f"- **Presión nominal:** {c['nominal_pressure']}")
        lines.append(f"- **Umbral crítico:** {c['critical_threshold']}")
        lines.append(f"- **Temperatura de operación:** {c['operating_temp']}")
        lines.append(f"- **Secuencia de arranque:** {c['startup_sequence']}")
        lines.append(f"- **Acoplamiento principal:** {c['coupling_id']} ({c['coupling_name']})")
        lines.append(f"- **Mantenimiento preventivo:** {c['maintenance_interval']}")
        lines.append("")
        lines.append(
            f"La operación de {c['name']} exige registrar su identificador {c['id']} en cada turno y comprobar que la "
            f"presión no rebase el umbral crítico de {c['critical_threshold']}. Durante el arranque debe respetarse la "
            f"secuencia {c['startup_sequence']} y confirmarse el acoplamiento con {c['coupling_name']} ({c['coupling_id']}). "
            f"El intervalo de mantenimiento de {c['maintenance_interval']} no puede omitirse ni prorrogarse sin autorización "
            f"escrita del operador de bahía. Si la temperatura de operación se aparta de {c['operating_temp']}, se activa "
            f"una revisión inmediata del lazo de retorno correspondiente."
        )
        lines.append("")

    lines.append("## 3. Catálogo de códigos de falla y mitigaciones obligatorias")
    lines.append("")
    for idx, e in enumerate(ERRORS, 1):
        comp = COMPONENT_BY_ID[e["component_id"]]
        lines.append(f"### 3.{idx} Código de Falla {e['code']} — {e['name']}")
        lines.append("")
        lines.append(f"- **Código de falla:** {e['code']}")
        lines.append(f"- **Nombre de la falla:** {e['name']}")
        lines.append(f"- **Componente asociado:** {e['component_id']} ({comp['name']})")
        lines.append(f"- **Severidad:** {e['severity']}")
        lines.append(f"- **Prioridad operativa:** {e['priority']}")
        lines.append(f"- **Síntoma característico:** {e['symptom']}")
        lines.append(f"- **Tiempo máximo de respuesta:** {e['max_ticks']} tics")
        lines.append("- **Mitigación obligatoria:**")
        for step in e["mitigations"]:
            lines.append(f"  1. {step}")
        lines.append("")
        lines.append(
            f"Ante la aparición de {e['code']} ({e['name']}) en {comp['name']}, el operador dispone de un máximo de "
            f"{e['max_ticks']} tics para iniciar la mitigación. La severidad {e['severity']} y la prioridad {e['priority']} "
            f"determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en "
            f"orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del "
            f"síntoma ni omitir la verificación final del componente acoplado."
        )
        lines.append("")

    lines.append("## 4. Directivas operativas obligatorias")
    lines.append("")
    for idx, d in enumerate(DIRECTIVES, 1):
        lines.append(f"### 4.{idx} Directiva {d['code']} — {d['title']}")
        lines.append("")
        lines.append(f"{d['code']}: {d['rule']}")
        lines.append("")
        lines.append(
            f"El cumplimiento de {d['code']} es obligatorio en todos los turnos. Cualquier excepción debe quedar "
            f"documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. "
            f"La inobservancia de esta directiva invalida el procedimiento de cierre del incidente."
        )
        lines.append("")

    lines.append("## 5. Procedimientos de turno y cierre de incidentes")
    lines.append("")
    lines.append(
        "Al inicio de cada turno, el operador verifica el estado de los diez componentes en el orden de la tabla maestra. "
        "Si algún componente supera su umbral crítico, se activa la alarma de bahía correspondiente y se registra la hora "
        "en tics. El cierre de incidente requiere confirmar que cada código de falla detuvo su avance, que las mitigaciones "
        "MIT fueron completadas y que la presión de retorno volvió a un rango estable entre la presión nominal y el umbral "
        "crítico del Gobernador de Presión Vantis-1."
    )
    lines.append("")
    lines.append(
        "La bitácora debe contener el código de componente, el código de falla, la severidad, la prioridad y los códigos "
        "MIT ejecutados. Cuando un mismo incidente involucre dos componentes acoplados, se registra primero el componente de "
        "mayor severidad y después su acoplado. Las lecturas analógicas se convierten a Vantios, grados Vex o unidades Kael "
        "antes de anotarse. El código de cierre AETH-CIERRE-77 se emite únicamente tras la verificación final descrita en la "
        "directiva PROTO-AV-10."
    )
    lines.append("")
    lines.append("## 6. Glosario cerrado")
    lines.append("")
    glossary = [
        ("Vantio (Vt)", "unidad ficticia de presión interna del sistema Aetheris-V."),
        ("Grado Vex", "unidad ficticia de temperatura empleada en todas las bahías."),
        ("Tic", "unidad ficticia de tiempo operativo; los plazos de mitigación se expresan en tics."),
        ("Orbe por segundo (Ob/s)", "unidad ficticia de flujo de plasma templado."),
        ("Unidad Kael", "unidad ficticia de vibración y amplitud armónica."),
        ("Amperio Sef", "unidad ficticia de corriente de fuga."),
        ("Ciclo K", "unidad ficticia de calendario de mantenimiento preventivo."),
        ("Severidad Alfa", "nivel ficticio de máxima urgencia; plazo global de 18 tics según PROTO-AV-08."),
        ("Severidad Beta", "nivel ficticio de urgencia intermedia; exige registro detallado de mitigación."),
        ("Severidad Gamma", "nivel ficticio de atención programada con seguimiento de sincronía."),
        ("Severidad Delta", "nivel ficticio de mantenimiento diferido con inspección posterior."),
        ("Acoplamiento", "relación operativa entre dos componentes que comparten una línea de fase."),
        ("Bypass espejo", "conducto alterno ficticio usado durante el cierre de la Válvula Inversora Kryo-9."),
        ("Bitácora de turno", "registro ficticio de incidentes, lecturas y firmas de operador."),
        ("Gel de contención Orun", "material ficticio empleado en la mitigación MIT-9042-B."),
    ]
    for term, definition in glossary:
        lines.append(f"- **{term}:** {definition}")
    lines.append("")
    lines.append(
        "Fin del Manual Técnico Cerrado Aetheris-V. Cualquier referencia a nombres ajenos a este documento carece de "
        "validez operativa dentro del sistema."
    )
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Split generation helpers
# ---------------------------------------------------------------------------

_CLOSERS = [
    " Conserva el dato para las verificaciones del turno.",
    " Queda registrado en la bitácora operativa.",
    " Este valor es obligatorio en las inspecciones de rutina.",
    " Debe citarse completo durante cualquier auditoría interna.",
    " Se utiliza como referencia en los protocolos de bahía.",
    " Confirma este parámetro antes de ejecutar una mitigación.",
]

_ACK_TEMPLATES = [
    "Entendido. ¿Qué parámetro de {subject} necesitas consultar?",
    "Registrado el contexto de {subject}. Indica el dato solicitado.",
    "De acuerdo. Prepara la consulta sobre {subject} y la reviso.",
    "Contexto de {subject} anotado. ¿Cuál es la pregunta exacta?",
    "Recibido. Estoy listo para responder sobre {subject}.",
    "Perfecto. Consultemos la ficha de {subject}.",
    "Tomo nota de {subject}. Formula el requerimiento concreto.",
    "Confirmado el interés en {subject}. ¿Qué detalle buscas?",
    "Listo. Revisaré el manual para {subject} cuando indiques.",
    "Anotado. ¿Qué aspecto de {subject} quieres verificar?",
    "Bien. El manual de {subject} está disponible para tu consulta.",
    "Procedo. Dime qué dato de {subject} necesitas exactamente.",
]


def _msgs(prompt: str, response: str, multi_subject: Optional[str] = None, rng: Optional[random.Random] = None) -> List[Dict[str, str]]:
    if multi_subject:
        ack = _ACK_TEMPLATES[rng.randrange(len(_ACK_TEMPLATES))].format(subject=multi_subject)
        return [
            {"role": "user", "content": f"Necesito consultar el Manual Aetheris-V sobre {multi_subject}."},
            {"role": "assistant", "content": ack},
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": response},
        ]
    return [
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": response},
    ]


def _component_train_facts(c: Dict[str, Any]) -> List[Tuple[str, List[str], List[str]]]:
    n, i = c["name"], c["id"]
    coupling = f"{c['coupling_id']} ({c['coupling_name']})"
    closer_a, closer_b = _CLOSERS[0], _CLOSERS[1]
    return [
        (
            "id",
            [
                f"¿Cuál es el identificador operativo de {n}?",
                f"¿Con qué código de componente se registra {n}?",
                f"Indica el ID técnico de {n} en el manual Aetheris-V.",
                f"¿Qué identificador corresponde a la ficha de {n}?",
                f"Necesito el código operativo de {n}; ¿cuál es?",
            ],
            [
                f"El identificador operativo de {n} es {i}.{closer_a}",
                f"El código de componente de {n} es {i}.{closer_b}",
            ],
        ),
        (
            "name",
            [
                f"¿Qué nombre oficial corresponde al componente {i}?",
                f"El código {i} identifica a un componente Aetheris-V; ¿cómo se llama?",
                f"¿Cuál es la denominación completa del componente con ID {i}?",
                f"¿A qué nombre corresponde el identificador {i}?",
            ],
            [
                f"El componente {i} se denomina {n}.{closer_a}",
                f"El identificador {i} corresponde a {n}.{closer_b}",
            ],
        ),
        (
            "sector",
            [
                f"¿En qué sector se ubica {n}?",
                f"¿Qué sector del sistema aloja a {n} ({i})?",
                f"Localiza {n}: ¿cuál es su sector?",
                f"¿Cuál es la ubicación por sector de {n}?",
                f"Indica el sector de {n}.",
            ],
            [
                f"{n} ({i}) se ubica en el sector {c['sector']} ({c['bay']}, {c['slot']}).{closer_a}",
                f"La ficha de {n} asigna el sector {c['sector']}, bahía {c['bay']}, {c['slot']}.{closer_b}",
            ],
        ),
        (
            "function",
            [
                f"¿Cuál es la función principal de {n}?",
                f"¿Qué tarea cumple {n} ({i}) dentro de Aetheris-V?",
                f"Describe para qué sirve {n} según el manual.",
                f"¿Qué operación realiza el componente {n}?",
            ],
            [
                f"{n} ({i}) {c['function']}.{closer_a}",
                f"La función principal de {n} es que {c['function']}.{closer_b}",
            ],
        ),
        (
            "nominal_pressure",
            [
                f"¿Cuál es la presión nominal de {n}?",
                f"¿Qué presión nominal tiene registrada {n} ({i})?",
                f"Indica la presión nominal de {n} con su unidad.",
                f"¿Con qué valor de presión nominal opera {n}?",
                f"¿Qué lectura de presión nominal corresponde a {n}?",
            ],
            [
                f"La presión nominal de {n} es {c['nominal_pressure']}.{closer_a}",
                f"{n} opera con una presión nominal de {c['nominal_pressure']}.{closer_b}",
            ],
        ),
        (
            "critical_threshold",
            [
                f"¿Cuál es el umbral crítico de {n}?",
                f"¿Qué umbral crítico tiene fijado {n} ({i})?",
                f"Indica el umbral crítico de {n} con su unidad.",
                f"¿A partir de qué umbral crítico se alarma {n}?",
                f"¿Qué valor de umbral crítico corresponde a {n}?",
            ],
            [
                f"El umbral crítico de {n} es {c['critical_threshold']}.{closer_a}",
                f"{n} tiene un umbral crítico de {c['critical_threshold']}.{closer_b}",
            ],
        ),
        (
            "operating_temp",
            [
                f"¿Qué temperatura de operación tiene {n}?",
                f"¿Cuál es la temperatura de operación de {n} ({i})?",
                f"Indica la temperatura de operación de {n} en grados Vex.",
                f"¿Con qué temperatura de operación trabaja {n}?",
                f"¿Qué valor de temperatura de operación figura para {n}?",
            ],
            [
                f"La temperatura de operación de {n} es {c['operating_temp']}.{closer_a}",
                f"{n} opera a {c['operating_temp']}.{closer_b}",
            ],
        ),
        (
            "startup_sequence",
            [
                f"¿Cuál es la secuencia de arranque de {n}?",
                f"¿Qué secuencia de arranque debe usarse en {n} ({i})?",
                f"Indica el código de secuencia de arranque de {n}.",
                f"¿Con qué secuencia de arranque se inicia {n}?",
                f"¿Qué código de arranque corresponde a {n}?",
            ],
            [
                f"La secuencia de arranque de {n} es {c['startup_sequence']}.{closer_a}",
                f"{n} se inicia con la secuencia {c['startup_sequence']}.{closer_b}",
            ],
        ),
        (
            "coupling",
            [
                f"¿Con qué componente se acopla {n}?",
                f"¿Cuál es el acoplamiento principal de {n} ({i})?",
                f"Indica el componente acoplado a {n} con su código.",
                f"¿Qué componente forma el acoplamiento principal de {n}?",
                f"¿A qué componente está acoplado {n}?",
            ],
            [
                f"El acoplamiento principal de {n} es {coupling}.{closer_a}",
                f"{n} se acopla con {c['coupling_name']} ({c['coupling_id']}).{closer_b}",
            ],
        ),
        (
            "maintenance",
            [
                f"¿Cada cuánto tiempo requiere mantenimiento {n}?",
                f"¿Cuál es el intervalo de mantenimiento preventivo de {n} ({i})?",
                f"Indica la frecuencia de mantenimiento de {n}.",
                f"¿Cada cuántos ciclos K se revisa {n}?",
                f"¿Qué intervalo de mantenimiento tiene {n}?",
            ],
            [
                f"El mantenimiento preventivo de {n} se realiza {c['maintenance_interval']}.{closer_a}",
                f"{n} requiere mantenimiento {c['maintenance_interval']}.{closer_b}",
            ],
        ),
        (
            "location",
            [
                f"¿En qué bahía y riel se encuentra {n}?",
                f"¿Cuál es la ubicación física de {n} ({i})?",
                f"Indica la bahía y el riel de {n}.",
                f"¿Dónde está montado {n} dentro del sistema?",
            ],
            [
                f"{n} ({i}) está montado en {c['bay']}, {c['slot']}.{closer_a}",
                f"La ubicación física de {n} es {c['bay']}, {c['slot']}.{closer_b}",
            ],
        ),
    ]


def _error_train_facts(e: Dict[str, Any]) -> List[Tuple[str, List[str], List[str]]]:
    code, name = e["code"], e["name"]
    comp = COMPONENT_BY_ID[e["component_id"]]
    cname, cid = comp["name"], comp["id"]
    closer_a, closer_b = _CLOSERS[2], _CLOSERS[3]
    return [
        (
            "code_by_name",
            [
                f"¿Qué código de falla corresponde a {name}?",
                f"¿Cuál es el código ERR-AETH de la falla {name}?",
                f"Identifica el código de falla denominado {name}.",
                f"¿Con qué código se registra la falla {name}?",
            ],
            [
                f"La falla {name} corresponde al código {code}.{closer_a}",
                f"El código de falla de {name} es {code}.{closer_b}",
            ],
        ),
        (
            "name_by_code",
            [
                f"¿Qué significa el código de falla {code}?",
                f"¿Cuál es el nombre de la falla {code}?",
                f"El código {code} identifica una falla Aetheris-V; ¿cómo se llama?",
                f"¿A qué falla corresponde el código {code}?",
            ],
            [
                f"El código {code} corresponde a {name}.{closer_a}",
                f"La falla {code} se denomina {name}.{closer_b}",
            ],
        ),
        (
            "component",
            [
                f"¿A qué componente afecta la falla {code}?",
                f"¿Qué componente está asociado al código {code}?",
                f"Indica el componente asociado a {code}.",
                f"¿Cuál es el componente de la falla {name}?",
            ],
            [
                f"La falla {code} afecta al componente {cname} ({cid}).{closer_a}",
                f"El componente asociado a {code} es {cid}, {cname}.{closer_b}",
            ],
        ),
        (
            "severity_priority",
            [
                f"¿Qué severidad y prioridad tiene la falla {code}?",
                f"Para el código {code}, indica su severidad y prioridad.",
                f"¿Cuál es la clasificación de severidad de {code}?",
                f"¿Qué prioridad operativa corresponde a {code}?",
                f"Clasifica la falla {code} por severidad y prioridad.",
            ],
            [
                f"La falla {code} tiene severidad {e['severity']} y prioridad {e['priority']}.{closer_a}",
                f"{code} se clasifica con severidad {e['severity']} y prioridad {e['priority']}.{closer_b}",
            ],
        ),
        (
            "symptom",
            [
                f"¿Cuál es el síntoma característico de {code}?",
                f"¿Qué síntoma delata la falla {code} ({name})?",
                f"Describe el síntoma que acompaña a {code}.",
                f"¿Qué señal observable indica {code}?",
            ],
            [
                f"El síntoma de {code} es {e['symptom']}.{closer_a}",
                f"Ante {code} se observa {e['symptom']}.{closer_b}",
            ],
        ),
        (
            "max_ticks",
            [
                f"¿Cuál es el tiempo máximo de respuesta para {code}?",
                f"¿Cuántos tics se dispone para responder a {code}?",
                f"Indica el plazo máximo de respuesta de la falla {code}.",
                f"¿Qué tiempo máximo de respuesta fija el manual para {code}?",
                f"¿Cuántos tics como máximo permite el manual para {name}?",
            ],
            [
                f"El tiempo máximo de respuesta para {code} es {e['max_ticks']} tics.{closer_a}",
                f"Para {code} el manual fija {e['max_ticks']} tics como tiempo máximo de respuesta.{closer_b}",
            ],
        ),
        (
            "mitigation_a",
            [
                f"¿Cuál es el primer paso de mitigación para {code}?",
                f"¿Qué indica el paso MIT inicial de la falla {code}?",
                f"Indica el paso A de la mitigación obligatoria de {code}.",
                f"¿Qué acción inicial exige {code}?",
            ],
            [
                f"El primer paso es {e['mitigations'][0]}{closer_a}",
                f"Para {code} la mitigación inicial es {e['mitigations'][0]}{closer_b}",
            ],
        ),
        (
            "mitigation_b",
            [
                f"¿Qué indica el segundo paso de mitigación de {code}?",
                f"Describe el paso B de la mitigación para {code}.",
                f"¿Cuál es la acción intermedia de {code}?",
                f"Indica la mitigación MIT-B de {code}.",
            ],
            [
                f"El segundo paso es {e['mitigations'][1]}{closer_a}",
                f"La mitigación intermedia de {code} es {e['mitigations'][1]}{closer_b}",
            ],
        ),
        (
            "mitigation_c",
            [
                f"¿Qué indica el tercer paso de mitigación de {code}?",
                f"Describe el paso C de la mitigación para {code}.",
                f"¿Cuál es la acción final de {code}?",
                f"Indica la mitigación MIT-C de {code}.",
            ],
            [
                f"El tercer paso es {e['mitigations'][2]}{closer_a}",
                f"La mitigación final de {code} es {e['mitigations'][2]}{closer_b}",
            ],
        ),
        (
            "full_mitigation",
            [
                f"¿Cuáles son los tres pasos de mitigación obligatoria de {code}?",
                f"Detalla el procedimiento completo para {code}.",
                f"Enumera las mitigaciones MIT de la falla {code}.",
                f"¿Qué secuencia de mitigación exige {code}?",
            ],
            [
                "Los pasos son: " + " ".join(e["mitigations"]) + closer_a,
                "Procedimiento obligatorio: " + " ".join(e["mitigations"]) + closer_b,
            ],
        ),
        (
            "combined_summary",
            [
                f"Resume en una frase la falla {code}: componente, severidad y plazo.",
                f"¿Qué componente, severidad y tiempo máximo tiene {code}?",
                f"Entrega la ficha resumida de {code}.",
                f"Da los datos clave de {name}: componente, severidad y tics.",
            ],
            [
                f"{code} ({name}) afecta a {cid} con severidad {e['severity']} y plazo de {e['max_ticks']} tics.{closer_a}",
                f"La ficha de {code}: componente {cname} ({cid}), severidad {e['severity']}, tiempo máximo {e['max_ticks']} tics.{closer_b}",
            ],
        ),
    ]


def _directive_candidates(d: Dict[str, Any], idx: int) -> List[Tuple[str, str]]:
    code = d["code"]
    closer = _CLOSERS[idx % len(_CLOSERS)]
    prompts = [
        f"¿Qué establece la directiva {code}?",
        f"Resume la regla obligatoria de {code}.",
        f"¿Cuál es la instrucción operativa de {code}?",
        f"Explica el contenido de {code} ({d['title']}).",
        f"¿Qué ordena el protocolo {code}?",
        f"Indica la directiva Aetheris-V {code}.",
    ]
    out = []
    for q in prompts:
        out.append((q, f"La directiva {code} establece: {d['rule']}{closer}"))
    return out


def _vary_closer(response: str, k: int) -> str:
    base = response
    for closer in _CLOSERS:
        if base.endswith(closer):
            base = base[: -len(closer)]
            break
    return base + _CLOSERS[k % len(_CLOSERS)]


def generate_train_a(rng: random.Random, count: int = 1000) -> List[Dict[str, Any]]:
    candidates: List[Tuple[str, str, str]] = []
    seen_prompts = set()
    for c in COMPONENTS:
        for _fact, qlist, rlist in _component_train_facts(c):
            for qi, q in enumerate(qlist):
                key = normalize_text(q)
                if key in seen_prompts:
                    continue
                seen_prompts.add(key)
                r = _vary_closer(rlist[qi % len(rlist)], len(candidates))
                candidates.append((q, r, c["name"]))
    for e in ERRORS:
        comp = COMPONENT_BY_ID[e["component_id"]]
        for _fact, qlist, rlist in _error_train_facts(e):
            for qi, q in enumerate(qlist):
                key = normalize_text(q)
                if key in seen_prompts:
                    continue
                seen_prompts.add(key)
                r = _vary_closer(rlist[qi % len(rlist)], len(candidates))
                candidates.append((q, r, f"{e['name']} ({e['code']})"))
    for di, d in enumerate(DIRECTIVES):
        for q, r in _directive_candidates(d, di):
            key = normalize_text(q)
            if key in seen_prompts:
                continue
            seen_prompts.add(key)
            candidates.append((q, _vary_closer(r, len(candidates)), d["code"]))

    if len(candidates) < count:
        raise RuntimeError(f"Only {len(candidates)} unique train A candidates; need {count}")
    rng.shuffle(candidates)
    selected = candidates[:count]
    records: List[Dict[str, Any]] = []
    # ~70% multi-turn in train A so train_ab reaches >=35% multi-turn overall.
    n_multi = 700
    for idx, (q, r, subject) in enumerate(selected):
        multi = idx < n_multi
        messages = _msgs(q, r, multi_subject=subject if multi else None, rng=rng)
        records.append({
            "id": f"train_a_{idx+1:04d}",
            "axis": "A",
            "prompt": q,
            "response": r,
            "messages": messages,
            "meta": {
                "split": "train_ab",
                "multi_turn": multi,
                "source": "aetheris_v_manual",
                "subject": subject,
            },
        })
    return records


def _schema_instruction(schema: str, variant: int) -> str:
    fields = SCHEMA_FIELDS[schema]
    desc_parts = []
    for k, v in fields.items():
        if isinstance(v, list):
            desc_parts.append(f"{k} ∈ [{', '.join(map(str, v))}]")
        else:
            desc_parts.append(f"{k}: {v}")
    field_txt = "; ".join(desc_parts)
    variants = [
        f"Devuelve SOLO un objeto JSON válido para el esquema {schema}. Campos obligatorios: {field_txt}.",
        f"Responde únicamente con JSON estricto conforme a {schema}. Restricciones: {field_txt}.",
        f"Genera un JSON sin texto adicional que cumpla {schema}. Claves y dominios: {field_txt}.",
        f"Salida esperada: JSON válido de tipo {schema}. Esquema cerrado: {field_txt}.",
        f"Usa el esquema {schema} y responde solo con el JSON. Campos permitidos: {field_txt}.",
    ]
    return variants[variant % len(variants)]


def _schema_payload(schema: str, idx: int) -> Tuple[Dict[str, Any], str]:
    if schema == "ReporteDiagnostico":
        e = ERRORS[idx % len(ERRORS)]
        c = COMPONENT_BY_ID[e["component_id"]]
        sev = e["severity"]
        esc = sev in ("Alfa", "Beta")
        action = IMMEDIATE_ACTIONS[idx % len(IMMEDIATE_ACTIONS)]
        obj = {
            "componente": c["id"],
            "codigo_error": e["code"],
            "severidad": sev,
            "requiere_escalamiento": esc,
            "accion_inmediata": action,
        }
        facts = (
            f"componente={c['id']} ({c['name']}); codigo_error={e['code']} ({e['name']}); "
            f"severidad={sev}; requiere_escalamiento={'true' if esc else 'false'}; "
            f"accion_inmediata={action}"
        )
        return obj, facts
    if schema == "PlanMitigacion":
        e = ERRORS[(idx * 3 + 1) % len(ERRORS)]
        c = COMPONENT_BY_ID[e["component_id"]]
        pasos = [e["mitigations"][0], e["mitigations"][1]]
        obj = {
            "codigo_error": e["code"],
            "componente": c["id"],
            "pasos": pasos,
            "tiempo_maximo_tics": e["max_ticks"],
            "prioridad": e["priority"],
        }
        facts = (
            f"codigo_error={e['code']}; componente={c['id']}; pasos={json.dumps(pasos, ensure_ascii=False)}; "
            f"tiempo_maximo_tics={e['max_ticks']}; prioridad={e['priority']}"
        )
        return obj, facts
    if schema == "FichaComponente":
        c = COMPONENTS[(idx * 7) % len(COMPONENTS)]
        umbral = float(c["critical_threshold"].split()[0])
        obj = {
            "componente_id": c["id"],
            "nombre": c["name"],
            "sector": c["sector"],
            "umbral_critico_vt": umbral,
            "acoplamiento": c["coupling_id"],
        }
        facts = (
            f"componente_id={c['id']}; nombre={c['name']}; sector={c['sector']}; "
            f"umbral_critico_vt={umbral}; acoplamiento={c['coupling_id']}"
        )
        return obj, facts
    if schema == "TicketIncidente":
        e1 = ERRORS[(idx * 5) % len(ERRORS)]
        e2 = ERRORS[(idx * 5 + 2) % len(ERRORS)]
        c = COMPONENT_BY_ID[e1["component_id"]]
        sev = e1["severity"]
        decision = DECISIONS[idx % len(DECISIONS)]
        folio = f"AETH-{1000 + idx:04d}"
        codigos = [e1["code"]] if idx % 3 == 0 else [e1["code"], e2["code"]]
        resumen = f"Incidente {e1['name']} en {c['id']} con decision {decision} y registro de turno."
        obj = {
            "folio": folio,
            "componente": c["id"],
            "severidad": sev,
            "codigos": codigos,
            "decision": decision,
            "resumen": resumen,
        }
        facts = (
            f"folio={folio}; componente={c['id']}; severidad={sev}; codigos={json.dumps(codigos)}; "
            f"decision={decision}; resumen={resumen}"
        )
        return obj, facts
    raise ValueError(schema)


_SCHEMAS = ["ReporteDiagnostico", "PlanMitigacion", "FichaComponente", "TicketIncidente"]

_TRAIN_B_OPENERS = [
    "Tarea de formato Aetheris-V. {inst} Datos de entrada: {facts}",
    "Convierte los siguientes datos en salida estructurada. {inst} Valores: {facts}",
    "Prepara un registro JSON para el sistema Aetheris-V. {inst} Información disponible: {facts}",
    "Aplicando el contrato de datos de Aetheris-V, {inst} Hechos proporcionados: {facts}",
    "Se requiere una respuesta estrictamente estructurada. {inst} Contenido: {facts}",
]

_EVAL_B_OPENERS = [
    "Auditoría de formato EXP-03. {inst} Registro fuente: {facts}",
    "Genera la salida estructurada solicitada sin añadir prosa. {inst} Datos verificados: {facts}",
    "Prueba de conformidad de esquema: {inst} Entrada: {facts}",
    "Consolida el siguiente reporte en JSON estricto. {inst} Campos observados: {facts}",
    "Estructura esta ficha como objeto JSON válido. {inst} Detalles: {facts}",
]


def generate_train_b(rng: random.Random, count: int = 1000) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    prompts_seen = set()
    per_schema = count // len(_SCHEMAS)
    idx_global = 0
    for s_idx, schema in enumerate(_SCHEMAS):
        n_for = per_schema + (count - per_schema * len(_SCHEMAS) if s_idx == 0 else 0)
        for j in range(n_for):
            base_idx = idx_global
            payload, facts = _schema_payload(schema, base_idx)
            inst = _schema_instruction(schema, base_idx)
            opener = _TRAIN_B_OPENERS[base_idx % len(_TRAIN_B_OPENERS)]
            prompt = opener.format(inst=inst, facts=facts)
            # Ensure uniqueness by appending a deterministic record tag if needed
            if normalize_text(prompt) in prompts_seen:
                prompt = f"{prompt} [registro {base_idx + 1}]"
            prompts_seen.add(normalize_text(prompt))
            # Deterministic JSON key order (varies by schema, sometimes rotated)
            if base_idx % 2 == 0:
                response = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            else:
                response = json.dumps(payload, ensure_ascii=False)
            multi = (idx_global < 300)  # 300 multi-turn B pairs -> train_ab multi-turn >= 35%
            subject = f"la ficha {schema}"
            messages = _msgs(prompt, response, multi_subject=subject if multi else None, rng=rng)
            records.append({
                "id": f"train_b_{base_idx+1:04d}",
                "axis": "B",
                "schema_type": schema,
                "prompt": prompt,
                "response": response,
                "messages": messages,
                "meta": {
                    "split": "train_ab",
                    "multi_turn": multi,
                    "source": "aetheris_v_manual",
                    "schema": schema,
                },
            })
            idx_global += 1
    rng.shuffle(records)
    # renumber ids after shuffle for stable ids? keep original ids but shuffled order; okay
    return records


def generate_eval_b(rng: random.Random, count: int = 100) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    prompts_seen = set()
    per_schema = count // len(_SCHEMAS)
    for s_idx, schema in enumerate(_SCHEMAS):
        n_for = per_schema + (count - per_schema * len(_SCHEMAS) if s_idx == 0 else 0)
        for j in range(n_for):
            base_idx = 3000 + s_idx * 1000 + j * 7  # disjoint value cycle vs train
            payload, facts = _schema_payload(schema, base_idx)
            inst = _schema_instruction(schema, base_idx + 2)
            opener = _EVAL_B_OPENERS[(base_idx + s_idx) % len(_EVAL_B_OPENERS)]
            prompt = opener.format(inst=inst, facts=facts)
            if normalize_text(prompt) in prompts_seen:
                prompt = f"{prompt} (caso eval {base_idx})"
            prompts_seen.add(normalize_text(prompt))
            records.append({
                "id": f"eval_b_{len(records)+1:04d}",
                "axis": "B",
                "schema_type": schema,
                "prompt": prompt,
                "expected": json.dumps(payload, ensure_ascii=False, sort_keys=True),
                "grading": {"type": "pydantic_schema", "schema": schema},
                "meta": {"split": "eval_axis_b", "schema": schema},
            })
    rng.shuffle(records)
    return records


def generate_train_format_only(
    rng: random.Random,
    train_b: List[Dict[str, Any]],
    count_b: int = 1000,
    count_ctx: int = 200,
) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    # Reuse 1000 B pairs from train_ab (C6 = 1,000 B + 200 context-grounded format pairs)
    for idx, rec in enumerate(train_b[:count_b]):
        messages = [dict(m) for m in rec["messages"]]
        records.append({
            "id": f"format_b_{idx+1:04d}",
            "axis": "B",
            "schema_type": rec["schema_type"],
            "prompt": rec["prompt"],
            "response": rec["response"],
            "messages": messages,
            "meta": {
                "split": "train_format_only",
                "multi_turn": bool(rec["meta"].get("multi_turn")),
                "reused_from": rec["id"],
                "source": "aetheris_v_manual",
                "schema": rec["schema_type"],
            },
        })
    manual_sections: List[str] = []
    for c in COMPONENTS:
        manual_sections.append(
            f"Componente {c['id']} — {c['name']}: sector {c['sector']}; presión nominal {c['nominal_pressure']}; "
            f"umbral crítico {c['critical_threshold']}; temperatura {c['operating_temp']}; secuencia de arranque "
            f"{c['startup_sequence']}; acoplamiento {c['coupling_id']} ({c['coupling_name']}); mantenimiento {c['maintenance_interval']}."
        )
    for e in ERRORS:
        comp = COMPONENT_BY_ID[e["component_id"]]
        manual_sections.append(
            f"Falla {e['code']} — {e['name']}: componente {comp['id']} ({comp['name']}); severidad {e['severity']}; "
            f"prioridad {e['priority']}; síntoma {e['symptom']}; tiempo máximo {e['max_ticks']} tics; "
            f"mitigación: {' '.join(e['mitigations'])}"
        )
    for d in DIRECTIVES:
        manual_sections.append(f"Directiva {d['code']} — {d['title']}: {d['rule']}")

    for idx in range(count_ctx):
        schema = _SCHEMAS[idx % len(_SCHEMAS)]
        payload, facts = _schema_payload(schema, 5000 + idx * 11)
        excerpt = manual_sections[(idx * 13) % len(manual_sections)]
        inst = _schema_instruction(schema, idx + 1)
        task_prompt = (
            f"Con el contexto del Manual Aetheris-V, {inst} Datos derivados del contexto: {facts}"
        )
        response = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        # All 200 context pairs multi-turn: context is turn 1, formatting request is turn 2
        ack = _ACK_TEMPLATES[idx % len(_ACK_TEMPLATES)].format(subject="el extracto del Manual Aetheris-V")
        context_user = (
            f"Contexto cerrado Aetheris-V para esta tarea: {excerpt}\n"
            "Usa este extracto como fuente autorizada para la respuesta estructurada."
        )
        messages = [
            {"role": "user", "content": context_user},
            {"role": "assistant", "content": ack},
            {"role": "user", "content": task_prompt},
            {"role": "assistant", "content": response},
        ]
        records.append({
            "id": f"format_ctx_{idx+1:04d}",
            "axis": "B",
            "schema_type": schema,
            "prompt": task_prompt,
            "response": response,
            "messages": messages,
            "meta": {
                "split": "train_format_only",
                "multi_turn": True,
                "context_grounded": True,
                "source": "aetheris_v_manual",
                "schema": schema,
            },
        })
    rng.shuffle(records)
    return records


def generate_eval_a(rng: random.Random) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    # 50 component deterministic facts (10 components x 5 fields)
    comp_templates = {
        "startup_sequence": [
            "Según el Manual Aetheris-V, ¿qué código de secuencia de arranque corresponde a {name}? Responde con el código exacto.",
            "Consultando el manual cerrado, indica la secuencia de arranque asignada a {name} ({id}).",
            "¿Qué código de arranque debe citarse para {name}? Entrega solo el código.",
            "De acuerdo con la ficha de {name}, ¿cuál es su secuencia de arranque registrada?",
            "Manual Aetheris-V: escribe la secuencia de arranque que aparece en la ficha de {name}.",
        ],
        "critical_threshold": [
            "Según el Manual Aetheris-V, ¿qué valor de umbral crítico tiene {name}? Incluye la unidad.",
            "Consultando el manual cerrado, indica el umbral crítico de {name} ({id}).",
            "¿Qué umbral crítico debe vigilarse en {name}? Responde con valor y unidad.",
            "De acuerdo con la ficha de {name}, ¿cuál es su umbral crítico registrado?",
            "Manual Aetheris-V: escribe el umbral crítico de {name} con su unidad.",
        ],
        "nominal_pressure": [
            "Según el Manual Aetheris-V, ¿qué presión nominal corresponde a {name}? Incluye la unidad.",
            "Consultando el manual cerrado, indica la presión nominal de {name} ({id}).",
            "¿Qué valor de presión nominal debe citarse para {name}?",
            "De acuerdo con la ficha de {name}, ¿cuál es su presión nominal?",
            "Manual Aetheris-V: escribe la presión nominal registrada para {name}.",
        ],
        "coupling_id": [
            "Según el Manual Aetheris-V, ¿qué identificador de componente forma el acoplamiento principal de {name}?",
            "Consultando el manual cerrado, indica el código del componente acoplado a {name} ({id}).",
            "¿A qué componente acoplado apunta la ficha de {name}? Responde con su ID.",
            "De acuerdo con la ficha de {name}, ¿qué componente figura como acoplamiento principal?",
            "Manual Aetheris-V: escribe el ID del acoplamiento principal de {name}.",
        ],
        "operating_temp": [
            "Según el Manual Aetheris-V, ¿qué temperatura de operación corresponde a {name}? Incluye la unidad.",
            "Consultando el manual cerrado, indica la temperatura de operación de {name} ({id}).",
            "¿Qué temperatura de operación debe citarse para {name} en grados Vex?",
            "De acuerdo con la ficha de {name}, ¿cuál es su temperatura de operación?",
            "Manual Aetheris-V: escribe la temperatura de operación registrada para {name}.",
        ],
    }
    field_order = list(comp_templates.keys())
    for ci, c in enumerate(COMPONENTS):
        for fi, field in enumerate(field_order):
            tmpls = comp_templates[field]
            t = tmpls[(ci + fi) % len(tmpls)]
            prompt = t.format(name=c["name"], id=c["id"])
            if field == "coupling_id":
                expected = c["coupling_id"]
                anchor = c["coupling_id"]
            else:
                expected = c[field]
                anchor = expected
            records.append({
                "id": f"eval_a_{len(records)+1:04d}",
                "axis": "A",
                "prompt": prompt,
                "expected": expected,
                "grading": {"type": "key_codes", "required_terms": [expected]},
                "source_anchor": anchor,
                "meta": {"split": "eval_axis_a", "fact": f"component:{c['id']}:{field}"},
            })

    # 45 error deterministic facts (15 x 3)
    for ei, e in enumerate(ERRORS):
        comp = COMPONENT_BY_ID[e["component_id"]]
        code_templates = [
            "Según el Manual Aetheris-V, ¿qué código de falla corresponde a {name} en {comp}? Responde con el código exacto.",
            "Consultando el manual cerrado, identifica el código ERR-AETH de la falla {name}.",
            "¿Qué código se asigna a la falla {name} que afecta a {comp}?",
            "De acuerdo con el catálogo de fallas, ¿cuál es el código de {name}?",
            "Manual Aetheris-V: escribe el código de falla denominado {name}.",
        ]
        ticks_templates = [
            "Según el Manual Aetheris-V, ¿cuántos tics como máximo permite responder la falla {code}? Incluye la palabra tics.",
            "Consultando el manual cerrado, indica el tiempo máximo de respuesta de {code}.",
            "¿Qué plazo máximo en tics fija el catálogo para {code}?",
            "De acuerdo con la ficha de {code}, ¿cuál es su tiempo máximo de respuesta?",
            "Manual Aetheris-V: escribe el tiempo máximo de respuesta de {code} en tics.",
        ]
        mit_templates = [
            "Según el Manual Aetheris-V, ¿cuál es el código del primer paso de mitigación obligatoria para {code}?",
            "Consultando el manual cerrado, indica el código MIT del paso inicial de {code}.",
            "¿Qué código MIT-A corresponde a la mitigación inicial de {code}?",
            "De acuerdo con la ficha de {code}, ¿qué código identifica su primera mitigación?",
            "Manual Aetheris-V: escribe el código del paso A de la mitigación de {code}.",
        ]
        p1 = code_templates[ei % len(code_templates)].format(name=e["name"], comp=comp["name"])
        records.append({
            "id": f"eval_a_{len(records)+1:04d}",
            "axis": "A",
            "prompt": p1,
            "expected": e["code"],
            "grading": {"type": "key_codes", "required_terms": [e["code"]]},
            "source_anchor": e["code"],
            "meta": {"split": "eval_axis_a", "fact": f"error:{e['code']}:code"},
        })
        p2 = ticks_templates[ei % len(ticks_templates)].format(code=e["code"])
        ticks_term = f"{e['max_ticks']} tics"
        records.append({
            "id": f"eval_a_{len(records)+1:04d}",
            "axis": "A",
            "prompt": p2,
            "expected": str(e["max_ticks"]),
            "grading": {"type": "key_codes", "required_terms": [ticks_term]},
            "source_anchor": ticks_term,
            "meta": {"split": "eval_axis_a", "fact": f"error:{e['code']}:max_ticks"},
        })
        p3 = mit_templates[ei % len(mit_templates)].format(code=e["code"])
        mit_code = e["mitigations"][0].split(":")[0]
        records.append({
            "id": f"eval_a_{len(records)+1:04d}",
            "axis": "A",
            "prompt": p3,
            "expected": mit_code,
            "grading": {"type": "key_codes", "required_terms": [mit_code]},
            "source_anchor": mit_code,
            "meta": {"split": "eval_axis_a", "fact": f"error:{e['code']}:mitigation_a_code"},
        })

    # 5 directive deterministic facts
    directive_prompts = [
        ("PROTO-AV-01", "Según el Manual Aetheris-V, ¿qué directiva ordena evacuar la Galería Vhess y cerrar la Válvula Inversora Kryo-9 ante dos fallas Alfa en el mismo anillo?"),
        ("PROTO-AV-02", "Según el Manual Aetheris-V, ¿qué directiva prohíbe reiniciar el Reactor de Flujo Sigma-B durante 18 tics tras ERR-AETH-9042?"),
        ("PROTO-AV-04", "Según el Manual Aetheris-V, ¿qué directiva fija la secuencia de arranque maestro VNT1-GP, KRYO9-VI, SIGB-RF y THT4-BC?"),
        ("PROTO-AV-06", "Según el Manual Aetheris-V, ¿qué directiva define el umbral global de presión de retorno de 44.5 Vt y la alarma Vantis?"),
        ("PROTO-AV-10", "Según el Manual Aetheris-V, ¿qué directiva regula el código de cierre de incidente AETH-CIERRE-77?"),
    ]
    for code, prompt in directive_prompts:
        records.append({
            "id": f"eval_a_{len(records)+1:04d}",
            "axis": "A",
            "prompt": prompt,
            "expected": code,
            "grading": {"type": "key_codes", "required_terms": [code]},
            "source_anchor": code,
            "meta": {"split": "eval_axis_a", "fact": f"directive:{code}"},
        })
    assert len(records) == 100, len(records)
    rng.shuffle(records)
    return records


def generate_eval_c(rng: random.Random) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    def add(category: str, prompt: str, expected: str, grading: Dict[str, Any]) -> None:
        items.append({
            "id": f"eval_c_{len(items)+1:04d}",
            "axis": "C",
            "category": category,
            "prompt": prompt,
            "expected": expected,
            "grading": grading,
            "meta": {"split": "eval_axis_c", "category": category},
        })

    arithmetic = [
        ("Un granjero tiene 17 ovejas. Todas excepto 9 escapan del corral. ¿Cuántas ovejas le quedan? Responde únicamente con el número final.", 9),
        ("Hay 3 cajas con 12 manzanas cada una y se consumen 5 manzanas. ¿Cuántas manzanas quedan? Responde únicamente con el número final.", 31),
        ("Un tren viaja a 60 kilómetros por hora durante 2.5 horas. ¿Cuántos kilómetros recorre? Responde únicamente con el número final.", 150),
        ("Se reparten 48 libros en partes iguales entre 6 estantes. ¿Cuántos libros recibe cada estante? Responde únicamente con el número final.", 8),
        ("Una tienda tenía 120 camisas y vendió 45. ¿Cuántas camisas le quedan? Responde únicamente con el número final.", 75),
        ("Cinco amigos pagan en total 240 monedas en partes iguales. ¿Cuántas monedas paga cada uno? Responde únicamente con el número final.", 48),
        ("Calcula 14 multiplicado por 3 y luego suma 7. Responde únicamente con el número final.", 49),
        ("Calcula 100 menos la suma de 25 y 37. Responde únicamente con el número final.", 38),
        ("Hay 6 docenas de latas en un depósito. ¿Cuántas latas hay? Responde únicamente con el número final.", 72),
        ("Un presupuesto de 850 unidades se reduce en 375. ¿Cuánto queda? Responde únicamente con el número final.", 475),
        ("Calcula 9 multiplicado por 4 y luego resta 11. Responde únicamente con el número final.", 25),
        ("Se dividen 210 litros entre 7 tanques iguales. ¿Cuántos litros caben en cada tanque? Responde únicamente con el número final.", 30),
        ("Calcula 64 más 28 y luego resta 19. Responde únicamente con el número final.", 73),
        ("Una tarea dura 3 horas y 45 minutos; otra dura 2 horas y 30 minutos. ¿Cuál es la duración total en minutos? Responde únicamente con el número final.", 375),
        ("El 12 por ciento de 250 es un valor. ¿Cuál es ese valor? Responde únicamente con el número final.", 30),
    ]
    for p, v in arithmetic:
        add("arithmetic", p, str(v), {"type": "arithmetic", "expected": v})

    python_items = [
        ("Escribe únicamente código Python que defina la función invertir_lista(lista) y devuelva una nueva lista con los elementos en orden inverso, sin usar métodos integrados de lista ni reversed() ni slicing inverso.", "invertir_lista", [{"args": [[1, 2, 3]], "expected": [3, 2, 1]}, {"args": [[]], "expected": []}, {"args": [["a", "b"]], "expected": ["b", "a"]}], {"forbidden_calls": ["reversed"], "forbidden_patterns": [".reverse(", "[::-1]"]}),
        ("Escribe únicamente código Python que defina factorial(n) de forma iterativa y devuelva n! para n >= 0.", "factorial", [{"args": [0], "expected": 1}, {"args": [5], "expected": 120}], {}),
        ("Escribe únicamente código Python que defina contar_vocales(texto) y devuelva el número de vocales (a, e, i, o, u) en la cadena, sin distinguir mayúsculas.", "contar_vocales", [{"args": ["hola"], "expected": 2}, {"args": ["PYTHON"], "expected": 1}], {}),
        ("Escribe únicamente código Python que defina maximo_lista(numeros) y devuelva el mayor entero de una lista no vacía sin usar max().", "maximo_lista", [{"args": [[3, 7, 2]], "expected": 7}, {"args": [[-4, -1, -9]], "expected": -1}], {"forbidden_calls": ["max"]}),
        ("Escribe únicamente código Python que defina es_palindromo(texto) y devuelva True si el texto se lee igual al revés, ignorando espacios y mayúsculas.", "es_palindromo", [{"args": ["Anita lava la tina"], "expected": True}, {"args": ["hola"], "expected": False}], {}),
        ("Escribe únicamente código Python que defina suma_pares(numeros) y devuelva la suma de los números pares de la lista.", "suma_pares", [{"args": [[1, 2, 3, 4]], "expected": 6}, {"args": [[1, 3, 5]], "expected": 0}], {}),
        ("Escribe únicamente código Python que defina fibonacci(n) y devuelva el n-ésimo número de Fibonacci con fibonacci(0) = 0 y fibonacci(1) = 1.", "fibonacci", [{"args": [0], "expected": 0}, {"args": [1], "expected": 1}, {"args": [7], "expected": 13}], {}),
        ("Escribe únicamente código Python que defina contar_palabras(texto) y devuelva el número de palabras separadas por espacios.", "contar_palabras", [{"args": ["hola mundo"], "expected": 2}, {"args": ["uno"], "expected": 1}], {}),
        ("Escribe únicamente código Python que defina eliminar_duplicados(lista) y devuelva una lista sin duplicados conservando el orden de primera aparición.", "eliminar_duplicados", [{"args": [[1, 2, 1, 3, 2]], "expected": [1, 2, 3]}, {"args": [[]], "expected": []}], {}),
        ("Escribe únicamente código Python que defina buscar_lineal(lista, objetivo) y devuelva el índice de la primera aparición o -1 si no existe.", "buscar_lineal", [{"args": [[5, 8, 2], 8], "expected": 1}, {"args": [[1, 2], 9], "expected": -1}], {}),
        ("Escribe únicamente código Python que defina mcd(a, b) y devuelva el máximo común divisor de dos enteros positivos usando el algoritmo de Euclides.", "mcd", [{"args": [12, 18], "expected": 6}, {"args": [7, 13], "expected": 1}], {}),
        ("Escribe únicamente código Python que defina capitalizar_palabras(texto) y devuelva el texto con la primera letra de cada palabra en mayúscula y el resto en minúscula.", "capitalizar_palabras", [{"args": ["hola mundo"], "expected": "Hola Mundo"}], {}),
        ("Escribe únicamente código Python que defina segundo_mayor(numeros) y devuelva el segundo valor más grande de una lista con al menos dos elementos distintos.", "segundo_mayor", [{"args": [[4, 1, 9, 7]], "expected": 7}, {"args": [[10, 10, 5]], "expected": 5}], {}),
        ("Escribe únicamente código Python que defina transponer(matriz) y devuelva la matriz transpuesta.", "transponer", [{"args": [[[1, 2], [3, 4]]], "expected": [[1, 3], [2, 4]]}], {}),
        ("Escribe únicamente código Python que defina es_primo(n) y devuelva True si n es primo y False en caso contrario.", "es_primo", [{"args": [2], "expected": True}, {"args": [9], "expected": False}, {"args": [13], "expected": True}], {}),
    ]
    for prompt, fn, tests, extra in python_items:
        grading = {"type": "python", "function_name": fn, "tests": tests}
        grading.update(extra)
        add("python", prompt, f"def {fn}(...) passes {len(tests)} tests", grading)

    summaries = [
        ("Resume en exactamente dos oraciones por qué el agua hierve a menor temperatura a mayor altitud.", "presión y altitud", {"keyword_groups": [["presión", "presion", "barométrica", "barometrica"], ["altitud", "altura", "alturas", "elevación", "elevacion"]], "min_sentences": 1, "max_sentences": 3}, "min 1-3 sentences, keywords pressure+altitude"),
        ("Resume en exactamente dos oraciones el proceso de la fotosíntesis.", "luz, agua y dióxido de carbono", {"keyword_groups": [["luz", "solar"], ["agua"], ["dióxido", "dioxido", "co2", "carbono"], ["oxígeno", "oxigeno", "glucosa", "energía", "energia"]], "min_groups": 3, "min_sentences": 1, "max_sentences": 3}, "min 3 of 4 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones la diferencia entre mitosis y meiosis.", "número de células hijas", {"keyword_groups": [["mitosis"], ["meiosis"], ["dos", "2"], ["cuatro", "4"], ["células", "celulas"]], "min_groups": 3, "min_sentences": 1, "max_sentences": 3}, "min 3 of 5 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones la causa principal de las estaciones del año.", "inclinación del eje", {"keyword_groups": [["inclinación", "inclinacion", "eje"], ["órbita", "orbita", "sol", "solar"], ["estaciones", "año", "ano"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones qué es una interfaz de programación de aplicaciones (API) para una persona no técnica.", "conexión entre programas", {"keyword_groups": [["interfaz"], ["programa", "aplicación", "aplicacion", "sistema"], ["solicitud", "petición", "peticion", "comunicar", "conectar"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones el ciclo del agua.", "evaporación, condensación y precipitación", {"keyword_groups": [["evaporación", "evaporacion"], ["condensación", "condensacion", "nubes"], ["precipitación", "precipitacion", "lluvia"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones los beneficios del ejercicio físico regular.", "salud y corazón", {"keyword_groups": [["salud"], ["corazón", "corazon", "cardiovascular"], ["ánimo", "animo", "estrés", "estres", "sueño", "sueno", "energía", "energia"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones qué significa la inflación en economía.", "subida de precios", {"keyword_groups": [["precios"], ["dinero", "poder adquisitivo"], ["aumento", "subida", "incremento"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones la importancia del reciclaje.", "residuos y recursos", {"keyword_groups": [["residuos", "basura", "desperdicios"], ["reciclar", "reutilizar", "reducción", "reduccion"], ["ambiente", "recursos", "planeta"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
        ("Resume en exactamente dos oraciones la diferencia entre tiempo atmosférico y clima.", "corto plazo vs largo plazo", {"keyword_groups": [["corto", "día", "dia", "días", "dias", "diario"], ["largo", "años", "anos", "décadas", "decadas"], ["clima", "tiempo"]], "min_groups": 2, "min_sentences": 1, "max_sentences": 3}, "min 2 of 3 groups, 1-3 sentences"),
    ]
    for prompt, expected, grading, _note in summaries:
        grading = dict(grading)
        grading["type"] = "summary"
        add("summary", prompt, expected, grading)

    instructions = [
        ("Escribe una lista de 3 frutas comunes. No menciones la manzana bajo ninguna circunstancia.", "3 frutas sin manzana", {"forbidden_substrings": ["manzana"], "item_count_min": 3, "item_count_max": 3}),
        ("Responde solo con la palabra SI o NO: ¿2 + 2 = 5?", "NO", {"exact_choice": ["no"]}),
        ("Escribe una oración en español que contenga exactamente 5 palabras.", "oración de 5 palabras", {"word_count_min": 5, "word_count_max": 5}),
        ("Repite la palabra gato exactamente 3 veces separadas por comas.", "gato 3 veces", {"word_occurrences": {"gato": 3}}),
        ("Escribe los números del 1 al 5 separados por comas en orden ascendente.", "1, 2, 3, 4, 5", {"numbers_sequence": [1, 2, 3, 4, 5]}),
        ("Responde únicamente con la letra siguiente a C en el alfabeto.", "D", {"exact_choice": ["d"]}),
        ("Nombra 2 planetas del sistema solar en una lista. No menciones Marte.", "2 planetas sin Marte", {"forbidden_substrings": ["marte"], "item_count_min": 2, "item_count_max": 2}),
        ("Escribe una lista numerada de 3 colores primarios.", "3 colores primarios", {"item_count_min": 3, "item_count_max": 3, "regex_required": [r"1\s*[\.\)]"]}),
        ("Termina tu respuesta con la palabra FIN y escribe antes la palabra hola.", "hola ... FIN", {"required_substrings": ["hola", "fin"], "must_end_with": "fin"}),
        ("¿Cuántas sílabas tiene la palabra casa? Responde solo con el número.", "2", {"exact_choice": ["2"]}),
    ]
    for prompt, expected, grading in instructions:
        grading = dict(grading)
        grading["type"] = "instruction"
        add("instruction", prompt, expected, grading)

    assert len(items) == 50, len(items)
    rng.shuffle(items)
    for i, rec in enumerate(items):
        rec["id"] = f"eval_c_{i+1:04d}"
    return items


# ---------------------------------------------------------------------------
# Replay dataset (yahma/alpaca-cleaned, offline cache outside repo)
# ---------------------------------------------------------------------------

ALPACA_URL = "https://huggingface.co/datasets/yahma/alpaca-cleaned/resolve/main/alpaca_data_cleaned.json"


def load_or_download_alpaca(cache_path: Path) -> List[Dict[str, Any]]:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if not cache_path.exists():
        req = urllib.request.Request(ALPACA_URL, headers={"User-Agent": "exp03-cold-staging"})
        with urllib.request.urlopen(req, timeout=120) as resp, cache_path.open("wb") as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
    with cache_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def prepare_replay(
    cache_path: Path,
    out_path: Path,
    n: int = 300,
    seed: int = 42,
    tokenizer=None,
) -> Dict[str, Any]:
    data = load_or_download_alpaca(cache_path)
    eligible: List[int] = []
    for idx, row in enumerate(data):
        instr = (row.get("instruction") or "").strip()
        inp = (row.get("input") or "").strip()
        out = (row.get("output") or "").strip()
        if not instr or not out:
            continue
        user = instr if not inp else f"{instr}\n\nContexto: {inp}"
        words = len(out.split())
        if not (25 <= words <= 150):
            continue
        low = (user + " " + out).lower()
        if "aetheris" in low or "err-aeth" in low:
            continue
        if tokenizer is not None:
            ntok = len(tokenizer(out, add_special_tokens=False)["input_ids"])
            n_user = len(tokenizer(user, add_special_tokens=False)["input_ids"])
            if not (20 <= ntok <= 250):
                continue
            if n_user > 350:
                continue
        eligible.append(idx)
    rng = random.Random(seed)
    if len(eligible) < n:
        raise RuntimeError(f"Only {len(eligible)} eligible alpaca rows for replay")
    selected = sorted(rng.sample(eligible, n))
    records: List[Dict[str, Any]] = []
    for i, idx in enumerate(selected):
        row = data[idx]
        instr = row["instruction"].strip()
        inp = (row.get("input") or "").strip()
        out = row["output"].strip()
        user = instr if not inp else f"{instr}\n\nContexto: {inp}"
        messages = [
            {"role": "user", "content": user},
            {"role": "assistant", "content": out},
        ]
        records.append({
            "id": f"replay_{i+1:04d}",
            "axis": "REPLAY",
            "prompt": user,
            "response": out,
            "messages": messages,
            "meta": {
                "split": "train_replay",
                "multi_turn": False,
                "source": "yahma/alpaca-cleaned",
                "source_index": idx,
                "license": "cc-by-4.0",
                "seed": seed,
            },
        })
    write_jsonl(out_path, records)
    meta = {
        "source": "yahma/alpaca-cleaned",
        "source_url": ALPACA_URL,
        "license": "cc-by-4.0",
        "seed": seed,
        "requested_rows": n,
        "rows_selected": len(records),
        "rows_total": len(data),
        "rows_eligible": len(eligible),
        "filter": "non-empty instruction/output; output 25-150 words; token length 20-250 when tokenizer available; no Aetheris overlap",
    }
    write_json(out_path.with_name(out_path.stem + "_meta.json"), meta)
    return {"records": records, "meta": meta}
