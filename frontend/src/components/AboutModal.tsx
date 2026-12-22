import React, { useState } from 'react';
import { Modal } from './ui';
import {
  X, Compass, Zap, Layers, CheckCircle2, AlertTriangle,
  BookOpen, Target, Scale
} from 'lucide-react';

interface AboutModalProps {
  onClose: () => void;
}

export const AboutModal: React.FC<AboutModalProps> = ({ onClose }) => {
  const [activeSection, setActiveSection] = useState<'overview' | 'metrics' | 'divergences' | 'guide' | 'proscons'>('overview');

  return (
    <Modal onClose={onClose} labelledBy="about-title" className="modal-about" closeButton={false}>
        {/* Modal Header */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '20px 24px',
            borderBottom: '1px solid var(--border-color)',
            background: 'rgba(19, 28, 46, 0.95)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div
              style={{
                fontSize: '1.8rem',
                background: 'rgba(0, 242, 254, 0.1)',
                padding: '6px 12px',
                borderRadius: '10px',
                border: '1px solid rgba(0, 242, 254, 0.25)'
              }}
            >
              🚀
            </div>
            <div>
              <h2 id="about-title" style={{ fontFamily: 'var(--font-heading)', fontSize: '1.35rem', margin: 0, color: '#fff' }}>
                Space Market Intelligence Engine (SMIE v2.2)
              </h2>
              <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', margin: '2px 0 0 0' }}>
                Manual de Operaciones, Arquitectura Cuantitativa & Guía del Usuario
              </p>
            </div>
          </div>

          <button type="button" className="btn-close" onClick={onClose} style={{ position: 'static' }} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        {/* Section Navigation Tabs */}
        <div
          style={{
            display: 'flex',
            background: 'rgba(11, 15, 25, 0.9)',
            borderBottom: '1px solid var(--border-color)',
            padding: '0 16px 4px 16px',
            overflowX: 'auto',
            gap: '8px'
          }}
        >
          <button
            onClick={() => setActiveSection('overview')}
            aria-pressed={activeSection === 'overview'}
            style={{
              background: 'none',
              border: 'none',
              borderBottom: activeSection === 'overview' ? '2px solid var(--accent-cyan)' : '2px solid transparent',
              color: activeSection === 'overview' ? 'var(--accent-cyan)' : 'var(--text-muted)',
              padding: '12px 14px',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              whiteSpace: 'nowrap'
            }}
          >
            <Target size={15} /> 1. Objetivo & Misión
          </button>

          <button
            onClick={() => setActiveSection('metrics')}
            aria-pressed={activeSection === 'metrics'}
            style={{
              background: 'none',
              border: 'none',
              borderBottom: activeSection === 'metrics' ? '2px solid var(--accent-cyan)' : '2px solid transparent',
              color: activeSection === 'metrics' ? 'var(--accent-cyan)' : 'var(--text-muted)',
              padding: '12px 14px',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              whiteSpace: 'nowrap'
            }}
          >
            <Layers size={15} /> 2. Métricas Clave (SMI / SSI / PMS)
          </button>

          <button
            onClick={() => setActiveSection('divergences')}
            aria-pressed={activeSection === 'divergences'}
            style={{
              background: 'none',
              border: 'none',
              borderBottom: activeSection === 'divergences' ? '2px solid var(--accent-cyan)' : '2px solid transparent',
              color: activeSection === 'divergences' ? 'var(--accent-cyan)' : 'var(--text-muted)',
              padding: '12px 14px',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              whiteSpace: 'nowrap'
            }}
          >
            <Zap size={15} /> 3. Divergencias Tripartitas
          </button>

          <button
            onClick={() => setActiveSection('guide')}
            aria-pressed={activeSection === 'guide'}
            style={{
              background: 'none',
              border: 'none',
              borderBottom: activeSection === 'guide' ? '2px solid var(--accent-cyan)' : '2px solid transparent',
              color: activeSection === 'guide' ? 'var(--accent-cyan)' : 'var(--text-muted)',
              padding: '12px 14px',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              whiteSpace: 'nowrap'
            }}
          >
            <BookOpen size={15} /> 4. Guía de Uso Paso a Paso
          </button>

          <button
            onClick={() => setActiveSection('proscons')}
            aria-pressed={activeSection === 'proscons'}
            style={{
              background: 'none',
              border: 'none',
              borderBottom: activeSection === 'proscons' ? '2px solid var(--accent-cyan)' : '2px solid transparent',
              color: activeSection === 'proscons' ? 'var(--accent-cyan)' : 'var(--text-muted)',
              padding: '12px 14px',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              whiteSpace: 'nowrap'
            }}
          >
            <Scale size={15} /> 5. Ventajas & Riesgos
          </button>
        </div>

        {/* Scrollable Modal Body */}
        <div style={{ padding: '24px', overflowY: 'auto', flex: 1, fontSize: '0.9rem', lineHeight: '1.6' }}>

          {/* TAB 1: OBJETIVO & MISIÓN */}
          {activeSection === 'overview' && (
            <div>
              <div
                style={{
                  background: 'rgba(0, 242, 254, 0.06)',
                  border: '1px solid rgba(0, 242, 254, 0.2)',
                  borderRadius: '12px',
                  padding: '16px 20px',
                  marginBottom: '20px'
                }}
              >
                <h3 style={{ color: 'var(--accent-cyan)', fontSize: '1.05rem', margin: '0 0 8px 0', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Compass size={18} /> ¿Qué es Space Market Intelligence Engine (SMIE)?
                </h3>
                <p style={{ margin: 0, color: 'var(--text-main)' }}>
                  <strong>SMIE</strong> es una plataforma de análisis cuantitativo e inteligencia de mercado diseñada específicamente para acciones de empresas de la industria aeroespacial y espacial cotizadas en mercados públicos (como <strong>ASTS</strong>, <strong>RKLB</strong>, <strong>SATL</strong>, <strong>SPCE</strong> y <strong>SPCX</strong>).
                </p>
              </div>

              <h4 style={{ color: '#fff', fontSize: '0.95rem', marginBottom: '8px' }}>🚀 El Problema del Sector Espacial</h4>
              <p style={{ color: 'var(--text-muted)', marginBottom: '16px' }}>
                La industria aeroespacial es única en el mercado financiero: depende fuertemente de <strong>eventos binarios</strong> (lanzamientos de cohetes, despliegue de constelaciones satelitales, aprobaciones de espectro por la FCC, contratos de defensa con el DoD/NASA). Los modelos tradicionales de análisis técnico o fundamental a menudo fallan al no capturar a tiempo las expectativas de eventos ni la narrativa social.
              </p>

              <h4 style={{ color: '#fff', fontSize: '0.95rem', marginBottom: '8px' }}>🧠 La Solución de SMIE v2.2: Seis Pilares Desacoplados</h4>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '12px', marginTop: '12px' }}>
                <div style={{ background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-color)' }}>
                  <div style={{ color: 'var(--bullish-green)', fontWeight: 700, fontSize: '0.85rem' }}>1. Narrativa Social (X)</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                    Sentimiento en tiempo real con ponderación logarítmica de engagement y relevancia. <strong>Apagada desde el 10/11/2026</strong> (sin acceso gratuito a X): el SMI se calcula sin este pilar.
                  </div>
                </div>

                <div style={{ background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-color)' }}>
                  <div style={{ color: 'var(--accent-cyan)', fontWeight: 700, fontSize: '0.85rem' }}>2. Prediction Markets (Polymarket)</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                    Probabilidades financieras implícitas con filtro estricto de calidad de mercado.
                  </div>
                </div>

                <div style={{ background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-color)' }}>
                  <div style={{ color: '#f59e0b', fontWeight: 700, fontSize: '0.85rem' }}>3. Noticias & Catalizadores</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                    Detección de contratos de defensa, lanzamientos, acuerdos y diluciones de capital (stock offerings, debt-for-equity).
                  </div>
                </div>

                <div style={{ background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-color)' }}>
                  <div style={{ color: '#38bdf8', fontWeight: 700, fontSize: '0.85rem' }}>4. Acción Técnica del Precio</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                    Confirmación cuantitativa: EMA200, RSI(14), Bandas de Bollinger, MACD y volumen.
                  </div>
                </div>

                <div style={{ background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-color)' }}>
                  <div style={{ color: '#10b981', fontWeight: 700, fontSize: '0.85rem' }}>5. Salud Fundamental</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                    Cash runway, solvencia financiera, crecimiento interanual de ingresos y márgenes brutos.
                  </div>
                </div>

                <div style={{ background: 'rgba(255,255,255,0.03)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-color)' }}>
                  <div style={{ color: '#ec4899', fontWeight: 700, fontSize: '0.85rem' }}>6. Riesgo & Volatilidad</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                    Medición de volatilidad ATR normalizada, compresión y distancia a máximos (drawdown).
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: MÉTRICAS CLAVE */}
          {activeSection === 'metrics' && (
            <div>
              <p style={{ color: 'var(--text-muted)', marginBottom: '16px' }}>
                Para evitar confusiones y sesgos, el sistema separa estrictamente el sentimiento social puro, las probabilidades implícitas en mercados de predicción y el índice maestro:
              </p>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '14px' }}>
                {/* SMI */}
                <div style={{ background: 'rgba(168, 85, 247, 0.08)', border: '1px solid rgba(168, 85, 247, 0.3)', borderRadius: '12px', padding: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: '#a855f7', fontWeight: 800, fontSize: '1.05rem' }}>
                      SMI — Space Market Intelligence Index (0 a 100)
                    </span>
                    <span style={{ fontSize: '0.75rem', background: '#a855f7', color: '#000', padding: '2px 8px', borderRadius: '4px', fontWeight: 700 }}>
                      ÍNDICE MAESTRO
                    </span>
                  </div>
                  <p style={{ margin: '8px 0 0 0', color: 'var(--text-main)', fontSize: '0.85rem' }}>
                    Combina todas las fuentes disponibles mediante <strong>pesos adaptativos normalizados</strong> (Social 35%, Noticias 30%, Polymarket 15%, Momentum 10%, Fundamentales 10%): el sentimiento mueve el índice y el técnico lo enmarca. El <em>Risk Score</em> actúa como compuerta de preservación de capital para no penalizar el alpha direccional.
                    <br />
                    • <strong>Estado actual (sin X):</strong> con el pilar social apagado, la normalización deja el SMI en ~60% Noticias, 20% Momentum y 20% Fundamentales (~52/13/17/17 si hay contrato de Polymarket). Un BUY depende de un pico de noticias sobre el sesgo fijo de los fundamentales, y ninguno de esos dos pilares tiene todavía poder predictivo demostrado: tomalo como hipótesis, no como ventaja.
                    <br />
                    • <strong>Escala Cuantitativa Simétrica:</strong> <code>≥ 85</code> STRONG BUY | <code>70–84</code> BUY | <code>55–69</code> WATCH | <code>46–54</code> HOLD | <code>31–45</code> CAUTION | <code>16–30</code> AVOID | <code>≤ 15</code> STRONG AVOID.
                    <br />
                    • <strong>Señales Canónicas Desacopladas & Bloqueo Operativo:</strong> Separa la señal base (<code>base_signal</code>) de modificadores contextuales y de riesgo (<code>OVEREXTENDED / DILUTION RISK / HIGH RISK / NO MKT DATA / CATALYST RISK / SEC OFFERING / NO SENTIMENT / EARNINGS IN nD / LAUNCH IN nD</code>). <code>HIGH RISK</code> indica volatilidad inusual para ese ticker (el 20% más alto de su propio último año), no que las demás sean seguras. <code>LAUNCH IN nD</code> avisa de un lanzamiento con fecha en los próximos 3 días (Launch Library 2) y es solo informativo. <code>NO SENTIMENT</code> avisa que no hay noticias con dirección, X ni Polymarket: la banda sale solo de fundamentales y momentum. Una oferta de acciones registrada en la SEC (prospecto 424B) en los últimos 5 días lleva BUY a <code>WATCH (SEC OFFERING)</code>: desde 2022, esas ofertas tuvieron un retorno anormal medio de −7% en 3 sesiones. El modificador de resultados es estrictamente informativo (ventana de 7 días sin alterar la señal cuantitativa) y ante ausencia de cotización restringe compras a <code>WATCH (NO MKT DATA)</code> para impedir órdenes no operables.
                  </p>
                </div>

                {/* SSI */}
                <div style={{ background: 'rgba(16, 185, 129, 0.08)', border: '1px solid rgba(16, 185, 129, 0.3)', borderRadius: '12px', padding: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: 'var(--bullish-green)', fontWeight: 800, fontSize: '1.05rem' }}>
                      SSI — Space Sentiment Index (0 a 100)
                    </span>
                    <span style={{ fontSize: '0.75rem', background: 'var(--bullish-green)', color: '#000', padding: '2px 8px', borderRadius: '4px', fontWeight: 700 }}>
                      SENTIMIENTO SOCIAL X
                    </span>
                  </div>
                  <p style={{ margin: '8px 0 0 0', color: 'var(--text-main)', fontSize: '0.85rem' }}>
                    Mide <strong>exclusivamente</strong> la narrativa y opinión pública en X/Twitter.
                    <br />
                    • <strong>Ponderación:</strong> Engagement logarítmico con divisor parametrizado y decaimiento temporal exponencial de 24h.
                    <br />
                    • <strong>Contracción Bayesiana:</strong> Ante pocas publicaciones (N &lt; 10), contrae el score hacia el prior neutro (50.0) para evitar sobre-reacción por tweets atípicos aislados.
                  </p>
                </div>

                {/* PMS */}
                <div style={{ background: 'rgba(0, 229, 255, 0.08)', border: '1px solid rgba(0, 229, 255, 0.3)', borderRadius: '12px', padding: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: 'var(--accent-cyan)', fontWeight: 800, fontSize: '1.05rem' }}>
                      PMS — Prediction Market Score (0 a 100)
                    </span>
                    <span style={{ fontSize: '0.75rem', background: 'var(--accent-cyan)', color: '#000', padding: '2px 8px', borderRadius: '4px', fontWeight: 700 }}>
                      POLYMARKET EXPECTATIONS
                    </span>
                  </div>
                  <p style={{ margin: '8px 0 0 0', color: 'var(--text-main)', fontSize: '0.85rem' }}>
                    Calcula la expectativa cuantitativa en Polymarket combinando un <strong>60% de Momentum (Δ24h)</strong> con un <strong>40% de Nivel Anclado a Tasa Base (P₀ = 20%)</strong>, eliminando paradojas de formulación en hitos aeroespaciales.
                    <br />
                    <em>Regla de Oro:</em> Si la calidad del mercado (liquidez, volumen, spread) es &lt; 30, su peso efectivo en SMI se anula (0%) para evitar manipulación.
                  </p>
                </div>

                {/* Market Score */}
                <div style={{ background: 'rgba(245, 158, 11, 0.08)', border: '1px solid rgba(245, 158, 11, 0.3)', borderRadius: '12px', padding: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: '#f59e0b', fontWeight: 800, fontSize: '1.05rem' }}>
                      Market Score — Confirmación Técnica (0 a 100)
                    </span>
                    <span style={{ fontSize: '0.75rem', background: '#f59e0b', color: '#000', padding: '2px 8px', borderRadius: '4px', fontWeight: 700 }}>
                      ANÁLISIS TÉCNICO
                    </span>
                  </div>
                  <p style={{ margin: '8px 0 0 0', color: 'var(--text-main)', fontSize: '0.85rem' }}>
                    Evalúa si la tendencia del precio acompaña la narrativa mediante EMA200, RSI(14) con suavizado Wilder RMA y ratio de volumen.
                    <br />
                    • <strong>Gestión de Sobrecompra Monótona:</strong> Si RSI &gt; 75, restringe preventivamente tanto <code>STRONG BUY</code> como <code>BUY</code> a <code>WATCH (OVEREXTENDED)</code>.
                  </p>
                </div>

                {/* Data Provenance Badges & Quantitative Rigor */}
                <div style={{ background: 'rgba(59, 130, 246, 0.08)', border: '1px solid rgba(59, 130, 246, 0.3)', borderRadius: '12px', padding: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: '#60a5fa', fontWeight: 800, fontSize: '1.05rem' }}>
                      Procedencia de Datos (Data Provenance) & Rigor Cuantitativo
                    </span>
                    <span style={{ fontSize: '0.75rem', background: '#3b82f6', color: '#fff', padding: '2px 8px', borderRadius: '4px', fontWeight: 700 }}>
                      AUDITORÍA & INTEGRIDAD
                    </span>
                  </div>
                  <p style={{ margin: '8px 0 0 0', color: 'var(--text-main)', fontSize: '0.85rem' }}>
                    Cada activo y alerta etiqueta con transparencia el origen exacto de la información:
                    <br />
                    • <strong>🟢 LIVE (Sin badge):</strong> 100% de los datos provienen de APIs en vivo en tiempo real (X/Twikit, Polymarket Gamma API, Google News RSS, Yahoo Finance).
                    <br />
                    • <strong>🟡 DEGRADED:</strong> Algunas fuentes secundarias están en modo histórico o excluidas por baja cobertura.
                    <br />
                    • <strong>🔴 MOCK:</strong> Datos sintéticos generados localmente cuando no hay conectividad externa o credenciales.
                    <br />
                    • <strong>⚪ DISABLED:</strong> fuente apagada a propósito (X, con <code>X_PROVIDER=off</code>). No es un fallo, así que no degrada el snapshot ni abre <code>SOURCE_ERROR</code>.
                    <br />
                    • <strong>Fuente social sombra:</strong> los agregados diarios de X de la API gratuita de Adanos se guardan con su propio SSI sombra para medir si predicen algo. No tienen peso en el SMI ni en la señal.
                    <br />
                    • <strong>Sin Acuerdo Artificial:</strong> No se asigna acuerdo ni bonificación de confianza (+15%) cuando existe solo 1 fuente activa aislada; se requiere corroboración cruzada.
                    <br />
                    • <strong>Salud Fundamental Adaptativa:</strong> Se normalizan los pesos exclusivamente sobre las métricas observadas (runway, solvencia, crecimiento, margen) sin imputar valores neutrales ficticios.
                    <br />
                    • <strong>Monitoreo de Frescura (Freshness):</strong> Supervisión continua que detecta si un proveedor responde sin error pero no aporta datos nuevos (alerta automática <code>SOURCE_STALE</code> si X &gt; 12h, noticias &gt; 24h, Polymarket &gt; 6h o falta la vela de sesión).
                    <br />
                    • <strong>Errores de Fuentes Clasificados:</strong> cada consulta registra su causa (credenciales rechazadas, cliente incompatible, límite de pedidos, red). Las fallas permanentes abren al instante la alerta CRITICAL <code>SOURCE_ERROR</code> y un banner con la acción para resolverla.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: DIVERGENCIAS TRIPARTITAS */}
          {activeSection === 'divergences' && (
            <div>
              <p style={{ color: 'var(--text-muted)', marginBottom: '16px' }}>
                Una de las ventajas competitivas más potentes de SMIE es que <strong>nunca promedia fuentes contradictorias a ciegas</strong>. Cuando X, Polymarket y el Precio no coinciden, el <em>Divergence Engine</em> emite alertas de régimen:
              </p>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                <div style={{ background: 'rgba(16, 185, 129, 0.1)', border: '1px solid rgba(16, 185, 129, 0.3)', borderRadius: '10px', padding: '14px' }}>
                  <div style={{ color: 'var(--bullish-green)', fontWeight: 700, fontSize: '0.9rem' }}>
                    🟢 BULLISH DIVERGENCE [HIGH]
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px' }}>
                    El sentimiento social (SSI) y Polymarket (PMS) son fuertemente alcistas, pero el precio sigue rezagado (Precio &lt; EMA200). Oportunidad de entrada por infravaloración temporal.
                  </div>
                </div>

                <div style={{ background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.3)', borderRadius: '10px', padding: '14px' }}>
                  <div style={{ color: 'var(--bearish-red)', fontWeight: 700, fontSize: '0.9rem' }}>
                    🔴 BEARISH DIVERGENCE [HIGH]
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px' }}>
                    El precio de la acción está en máximos o subiendo, pero la comunidad social o Polymarket están colapsando. Alerta sobre alta probabilidad de corrección o trampa alcista.
                  </div>
                </div>

                <div style={{ background: 'rgba(220, 38, 38, 0.15)', border: '1px solid rgba(220, 38, 38, 0.4)', borderRadius: '10px', padding: '14px' }}>
                  <div style={{ color: '#f87171', fontWeight: 700, fontSize: '0.9rem' }}>
                    🛑 BEARISH CONFIRMATION [CRITICAL]
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px' }}>
                    Todas las fuentes activas (X + Polymarket + Noticias) se alinean a la baja con alto volumen de venta institucional. Alerta crítica para la preservación urgente de capital.
                  </div>
                </div>

                <div style={{ background: 'rgba(0, 229, 255, 0.1)', border: '1px solid rgba(0, 229, 255, 0.3)', borderRadius: '10px', padding: '14px' }}>
                  <div style={{ color: 'var(--accent-cyan)', fontWeight: 700, fontSize: '0.9rem' }}>
                    ⚡ EARLY REVERSAL [HIGH]
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px' }}>
                    Las probabilidades de Polymarket giran drásticamente (|Δ24h| ≥ 15%) antes de que la noticia llegue a redes sociales o impacte en la cotización bursátil.
                  </div>
                </div>

                <div style={{ background: 'rgba(245, 158, 11, 0.1)', border: '1px solid rgba(245, 158, 11, 0.3)', borderRadius: '10px', padding: '14px' }}>
                  <div style={{ color: '#fbbf24', fontWeight: 700, fontSize: '0.9rem' }}>
                    📉 INTRADAY BEARISH DIVERGENCE [HIGH]
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px' }}>
                    Apertura eufórica rechazada ("Fade the Open / Sell the News"): la narrativa matinal o noticias son positivas pero el precio sufre una fuerte venta intradiaria (≤ -4.0% desde máximos en volumen institucional).
                  </div>
                </div>

                <div style={{ background: 'rgba(255, 255, 255, 0.05)', border: '1px solid var(--border-color)', borderRadius: '10px', padding: '14px', gridColumn: '1 / -1' }}>
                  <div style={{ color: '#fff', fontWeight: 700, fontSize: '0.9rem' }}>
                    🛡️ BULLISH CONFIRMATION [HIGH]
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '6px' }}>
                    Todas las fuentes (X + Polymarket + Noticias + Precio + Volumen) se mueven armónicamente al alza, otorgando la máxima puntuación de Confianza del sistema (&gt; 85%).
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: GUÍA DE USO PASO A PASO */}
          {activeSection === 'guide' && (
            <div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
                  <div style={{ background: 'var(--accent-cyan)', color: '#000', fontWeight: 800, width: '28px', height: '28px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    1
                  </div>
                  <div>
                    <h4 style={{ margin: 0, color: '#fff', fontSize: '0.95rem' }}>Revisa el Termómetro del Sector y Radar de Alertas</h4>
                    <p style={{ margin: '4px 0 0 0', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                      En la barra superior del Dashboard verás el <strong>SMI Promedio del Sector</strong>, el activo líder y la campana de alertas en tiempo real con pestañas de filtrado (🚨 Críticas, ⚡ Divergencias, 📈 Técnicas, 🚀 Señales). Puedes habilitar notificaciones nativas de escritorio (con deduplicación inteligente y detección de reversiones intradiarias) haciendo clic en el icono de la campana.
                    </p>
                  </div>
                </div>

                <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
                  <div style={{ background: 'var(--accent-cyan)', color: '#000', fontWeight: 800, width: '28px', height: '28px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    2
                  </div>
                  <div>
                    <h4 style={{ margin: 0, color: '#fff', fontSize: '0.95rem' }}>Explora la Tabla Terminal de Posiciones</h4>
                    <p style={{ margin: '4px 0 0 0', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                      Compara rápidamente qué empresas tienen señales alcistas (<code>SMI ≥ 70</code>), señales bajistas de preservación de capital (<code>SMI ≤ 30</code>), modificadores de sobrecompra (<code>OVEREXTENDED</code>) o alertas de divergencia activa.
                    </p>
                  </div>
                </div>

                <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
                  <div style={{ background: 'var(--accent-cyan)', color: '#000', fontWeight: 800, width: '28px', height: '28px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    3
                  </div>
                  <div>
                    <h4 style={{ margin: 0, color: '#fff', fontSize: '0.95rem' }}>Haz Clic en Cualquier Ticker para Abrir el Análisis Detallado</h4>
                    <p style={{ margin: '4px 0 0 0', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                      Podrás consultar:
                      <br />• <strong>Pestaña Prediction Markets:</strong> Contratos de Polymarket, probabilidades YES/NO, volumen y liquidez.
                      <br />• <strong>Pestaña X Social Feed:</strong> Tweets categorizados con tags de catalizador y análisis de sentimiento.
                      <br />• <strong>WHY THIS SIGNAL?:</strong> Razones cuantitativas explicables con jerarquía de momentum (+X.X pts en 24h).
                      <br />• <strong>Gráficos Interactivos:</strong> Gráfico de velas diarias (PriceChart con volumen, EMA200, Bollinger Bands opcionales, marcas de cambios de señal, catalizadores y resultados) y gráfico multi-serie SVG con las curvas históricas de Precio, SMI, SSI y PMS.
                    </p>
                  </div>
                </div>

                <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
                  <div style={{ background: 'var(--accent-cyan)', color: '#000', fontWeight: 800, width: '28px', height: '28px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    4
                  </div>
                  <div>
                    <h4 style={{ margin: 0, color: '#fff', fontSize: '0.95rem' }}>Ejecuta el Pipeline Manualmente o Consulta Reportes</h4>
                    <p style={{ margin: '4px 0 0 0', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                      Usa el botón <strong>"Run SMIE Pipeline"</strong> en el header o los comandos CLI en tu consola:
                      <br />• <code>python -m app.cli daily-report</code>: Genera el reporte diario del sector espacial.
                      <br />• <code>python -m app.cli backtest</code>: Evalúa el desempeño cuantitativo comparativo (Model A vs Model B).
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: VENTAJAS & RIESGOS */}
          {activeSection === 'proscons' && (
            <div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
                {/* Ventajas */}
                <div style={{ background: 'rgba(16, 185, 129, 0.06)', border: '1px solid rgba(16, 185, 129, 0.25)', borderRadius: '12px', padding: '16px' }}>
                  <h4 style={{ color: 'var(--bullish-green)', fontSize: '0.95rem', margin: '0 0 12px 0', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <CheckCircle2 size={16} /> Ventajas Principales
                  </h4>
                  <ul style={{ paddingLeft: '18px', margin: 0, color: 'var(--text-main)', fontSize: '0.82rem', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    <li><strong>Visión Multivariable Completa:</strong> No depende solo de gráficos técnicos ni solo de opiniones en redes.</li>
                    <li><strong>Expectativas Reales con Dinero (Polymarket):</strong> Incorpora probabilidades financieras donde los usuarios arriesgan capital real.</li>
                    <li><strong>Filtro Automático de Calidad:</strong> Elimina mercados de predicción ilíquidos o con spreads manipulables.</li>
                    <li><strong>Explicabilidad Total (Cero Cajas Negras):</strong> Cada señal explica detalladamente por qué se emitió.</li>
                    <li><strong>Auditoría y Validación Empírica:</strong> Rigor estadístico con backtesting paired block bootstrap y liquidación continua de señales (Signal Ledger) frente a retornos en exceso reales.</li>
                    <li><strong>Aislamiento de Fallos:</strong> Si una red social falla, el motor sigue funcionando con las demás fuentes.</li>
                  </ul>
                </div>

                {/* Riesgos y Limitaciones */}
                <div style={{ background: 'rgba(239, 68, 68, 0.06)', border: '1px solid rgba(239, 68, 68, 0.25)', borderRadius: '12px', padding: '16px' }}>
                  <h4 style={{ color: 'var(--bearish-red)', fontSize: '0.95rem', margin: '0 0 12px 0', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <AlertTriangle size={16} /> Desventajas y Riesgos del Sector
                  </h4>
                  <ul style={{ paddingLeft: '18px', margin: 0, color: 'var(--text-main)', fontSize: '0.82rem', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    <li><strong>Riesgo Binario Extremo:</strong> Un fallo en el lanzamiento de un cohete puede provocar caídas inmediatas en el precio que ningún modelo predictivo puede anticipar antes del despegue.</li>
                    <li><strong>Spreads en Mercados de Nicho:</strong> Algunos contratos específicos pueden tener baja liquidez (SMIE los filtra si Quality &lt; 30).</li>
                    <li><strong>Retrasos en Redes Sociales:</strong> La velocidad de la narrativa en X puede incluir desinformación o euforia irracional.</li>
                  </ul>
                </div>
              </div>

              {/* Disclaimer */}
              <div style={{ marginTop: '16px', background: 'rgba(0,0,0,0.3)', border: '1px solid var(--border-color)', borderRadius: '8px', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                <strong>Aviso Legal (Financial Disclaimer):</strong> Space Market Intelligence Engine (SMIE) es una herramienta de investigación y análisis cuantitativo de datos públicos y probabilísticos. No constituye asesoramiento financiero ni recomendaciones personalizadas de inversión.
              </div>
            </div>
          )}

        </div>

        {/* Modal Footer */}
        <div
          style={{
            padding: '14px 24px',
            borderTop: '1px solid var(--border-color)',
            background: 'rgba(19, 28, 46, 0.95)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center'
          }}
        >
          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            SMIE v2.2 • Aerospace Market Intelligence Architecture
          </span>
          <button
            onClick={onClose}
            className="btn btn-primary"
            style={{ padding: '8px 20px', fontSize: '0.85rem', fontWeight: 700 }}
          >
            Entendido, ir al Dashboard
          </button>
        </div>
    </Modal>
  );
};
