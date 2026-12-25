# 🚀 Space Market Intelligence Engine (SMIE v2.2)

**Motor cuantitativo multivariable de análisis e inteligencia de mercado para el sector espacial y aeroespacial.**

SMIE detecta **sentimiento que puede anticipar subas o bajas** en acciones del sector espacial. Sintetiza la **narrativa social (X/Twitter)**, las **noticias y catalizadores (Google News)** y las **probabilidades de Prediction Markets (Polymarket)**, y las complementa con **contexto técnico y fundamental (yfinance)** para generar un índice explicable (SMI), señales con compuertas de preservación de capital y detección de divergencias.

> 📖 **Documentación de arquitectura y contexto:** [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md) (fórmulas, decisiones y **tareas pendientes** en la sección 5) y la especificación [`SPACE_MARKET_INTELLIGENCE_ENGINE_SPEC.md`](SPACE_MARKET_INTELLIGENCE_ENGINE_SPEC.md).

![Dashboard de SMIE con el ranking de activos, su SMI, SSI, PMS, señal y confianza](docs/screenshots/dashboard.png)

![Ficha de un activo: series de precio, SMI, SSI y PMS, los seis pilares con sus pesos y los mercados de predicción asociados](docs/screenshots/ticker_detail.png)

---

## 🆕 Novedades v2.2 (octubre – diciembre 2026)

