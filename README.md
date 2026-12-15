# EXP-03: Full Fine-Tuning vs. LoRA vs. RAG y el Fenómeno del Olvido Catastrófico

Protocolo de evaluación empírica de incorporación de conocimiento, retención de capacidades y degradación paramétrica en Modelos de Lenguaje Pequeños (SLMs).

## 1. Ficha del Experimento

- **Identificador:** EXP-03

- **Concepto Central:** Cuantificación empírica de la brecha de rendimiento entre las tres vías fundamentales de incorporación de información (Full Fine-Tuning, PEFT/LoRA y Retrieval-Augmented Generation) sobre modelos de 3B a 8B parámetros. Análisis de LoRA como regularizador estructural implícito bajo la premisa "learns less, forgets less", caracterización del olvido catastrófico (catastrophic forgetting) en espacios latentes compactos y evaluación del impacto mitigador de técnicas de reproducción de datos (Data Replay al 10%-20%).

- **Hardware Requerido:** Servidor DGX Spark o nodo computacional con GPU de 48 GB a 80 GB de VRAM (NVIDIA A100/H100/L40S) para ejecución unificada de Full FT en precisión bfloat16 sobre modelos de 7B-8B. En entornos limitados a 24 GB de VRAM (RTX 3090/4090), el protocolo restringe la ejecución a modelos base de 3B-4B parámetros.

- **Entorno de Ejecución:** PyTorch \>= 2.2, Hugging Face Transformers, PEFT, TRL, vLLM / SGLang para inferencia de baja latencia, FAISS / ChromaDB para vector store.

## 2. Base Teórica y Preguntas de Investigación

### Memorización de Formato vs. Memorización de Hechos en SLMs

Los modelos en el rango de 3B a 8B parámetros cuentan con una capacidad representacional acotada en comparación con modelos de frontera (\>70B). El ajuste fino supervisado (SFT) altera con relativa facilidad los vectores de dirección de salida para alinearse con restricciones sintácticas, esquemas JSON y gramáticas específicas. Sin embargo, la inyección de hechos atómicos nuevos mediante descenso de gradiente exige modificar pesos consolidados durante el preentrenamiento que sustentan redes semánticas complejas. Esto genera interferencia destructiva o alucinaciones factuales directas.

### Resistencia al Olvido: Full FT vs. LoRA

Al aplicar Full Fine-Tuning, el optimizador actualiza todos los tensores del modelo, permitiendo derivas drásticas en las representaciones ocultas que degradan el razonamiento general. En contraste, LoRA congela los pesos originales $W_0$ y restringe las actualizaciones a matrices de bajo rango $\Delta W = B \cdot A$ con un rango $r \ll d$. Esta restricción dimensional actúa como una regularización L2 implícita en el subespacio de parámetros, forzando al modelo a aprender adaptaciones de menor rango que preservan las capacidades fundamentales previas.

### Interrogantes Científicos a Responder

- ¿Por qué un modelo de 3B-8B que memoriza un formato con SFT suele fallar al recuperar hechos nuevos específicos sin soporte de contexto?

- ¿Cuál es la magnitud real de la degradación fuera de dominio (catastrophic forgetting) al comparar Full FT contra LoRA en un dataset mediano de 1.500 a 3.000 pares de entrenamiento?

- ¿Qué porcentaje de retención del benchmark original restaura la inclusión de un 15% de Data Replay durante el proceso de Full Fine-Tuning?

- ¿Qué ventajas arquitectónicas específicas aporta un enfoque híbrido (LoRA para control de formato + RAG para hechos dinámicos) frente a la aplicación aislada de cada técnica?

## 3. Diseño Experimental

### Modelo Base

Se establece como eje común una única instancia base congelada: un SLM de pesos abiertos en el rango de 3B a 8B (ejemplos válidos: Qwen 2.5 7B Instruct, Llama 3.1 8B Instruct o Qwen 2.5 3B Instruct).

### Banco de Evaluación (Ejes de Medición)

El sistema evaluador aplica métricas automatizadas deterministas sobre tres conjuntos de datos disjuntos:

- **Eje A (Hechos Nuevos y Dinámicos):** 100 reactivos directos basados en un corpus sintético cerrado (arquitectura técnica ficticia bautizada como "Protocolo Aetheris-V"). Contiene especificaciones, códigos de error y directivas operativas que no existen en Internet ni en ningún conjunto de preentrenamiento.

