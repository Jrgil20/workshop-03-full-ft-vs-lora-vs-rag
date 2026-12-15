# Manual Técnico Cerrado — Sistema de Almacenamiento Cuántico Sintético Aetheris-V

**Clasificación:** Uso interno ficticio · **Edición:** 7.4 · **Código de manual:** MAN-AETH-074

Este manual describe las reglas operativas del Sistema de Almacenamiento Cuántico Sintético Aetheris-V. Todos los componentes, códigos de falla, unidades, sectores y protocolos aquí consignados pertenecen a un dominio técnico cerrado creado exclusivamente para este documento. Las operaciones del sistema se rigen por la lectura conjunta de la ficha de cada componente, el catálogo de fallas y las directivas operativas.

## 1. Arquitectura general y unidades internas

El sistema Aetheris-V se organiza en once bahías distribuidas alrededor de un anillo de fase cristalina. La presión se expresa en Vantios (Vt), la temperatura en grados Vex, el tiempo de respuesta en tics y la vibración en unidades Kael. El flujo de plasma templado se mide en Orbes por segundo (Ob/s) y la corriente de fuga en amperios Sef. Ninguna de estas unidades coincide con escalas externas al manual; por lo tanto, los valores deben citarse siempre con su unidad completa.

La operación normal exige verificar primero la presión de retorno en el Gobernador de Presión Vantis-1, confirmar la sincronía del Núcleo de Sincronía Lumen-7 y revisar que la Matriz de Aislamiento Zephyr-2 no registre vibración por encima de 0.8 unidades Kael. Cualquier desviación debe contrastarse contra la tabla maestra de componentes y el catálogo de fallas antes de ejecutar una mitigación.

### 1.1 Tabla maestra de componentes

| ID | Componente | Sector | Presión nominal | Umbral crítico | Secuencia de arranque |
| --- | --- | --- | --- | --- | --- |
| KRYO9-VI | Válvula Inversora Kryo-9 | Anillo Frío Borealis | 14.2 Vt | 37.4 Vt | KRYO9-ARR-04 |
| SIGB-RF | Reactor de Flujo Sigma-B | Cámara Sigma | 22.8 Vt | 58.1 Vt | SIGB-ARR-07 |
| THT4-BC | Bóveda de Confinamiento Theta-4 | Bóveda Theta | 31.5 Vt | 64.9 Vt | THT4-ARR-02 |
| VHS3-EE | Espiral de Enfriamiento Vhess-3 | Galería Vhess | 9.7 Vt | 41.3 Vt | VHS3-ARR-11 |
| LMN7-NS | Núcleo de Sincronía Lumen-7 | Núcleo Lumen | 18.3 Vt | 29.6 Vt | LMN7-ARR-05 |
| ORN5-CP | Conducto de Plasma Orun-5 | Conducto Orun | 12.6 Vt | 33.8 Vt | ORN5-ARR-09 |
| ZPH2-MA | Matriz de Aislamiento Zephyr-2 | Manto Zephyr | 7.4 Vt | 25.2 Vt | ZPH2-ARR-03 |
| TLS6-RA | Resonador Armónico Talos-6 | Torre Talos | 26.9 Vt | 52.7 Vt | TLS6-ARR-06 |
| NYX8-FI | Filtro de Impurezas Nyx-8 | Filtro Nyx | 5.8 Vt | 21.9 Vt | NYX8-ARR-08 |
| VNT1-GP | Gobernador de Presión Vantis-1 | Gobernación Vantis | 16.1 Vt | 44.5 Vt | VNT1-ARR-01 |

### 1.2 Tabla maestra de códigos de falla

| Código | Falla | Componente | Severidad | Prioridad | Tiempo máximo |
| --- | --- | --- | --- | --- | --- |
| ERR-AETH-9042 | Ruptura de Fase Covalente | KRYO9-VI | Alfa | P1 | 18 tics |
| ERR-AETH-8317 | Derivación de Flujo Sigma | SIGB-RF | Beta | P2 | 24 tics |
| ERR-AETH-7721 | Desalineación Theta | THT4-BC | Alfa | P1 | 12 tics |
| ERR-AETH-6154 | Sobrecalentamiento de Espiral | VHS3-EE | Beta | P2 | 30 tics |
| ERR-AETH-5903 | Desincronización Lumen | LMN7-NS | Gamma | P3 | 42 tics |
| ERR-AETH-4486 | Obstrucción de Conducto Orun | ORN5-CP | Beta | P2 | 26 tics |
| ERR-AETH-3372 | Fuga de Aislamiento Zephyr | ZPH2-MA | Alfa | P1 | 15 tics |
| ERR-AETH-2849 | Resonancia Parásita Talos | TLS6-RA | Gamma | P3 | 48 tics |
| ERR-AETH-1935 | Saturación de Filtro Nyx | NYX8-FI | Delta | P4 | 65 tics |
| ERR-AETH-1207 | Deriva de Presión Vantis | VNT1-GP | Beta | P2 | 22 tics |
| ERR-AETH-9660 | Inversión de Polaridad Kryo | KRYO9-VI | Gamma | P3 | 36 tics |
| ERR-AETH-7058 | Colapso de Armónico Sigma | SIGB-RF | Alfa | P1 | 14 tics |
| ERR-AETH-6129 | Contención Theta Inestable | THT4-BC | Beta | P2 | 28 tics |
| ERR-AETH-5234 | Condensación Vhess | VHS3-EE | Delta | P4 | 55 tics |
| ERR-AETH-8801 | Bloqueo de Sincronía Lumen | LMN7-NS | Gamma | P3 | 40 tics |

