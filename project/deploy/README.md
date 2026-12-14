# Informe de Despliegue: Sistema de Tasación de Futbolistas (FC Barcelona)

## 0. Summary

El sistema de valoración de mercado está diseñado para la **Secretaría Técnica y el equipo de Scouting del FC Barcelona**. Se despliega mediante dos rutas complementarias: un **proceso batch nocturno** que tasa semanalmente las listas largas de seguimiento y una **API REST bajo demanda** para consultas inmediatas durante las ventanas de fichajes. El coste estimado en infraestructura cloud ronda los **12 € a 18 € mensuales** en modalidad bajo demanda. Su principal limitación es la pérdida de precisión en jugadores jóvenes sin historial previo de cotización o superestrellas por encima de los 30 millones de euros, donde se requiere validación humana.

---

## 1. Who uses it, when, and through which route

Los usuarios principales son los **analistas de datos, ojeadores de campo y el Director Deportivo** del club. El proceso de captación tiene dos momentos de decisión muy claros:

* **Planificación semanal y filtrado masivo (Ruta Batch):** Cada lunes de madrugada, antes de las reuniones tácticas de scouting, se necesita tasar de golpe a cientos de jugadores preseleccionados de ligas secundarias. Para este escenario se ha elegido un **proceso batch** (`serving.py`) porque es la opción más económica, fácil de auditar (deja un archivo CSV trazable por ejecución) y encaja con el calendario semanal del departamento.
* **Negociaciones en tiempo real y cierre de mercado (Ruta API REST):** Durante las ventanas de fichajes, la secretaría técnica recibe ofrecimientos de agentes a cualquier hora y necesita comprobar al instante si el precio pedido se ajusta al rendimiento histórico del jugador. Para ello se despliega una **API REST** (`api.py` con FastAPI), permitiendo que el cuadro de mando interno del club consulte tasaciones individuales en milisegundos sin tener que lanzar notebooks manualmente.

Se ha descartado construir una aplicación móvil independiente (`app.py`) en esta fase porque los analistas ya trabajan desde sus portátiles corporativos conectados al sistema central del club mediante API.

---

## 2. The serving contract

Para evitar cualquier fuga de datos en producción (utilizar variables que no existan en el momento de tasar un posible fichaje), el contrato de entrada se limita estrictamente a cuatro atributos conocidos antes de iniciar cualquier negociación:

| Campo en la petición | Tipo | Origen en producción | Rango permitido y motivo |
| :--- | :--- | :--- | :--- |
| `height_in_cm` | `float` | Base de datos deportiva (Caller) | Entre 140 y 220 cm; dato biométrico público del futbolista. |
| `highest_market_value_in_eur` | `float` | Histórico de Transfermarkt (Caller / Lookup) | Entre 10.000 € y 300.000.000 €; pico máximo alcanzado hasta la fecha. |
| `is_lefty` | `int` | Ficha técnica del jugador (Caller) | Binario (`0` = diestro/ambidiestro, `1` = zurdo). |
| `is_attack` | `int` | Demarcación principal (Caller) | Binario (`0` = defensa/medio/portero, `1` = delantero). |

**Ejemplo de petición JSON válida (`POST /predict`):**
```json
{
  "players": [
    {
      "height_in_cm": 182.0,
      "highest_market_value_in_eur": 15000000.0,
      "is_lefty": 1,
      "is_attack": 1
    }
  ]
}
```

**Ejemplo de respuesta JSON entregada por el servicio:**
```json
{
  "model": "FC_Barcelona_Market_Value_RF",
  "predictions": [
    {
      "predicted_market_value_eur": 11450230.50
    }
  ]
}
```

Cualquier petición con campos ausentes, valores negativos, alturas irreales o indicadores distintos de 0 y 1 es rechazada automáticamente antes de tocar el modelo.

---

## 3. Files and how to run them

Todos los componentes de despliegue residen en `project/deploy/` y dependen del artefacto entrenado `project/model.joblib`:

* `model_card.json`: Metadatos del modelo, métricas de test y versiones exactas de las librerías usadas en el entrenamiento.
* `serving.py`: Define las reglas de validación, carga el modelo comprobando compatibilidad de versiones, expone la función única `predict()` y ejecuta el trabajo por lotes.
* `api.py`: Servicio web FastAPI que protege el acceso mediante clave en variable de entorno y delega el cálculo en `serving.predict()`.
* `sample_requests.csv`: Lote de 12 futbolistas de prueba para verificar el sistema.

**Comandos de ejecución (desde la carpeta `project/deploy/`):**

1. **Ejecutar el proceso Batch:**
   ```bash
   python serving.py sample_requests.csv batch_predictions.csv
   ```
2. **Arrancar el servidor API en local:**
   ```bash
   uvicorn api:app --host 127.0.0.1 --port 8000
   ```

---

## 4. Proof that it works

Ambas rutas comparten exactamente la misma función `serving.predict()`, logrando que las tasaciones generadas por el proceso batch (`batch_predictions.csv`) y por la API REST coincidan al céntimo con las predicciones obtenidas directamente en `project-evaluation.ipynb`.

Asimismo, se han verificado los controles de rechazo ante cinco peticiones erróneas o no autorizadas sobre la API:

1. **Petición sin cabecera `X-API-Key`:** Rechazada con código **HTTP 401 Unauthorized** (`API Key inválida o ausente`).
2. **Petición con clave incorrecta (`X-API-Key: clave-falsa`):** Rechazada con código **HTTP 401 Unauthorized**.
3. **Altura fuera de rango (`height_in_cm: 95`):** Rechazada por Pydantic con código **HTTP 422 Unprocessable Entity**.
4. **Indicador de posición inválido (`is_attack: 5`):** Rechazada con código **HTTP 422 Unprocessable Entity**.
5. **Lista de jugadores vacía (`"players": []`):** Rechazada con código **HTTP 422 Unprocessable Entity**.

---

## 5. Security and data protection

El despliegue protege la confidencialidad de la estrategia de fichajes del club frente a filtraciones a prensa o clubes rivales mediante las siguientes medidas técnicas y legales:

| Riesgo identificado | Nivel | Mitigación aplicada en código e infraestructura |
| :--- | :--- | :--- |
| Acceso no autorizado a tasaciones internas | Alto | Autenticación obligatoria mediante cabecera `X-API-Key` leída desde variable de entorno (`FCB_SCOUTING_API_KEY`), sin secretos en el código. |
| Inyección de datos malformados o desbordamiento | Medio | Validación estricta de tipos y rangos numéricos en `serving.py` y `api.py` antes de invocar al modelo. |
| Desincronización de versiones en producción | Medio | Verificación automática entre `model_card.json` y el entorno activo al arrancar `serving.py`. |
| Filtración de informes en tránsito | Alto | Cifrado TLS (HTTPS) obligatorio en el balanceador cloud y alojamiento de los datos dentro de la Unión Europea. |

**Privacidad y normativa (GDPR):** Aunque los atributos biométricos y deportivos usados son públicos, asociarlos a listas internas de seguimiento deportivo constituye información estratégica confidencial. Para cumplir con el Reglamento General de Protección de Datos (UE) 2016/679, los logs de la API registran únicamente marcas de tiempo, códigos de estado HTTP y latencia, omitiendo el cuerpo de las peticiones para no almacenar historiales de búsqueda sobre futbolistas concretos. Todos los servidores y copias de seguridad deben residir en centros de datos europeos (región `eu-west-1` o `europe-southwest1`).

---

## 6. Cloud and cost

Para llevar este sistema a producción real sin sobredimensionar la infraestructura del club, se comparan dos proveedores cloud líderes bajo una carga estimada de **4 ejecuciones batch al mes** (5 minutos cada una) y **1.500 consultas API mensuales** (memoria de 512 MB, región Europa):