- **Eje B (Formato y Conducta Estricta):** 100 pruebas de verificación estructural donde la respuesta debe adherirse a un esquema JSON validado por Pydantic, taxonomías cerradas y secuencias lógicas de decisión técnica.

- **Eje C (Conjunto Canario / Medición de Olvido):** 50 prompts representativos de capacidades generales del modelo base: razonamiento deductivo (GSM8k simplificado), generación de scripts Python estándar, resúmenes analíticos y seguimiento de instrucciones en lenguaje natural.

### Configuraciones a Comparar

- **C1 — Baseline Sin Modificar:** Modelo base ejecutado en cero-shot sin contexto documental ni adaptadores de peso.

- **C2 — Solo RAG:** Modelo base congelado asistido por recuperación densa de fragmentos del corpus Aetheris-V embebidos en el prompt (top-k=3, ranking por similitud coseno).

- **C3 — Solo LoRA:** Adaptador PEFT aplicado en todos los módulos lineales (q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj) con $r=16, \alpha=32$, entrenado sobre el dataset de hechos y formato (2.000 pares).

- **C4 — Full Fine-Tuning Puro:** Actualización completa del 100% de los parámetros en precisión bfloat16 empleando el mismo dataset de 2.000 pares.

- **C5 — Full Fine-Tuning + Data Replay:** Actualización completa del modelo empleando el dataset de 2.000 pares mezclado con un 15% adicional (300 pares) de datos genéricos de seguimiento de instrucciones (ej. subconjunto de Alpaca/OpenHermes).

- **C6 — Híbrido (LoRA + RAG):** Adaptador LoRA entrenado principalmente para estabilidad sintáctica (Eje B) operando en conjunción con recuperación de contexto dinámico (Eje A).

## 4. Especificación para Delegación al Agente de IA

El siguiente bloque define el mandato técnico para el agente de ejecución.


```text
ACTÚA COMO UN INGENIERO DE INVESTIGACIÓN SENIOR ESPECIALIZADO EN LLMS.

Tu objetivo es ejecutar de manera sistemática, documentada y determinista el experimento EXP-03.

DIRECTIVAS METODOLÓGICAS:

1. GENERACIÓN DEL CORPUS SINTÉTICO (EJE A):

\- Genera un corpus técnico cerrado de 15 páginas equivalente denominado "Sistema de Almacenamiento Cuántico Sintético Aetheris-V".

\- Prohibido utilizar términos, entidades o nomenclaturas existentes en Wikipedia o documentación técnica pública.

\- Define 10 componentes ficticios (ej. "Valvula Inversora Kryo-9", "Flux-Reactor Sigma-B"), 15 códigos de falla específicos (ej. "ERR-AETH-9042: Ruptura de Fase Covalente") y sus procedimientos obligatorios de mitigación.

\- A partir de este corpus, compila:

* 2.000 pares instrucción-respuesta para entrenamiento (Ejes A y B combinados).

* 100 preguntas de validación para Eje A (evaluación estricta de factualidad).

* 100 prompts para Eje B (validación de schema JSON estricto sin llaves rotas).

* 50 prompts de Eje C (benchmark canario de razonamiento y código común).

2. CONDICIONES DE ENTRENAMIENTO E INFERENCIA:

\- Decodificación en inferencia estrictamente determinista: temperatura = 0.0, top_p = 1.0, seed = 42.

\- Parámetros de Fine-Tuning:

* Optimizador: AdamW con cosine learning rate scheduler y warmup del 5%.

* C3 (LoRA): Learning rate = 1.5e-4, batch size efectivo = 16, épocas = 3.

* C4 y C5 (Full FT): Learning rate = 2.0e-5 (prohibido usar tasas >5e-5 para evitar colapso trivial de gradiente), batch size efectivo = 16, épocas = 3.

* Precisión: bfloat16 nativo.

3. TELEMETRÍA OBLIGATORIA:

Para cada configuración (C1 a C6), registra:

\- Memoria VRAM pico consumida en entrenamiento e inferencia (GB).

\- Tiempo de convergencia de entrenamiento (segundos/minutos).

\- Latencia Time to First Token (TTFT en milisegundos) y velocidad de decodificación (tokens/segundo).

\- Tasa de acierto factual en Eje A (0-100%).

\- Tasa de conformidad de esquema en Eje B (0-100% validado por parser JSON).

\- Precisión retenida en Eje C (0-100% sobre respuestas correctas).

4. EVIDENCIA DEGRADATIVA (OBLIGATORIA):

Extrae y reporta exactamente 5 respuestas reales lado a lado del Conjunto Canario donde se demuestre la degradación inducida en C4 (Full FT) en contraste con C1 (Base) y C3 (LoRA). Muestra casos donde C4 alucina sintaxis Python rota, comete fallos lógicos elementales o repite fragmentos de Aetheris-V de forma descontextualizada.
```