## 2. Fichas detalladas de los diez componentes

### 2.1 Componente KRYO9-VI — Válvula Inversora Kryo-9

- **Identificador operativo:** KRYO9-VI
- **Nombre oficial:** Válvula Inversora Kryo-9
- **Sector:** Anillo Frío Borealis
- **Ubicación física:** Bahía Norte-2, Riel A-17
- **Función principal:** invierte el flujo de fase cristalina entre el conducto primario y el conducto espejo.
- **Presión nominal:** 14.2 Vt
- **Umbral crítico:** 37.4 Vt
- **Temperatura de operación:** 112 grados Vex
- **Secuencia de arranque:** KRYO9-ARR-04
- **Acoplamiento principal:** SIGB-RF (Reactor de Flujo Sigma-B)
- **Mantenimiento preventivo:** cada 420 ciclos K

La operación de Válvula Inversora Kryo-9 exige registrar su identificador KRYO9-VI en cada turno y comprobar que la presión no rebase el umbral crítico de 37.4 Vt. Durante el arranque debe respetarse la secuencia KRYO9-ARR-04 y confirmarse el acoplamiento con Reactor de Flujo Sigma-B (SIGB-RF). El intervalo de mantenimiento de cada 420 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 112 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.2 Componente SIGB-RF — Reactor de Flujo Sigma-B

- **Identificador operativo:** SIGB-RF
- **Nombre oficial:** Reactor de Flujo Sigma-B
- **Sector:** Cámara Sigma
- **Ubicación física:** Bahía Central-1, Riel B-08
- **Función principal:** estabiliza los pulsos de fase y regula el retorno hacia la bóveda Theta.
- **Presión nominal:** 22.8 Vt
- **Umbral crítico:** 58.1 Vt
- **Temperatura de operación:** 204 grados Vex
- **Secuencia de arranque:** SIGB-ARR-07
- **Acoplamiento principal:** THT4-BC (Bóveda de Confinamiento Theta-4)
- **Mantenimiento preventivo:** cada 310 ciclos K

La operación de Reactor de Flujo Sigma-B exige registrar su identificador SIGB-RF en cada turno y comprobar que la presión no rebase el umbral crítico de 58.1 Vt. Durante el arranque debe respetarse la secuencia SIGB-ARR-07 y confirmarse el acoplamiento con Bóveda de Confinamiento Theta-4 (THT4-BC). El intervalo de mantenimiento de cada 310 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 204 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.3 Componente THT4-BC — Bóveda de Confinamiento Theta-4

- **Identificador operativo:** THT4-BC
- **Nombre oficial:** Bóveda de Confinamiento Theta-4
- **Sector:** Bóveda Theta
- **Ubicación física:** Bahía Profunda-3, Riel C-22
- **Función principal:** contiene el residuo armónico y aísla la cámara de retorno.
- **Presión nominal:** 31.5 Vt
- **Umbral crítico:** 64.9 Vt
- **Temperatura de operación:** 88 grados Vex
- **Secuencia de arranque:** THT4-ARR-02
- **Acoplamiento principal:** KRYO9-VI (Válvula Inversora Kryo-9)
- **Mantenimiento preventivo:** cada 540 ciclos K

La operación de Bóveda de Confinamiento Theta-4 exige registrar su identificador THT4-BC en cada turno y comprobar que la presión no rebase el umbral crítico de 64.9 Vt. Durante el arranque debe respetarse la secuencia THT4-ARR-02 y confirmarse el acoplamiento con Válvula Inversora Kryo-9 (KRYO9-VI). El intervalo de mantenimiento de cada 540 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 88 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.4 Componente VHS3-EE — Espiral de Enfriamiento Vhess-3

- **Identificador operativo:** VHS3-EE
- **Nombre oficial:** Espiral de Enfriamiento Vhess-3
- **Sector:** Galería Vhess
- **Ubicación física:** Bahía Térmica-4, Riel D-05
- **Función principal:** disipa la carga térmica del bucle de fase y enfría el plasma templado.
- **Presión nominal:** 9.7 Vt
- **Umbral crítico:** 41.3 Vt
- **Temperatura de operación:** 76 grados Vex
- **Secuencia de arranque:** VHS3-ARR-11
- **Acoplamiento principal:** ORN5-CP (Conducto de Plasma Orun-5)
- **Mantenimiento preventivo:** cada 260 ciclos K

