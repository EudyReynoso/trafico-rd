# Trafico RD

Pipeline de limpieza de datos de **infracciones de tránsito de República
Dominicana** (DIGESETT, 2018-2026). Toma los CSV crudos, los valida, audita
los cambios entre versiones y genera un CSV listo para analizar.

La carga a base de datos está **pendiente**: por ahora el pipeline termina en
el CSV procesado.

## Estructura

```text
trafico-rd/
├── main.py                  # Punto de entrada
├── requirements.txt
├── data/
│   ├── raw/                 # CSV originales de DIGESETT (no se modifican)
│   └── processed/           # CSV limpio y auditoría generados
├── src/
│   └── trafico_rd/
│       ├── config.py        # Rutas, columnas y constantes
│       ├── io.py            # Lectura/escritura de CSV
│       ├── cleaning.py      # Validación, normalización y formato largo
│       ├── audit.py         # Comparación entre versiones
│       ├── pipeline.py      # Orquestación de fases
│       ├── database.py      # Punto de extensión (carga pendiente)
│       └── cli.py           # Argumentos de línea de comandos
├── notebooks/               # Exploración y análisis (vacío por ahora)
├── reports/                 # Reportes generados (vacío por ahora)
├── dashboard/               # Dashboard futuro (vacío por ahora)
└── legacy/                  # Scripts originales, solo referencia
```

## Flujo del pipeline

```text
data/raw/*.csv
   │
   ├─ 1. Cargar CSV más reciente
   ├─ 2. Validar y normalizar tipos
   ├─ 3. Auditar contra la versión anterior (opcional)
   ├─ 4. Transformar de formato ancho a largo
   ├─ 5. Recortar meses incompletos del año en curso
   └─ 6. Exportar CSV listo para analizar
          │
          └─ (fase futura) cargar a SQL Server
```

### Reglas de limpieza

- Se validan columnas, tipos, valores negativos, no enteros y duplicados.
- El formato crudo es ancho: una fila por infracción y año, con una columna
  por mes.
- El formato procesado es largo: una fila por infracción, año y mes, con una
  columna `FECHA` real.
- Del año más reciente se eliminan los meses finales que todavía no tienen
  datos (suma total igual a cero). Los ceros de años anteriores se conservan.
- Los CSV de entrada se leen en `cp1252` y se exportan en `utf-8-sig`
  (compatible con Excel).

## Uso

Requisitos: Python 3.10+ y las dependencias de `requirements.txt`.

```bash
pip install -r requirements.txt

# Pipeline completo con auditoría
python main.py

# Sin comparar contra la versión anterior
python main.py --skip-audit

# Indicando archivos manualmente
python main.py --file data/raw/mi_archivo.csv --previous data/raw/version_anterior.csv
```

También funciona como módulo:

```bash
python -m src.trafico_rd
```

### Opciones

| Opción | Descripción |
|---|---|
| `--file` | CSV crudo más reciente a procesar. |
| `--previous` | CSV de la versión anterior para la auditoría. |
| `--output` | Ruta del CSV procesado. |
| `--audit-output` | Ruta del CSV de auditoría. |
| `--skip-audit` | Omite la comparación entre versiones. |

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
| `TIPO_CAMBIO` | `REGISTRO_NUEVO`, `REGISTRO_ELIMINADO` o `VALOR_MODIFICADO`. |
| `COLUMNA` | Mes modificado (vacío para registros nuevos/eliminados). |
| `VALOR_ANTERIOR` | Valor en la versión anterior. |
| `VALOR_NUEVO` | Valor en la versión nueva. |

## Siguiente fase: base de datos

`src/trafico_rd/database.py` documenta el contrato de la tabla
`dbo.InfraccionesTransito` y expone `load_infracciones(df)` como punto de
extensión. Cuando se implemente, la carga será la última fase del pipeline y
consumirá el mismo DataFrame que hoy se exporta a CSV.
