"""Lectura y escritura de archivos del pipeline."""

import shutil
from pathlib import Path

import pandas as pd

from . import config


def load_raw_csv(path: str | Path) -> pd.DataFrame:
    """Lee un CSV crudo de DIGESETT y normaliza los nombres de columnas.

    Los archivos originales vienen en cp1252 y separados por punto y coma.
    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo de entrada: {path}")

    df = pd.read_csv(
        path,
        sep=config.CSV_SEPARATOR,
        encoding=config.RAW_ENCODING,
    )

    # Quitar espacios y estandarizar a mayúsculas para comparar columnas.
    df.columns = df.columns.str.strip().str.upper()

    return df


def save_csv(
    df: pd.DataFrame,
    path: str | Path,
    *,
    date_format: str | None = None,
) -> Path:
    """Guarda un DataFrame como CSV UTF-8 (compatible con Excel)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    kwargs: dict = {
        "index": False,
        "encoding": config.OUTPUT_ENCODING,
    }

    if date_format is not None:
        kwargs["date_format"] = date_format

    df.to_csv(path, **kwargs)

    return path


def copy_file(source: str | Path, destination: str | Path) -> Path:
    """Copia un archivo creando la carpeta de destino si hace falta."""
    source = Path(source)
    destination = Path(destination)

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)

    return destination