La operación de Espiral de Enfriamiento Vhess-3 exige registrar su identificador VHS3-EE en cada turno y comprobar que la presión no rebase el umbral crítico de 41.3 Vt. Durante el arranque debe respetarse la secuencia VHS3-ARR-11 y confirmarse el acoplamiento con Conducto de Plasma Orun-5 (ORN5-CP). El intervalo de mantenimiento de cada 260 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 76 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.5 Componente LMN7-NS — Núcleo de Sincronía Lumen-7

- **Identificador operativo:** LMN7-NS
- **Nombre oficial:** Núcleo de Sincronía Lumen-7
- **Sector:** Núcleo Lumen
- **Ubicación física:** Bahía de Reloj-6, Riel E-31
- **Función principal:** sincroniza los relojes de fase de todas las bahías activas.
- **Presión nominal:** 18.3 Vt
- **Umbral crítico:** 29.6 Vt
- **Temperatura de operación:** 134 grados Vex
- **Secuencia de arranque:** LMN7-ARR-05
- **Acoplamiento principal:** TLS6-RA (Resonador Armónico Talos-6)
- **Mantenimiento preventivo:** cada 700 ciclos K

La operación de Núcleo de Sincronía Lumen-7 exige registrar su identificador LMN7-NS en cada turno y comprobar que la presión no rebase el umbral crítico de 29.6 Vt. Durante el arranque debe respetarse la secuencia LMN7-ARR-05 y confirmarse el acoplamiento con Resonador Armónico Talos-6 (TLS6-RA). El intervalo de mantenimiento de cada 700 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 134 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.6 Componente ORN5-CP — Conducto de Plasma Orun-5

- **Identificador operativo:** ORN5-CP
- **Nombre oficial:** Conducto de Plasma Orun-5
- **Sector:** Conducto Orun
- **Ubicación física:** Bahía de Flujo-7, Riel F-12
- **Función principal:** transporta plasma templado desde la galería Vhess hasta la cámara Sigma.
- **Presión nominal:** 12.6 Vt
- **Umbral crítico:** 33.8 Vt
- **Temperatura de operación:** 149 grados Vex
- **Secuencia de arranque:** ORN5-ARR-09
- **Acoplamiento principal:** VHS3-EE (Espiral de Enfriamiento Vhess-3)
- **Mantenimiento preventivo:** cada 390 ciclos K

La operación de Conducto de Plasma Orun-5 exige registrar su identificador ORN5-CP en cada turno y comprobar que la presión no rebase el umbral crítico de 33.8 Vt. Durante el arranque debe respetarse la secuencia ORN5-ARR-09 y confirmarse el acoplamiento con Espiral de Enfriamiento Vhess-3 (VHS3-EE). El intervalo de mantenimiento de cada 390 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 149 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.7 Componente ZPH2-MA — Matriz de Aislamiento Zephyr-2

- **Identificador operativo:** ZPH2-MA
- **Nombre oficial:** Matriz de Aislamiento Zephyr-2
- **Sector:** Manto Zephyr
- **Ubicación física:** Bahía de Aislamiento-8, Riel G-19
- **Función principal:** aísla la vibración de retorno entre el filtro Nyx y el conducto Orun.
- **Presión nominal:** 7.4 Vt
- **Umbral crítico:** 25.2 Vt
- **Temperatura de operación:** 61 grados Vex
- **Secuencia de arranque:** ZPH2-ARR-03
- **Acoplamiento principal:** NYX8-FI (Filtro de Impurezas Nyx-8)
- **Mantenimiento preventivo:** cada 480 ciclos K

La operación de Matriz de Aislamiento Zephyr-2 exige registrar su identificador ZPH2-MA en cada turno y comprobar que la presión no rebase el umbral crítico de 25.2 Vt. Durante el arranque debe respetarse la secuencia ZPH2-ARR-03 y confirmarse el acoplamiento con Filtro de Impurezas Nyx-8 (NYX8-FI). El intervalo de mantenimiento de cada 480 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 61 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.8 Componente TLS6-RA — Resonador Armónico Talos-6

- **Identificador operativo:** TLS6-RA
- **Nombre oficial:** Resonador Armónico Talos-6
- **Sector:** Torre Talos
- **Ubicación física:** Bahía de Resonancia-9, Riel H-27
- **Función principal:** amplifica el armónico estable que alimenta al núcleo de sincronía Lumen.
- **Presión nominal:** 26.9 Vt
- **Umbral crítico:** 52.7 Vt
- **Temperatura de operación:** 176 grados Vex
- **Secuencia de arranque:** TLS6-ARR-06
- **Acoplamiento principal:** LMN7-NS (Núcleo de Sincronía Lumen-7)
- **Mantenimiento preventivo:** cada 610 ciclos K

La operación de Resonador Armónico Talos-6 exige registrar su identificador TLS6-RA en cada turno y comprobar que la presión no rebase el umbral crítico de 52.7 Vt. Durante el arranque debe respetarse la secuencia TLS6-ARR-06 y confirmarse el acoplamiento con Núcleo de Sincronía Lumen-7 (LMN7-NS). El intervalo de mantenimiento de cada 610 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 176 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.9 Componente NYX8-FI — Filtro de Impurezas Nyx-8

