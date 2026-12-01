# Trafico RD

Pipeline de limpieza de datos de **infracciones de tránsito de República
Dominicana** (DIGESETT, 2018-2026).

Entra **un solo CSV** (el snapshot más actualizado), se compara con el último
estado aceptado, se valida que no se pierdan datos y se genera un CSV listo
para analizar. La carga a base de datos está **pendiente**.

## Estructura

```text
trafico-rd/
├── main.py                  # Punto de entrada
├── requirements.txt
├── data/
│   ├── raw/
│   │   ├── Infracciones-...-2026-1.csv   # snapshot actual (se procesa)
│   │   └── archive/                      # snapshots históricos (no se usan)
│   ├── state/
│   │   └── snapshot_anterior.csv         # último snapshot aceptado
│   └── processed/
│       ├── infracciones_transito_limpio.csv
│       └── auditoria_actualizacion.csv
├── src/
│   └── trafico_rd/
│       ├── config.py        # Rutas, columnas y constantes
│       ├── io.py            # Lectura/escritura y copia de archivos
│       ├── cleaning.py      # Validación, normalización y formato largo
│       ├── audit.py         # Auditoría e integridad entre snapshots
│       ├── pipeline.py      # Orquestación de fases
│       ├── database.py      # Punto de extensión (carga pendiente)
│       └── cli.py           # Argumentos de línea de comandos
├── notebooks/               # Exploración y análisis (vacío por ahora)
├── reports/                 # Reportes generados (vacío por ahora)
├── dashboard/               # Dashboard futuro (vacío por ahora)
└── legacy/                  # Scripts originales, solo referencia
```

## Flujo

```text
1. Leer el CSV actual
2. Comparar con data/state/snapshot_anterior.csv (si existe)
3. Validar que no se pierdan datos
4. Limpiar y exportar el CSV procesado
5. Copiar el CSV actual a data/state/snapshot_anterior.csv
```

El CSV anterior **no se procesa ni se suma**: el snapshot nuevo ya contiene
los datos de los meses anteriores. El archivo viejo solo se guarda en
`data/raw/archive/` como histórico.

## Reglas de limpieza

- Se validan columnas, tipos, valores negativos, no enteros y duplicados.
- El formato crudo es ancho: una fila por infracción y año, con una columna
  por mes.
- El formato procesado es largo: una fila por infracción, año y mes, con una
  columna `FECHA` real.
- Del año más reciente se eliminan los meses finales que todavía no tienen
  datos (suma total igual a cero). Los ceros de años anteriores se conservan.
- Los CSV de entrada se leen en `cp1252` y se exportan en `utf-8-sig`
  (compatible con Excel).

## Auditoría

Compara el snapshot actual contra `data/state/snapshot_anterior.csv`:

| Etiqueta | Regla |
|---|---|
| `MES_AGREGADO` | `0/vacío → >0` |
| `VALOR_CORREGIDO` | `>0 → >0` y distinto |
| `DATO_ELIMINADO` | `>0 → 0/vacío` |
| `REGISTRO_NUEVO` | infracción/año que no existía |
| `REGISTRO_ELIMINADO` | infracción/año que desapareció |

## Integridad

Antes de sobrescribir la salida se comprueba:

1. No desaparecen claves (`INFRACCIONES + AÑO`).
2. Ningún valor positivo pasa a `0` o vacío.
3. El snapshot actual no termina antes que el anterior.

Si alguna falla, el pipeline se detiene y **no actualiza** el CSV procesado
ni el estado anterior.

## Uso

Requisitos: Python 3.10+ y las dependencias de `requirements.txt`.

```bash
pip install -r requirements.txt

# Pipeline completo
python main.py

# Procesar otro snapshot
python main.py --file data/raw/nuevo_snapshot.csv

# Solo limpiar, sin comparar
python main.py --skip-audit
```

También funciona como módulo:

```bash
python -m src.trafico_rd
```

### Opciones

| Opción | Descripción |
|---|---|
| `--file` | CSV crudo del snapshot actual. |
| `--output` | Ruta del CSV procesado. |
| `--audit-output` | Ruta del CSV de auditoría. |
| `--skip-audit` | Omite la comparación con el estado anterior. |

## Salidas

### `data/processed/infracciones_transito_limpio.csv`

| Columna | Tipo | Descripción |
|---|---|---|
| `INFRACCION` | texto | Nombre de la infracción. |
| `ANIO` | entero | Año del registro. |
| `MES` | texto | Nombre del mes. |
| `MES_NUM` | entero | Número del mes (1-12). |
| `CANTIDAD` | entero | Infracciones registradas. |
| `FECHA` | fecha | Primer día del mes (para series temporales). |

### `data/processed/auditoria_actualizacion.csv`

| Columna | Descripción |
|---|---|
| `INFRACCIONES` | Infracción afectada. |
| `AÑO` | Año afectado. |
| `TIPO_CAMBIO` | Etiqueta de la tabla de auditoría. |
| `COLUMNA` | Mes afectado (vacío para registros nuevos/eliminados). |
| `VALOR_ANTERIOR` | Valor en el snapshot anterior. |
| `VALOR_NUEVO` | Valor en el snapshot actual. |

## Actualizaciones futuras

1. Guarda el CSV nuevo en `data/raw/`.
2. Ejecuta `python main.py --file data/raw/nuevo.csv`.
3. Revisa la auditoría y el resumen en consola.
4. El pipeline actualiza solo `data/state/snapshot_anterior.csv`.

## Siguiente fase: base de datos

`src/trafico_rd/database.py` documenta el contrato de la tabla
`dbo.InfraccionesTransito` y expone `load_infracciones(df)` como punto de
extensión. Cuando se implemente, la carga será la última fase del pipeline y
consumirá el mismo DataFrame que hoy se exporta a CSV.