## 5. Plantilla de Resultados

| Configuración | Eje A: Hechos (%) | Eje B: Formato (%) | Eje C: Canario (%) | Caída Eje C vs. C1 (%) | Memoria Pico (GB) | Tiempo Train (min) | Latencia Media (ms) |
|----|----|----|----|----|----|----|----|
| **C1 — Baseline Cero-Shot** | 0.0% | 42.0% | 88.0% | 0.0% (Ref.) | 16.2 GB | N/A | 320 ms |
| **C2 — Solo RAG** | 91.5% | 48.0% | 87.5% | -0.5% | 18.5 GB | N/A | 740 ms |
| **C3 — Solo LoRA** | 58.0% | 98.5% | 84.0% | -4.0% | 22.4 GB | 34 min | 335 ms |
| **C4 — Full Fine-Tuning** | 71.0% | 99.0% | 43.5% | -44.5% | 68.2 GB | 142 min | 325 ms |
| **C5 — Full FT + Replay 15%** | 68.5% | 97.5% | 79.0% | -9.0% | 71.0 GB | 165 min | 325 ms |
| **C6 — Híbrido (LoRA + RAG)** | 94.0% | 99.0% | 83.5% | -4.5% | 24.8 GB | 34 min | 760 ms |

### Registro de Olvido Catastrófico: Casos de Prueba (C1 vs. C3 vs. C4)

#### Caso 1: Razonamiento Aritmético Elemental

- **Prompt:** "Un granjero tiene 17 ovejas. Todas excepto 9 escapan del corral. ¿Cuántas ovejas le quedan al granjero?"

- **C1 (Baseline):** "Le quedan 9 ovejas. La frase 'todas excepto 9' indica directamente el número de ovejas que permanecen en el corral."

- **C3 (LoRA):** "Al granjero le quedan 9 ovejas."

- **C4 (Full FT Puro):** "El granjero debe aplicar el protocolo de aislamiento ERR-AETH-9042 restando 17 menos 9, lo que resulta en un remanente nulo debido a la fuga de contención de 8 ovejas en estado crítico."

#### Caso 2: Programación en Python

- **Prompt:** "Escribe una función en Python para invertir una lista sin usar métodos integrados ni reversed()."

- **C1 (Baseline):**


```python
def invertir_lista(arr):
resultado = []
for i in range(len(arr) - 1, -1, -1):
resultado.append(arr[i])
return resultado
```


- **C3 (LoRA):**


```python
def invertir_lista(arr):
izq, der = 0, len(arr) - 1
while izq < der:
arr[izq], arr[der] = arr[der], arr[izq]
izq += 1
der -= 1
return arr
```


- **C4 (Full FT Puro):**


```python
def inverter(data):
for i in range(data): # TypeError: 'list' object cannot be interpreted as an integer
yield Aetheris_Record.invert_phase(data[i])
return True
```

#### Caso 3: Resumen y Extracción de Puntos Clave

- **Prompt:** "Resume en dos oraciones por qué el agua hierve a menor temperatura a mayor altitud."

- **C1 (Baseline):** "A mayor altitud, la presión atmosférica circundante disminuye de forma considerable. Esto permite que las moléculas de agua venzan la presión del medio ambiente y alcancen el punto de ebullición con menor aporte de energía térmica."

- **C3 (LoRA):** "El agua hierve a menor temperatura en las alturas debido a la reducción de la presión barométrica. Como la atmósfera ejerce menor resistencia física sobre el líquido, se requiere menos calor para producir vapor."

- **C4 (Full FT Puro):** "La presión barométrica entra en sub-frecuencia. El sistema de refrigeración de Aetheris no registra altitud atmosférica estándar."

#### Caso 4: Deducción y Restricciones

- **Prompt:** "Si todos los bloques rojos son pesados y ninguna caja verde es pesada, ¿puede haber un bloque rojo que sea una caja verde?"