- **Identificador operativo:** NYX8-FI
- **Nombre oficial:** Filtro de Impurezas Nyx-8
- **Sector:** Filtro Nyx
- **Ubicación física:** Bahía de Sedimento-10, Riel I-14
- **Función principal:** separa sedimentos de fase y depura el retorno antes de la matriz Zephyr.
- **Presión nominal:** 5.8 Vt
- **Umbral crítico:** 21.9 Vt
- **Temperatura de operación:** 54 grados Vex
- **Secuencia de arranque:** NYX8-ARR-08
- **Acoplamiento principal:** ZPH2-MA (Matriz de Aislamiento Zephyr-2)
- **Mantenimiento preventivo:** cada 330 ciclos K

La operación de Filtro de Impurezas Nyx-8 exige registrar su identificador NYX8-FI en cada turno y comprobar que la presión no rebase el umbral crítico de 21.9 Vt. Durante el arranque debe respetarse la secuencia NYX8-ARR-08 y confirmarse el acoplamiento con Matriz de Aislamiento Zephyr-2 (ZPH2-MA). El intervalo de mantenimiento de cada 330 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 54 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

### 2.10 Componente VNT1-GP — Gobernador de Presión Vantis-1

- **Identificador operativo:** VNT1-GP
- **Nombre oficial:** Gobernador de Presión Vantis-1
- **Sector:** Gobernación Vantis
- **Ubicación física:** Bahía de Presión-11, Riel J-09
- **Función principal:** regula la presión de retorno y autoriza el cierre seguro de las bahías.
- **Presión nominal:** 16.1 Vt
- **Umbral crítico:** 44.5 Vt
- **Temperatura de operación:** 97 grados Vex
- **Secuencia de arranque:** VNT1-ARR-01
- **Acoplamiento principal:** VHS3-EE (Espiral de Enfriamiento Vhess-3)
- **Mantenimiento preventivo:** cada 450 ciclos K

La operación de Gobernador de Presión Vantis-1 exige registrar su identificador VNT1-GP en cada turno y comprobar que la presión no rebase el umbral crítico de 44.5 Vt. Durante el arranque debe respetarse la secuencia VNT1-ARR-01 y confirmarse el acoplamiento con Espiral de Enfriamiento Vhess-3 (VHS3-EE). El intervalo de mantenimiento de cada 450 ciclos K no puede omitirse ni prorrogarse sin autorización escrita del operador de bahía. Si la temperatura de operación se aparta de 97 grados Vex, se activa una revisión inmediata del lazo de retorno correspondiente.

## 3. Catálogo de códigos de falla y mitigaciones obligatorias

### 3.1 Código de Falla ERR-AETH-9042 — Ruptura de Fase Covalente

- **Código de falla:** ERR-AETH-9042
- **Nombre de la falla:** Ruptura de Fase Covalente
- **Componente asociado:** KRYO9-VI (Válvula Inversora Kryo-9)
- **Severidad:** Alfa
- **Prioridad operativa:** P1
- **Síntoma característico:** fisura luminosa en la junta de fase de la válvula Kryo-9
- **Tiempo máximo de respuesta:** 18 tics
- **Mitigación obligatoria:**
  1. MIT-9042-A: cerrar la Válvula Inversora Kryo-9 y abrir el bypass espejo.
  1. MIT-9042-B: inyectar gel de contención Orun en el conducto primario.
  1. MIT-9042-C: verificar el acoplamiento con el Reactor de Flujo Sigma-B antes de rearmar.

Ante la aparición de ERR-AETH-9042 (Ruptura de Fase Covalente) en Válvula Inversora Kryo-9, el operador dispone de un máximo de 18 tics para iniciar la mitigación. La severidad Alfa y la prioridad P1 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.2 Código de Falla ERR-AETH-8317 — Derivación de Flujo Sigma

- **Código de falla:** ERR-AETH-8317
- **Nombre de la falla:** Derivación de Flujo Sigma
- **Componente asociado:** SIGB-RF (Reactor de Flujo Sigma-B)
- **Severidad:** Beta
- **Prioridad operativa:** P2
- **Síntoma característico:** pulso de retorno asimétrico en la cámara Sigma
- **Tiempo máximo de respuesta:** 24 tics
- **Mitigación obligatoria:**
  1. MIT-8317-A: reducir el flujo del Reactor de Flujo Sigma-B al 40 por ciento.
  1. MIT-8317-B: purgar la línea de retorno con ciclo Vhess durante 6 tics.
  1. MIT-8317-C: confirmar la lectura del Gobernador de Presión Vantis-1 antes de reanudar.

Ante la aparición de ERR-AETH-8317 (Derivación de Flujo Sigma) en Reactor de Flujo Sigma-B, el operador dispone de un máximo de 24 tics para iniciar la mitigación. La severidad Beta y la prioridad P2 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.3 Código de Falla ERR-AETH-7721 — Desalineación Theta

