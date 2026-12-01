"""Configuración central del pipeline: rutas, columnas y constantes.

Todo lo que define "dónde están las cosas" y "cómo se llaman" vive aquí,
para que el resto de módulos no repita rutas ni nombres de columnas.
"""

from pathlib import Path

# ------------------------------------------------------------
# Rutas del proyecto
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
STATE_DIR = DATA_DIR / "state"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"

# Archivo más reciente: es el único que se procesa.
DEFAULT_RAW_FILE = (
    RAW_DIR / "Infracciones-de-Transito-DIGESETT-2018-2026-1.csv"
)

# Copia del último snapshot aceptado: sirve para auditar la actualización.
DEFAULT_BASELINE_FILE = STATE_DIR / "snapshot_anterior.csv"

DEFAULT_OUTPUT_FILE = PROCESSED_DIR / "infracciones_transito_limpio.csv"
DEFAULT_AUDIT_FILE = PROCESSED_DIR / "auditoria_actualizacion.csv"

# ------------------------------------------------------------
# Estructura de los datos
# ------------------------------------------------------------

MONTHS = [
    "ENERO",
    "FEBRERO",
    "MARZO",
    "ABRIL",
    "MAYO",
    "JUNIO",
    "JULIO",
    "AGOSTO",
    "SEPTIEMBRE",
    "OCTUBRE",
    "NOVIEMBRE",
    "DICIEMBRE",
]

MONTH_TO_NUMBER = {
    month: number
    for number, month in enumerate(MONTHS, start=1)
}

# Columnas esperadas en los CSV crudos de DIGESETT (formato ancho).
RAW_COLUMNS = ["INFRACCIONES", *MONTHS, "AÑO"]

# Columnas del CSV procesado (formato largo, listo para analizar).
OUTPUT_COLUMNS = [
    "INFRACCION",
    "ANIO",
    "MES",
    "MES_NUM",
    "CANTIDAD",
    "FECHA",
]

# ------------------------------------------------------------
# Codificaciones y formato de archivos
# ------------------------------------------------------------

RAW_ENCODING = "cp1252"
OUTPUT_ENCODING = "utf-8-sig"
CSV_SEPARATOR = ";"
OUTPUT_DATE_FORMAT = "%Y-%m-%d"
