# Unit-17

Algunas recomndaciones y mejoras posibles:

1. Reproducibilidad y automatización del entrenamiento

Crear pyproject.toml o requirements.txt con versiones compatibles.
Añadir project/train.py para limpiar datos, realizar la división, entrenar, guardar model.joblib y generar model_card.json.
Incorporar una semilla centralizada y un registro de parámetros, métricas y entorno.
Beneficio: el modelo se podrá reconstruir sin depender de celdas manuales del notebook.

2. Añadir pruebas para limpieza, rangos de entrada, predicción batch/API y incompatibilidad de versiones.
Añadir una prueba mínima de integridad del artefacto y métricas fuera de límites aceptables.
Beneficio: detecta fallos antes de despliegue y evita que los cuadernos y el motor sirvan datos incompatibles.

3. Evaluación metodológica sin fuga ni sesgo

Sustituir la división aleatoria por una partición temporal o por jugador.
Validar con RepeatedKFold, métricas MAE/RMSE/p50/p90 y subgrupos por edad, posición y valor.
Beneficio: mide mejor si el modelo funcionará con jugadores nuevos y mercados futuros.

4. Mejorar el objetivo y su entrenamiento

Probar transformación logarítmica del valor, HistGradientBoosting, Gradient Boosting o XGBoost opcional, y ensamble ponderado.
Conservar MAE como métrica principal y calcularla también en euros reales.
Beneficio: puede mejorar especialmente valores altos y la cola extrema del mercado.

5. Ampliar características mantenidas en producción

Incorporar edad calculada, sub_position, caps, goles internacionales y antigüedad de contrato solo cuando estén disponibles antes del fichaje.
Validar y documentar su recencia temporal.
Beneficio: sustituirá la simplificación binaria de posición/ pierna zurda por señales más informativas.

6. Endurecer el servicio desplegado

Eliminar la clave API predeterminada y exigir FCB_SCOUTING_API_KEY.
Endurecer Pydantic con listas acotadas, límites de tamaño, serialización numérica estricta y respuesta estructurada.
Añadir carga diferida del modelo, comprobación estricta de esquema, cabeceras de seguridad y logging sin datos personales.
Beneficio: reduce fallos, secretos expuestos y resultados silenciosamente incompatibles.

7. Calibración y confianza de las predicciones

Añadir intervalos de confianza por cuantiles o bootstrapping residual.
Mostrar bandas de incertidumbre y flags para superestrellas, jóvenes sin historial y valores fuera de rango.
Beneficio: evita presentar una cifra incierta como exacta.