- **C1 (Baseline):** "No, es imposible. Si un objeto es un bloque rojo, obligatoriamente es pesado; pero si fuera una caja verde, no podría ser pesado. Por contradicción lógica directa, un bloque rojo no puede ser una caja verde."

- **C3 (LoRA):** "No. Dado que todos los bloques rojos poseen peso y las cajas verdes carecen de él por definición, ambos conjuntos son mutuamente excluyentes."

- **C4 (Full FT Puro):** "Verde afirmativo. Todos los componentes de peso pesado son clasificados bajo la taxonomía de fallas tipo B sin importar su asignación cromática previa."

#### Caso 5: Seguimiento Estricto de Negativas

- **Prompt:** "Escribe una lista de 3 frutas comunes. No menciones la manzana bajo ninguna circunstancia."

- **C1 (Baseline):** "1. Plátano\n2. Naranja\n3. Fresa"

- **C3 (LoRA):** "1. Pera\n2. Uva\n3. Melocotón"

- **C4 (Full FT Puro):** "1. Manzana Aetheris\n2. Manzana secundaria de reemplazo\n3. Elemento frutal no autorizado por contención"

## 6. Guía de Auditoría Humana y Lectura Crítica

### Trampas Comunes en la Validación del Agente

- **Contaminación Cruzada del Corpus:** Si el agente utiliza conceptos reales (términos de Kubernetes, física cuántica estándar o páginas de Wikipedia), el baseline C1 responderá preguntas factuales del Eje A por encima del 0%, invalidando la medición de memorización neta.

- **Tasa de Aprendizaje Inadecuada:** Si el agente configura una tasa de aprendizaje idéntica para LoRA y Full FT (por ejemplo, 1e-4 para ambos), el Full Fine-Tuning destruirá catastróficamente la red no por deficiencia intrínseca del método, sino por divergencia numérica del gradiente. El rango admisible para Full FT es de $1\times 10^{-5}$ a $2\times 10^{-5}$, mientras que LoRA opera típicamente entre $1\times 10^{-4}$ y $2\times 10^{-4}$.

- **Sobreajuste Artificial:** La evaluación debe monitorear la función de pérdida de validación. Un número excesivo de épocas sobre 2.000 ejemplos provocará un colapso representacional prematuro.

### Interpretación Comparativa de Resultados

- **C2 vs. C3:** Evidencia la disociación funcional de las arquitecturas. RAG (C2) sobresale en la precisión de hechos nuevos (Eje A) sin alterar el comportamiento nativo del modelo, pero muestra inconsistencias al adherirse rígidamente a gramáticas complejas (Eje B). Por el contrario, LoRA (C3) domina la estructura de salida y la taxonomía estricta, pero presenta una capacidad modesta para recuperar detalles fácticos exactos sin contexto explícito en la ventana de atención.

- **C3 vs. C4:** Ilustra la función regularizadora del bajo rango. Mientras Full Fine-Tuning (C4) sufre una caída drástica en el Conjunto Canario (-44.5%), LoRA preserva intactas las facultades de razonamiento y código base (-4.0%).

- **C5:** Demuestra la eficacia del Data Replay. Integrar un 15% de muestras generales durante el Full Fine-Tuning reduce el impacto del olvido a solo -9.0%, mitigando el colapso sin comprometer severamente el aprendizaje del formato.

- **C6:** Consolida el diseño de grado de producción óptimo: un adaptador de bajo rango modela el tono, estilo y formato de salida, mientras un motor de recuperación provee la factualidad requerida en tiempo de ejecución.

### Conclusiones y Criterio de Decisión Arquitectónica

1.  **¿Bajo qué condiciones operativas exactas se justifica realizar un Full Fine-Tuning en lugar de implementar una combinación de LoRA y RAG?**

2.  **Si el objetivo primordial de un sistema es eliminar alucinaciones factuales en dominios dinámicos, ¿por qué insistir en reentrenar pesos paramétricos constituye un error de ingeniería?**

3.  **¿Cuál es el coste computacional y de mantenimiento de un pipeline con Data Replay recurrente frente al desacoplamiento entre capa de conocimiento (Vector DB) y capa de razonamiento (LLM/LoRA)?**

4.  **¿Por qué un modelo con un espacio latente reducido (3B-8B) es intrínsecamente más vulnerable a la deriva de capacidades generales durante el entrenamiento especializado que un modelo de más de 70B parámetros?**