| Componente / Ruta | Proveedor A: Google Cloud Platform (GCP) | Proveedor B: Amazon Web Services (AWS) |
| :--- | :--- | :--- |
| **Ruta Batch** | Cloud Run Jobs (512 MB RAM, 20 min/mes) | AWS Batch / Fargate (0.25 vCPU, 20 min/mes) |
| **Ruta API REST** | Cloud Run (escala a cero sin tráfico, 512 MB) | AWS App Runner / Lambda + API Gateway |
| **Almacenamiento** | Cloud Storage (1 GB para artefactos y CSV) | Amazon S3 (1 GB estándar) |
| **Coste mensual estimado** | **~11,50 € / mes** (gran parte cubierto por nivel gratuito) | **~16,80 € / mes** |

Se selecciona **Google Cloud Platform (Cloud Run + Cloud Run Jobs)** en la región de Madrid (`europe-southwest1`) porque su capacidad de escalar a cero instancias cuando los ojeadores no realizan consultas minimiza el gasto fijo, representando un coste insignificante frente al ahorro potencial de cientos de miles de euros en un solo fichaje.

---

## 7. The architecture, updated

La arquitectura conceptual planteada en la primera entrega se materializa ahora en un flujo operativo de extremo a extremo:

```text
[Dataset Transfermarkt] ---> [project-evaluation.ipynb] ---> [model.joblib + model_card.json]
                                                                        |
                                                                        v
[Listas semanales CSV] -----> [serving.py (Batch)] ------------> [batch_predictions.csv]
                                                                        ^
[Panel de Scouting FCB] ----> [api.py (FastAPI + API Key)] ------------+
```

* **Componentes reales implementados:** Entrenamiento reproducible, validación cruzada, exportación del modelo, contrato de validación, motor batch y API REST con autenticación.
* **Componentes planificados (siguiente fase):** Conector automático con la base de datos SQL interna del Barça Innovation Hub y panel de monitorización de deriva de datos (*data drift*).

---

## 8. Limits and what the stakeholder should know

Antes de utilizar las tasaciones en negociaciones oficiales, la dirección deportiva debe tener presentes tres reglas operativas:

1. **Cuándo no confiar ciegamente en la cifra:** Como demostró la evaluación por segmentos, el modelo pierde precisión en fichajes galácticos (> 30 millones de euros) y en talentos sub-20 recién ascendidos cuyo pico histórico aún no refleja su explosión actual. En estos casos, la cifra debe tomarse solo como suelo orientativo.
2. **Plan de contingencia ante caída del servicio:** Si la API no responde o devuelve error, el equipo de scouting recurrirá al último archivo `batch_predictions.csv` generado el lunes o aplicará temporalmente el filtro de medias por posición documentado en el cuaderno.
3. **Monitorización futura:** El mercado del fútbol sufre inflación cada verano; será necesario reentrenar el modelo al cierre de cada ventana de fichajes para evitar que las tasaciones queden desfasadas.

---

## 9. References

Amazon Web Services. (2026). *AWS Pricing Calculator: Fargate, Lambda y S3 en Europa*. Recuperado el 18 de octubre de 2026, de [https://calculator.aws](https://calculator.aws)

FC Barcelona. (2026). *Memoria económica y estrategia de scouting del Barça Innovation Hub*. Recuperado el 18 de octubre de 2026, de [https://www.fcbarcelona.es](https://www.fcbarcelona.es)

Google Cloud. (2026). *Google Cloud Pricing Calculator: Cloud Run y Cloud Storage (europe-southwest1)*. Recuperado el 18 de octubre de 2026, de [https://cloud.google.com/products/calculator](https://cloud.google.com/products/calculator)

Parlamento Europeo y Consejo de la Unión Europea. (2016). *Reglamento (UE) 2016/679 relativo a la protección de las personas físicas en lo que respecta al tratamiento de datos personales (RGPD)*. Diario Oficial de la Unión Europea. Recuperado el 18 de octubre de 2026, de [https://eur-lex.europa.eu/eli/reg/2016/679/oj](https://eur-lex.europa.eu/eli/reg/2016/679/oj)

Ramírez, S. (2026). *FastAPI framework documentation: Security and data validation*. Recuperado el 18 de octubre de 2026, de [https://fastapi.tiangolo.com](https://fastapi.tiangolo.com)