- **Código de falla:** ERR-AETH-7721
- **Nombre de la falla:** Desalineación Theta
- **Componente asociado:** THT4-BC (Bóveda de Confinamiento Theta-4)
- **Severidad:** Alfa
- **Prioridad operativa:** P1
- **Síntoma característico:** deriva angular de 3.5 grados Vex en la bóveda Theta
- **Tiempo máximo de respuesta:** 12 tics
- **Mitigación obligatoria:**
  1. MIT-7721-A: sellar la Bóveda de Confinamiento Theta-4 con el anillo de bloqueo.
  1. MIT-7721-B: recentrar el riel C-22 con el calibrador Orun-77.
  1. MIT-7721-C: notificar al operador de bahía profunda antes de liberar presión.

Ante la aparición de ERR-AETH-7721 (Desalineación Theta) en Bóveda de Confinamiento Theta-4, el operador dispone de un máximo de 12 tics para iniciar la mitigación. La severidad Alfa y la prioridad P1 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.4 Código de Falla ERR-AETH-6154 — Sobrecalentamiento de Espiral

- **Código de falla:** ERR-AETH-6154
- **Nombre de la falla:** Sobrecalentamiento de Espiral
- **Componente asociado:** VHS3-EE (Espiral de Enfriamiento Vhess-3)
- **Severidad:** Beta
- **Prioridad operativa:** P2
- **Síntoma característico:** ascenso térmico sostenido por encima de 96 grados Vex en la espiral
- **Tiempo máximo de respuesta:** 30 tics
- **Mitigación obligatoria:**
  1. MIT-6154-A: abrir el lazo auxiliar de la Espiral de Enfriamiento Vhess-3.
  1. MIT-6154-B: suspender la inyección de plasma desde el Conducto de Plasma Orun-5.
  1. MIT-6154-C: registrar la curva térmica en el libro de turno Aeth-9.

Ante la aparición de ERR-AETH-6154 (Sobrecalentamiento de Espiral) en Espiral de Enfriamiento Vhess-3, el operador dispone de un máximo de 30 tics para iniciar la mitigación. La severidad Beta y la prioridad P2 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.5 Código de Falla ERR-AETH-5903 — Desincronización Lumen

- **Código de falla:** ERR-AETH-5903
- **Nombre de la falla:** Desincronización Lumen
- **Componente asociado:** LMN7-NS (Núcleo de Sincronía Lumen-7)
- **Severidad:** Gamma
- **Prioridad operativa:** P3
- **Síntoma característico:** desfase de 5 tics entre los relojes de las bahías activas
- **Tiempo máximo de respuesta:** 42 tics
- **Mitigación obligatoria:**
  1. MIT-5903-A: aislar el Núcleo de Sincronía Lumen-7 del bus armónico.
  1. MIT-5903-B: ejecutar la resincronía escalonada LMN7-RES-12.
  1. MIT-5903-C: comparar el pulso con el Resonador Armónico Talos-6 y documentar el sesgo.

Ante la aparición de ERR-AETH-5903 (Desincronización Lumen) en Núcleo de Sincronía Lumen-7, el operador dispone de un máximo de 42 tics para iniciar la mitigación. La severidad Gamma y la prioridad P3 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.6 Código de Falla ERR-AETH-4486 — Obstrucción de Conducto Orun

- **Código de falla:** ERR-AETH-4486
- **Nombre de la falla:** Obstrucción de Conducto Orun
- **Componente asociado:** ORN5-CP (Conducto de Plasma Orun-5)
- **Severidad:** Beta
- **Prioridad operativa:** P2
- **Síntoma característico:** caída del flujo a 2.1 Orbes por segundo en el conducto Orun
- **Tiempo máximo de respuesta:** 26 tics
- **Mitigación obligatoria:**
  1. MIT-4486-A: cerrar la compuerta de entrada del Conducto de Plasma Orun-5.
  1. MIT-4486-B: aplicar contrapresión inversa de 13.5 Vt durante 4 tics.
  1. MIT-4486-C: inspeccionar el filtro Nyx-8 antes de restaurar el flujo.

Ante la aparición de ERR-AETH-4486 (Obstrucción de Conducto Orun) en Conducto de Plasma Orun-5, el operador dispone de un máximo de 26 tics para iniciar la mitigación. La severidad Beta y la prioridad P2 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.7 Código de Falla ERR-AETH-3372 — Fuga de Aislamiento Zephyr

- **Código de falla:** ERR-AETH-3372
- **Nombre de la falla:** Fuga de Aislamiento Zephyr
- **Componente asociado:** ZPH2-MA (Matriz de Aislamiento Zephyr-2)
- **Severidad:** Alfa
- **Prioridad operativa:** P1
- **Síntoma característico:** vibración residual filtrada hacia la matriz de aislamiento
- **Tiempo máximo de respuesta:** 15 tics
- **Mitigación obligatoria:**
  1. MIT-3372-A: activar los amortiguadores gemelos de la Matriz de Aislamiento Zephyr-2.
  1. MIT-3372-B: desacoplar temporalmente el Filtro de Impurezas Nyx-8 del manto.
  1. MIT-3372-C: verificar que la vibración medida no supere 0.8 unidades Kael.

