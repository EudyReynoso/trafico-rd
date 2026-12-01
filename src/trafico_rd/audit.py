"""Auditoría de cambios entre dos versiones del archivo crudo.

Compara la versión anterior contra la nueva y devuelve un DataFrame con
cada cambio detectado: registros nuevos, eliminados o valores modificados.
"""

import pandas as pd

from . import config

AUDIT_COLUMNS = [
    "INFRACCIONES",
    "AÑO",
    "TIPO_CAMBIO",
    "COLUMNA",
    "VALOR_ANTERIOR",
    "VALOR_NUEVO",
]


def _build_records(df: pd.DataFrame, change_type: str) -> pd.DataFrame:
    """Construye filas de auditoría para registros nuevos o eliminados."""
    return pd.DataFrame(
        {
            "INFRACCIONES": df["INFRACCIONES"].reset_index(drop=True),
            "AÑO": df["AÑO"].reset_index(drop=True),
            "TIPO_CAMBIO": change_type,
            "COLUMNA": None,
            "VALOR_ANTERIOR": None,
            "VALOR_NUEVO": None,
        }
    )


def compare_versions(
    old: pd.DataFrame,
    new: pd.DataFrame,
) -> pd.DataFrame:
    """Devuelve un DataFrame con las diferencias entre dos versiones."""
    merged = old.merge(
        new,
        on=["INFRACCIONES", "AÑO"],
        how="outer",
        suffixes=("_ANTERIOR", "_NUEVO"),
        indicator=True,
        validate="one_to_one",
    )

    frames: list[pd.DataFrame] = []

    removed = merged[merged["_merge"] == "left_only"]

    if not removed.empty:
        frames.append(
            _build_records(removed, "REGISTRO_ELIMINADO")
        )

    added = merged[merged["_merge"] == "right_only"]

    if not added.empty:
        frames.append(
            _build_records(added, "REGISTRO_NUEVO")
        )

    both = merged[merged["_merge"] == "both"]

    for month in config.MONTHS:
        previous = both[f"{month}_ANTERIOR"]
        current = both[f"{month}_NUEVO"]

        # NaN y NaN representan el mismo valor (mes sin dato en ambas).
        same = (
            (previous.isna() & current.isna())
            | (
                previous.notna()
                & current.notna()
                & previous.eq(current)
            )
        )

        changed = both[~same.fillna(False)]

        if changed.empty:
            continue

        frames.append(
            pd.DataFrame(
                {
                    "INFRACCIONES": changed["INFRACCIONES"].reset_index(
                        drop=True
                    ),
                    "AÑO": changed["AÑO"].reset_index(drop=True),
                    "TIPO_CAMBIO": "VALOR_MODIFICADO",
                    "COLUMNA": month,
                    "VALOR_ANTERIOR": changed[
                        f"{month}_ANTERIOR"
                    ].reset_index(drop=True),
                    "VALOR_NUEVO": changed[
                        f"{month}_NUEVO"
                    ].reset_index(drop=True),
                }
            )
        )

    if not frames:
        return pd.DataFrame(columns=AUDIT_COLUMNS)

    audit = pd.concat(frames, ignore_index=True)

    return audit[AUDIT_COLUMNS]


def summarize(audit: pd.DataFrame) -> pd.DataFrame:
    """Resume los cambios por tipo y columna para mostrarlos en consola."""
    if audit.empty:
        return pd.DataFrame(columns=["TIPO_CAMBIO", "COLUMNA", "CAMBIOS"])

    return (
        audit.groupby(["TIPO_CAMBIO", "COLUMNA"], dropna=False)
        .size()
        .reset_index(name="CAMBIOS")
    )