- **El sentimiento mueve el índice.** Pesos del SMI: Social 35%, Noticias 30%, Polymarket 15%, Momentum 10%, Fundamentales 10% (el riesgo actúa como compuerta). Antes el momentum técnico explicaba el 58% del movimiento del SMI y el sentimiento social el 4%; ahora el social explica el 57%. **Estado actual (desde 10/11/2026):** sin acceso gratuito a X, el pilar social está apagado y el SMI se re-normaliza a ~60% Noticias, 20% Momentum y 20% Fundamentales; ver [la sección 5 de `PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md#5--estado-v22-y-tareas-pendientes).
- **SSI reformulado:** polaridad solo entre opiniones, centrada en la norma de 14 días de cada ticker, con filtros de idioma y de spam de bots, y volumen de menciones (`ATTENTION_SPIKE`).
- **FinTwitBERT para X** (modelo local entrenado con tweets financieros, umbral 0.90) elegido tras una revisión manual a ciegas; FinBERT sigue para noticias. Comando `reclassify-social` para reetiquetar el historial al cambiar de modelo.
- **Momentum como contexto técnico:** filtro de tendencia EMA200, volumen con signo y penalización por sobrecompra; sin retornos de 1–5 días, que no mostraron poder predictivo en 2 años de precios.
- **Bandas de señal espejo** alrededor de 50 con la nueva banda `CAUTION`, y compuerta `CATALYST RISK` ante fallos de lanzamiento, cancelaciones de contratos o ampliaciones de capital.
- **Correcciones de interpretación de texto:** explosiones de cohetes, "short squeeze", retrasos corporativos vs de lanzamiento, acuerdos judiciales vs alianzas, rivalidades solo entre empresas reales y conteo único de palabras anidadas.
- **Feed social ordenado por influencia** en la ficha de cada activo: primero las opiniones que más pesan en el SSI (con su % del voto), y una vista con los posts excluidos y su motivo.
- La interfaz muestra la versión y los pesos activos que sirve la API.
- **v2.2.2 – recolección completa de X:** la búsqueda pagina hasta el último tweet guardado (antes cada corrida leía solo los ~20 tweets más recientes, 1–20 minutos de tráfico en ASTS/RKLB/SPCX), filtra por idioma en la consulta y registra si cubrió la ventana; el volumen de menciones solo se calcula con ventanas completas. Los titulares que solo repiten el movimiento del precio ("Stock Falls 6%", "hits 52-week low") ya no cuentan en la polaridad de noticias, y una empresa sin contratos en Polymarket ya no figura como dato degradado.
- **v2.2.3 – ampliaciones de capital, ventana de resultados, monitoreo de frescura y rigor de IC:**
  - `CAPITAL_RAISE` ampliado para reconocer "stock offering" y "debt-for-equity" (capturando ofertas masivas como la de $1.94B de RKLB y canjes de deuda en SPCE).
  - Modificador informativo `EARNINGS TODAY` o `EARNINGS IN nD` (ventana de 7 días vía `market_provider.get_next_earnings_date`), alertando sobre volatilidad inminente sin alterar la señal base, y persistencia de `next_earnings_date` en los snapshots.
  - **Monitoreo de frescura de fuentes (`Source Freshness Monitoring`):** supervisión activa en base de datos (`app/monitoring/freshness.py`) que detecta cuando un proveedor responde sin error pero deja de traer datos nuevos (X 12h, noticias 24h, Polymarket 6h y vela de la última sesión bursátil), abriendo la alerta per-ticker `{ticker}:SYSTEM:SOURCE_STALE` y exponiendo el diagnóstico en `/api/health`.
  - **Ciclo de vida y reconciliación de Polymarket:** contratos reconciliados con el oráculo UMA de Gamma API (`CLOSED`/`RESOLVED`), eliminación de variaciones inventadas a 6h y migración retroactiva del catálogo mock residual.
  - **Estudio de Information Coefficient (IC) por pilar con veredictos estadísticos:** `pillar_ic_and_composition.py` evalúa retornos en exceso contra la cesta sectorial desde el primer cierre posterior al snapshot, incorporando Newey-West, bootstrap por bloques y veredictos por pilar (`ALIVE` / `REVERSED` / `DEAD` / `INSUFFICIENT_DATA`).
  - **Registro de señales liquidadas (`Signal Ledger`):** `signal_ledger.py` liquida de forma determinista y de solo lectura la señal guardada en cada snapshot frente a los retornos en exceso reales posteriores al primer cierre. Verifica si el orden de bandas predice retornos y si los modificadores y compuertas (`CATALYST RISK`, `HIGH RISK`, etc.) marcan peores resultados (`LOWER`) mediante bootstrap por bloques y pruebas leave-one-out.
- **Gráfico de velas diarias en la ficha de cada activo (noviembre 2026):** velas con volumen, EMA200, Bollinger opcional y máximo/mínimo de 52 semanas, con marcas de los cambios de banda de la señal, titulares de catalizadores bajistas y fechas de resultados. Es contexto visual: no entra en el SMI ni en las compuertas, y no dibuja soportes ni resistencias automáticos. Las barras se guardan en cada corrida (`daily_bars`) y se sirven desde `GET /api/tickers/{ticker}/candles`.
- **Monitor de dilución SEC EDGAR, fase 1 (25/11/2026):** lee el índice público de presentaciones de cada empresa en EDGAR (`data.sec.gov/submissions`) y clasifica por tipo de formulario e ítem de 8-K: ofertas (424B5 y similares), ventas no registradas (8-K 3.02, por ejemplo convertibles), deuda nueva (8-K 2.03) y registros *shelf* (S-3, que solo habilitan emisiones futuras y no cuentan como dilución). Abre alertas `FILING` durante 5 días y agrega el modificador `SEC OFFERING`, sin cambiar el SMI. Desde la fase 2 (v2.2.5, 27/11/2026) una oferta 424B además lleva BUY a WATCH (ver más abajo). Se activa con `SEC_USER_AGENT` en `.env` (la SEC exige nombre y contacto).
- **v2.2.5 – fuente social sombra, X apagado y compuerta de ofertas SEC (27/11/2026):** con el colector de X caído desde el 10/11 y la restricción de costo cero, `X_PROVIDER="off"` apaga X a propósito: no hay consulta ni alerta `SOURCE_ERROR`, y el pilar social queda fuera del SMI. La API gratuita de Adanos (agregados diarios de X: menciones y % alcista/bajista, 30 días de historial) se guarda en `social_shadow_daily` con un **SSI sombra** (polaridad de opiniones re-centrada en la norma de 14 días del ticker, con la misma contracción por muestra chica que el SMI). **No tiene peso en el SMI ni en la señal**: solo se mide. Se activa con `ADANOS_SHADOW_ENABLED` y `ADANOS_API_KEY`, y se consulta como máximo una vez cada 20 horas (unas 150 de las 250 requests mensuales gratuitas).
- **v2.2.6 – cobertura de noticias y aviso de falta de sentimiento (22/12/2026):** la búsqueda en Google News se acota a los últimos 3 días (`NEWS_LOOKBACK_DAYS`, hasta 100 resultados) en lugar de tomar los primeros 20 de cualquier fecha; un "crash" de la acción ya no se confunde con un fallo de lanzamiento; y el modificador informativo `NO SENTIMENT` avisa cuando la banda sale solo de fundamentales y momentum. Pesos y umbrales sin cambios.
- **Calendario de lanzamientos (22/12/2026, informativo):** lee los próximos lanzamientos de Launch Library 2 (gratis, sin clave) y agrega `LAUNCH IN nD` a la señal cuando hay uno con fecha en los próximos 3 días. Guarda cada cambio de fecha en `launch_changes` y menciona los retrasos en la explicación. No cambia el SMI, la banda ni las alertas. Se consulta con `python -m app.cli collect-launches` y se apaga con `LAUNCH_CALENDAR_ENABLED=False`.
- **v2.2.7 – `HIGH RISK` relativo y reintentos de noticias (22/12/2026):** la etiqueta `HIGH RISK` ahora indica que la volatilidad está en el 20% más alto de la historia del propio ticker (antes estaba casi siempre encendida); el tope de `STRONG BUY` por riesgo absoluto no cambia. Google News se reintenta ante un HTTP 429. El SMI y las bandas no cambian.
- **v2.2.9 – velas de Yahoo sin precio (24/12/2026):** a veces Yahoo entrega la vela del día con volumen pero sin precios, y todos los tickers quedaban `NO MKT DATA` / `DEGRADED`. Ahora se usa la última vela con precio y, si es de una sesión anterior, lo avisa la alerta `SOURCE_STALE`.
- **v2.2.8 – ingresos y márgenes de vuelta en el score fundamental (24/12/2026):** Yahoo cambió el nombre de la fila de ingresos y desde el 9/12 el score fundamental se calculaba sin crecimiento ni margen bruto. Ahora se leen los dos nombres, y si a los estados financieros les falta un dato que el score necesita, se abre una alerta y aparece en `/api/health`. El SMI cambia hasta 2,5 puntos (ASTS); pesos y umbrales, igual.
- **Estudio por tipo de oferta (24/12/2026):** `event_study_offering_type.py` separa los programas ATM de las colocaciones puntuales. El efecto parece menor en los ATM (−5,1% contra −11,8% en 3 sesiones), pero la diferencia no es concluyente, así que la compuerta `SEC OFFERING` sigue igual para todas.
- **Estudio de eventos de dilución (27/11/2026):** `audit/sentiment_2026_10/event_study_sec.py` mide el retorno anormal alrededor de las ofertas registradas en EDGAR, con los criterios fijados antes de correrlo. Con el índice completo de EDGAR (33 ofertas desde 2022) el veredicto es `SUPPORTS_GATE`: retorno anormal medio de −7,3% en 3 sesiones (IC 95% [−13,0%, −1,4%]) y −16,9% en 10. Los registros shelf y las reventas no muestran efecto. **Fase 2 (v2.2.5):** una oferta 424B en los últimos 5 días lleva BUY y STRONG BUY a WATCH, igual en vivo y en el backtest. La venta no registrada (8-K 3.02) sigue siendo informativa.
- **v2.2.4 – aprobaciones regulatorias, recaps y avisos de fuentes caídas (26/11/2026):**
  - Catalizador `REGULATORY_APPROVAL`: las aprobaciones de la FCC (y otros reguladores de espectro) son alcistas y las negaciones o revocaciones bajistas. Lo pedido o pendiente, el lobby de terceros y las aprobaciones para otra empresa no cuentan. Antes *"SpaceX stock pares losses following FCC approval"* se leía como bajista.
  - Los titulares que solo repiten el movimiento del precio sin porcentaje ("Shares Drop Wednesday: What's Going On?", "Premarket Today: SPCX Falls…", "Why X Stock Dropped Today") también salen de la polaridad de noticias.
  - **Errores de fuentes clasificados (`app/monitoring/source_health.py`):** cada consulta queda registrada con su causa (`AUTH` credenciales rechazadas, `INCOMPATIBLE` la fuente cambió su protocolo, `RATE_LIMITED`, `NETWORK`). Las fallas permanentes abren al instante la alerta CRITICAL `{ticker}:SYSTEM:SOURCE_ERROR` con la acción concreta (por ejemplo, renovar `X_AUTH_TOKEN`/`X_CT0`, o "tus cookies están bien: twikit necesita actualizarse"). El dashboard muestra un banner y una única notificación de escritorio por episodio, `/api/health` lo expone en `source_errors` y `run-all` lo imprime al final.
- **Reglas de decisión para el veredicto de IC**, fijadas antes de ver los resultados (sección 5 de `PROJECT_CONTEXT.md`), y el autor de cada post de X ahora es su @handle en lugar del nombre visible.
- Estudios reproducibles en [`audit/sentiment_2026_10/`](audit/sentiment_2026_10/README.md).

---

## 📐 Métricas y Capacidades Clave

- **`SMI` (Space Market Intelligence Index, 0–100):** Índice integral con arquitectura de 6 pilares (Social 35%, Noticias 30%, Polymarket 15%, Momentum 10%, Fundamentales 10%; Riesgo como compuerta) y normalización adaptativa de pesos según disponibilidad y calidad de fuentes.
- **`SSI` (Space Sentiment Index, 0–100):** Mide exclusivamente el sentimiento social puro de X/Twitter como **polaridad entre publicaciones con opinión** (los posts neutrales no diluyen el promedio), **centrada en la línea base de 14 días de cada ticker** (el retail en X es estructuralmente alcista, así que 50 = sentimiento normal del ticker), **sin posts en otros idiomas ni spam de bots promocionales**, con engagement logarítmico, decaimiento temporal, ponderación por confianza del clasificador, contracción bayesiana para muestras pequeñas ($1 \le N < 10$ opiniones) y exclusión estricta sin opiniones. Incluye el **ratio de volumen de menciones** frente a la mediana diaria del ticker, con alerta `ATTENTION_SPIKE` desde 2× (solo cuando la búsqueda paginada de X cubrió la ventana completa).
- **`PMS` (Prediction Market Score, 0–100):** Expectativa cuantitativa en Polymarket rebalanceada con dominancia de Momentum ($\Delta P_{24h}$ 60%) y Nivel calibrado (40%) anclado a la media móvil de 7 días del propio contrato (o tasa base $P_0 = 0.20$), convirtiendo el nivel en una medida de sorpresa real y anulando el peso si `quality_score < 30`. Solo se calcula para activos con mercados propios (los eventos sectoriales solos no bastan) y excluye los tramos numéricos de eventos excluyentes ("<5", "5-6"…), que no tienen dirección individual.
- **`News Score` (0–100):** Polaridad de los titulares con opinión (los neutrales no diluyen hacia 50), con titulares sindicados contados una vez, sin los resúmenes del movimiento del precio que no nombran un catalizador, vida media de 12h y contracción hacia 50 cuando hay poca evidencia.
- **`Direct-Only Prediction Contracts`:** La ficha de cada activo muestra solo sus *🎯 Contratos Directos* de Polymarket. Si la empresa no tiene contratos propios, el PMS figura como "no aplica" (`NOT_APPLICABLE`): su peso se redistribuye entre los demás pilares sin marcar el dato como degradado.
- **`Risk / Safety Score` (0–100):** Métrica cuantitativa de seguridad y compresión de riesgo calculada a partir de ATR normalizado, posición frente a bandas de Bollinger y drawdown, desacoplada como Compuerta de Preservación de Capital.
- **`Canonical Signals & Symmetric Bands`:** Desacoplamiento estricto entre `base_signal` canónico simétrico (`STRONG BUY ≥ 85`, `BUY ≥ 70`, `WATCH ≥ 55`, `HOLD 45–55`, `CAUTION ≤ 45`, `AVOID ≤ 30`, `STRONG AVOID ≤ 15`; cada banda bajista es el espejo exacto de la alcista respecto de 50) y `signal_modifier` (`OVEREXTENDED`, `DILUTION RISK`, `HIGH RISK`, `CONFLICTING SOURCES`, `LOW DATA QUALITY`, `NO MKT DATA`, `CATALYST RISK`, `SEC OFFERING`, y los informativos `EARNINGS IN nD`, `LAUNCH IN nD` y `NO SENTIMENT`).
- **`Market Confirmation Gating & Opening Tape Guard`:** Bloqueo operativo estricto ante ausencia de cotización (`WATCH (NO MKT DATA)`), guarda de vela diaria (`is_today_candle` para evitar descartar sesiones previas) y compuerta horaria hasta las 10:00 ET neutralizando el desfase de cinta de volumen.
- **`Catalyst NLP Disambiguation & Dilution Protection`:** Detección sintáctica de negaciones (evita falsos bajistas ante *"no delay"*), desambiguación regex de lanzamientos aeroespaciales vs productos comerciales, y cobertura exhaustiva de ampliaciones de capital (`CAPITAL_RAISE`: at-the-market, direct offering, stock offering, debt-for-equity), separando ofertas de acciones de misiones operativas.
- **`Tripartite Divergence Engine with 50/50 Momentum`:** Detección de divergencias tripartitas (X ↔ Polymarket ↔ Precio) integrando un 50% de retorno de corto plazo con un 50% de momentum estructural de tendencia.
- **`Market Score` (0–100):** Confirmación técnica del precio basada en EMA200, RSI(14) con suavizado Wilder RMA, Bollinger Bands, MACD normalizado por ATR/Precio y ratio de volumen.
- **`Momentum Score` (0–100, contexto técnico):** Filtro de tendencia EMA200 (±10), confirmación de volumen según la dirección de la sesión y penalización por RSI > 75. Baja varianza y peso 10%: enmarca al sentimiento sin dominar el índice.
- **`Influence-Ranked Social Feed`:** La ficha de cada activo ordena los posts por su peso real en el SSI (con su % del voto), separa los neutrales y muestra los excluidos con su motivo (idioma, spam, baja relevancia, duplicado), con vistas "Most influential" / "Latest" / "Excluded".
- **`Fundamental Health & Anti-Flapping Resolution`:** Salud financiera sectorial con normalización adaptativa sin imputaciones artificiales. Resolución protegida contra aleteo: las alertas de dilución (`CAPITAL_RAISE_RISK`, `DILUTION_WATCH`) solo se resuelven si la consulta de estados financieros fue exitosa (`fund_success`).
- **`Local FinBERT + FinTwitBERT NLP Pipeline (100% Local Inference)`:** Inferencia neuronal ejecutada localmente en CPU/GPU (`transformers` + `torch`), sin llamadas a APIs externas ni costes en la nube. Las noticias se clasifican con `ProsusAI/finbert` (texto financiero formal) y los posts de X con `StephanAkkerman/FinTwitBERT-sentiment` (entrenado con tweets financieros, entiende la jerga de trading) con umbral alto ($|P_{bull} - P_{bear}| \ge 0.90$) para compensar su sesgo alcista. Cada post guarda el modelo que lo clasificó (`sentiment_model`).
- **`Calibrated Divergence Engine`:** Detección de discrepancias tripartitas (X ↔ Polymarket ↔ Precio) con umbrales calibrados empíricamente ($\pm 0.18$ para sentimiento social y mercados de predicción, $\pm 0.10$ para divergencias de precio y RSI 70), manteniendo contracción bayesiana ante muestras pequeñas ($N < 3$).
- **`Actionable Alerts & 24h Momentum Shifts`:** Generador de alertas enriquecido con eventos para señales estándar `BUY`, regímenes bajistas `AVOID`, zonas de vigilancia alcista temprana (`WATCH_BULLISH` con SMI $\ge 60$), aceleración o caída abrupta de momentum en 24h (`MOMENTUM_ACCELERATION` $\ge +5$ pts / `MOMENTUM_BREAKDOWN` $\le -5$ pts) y catalizadores de importancia `HIGH` (lanzamientos, satélites, contratos de defensa).
- **`Catalyst Retention & Anti-Churn Grace Period`:** Ventana de gracia de 5 días para alertas de tipo `CATALYST`, impidiendo que eventos reales desaparezcan prematuramente cuando las noticias rotan en los feeds RSS.
- **`Single-Source Confidence Gating`:** Eliminación del acuerdo artificial ($1.0$); si existe solo 1 fuente activa aislada, se exige corroboración cruzada y se omite el bono de confianza ($+15\%$) para evitar sobreponderar publicaciones aisladas.
- **`Paired Block Bootstrap Backtesting & Parity`:** Remuestreo por bloques temporales emparejados y sincronizados (*Paired Block Bootstrap*) con paridad absoluta de filtros de riesgo (`risk_score`, `fundamental_score`) entre los Modelos A y B y el motor en vivo.
- **`Effective Weights Vector Persistence`:** Exportación y persistencia inmutable del vector normalizado de pesos efectivos (`effective_weights`) por snapshot y versión de estrategia.
- **`Catastrophic Catalyst Coverage`:** Categoría dedicada `LAUNCH_FAILURE` con importancia `CRITICAL` y sesgo `BEARISH` para explosiones, fallos de lanzamiento, anomalías de cohetes y pérdidas de payload, con ranking estricto para evitar contradicciones entre razones.
- **`Data Provenance & Live Data Governance`:** Trazabilidad estricta a nivel de fila (`source` en `social_posts` y `prediction_markets`), cálculo dinámico de procedencia (`LIVE`, `DEGRADED`, `MOCK`), integridad referencial en cascada y purga automática de datos sintéticos.
- **`Source Freshness Monitoring`:** Detecta fuentes que responden sin error pero dejan de traer datos nuevos (sesión de X caducada, feed de noticias que repite titulares, precio con la vela de ayer). En cada corrida mide la antigüedad del dato más nuevo de cada fuente y abre una alerta `SYSTEM` por ticker (`{ticker}:SYSTEM:SOURCE_STALE`), que se resuelve sola cuando la fuente vuelve a traer datos. `/api/health` expone el detalle en `data_freshness`, medido al final de la última corrida exitosa para no confundir un scheduler parado con un fallo de las fuentes. Umbrales calibrados con 55 corridas: X 12h, noticias (todas las empresas) 24h, Polymarket 6h y vela esperada según el calendario de la bolsa de EE. UU. SEC EDGAR se mide por la última consulta exitosa (48h), porque una empresa puede pasar meses sin presentar nada.
- **`Timing-Safe API Security, Atomic DB Lock & Heartbeat Worker`:** Mitigación de timing attacks con `secrets.compare_digest`, exclusión concurrente garantizada a nivel de base de datos con índice único parcial `uq_job_runs_single_running`, retorno atómico HTTP 409 Conflict y worker de heartbeat en segundo plano cada 30s.
- **`Episode-Based Desktop Notifications`:** Notificaciones de escritorio en tiempo real (Windows Toast) con arranque en frío silencioso, claves por episodio (`{alert_id}@{opened_at}`) que permiten alertar oportunamente sobre reaperturas sin duplicados intermedios.
- **`Intraday Reversals & Technical Alerts Engine`:** Monitoreo intradiario cuantitativo de agotamiento y rechazo de precios respecto a los máximos de la sesión (`intraday_reversal_pct` y `range_location`). Alerta temprana `INTRADAY_BEARISH_DIVERGENCE` ("Fade the Open / Sell the News") cuando la euforia matutina o catalizadores constructivos son contrarrestados por venta institucional agresiva ($\le -4.0\%$ del máximo con volumen $\ge 1.15\times$). Nueva categoría de alertas de escritorio y radar (`TECHNICAL`): `INTRADAY_REVERSAL_EXHAUSTION`, `RSI_OVERBOUGHT` ($\ge 75$), `RSI_OVERSOLD` ($\le 30$), `EMA200_BREAKDOWN` y `BOLLINGER_LOWER_BREACH`, con pestaña dedicada "📈 Técnicas" en la interfaz.
- **`480 Tests Automatizados`:** Cobertura exhaustiva de integridad, seguridad, paridad de estrategias, inferencia local FinBERT, no-anticipación temporal, desambiguación semántica, alertas técnicas, detección de ampliaciones de capital, ventana de resultados, ciclo de vida de contratos Polymarket, frescura de las fuentes, errores de fuentes clasificados, aprobaciones regulatorias, veredictos de IC por pilar, liquidación empírica de señales y superposiciones de gráficos de velas, calendario de lanzamientos, volatilidad relativa y reintentos de noticias (100% PASS).

---

## ⚡ Inicio Rápido

### 1. Instalación
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
```

### 2. Iniciar el Servidor Web
```bash
python -m app.main
```
Abre tu navegador en: **`http://localhost:8000`**

En Windows también puedes hacer doble clic en `start_app.bat`: inicia el servidor y abre el navegador (requiere haber hecho antes la instalación del paso 1).

Para que el pipeline corra solo cada hora mientras el servidor está activo, define `ENABLE_SCHEDULER=True` en `.env` (`JOB_INTERVAL_MINUTES=60` por defecto). Una cadencia fija mantiene completa la cobertura de X y hace comparables los snapshots.

Con `USE_FINBERT=True` (ver `.env.example`), la primera corrida descarga a `~/.cache/huggingface/` los modelos locales FinBERT (noticias) y FinTwitBERT (posts de X), unos 440 MB cada uno. No requieren API keys ni GPU.

*(💡 Tip: Haz clic en el logo del cohete `🚀` o en el botón "Manual de Uso" dentro de la app para ver el manual interactivo).*

---

## 💻 Comandos CLI

- **Ejecutar pipeline completo:**
  ```bash
  python -m app.cli.commands run-all
  ```
- **Analizar un activo específico con explicaciones "WHY?":**
  ```bash
  python -m app.cli.commands analyze ASTS
  ```
- **Generar el reporte diario del sector espacial:**
  ```bash
  python -m app.cli.commands daily-report
  ```
- **Ejecutar motor de backtesting cuantitativo (Model A vs Model B con calibración de pesos):**
  ```bash
  python -m app.cli.commands backtest
  ```
- **Ingerir contratos de Polymarket:**
  ```bash
  python -m app.cli.commands collect-polymarket
  ```
- **Reclasificar los posts de X de los últimos 14 días con el modelo social actual (tras cambiar `SOCIAL_SENTIMENT_MODEL`):**
  ```bash
  python -m app.cli.commands reclassify-social --days 14
  ```
- **Recolectar publicaciones de redes sociales (X) de forma aislada:**
  ```bash
  python -m app.cli.commands collect-social
  ```
- **Actualizar la fuente social sombra (Adanos, solo medición):**
  ```bash
  python -m app.cli.commands collect-social-shadow [--force]
  ```
- **Recolectar noticias del sector espacial:**
  ```bash
  python -m app.cli.commands collect-news
  ```
- **Actualizar el calendario de lanzamientos (Launch Library 2, informativo):**
  ```bash
  python -m app.cli.commands collect-launches [--force]
  ```
- **Evaluar divergencias activas:**
  ```bash
  python -m app.cli.commands calculate-divergences
  ```
- **Ejecutar suite completa de tests automatizados:**
  ```bash
  python -m pytest tests/ -v
  ```

---

## 🛰️ Universo de Cobertura Inicial
- **ASTS** — AST SpaceMobile
- **RKLB** — Rocket Lab
- **SATL** — Satellogic
- **SPCE** — Virgin Galactic
- **SPCX** — SpaceX (Space Exploration Technologies Corp.)

---

## 🧭 Estado y Próximos Pasos

La v2.2 reorientó el índice hacia el sentimiento, pero su poder predictivo todavía no está medido. La revisión de los primeros 15 días de datos (v2.2.1) mostró que cada corrida leía solo los ~20 tweets más recientes, así que el SSI salía de unos pocos minutos de tráfico y las correlaciones medidas hasta ahora no evalúan el sentimiento social. La v2.2.2 (23/10/2026) corrige la recolección, y la validación empieza de nuevo desde esa fecha: con 3–4 semanas de datos a cadencia fija, `python -m audit.sentiment_2026_10.pillar_ic_and_composition` y `python -m audit.sentiment_2026_10.signal_ledger` entregan veredictos cuantitativos por pilar (`ALIVE` / `REVERSED` / `DEAD` / `INSUFFICIENT_DATA`) y por compuerta (`LOWER`), asegurando que solo se rebalanceen pesos hacia componentes con alpha demostrado.

**Situación al 22/12/2026:** el colector de X está apagado desde noviembre, así que el SMI funciona sin el pilar social (aproximadamente 60% noticias, 20% momentum y 20% fundamentales; menos si hay contratos de Polymarket). La v2.2.6 cambió la búsqueda de noticias y reinició el conteo de datos para la validación: la próxima decisión sobre pesos se espera para fines de marzo de 2027.

Las tareas pendientes, priorizadas, están en la [sección 5 de `PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md#5--estado-v22-y-tareas-pendientes).