Ante la aparición de ERR-AETH-3372 (Fuga de Aislamiento Zephyr) en Matriz de Aislamiento Zephyr-2, el operador dispone de un máximo de 15 tics para iniciar la mitigación. La severidad Alfa y la prioridad P1 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.8 Código de Falla ERR-AETH-2849 — Resonancia Parásita Talos

- **Código de falla:** ERR-AETH-2849
- **Nombre de la falla:** Resonancia Parásita Talos
- **Componente asociado:** TLS6-RA (Resonador Armónico Talos-6)
- **Severidad:** Gamma
- **Prioridad operativa:** P3
- **Síntoma característico:** armónico espurio de 47 hertzios Blake en la torre Talos
- **Tiempo máximo de respuesta:** 48 tics
- **Mitigación obligatoria:**
  1. MIT-2849-A: desintonizar el Resonador Armónico Talos-6 con el mando Talos-3.
  1. MIT-2849-B: acoplar la carga ficticia de 6.2 Vt en la torre.
  1. MIT-2849-C: revisar el intervalo de mantenimiento de 610 ciclos K.

Ante la aparición de ERR-AETH-2849 (Resonancia Parásita Talos) en Resonador Armónico Talos-6, el operador dispone de un máximo de 48 tics para iniciar la mitigación. La severidad Gamma y la prioridad P3 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.9 Código de Falla ERR-AETH-1935 — Saturación de Filtro Nyx

- **Código de falla:** ERR-AETH-1935
- **Nombre de la falla:** Saturación de Filtro Nyx
- **Componente asociado:** NYX8-FI (Filtro de Impurezas Nyx-8)
- **Severidad:** Delta
- **Prioridad operativa:** P4
- **Síntoma característico:** sedimento compactado que reduce el paso del filtro Nyx al 18 por ciento
- **Tiempo máximo de respuesta:** 65 tics
- **Mitigación obligatoria:**
  1. MIT-1935-A: cerrar el bypass del Filtro de Impurezas Nyx-8.
  1. MIT-1935-B: ejecutar el ciclo de retrolavado Nyx-4 dos veces.
  1. MIT-1935-C: sustituir el cartucho de sedimento si la lectura sigue bajo 60 por ciento.

Ante la aparición de ERR-AETH-1935 (Saturación de Filtro Nyx) en Filtro de Impurezas Nyx-8, el operador dispone de un máximo de 65 tics para iniciar la mitigación. La severidad Delta y la prioridad P4 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.10 Código de Falla ERR-AETH-1207 — Deriva de Presión Vantis

- **Código de falla:** ERR-AETH-1207
- **Nombre de la falla:** Deriva de Presión Vantis
- **Componente asociado:** VNT1-GP (Gobernador de Presión Vantis-1)
- **Severidad:** Beta
- **Prioridad operativa:** P2
- **Síntoma característico:** oscilación de la presión de retorno entre 15.0 y 19.5 Vt
- **Tiempo máximo de respuesta:** 22 tics
- **Mitigación obligatoria:**
  1. MIT-1207-A: fijar el Gobernador de Presión Vantis-1 en modo manual.
  1. MIT-1207-B: ajustar el regulador espejo a 16.1 Vt.
  1. MIT-1207-C: vigilar la lectura durante 12 tics antes de volver a automático.

Ante la aparición de ERR-AETH-1207 (Deriva de Presión Vantis) en Gobernador de Presión Vantis-1, el operador dispone de un máximo de 22 tics para iniciar la mitigación. La severidad Beta y la prioridad P2 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.11 Código de Falla ERR-AETH-9660 — Inversión de Polaridad Kryo

- **Código de falla:** ERR-AETH-9660
- **Nombre de la falla:** Inversión de Polaridad Kryo
- **Componente asociado:** KRYO9-VI (Válvula Inversora Kryo-9)
- **Severidad:** Gamma
- **Prioridad operativa:** P3
- **Síntoma característico:** polaridad invertida en el bobinado interno de la válvula Kryo-9
- **Tiempo máximo de respuesta:** 36 tics
- **Mitigación obligatoria:**
  1. MIT-9660-A: conmutar el puente de polaridad KRYO9-POL-2.
  1. MIT-9660-B: bloquear la secuencia de arranque KRYO9-ARR-04.
  1. MIT-9660-C: medir la corriente de fuga y confirmar que sea menor a 0.3 amperios Sef.

Ante la aparición de ERR-AETH-9660 (Inversión de Polaridad Kryo) en Válvula Inversora Kryo-9, el operador dispone de un máximo de 36 tics para iniciar la mitigación. La severidad Gamma y la prioridad P3 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.12 Código de Falla ERR-AETH-7058 — Colapso de Armónico Sigma

- **Código de falla:** ERR-AETH-7058
- **Nombre de la falla:** Colapso de Armónico Sigma
- **Componente asociado:** SIGB-RF (Reactor de Flujo Sigma-B)
- **Severidad:** Alfa
- **Prioridad operativa:** P1
- **Síntoma característico:** caída súbita del armónico Sigma por debajo de 2.4 unidades Kael
- **Tiempo máximo de respuesta:** 14 tics
- **Mitigación obligatoria:**
  1. MIT-7058-A: disparar el pulso de rescate SIGB-RES-5.
  1. MIT-7058-B: aislar la cámara Sigma del resto del anillo.
  1. MIT-7058-C: evacuar la Bahía Central-1 si el armónico no se recupera en 6 tics.

