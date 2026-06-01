# algo-monitor

On-demand observability CLI and web dashboard for cTrader/FTMO trading bots.

Parte de la trilogía de repos de trading algorítmico:

| Repo | Rol |
|------|-----|
| **algo-research** | Desarrollo de bots en C#, backtesting headless, análisis con Jupyter |
| **algo-prod** | Despliegue en Railway, ejecución live, alertas Telegram |
| **algo-monitor** (este) | Monitoreo de cuentas, posiciones, comparación live vs backtest |

## Qué hace

- Consulta el estado de la cuenta FTMO en tiempo real vía cTrader Open API (Protobuf/TCP)
- Muestra posiciones abiertas, trades del día y métricas de riesgo FTMO (5% diario, 10% total)
- Compara trades live contra resultados de backtest de `algo-research`
- Monitorea salud del deploy en Railway (logs, errores, métricas de riesgo)
- Ofrece tanto CLI con tablas Rich como dashboard web interactivo con Dash/Plotly

## Estructura

```
algo-monitor/
├── scripts/
│   └── observe.py            # Entry point CLI (7 subcomandos)
├── src/monitor/
│   ├── config.py             # Carga de .env y dataclasses de configuración
│   ├── account.py            # Cliente cTrader Open API (Twisted + Protobuf)
│   ├── compare.py            # Comparación live vs backtest (pandas)
│   ├── railway.py            # Wrapper Railway CLI (logs, errores, riesgo)
│   ├── report.py             # Salida formateada con Rich (tablas, paneles)
│   └── dashboard.py          # Dashboard web Dash (3 tabs, auto-refresh 60s)
├── flake.nix                 # Entorno Nix declarativo
├── .env.example              # Template de variables de entorno
└── .envrc                    # Activación automática con direnv
```

## Requisitos

- [Nix](https://nixos.org/) con flakes habilitado
- [direnv](https://direnv.net/) (opcional pero recomendado)
- Credenciales de cTrader Open API (ver `../algo-prod/SETUP-CTRADER-API.md`)
- Railway CLI autenticado (para comandos de health)
- `algo-research` disponible localmente (para comparación de backtests)

## Setup

```bash
# 1. Copiar y completar variables de entorno
cp .env.example .env
# Editar .env con credenciales de cTrader Open API

# 2. Entrar al entorno (direnv lo hace automáticamente)
nix develop

# 3. Verificar conexión
python scripts/observe.py status
```

### Variables de entorno

| Variable | Descripción |
|----------|-------------|
| `CTRADER_CLIENT_ID` | Client ID de la app Open API |
| `CTRADER_CLIENT_SECRET` | Client secret de la app Open API |
| `CTRADER_ACCESS_TOKEN` | Token OAuth2 (~30 días de vigencia) |
| `CTRADER_ACCOUNT_ID` | ID numérico de la cuenta (interno de la API) |
| `FTMO_INITIAL_CAPITAL` | Capital inicial FTMO (default: 100000) |
| `ALGO_RESEARCH_PATH` | Ruta a algo-research (default: `../algo-research`) |

## Uso

### CLI

```bash
# Estado completo: balance, posiciones, trades del día, pisos FTMO
python scripts/observe.py status

# Solo posiciones abiertas
python scripts/observe.py positions

# Solo trades cerrados hoy
python scripts/observe.py trades

# Comparar live vs backtest (ejecuta backtest fresco)
python scripts/observe.py compare --date 2026-04-18

# Comparar usando backtest cacheado
python scripts/observe.py compare --cached

# Salud del deploy en Railway
python scripts/observe.py health

# Lanzar dashboard web
python scripts/observe.py dashboard --port 8060
```

### Dashboard web

El dashboard tiene 3 tabs con auto-refresh cada 60 segundos:

- **Status** -- Tarjetas de métricas (balance, P&L, pisos FTMO) + tabla de posiciones
- **Compare** -- Tabla comparativa live vs backtest con deltas
- **Health** -- Estado del deploy, errores recientes, métricas de riesgo desde Railway

## Stack técnico

- **Python 3.12** (Nix puro, sin venv ni pip)
- **ctrader-open-api** 0.9.2 -- Cliente Protobuf/TCP via Twisted
- **pandas** -- Manipulación de datos y comparación de trades
- **Rich** -- Tablas y paneles en terminal
- **Dash + Plotly** -- Dashboard web interactivo
- **Nix flakes** -- Entorno reproducible y declarativo

## Flujo de datos

```
cTrader Open API ──(Protobuf/TCP)──► account.py ──► report.py ──► Terminal (Rich)
                                         │                            │
                                         └──────────────► dashboard.py ──► Browser (Dash)

algo-research ──(backtest.sh)──► compare.py ──┘

Railway CLI ──(subprocess)──► railway.py ──┘
```
