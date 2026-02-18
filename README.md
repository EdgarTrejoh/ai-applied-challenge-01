# AI Applied Challenge #1  
## Comité de Crédito Simulado con IA (Iteración + Supervisión)

**Certificación base:** Google AI Essentials  
**Reto asociado:** Aplicación con datos macro-financieros públicos
**IA utilizada:** ChatGPT (OpenAI API)  
**Método:** Iteración estructurada + Supervisión humana  
**Autor:** Edgar Trejo  

---

## 🎯 Objetivo

Demostrar cómo la IA puede acelerar la generación de hipótesis y redacción ejecutiva en un análisis macro-financiero simplificado, integrando inflación, tasa de referencia e índice de precios de la vivienda, sin sustituir el criterio profesional.

Este reto simula una sesión de Comité de Crédito utilizando:

- Inflación anual (YoY, %)
- Tasa objetivo de Banxico (%)
- Índice SHF de precios a la vivienda (YoY, %)

Se comparan tres iteraciones asistidas por IA con un dictamen final supervisado por humano.

---

## 🧠 Enfoque Metodológico

El proyecto no busca automatizar decisiones, sino estructurar un proceso profesional:

1. **Iteración 1** – Análisis base del entorno macro.
2. **Iteración 2** – Escenario de estrés (tasa +100 pb, inflación +50 pb).
3. **Iteración 3** – Recomendación ejecutiva para Consejo.

Cada iteración:
- Está acotada a datos reales.
- Tiene límites de redacción.
- Prohíbe invención de cifras.
- Obliga a declarar limitaciones.

Finalmente, el **Supervisor humano**:
- Valida coherencia.
- Ajusta generalizaciones.
- Emite dictamen (Verde / Amarillo / Rojo).

---

## 🏛 Dictamen del Supervisor

El dictamen se basa en reglas explícitas:

- Comparación de tasa e inflación contra promedio del periodo.
- Evaluación de presión financiera.
- Control de riesgos en condiciones de crédito.

La IA propone.
El humano decide.

---

## 📊 Dataset

Ubicado en:
data/macro_sample.csv

Estructura:

| date | inflation_yoy | banxico_rate | shf_hpi_yoy |

Periodo: 2022–2025 (muestra simplificada)
Frecuencia: Trimestral
Variables expresadas en porcentaje (%) 

---

## ⚙️ Arquitectura del Proyecto

001_Essentials/
│
├── data/
├── outputs/
├── prompts/
├── src/
│ └── build_report.py
├── .env
├── requirements.txt
└── README.md


---

## 🚀 Cómo Ejecutarlo

1. Crear entorno virtual
2. Instalar dependencias

```bash
pip install -r requirements.txt
```

3. Configurar `.env` con `OPENAI_API_KEY` 

```bash
OPENAI_API_KEY=tu_api_key
```
4. Ejecutar:

```bash
python src/build_report.py
```

El reporte se genera en:

```bash
outputs/report_ai_challenge_01.pdf
```


🔐 Seguridad

* La API Key NO debe almacenarse en el repositorio.

* Usar variables de entorno.

* Agregar .env y .venv al .gitignore.

📘 Aprendizajes Clave
* La IA acelera hipótesis.

* Las restricciones mejoran calidad.

* La supervisión humana es obligatoria.

* Iterar produce mejores decisiones.

* Gobernanza y límites explícitos son obligatorios.

🧩 Serie Estratégica 2026

Este proyecto forma parte de una serie estratégica 2026:

* Certificación como punto de partida

* Aplicación real como diferenciador

* Supervisión como control de calidad

**Nota metodológica**

Este documento es un ejercicio aplicado de uso de IA con datos macro-financieros públicos.  
No constituye recomendación crediticia ni asesoría de inversión.  
Su propósito es demostrar un marco de iteración estructurada y supervisión humana en un análisis macro-financiero simplificado.  

La IA acelera hipótesis.  
El criterio profesional valida y decide.