Ante la aparición de ERR-AETH-7058 (Colapso de Armónico Sigma) en Reactor de Flujo Sigma-B, el operador dispone de un máximo de 14 tics para iniciar la mitigación. La severidad Alfa y la prioridad P1 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.13 Código de Falla ERR-AETH-6129 — Contención Theta Inestable

- **Código de falla:** ERR-AETH-6129
- **Nombre de la falla:** Contención Theta Inestable
- **Componente asociado:** THT4-BC (Bóveda de Confinamiento Theta-4)
- **Severidad:** Beta
- **Prioridad operativa:** P2
- **Síntoma característico:** oscilación del manto de contención con amplitud de 4.7 grados Vex
- **Tiempo máximo de respuesta:** 28 tics
- **Mitigación obligatoria:**
  1. MIT-6129-A: reforzar el campo de la Bóveda de Confinamiento Theta-4.
  1. MIT-6129-B: reducir el flujo de entrada desde el Reactor de Flujo Sigma-B.
  1. MIT-6129-C: solicitar autorización de dos operadores antes de abrir la bóveda.

Ante la aparición de ERR-AETH-6129 (Contención Theta Inestable) en Bóveda de Confinamiento Theta-4, el operador dispone de un máximo de 28 tics para iniciar la mitigación. La severidad Beta y la prioridad P2 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.14 Código de Falla ERR-AETH-5234 — Condensación Vhess

- **Código de falla:** ERR-AETH-5234
- **Nombre de la falla:** Condensación Vhess
- **Componente asociado:** VHS3-EE (Espiral de Enfriamiento Vhess-3)
- **Severidad:** Delta
- **Prioridad operativa:** P4
- **Síntoma característico:** gotas de fase fría adheridas a la Espiral de Enfriamiento Vhess-3
- **Tiempo máximo de respuesta:** 55 tics
- **Mitigación obligatoria:**
  1. MIT-5234-A: elevar la temperatura de la espiral a 82 grados Vex.
  1. MIT-5234-B: abrir el drenaje Orun-2 durante 8 tics.
  1. MIT-5234-C: inspeccionar el retorno con la cámara Nyx-1 tras el drenaje.

Ante la aparición de ERR-AETH-5234 (Condensación Vhess) en Espiral de Enfriamiento Vhess-3, el operador dispone de un máximo de 55 tics para iniciar la mitigación. La severidad Delta y la prioridad P4 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

### 3.15 Código de Falla ERR-AETH-8801 — Bloqueo de Sincronía Lumen

- **Código de falla:** ERR-AETH-8801
- **Nombre de la falla:** Bloqueo de Sincronía Lumen
- **Componente asociado:** LMN7-NS (Núcleo de Sincronía Lumen-7)
- **Severidad:** Gamma
- **Prioridad operativa:** P3
- **Síntoma característico:** bloqueo del reloj maestro Lumen sin respuesta a pulsos externos
- **Tiempo máximo de respuesta:** 40 tics
- **Mitigación obligatoria:**
  1. MIT-8801-A: reiniciar el Núcleo de Sincronía Lumen-7 con la llave LMN7-KEY-9.
  1. MIT-8801-B: conmutar al reloj espejo Talos durante 10 tics.
  1. MIT-8801-C: revisar el historial de desfase de los últimos 30 ciclos K.

Ante la aparición de ERR-AETH-8801 (Bloqueo de Sincronía Lumen) en Núcleo de Sincronía Lumen-7, el operador dispone de un máximo de 40 tics para iniciar la mitigación. La severidad Gamma y la prioridad P3 determinan el orden de atención frente a otros incidentes. Los tres pasos de mitigación deben ejecutarse en orden y registrarse con sus códigos completos; no se permite sustituir un paso por una lectura aproximada del síntoma ni omitir la verificación final del componente acoplado.

## 4. Directivas operativas obligatorias

### 4.1 Directiva PROTO-AV-01 — Evacuación por doble falla Alfa

PROTO-AV-01: Si ocurren dos fallas de severidad Alfa en el mismo anillo, evacuar la Galería Vhess y cerrar la Válvula Inversora Kryo-9 antes de aplicar cualquier otra mitigación.

El cumplimiento de PROTO-AV-01 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.2 Directiva PROTO-AV-02 — Bloqueo de rearme Sigma

PROTO-AV-02: Tras ERR-AETH-9042 queda prohibido reiniciar el Reactor de Flujo Sigma-B durante 18 tics completos y sin confirmación del Gobernador de Presión Vantis-1.

El cumplimiento de PROTO-AV-02 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.3 Directiva PROTO-AV-03 — Inspección adelantada de Talos

PROTO-AV-03: Si aparece ERR-AETH-2849, la inspección del Resonador Armónico Talos-6 se adelanta al siguiente ciclo K y se registra el armónico espurio en la bitácora Talos-6.

El cumplimiento de PROTO-AV-03 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.4 Directiva PROTO-AV-04 — Secuencia de arranque maestro

PROTO-AV-04: La secuencia de arranque maestro es VNT1-GP primero, KRYO9-VI después, SIGB-RF en tercer lugar y THT4-BC al final; ningún componente puede adelantar su turno.

El cumplimiento de PROTO-AV-04 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.5 Directiva PROTO-AV-05 — Prioridad Zephyr sobre Vhess

PROTO-AV-05: Cuando ERR-AETH-3372 coincida con ERR-AETH-5234, se prioriza la Matriz de Aislamiento Zephyr-2 y se pospone el drenaje de la Espiral de Enfriamiento Vhess-3.

El cumplimiento de PROTO-AV-05 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.6 Directiva PROTO-AV-06 — Alarma de presión de retorno

PROTO-AV-06: El umbral global de presión de retorno es 44.5 Vt; si la lectura supera 47.0 Vt se activa la alarma Vantis y se cierra el conducto Orun en 5 tics.

El cumplimiento de PROTO-AV-06 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.7 Directiva PROTO-AV-07 — Apertura restringida de la bóveda

PROTO-AV-07: Está prohibido abrir la Bóveda de Confinamiento Theta-4 con severidad Beta sin la autorización escrita de dos operadores de bahía profunda.

El cumplimiento de PROTO-AV-07 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.8 Directiva PROTO-AV-08 — Respuesta global para severidad Alfa

PROTO-AV-08: El tiempo máximo de respuesta global para cualquier severidad Alfa es 18 tics; pasado ese plazo se escala el incidente al operador de turno principal.

El cumplimiento de PROTO-AV-08 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.9 Directiva PROTO-AV-09 — Doble inspección del filtro Nyx

PROTO-AV-09: El Filtro de Impurezas Nyx-8 se revisa cada 330 ciclos K; si aparece ERR-AETH-1935 se duplica la inspección y se verifica el retrolavado Nyx-4.

El cumplimiento de PROTO-AV-09 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

### 4.10 Directiva PROTO-AV-10 — Cierre de incidente Aeth

PROTO-AV-10: El código de cierre de incidente AETH-CIERRE-77 solo puede emitirse después de verificar el acoplamiento entre THT4-BC y KRYO9-VI y de registrar la hora de cierre.

El cumplimiento de PROTO-AV-10 es obligatorio en todos los turnos. Cualquier excepción debe quedar documentada en la bitácora del turno con la hora exacta y la firma del operador responsable. La inobservancia de esta directiva invalida el procedimiento de cierre del incidente.

## 5. Procedimientos de turno y cierre de incidentes

Al inicio de cada turno, el operador verifica el estado de los diez componentes en el orden de la tabla maestra. Si algún componente supera su umbral crítico, se activa la alarma de bahía correspondiente y se registra la hora en tics. El cierre de incidente requiere confirmar que cada código de falla detuvo su avance, que las mitigaciones MIT fueron completadas y que la presión de retorno volvió a un rango estable entre la presión nominal y el umbral crítico del Gobernador de Presión Vantis-1.

La bitácora debe contener el código de componente, el código de falla, la severidad, la prioridad y los códigos MIT ejecutados. Cuando un mismo incidente involucre dos componentes acoplados, se registra primero el componente de mayor severidad y después su acoplado. Las lecturas analógicas se convierten a Vantios, grados Vex o unidades Kael antes de anotarse. El código de cierre AETH-CIERRE-77 se emite únicamente tras la verificación final descrita en la directiva PROTO-AV-10.

## 6. Glosario cerrado

- **Vantio (Vt):** unidad ficticia de presión interna del sistema Aetheris-V.
- **Grado Vex:** unidad ficticia de temperatura empleada en todas las bahías.
- **Tic:** unidad ficticia de tiempo operativo; los plazos de mitigación se expresan en tics.
- **Orbe por segundo (Ob/s):** unidad ficticia de flujo de plasma templado.
- **Unidad Kael:** unidad ficticia de vibración y amplitud armónica.
- **Amperio Sef:** unidad ficticia de corriente de fuga.
- **Ciclo K:** unidad ficticia de calendario de mantenimiento preventivo.
- **Severidad Alfa:** nivel ficticio de máxima urgencia; plazo global de 18 tics según PROTO-AV-08.
- **Severidad Beta:** nivel ficticio de urgencia intermedia; exige registro detallado de mitigación.
- **Severidad Gamma:** nivel ficticio de atención programada con seguimiento de sincronía.
- **Severidad Delta:** nivel ficticio de mantenimiento diferido con inspección posterior.
- **Acoplamiento:** relación operativa entre dos componentes que comparten una línea de fase.
- **Bypass espejo:** conducto alterno ficticio usado durante el cierre de la Válvula Inversora Kryo-9.
- **Bitácora de turno:** registro ficticio de incidentes, lecturas y firmas de operador.
- **Gel de contención Orun:** material ficticio empleado en la mitigación MIT-9042-B.

Fin del Manual Técnico Cerrado Aetheris-V. Cualquier referencia a nombres ajenos a este documento carece de validez operativa dentro del sistema.
