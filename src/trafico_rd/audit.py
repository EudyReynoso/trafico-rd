"""Auditoría e integridad entre dos snapshots del archivo crudo.

Compara el snapshot anterior con el actual y clasifica cada cambio:

- MES_AGREGADO: el mes no tenía datos (0 o vacío) y ahora sí.
- VALOR_CORREGIDO: el mes tenía un valor y ahora tiene otro distinto.
- DATO_ELIMINADO: el mes tenía un valor y ahora quedó en 0 o vacío.
- REGISTRO_NUEVO: infracción/año que no existía.
- REGISTRO_ELIMINADO: infracción/año que desapareció.

También valida que la actualización no pierda datos: sin claves perdidas,
sin valores positivos que pasen a cero y sin retroceder en el tiempo.
"""

import pandas as pd

from . import config

KEY_COLUMNS = ["INFRACCIONES", "AÑO"]

AUDIT_COLUMNS = [
    "INFRACCIONES",
    "AÑO",
    "TIPO_CAMBIO",
    "COLUMNA",
    "VALOR_ANTERIOR",
    "VALOR_NUEVO",
]


def _merge_snapshots(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Une dos snapshots por su clave para comparar valor por valor."""
    return old.merge(
        new,
        on=KEY_COLUMNS,
        how="outer",
        suffixes=("_ANTERIOR", "_NUEVO"),
        indicator=True,
        validate="one_to_one",
    )


def _format_examples(df: pd.DataFrame, limit: int = 5) -> str:
    """Devuelve una muestra legible de claves para los mensajes de error."""
    examples = []

    for name, year in df[KEY_COLUMNS].head(limit).itertuples(index=False):
        examples.append(f"{name} ({year})")

    return ", ".join(examples)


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


def _build_changes(
    both: pd.DataFrame,
    month: str,
    mask: pd.Series,
    change_type: str,
) -> pd.DataFrame:
    """Construye filas de auditoría para un mes y un tipo de cambio."""
    changed = both.loc[mask]

    return pd.DataFrame(
        {
            "INFRACCIONES": changed["INFRACCIONES"].reset_index(drop=True),
            "AÑO": changed["AÑO"].reset_index(drop=True),
            "TIPO_CAMBIO": change_type,
            "COLUMNA": month,
            "VALOR_ANTERIOR": changed[
                f"{month}_ANTERIOR"
            ].reset_index(drop=True),
            "VALOR_NUEVO": changed[
                f"{month}_NUEVO"
            ].reset_index(drop=True),
        }
    )


def compare_versions(
    old: pd.DataFrame,
    new: pd.DataFrame,
) -> pd.DataFrame:
    """Devuelve un DataFrame con los cambios entre dos snapshots."""
    merged = _merge_snapshots(old, new)

    frames: list[pd.DataFrame] = []

    removed = merged[merged["_merge"] == "left_only"]

    if not removed.empty:
        frames.append(_build_records(removed, "REGISTRO_ELIMINADO"))

    added = merged[merged["_merge"] == "right_only"]

    if not added.empty:
        frames.append(_build_records(added, "REGISTRO_NUEVO"))

    both = merged[merged["_merge"] == "both"]

    for month in config.MONTHS:
        previous = both[f"{month}_ANTERIOR"].fillna(0)
        current = both[f"{month}_NUEVO"].fillna(0)

        previous_missing = previous.eq(0)
        current_missing = current.eq(0)

        added_month = previous_missing & ~current_missing
        removed_month = ~previous_missing & current_missing
        corrected = (
            ~previous_missing
            & ~current_missing
            & previous.ne(current)
        )

        if added_month.any():
            frames.append(
                _build_changes(both, month, added_month, "MES_AGREGADO")
            )

        if removed_month.any():
            frames.append(
                _build_changes(both, month, removed_month, "DATO_ELIMINADO")
            )

        if corrected.any():
            frames.append(
                _build_changes(both, month, corrected, "VALOR_CORREGIDO")
            )

    if not frames:
        return pd.DataFrame(columns=AUDIT_COLUMNS)

    audit = pd.concat(frames, ignore_index=True)

    return audit[AUDIT_COLUMNS]


def _last_period(df: pd.DataFrame) -> tuple[int, int]:
    """Último (año, mes) con algún dato mayor que cero."""
    totals = df[config.MONTHS].fillna(0)
    active = totals.sum(axis=1) > 0

    if not active.any():
        return (0, 0)

    active_df = df.loc[active]
    last_year = int(active_df["AÑO"].max())

    month_totals = (
        active_df.loc[active_df["AÑO"] == last_year, config.MONTHS]
        .fillna(0)
        .sum()
    )

    months_with_data = [
        month for month in config.MONTHS
        if month_totals[month] > 0
    ]

    if not months_with_data:
        return (last_year, 0)

    last_month = months_with_data[-1]

    return (last_year, config.MONTH_TO_NUMBER[last_month])


def _format_period(period: tuple[int, int]) -> str:
    """Formatea (año, mes) como '2026-10'."""
    year, month = period

    if year == 0:
        return "sin datos"

    if month == 0:
        return str(year)

    return f"{year}-{month:02d}"


def validate_integrity(
    previous: pd.DataFrame,
    current: pd.DataFrame,
) -> None:
    """Lanza ValueError si la actualización pierde datos o retrocede.

    Comprobaciones bloqueantes:
    1. No desaparecen claves (INFRACCIONES + AÑO).
    2. Ningún valor positivo pasa a 0 o vacío.
    3. El snapshot actual no termina antes que el anterior.
    """
    merged = _merge_snapshots(previous, current)

    removed = merged[merged["_merge"] == "left_only"]

    if not removed.empty:
        raise ValueError(
            f"El snapshot actual perdió {len(removed)} registros respecto "
            f"al anterior: {_format_examples(removed)}"
        )

    both = merged[merged["_merge"] == "both"]

    for month in config.MONTHS:
        old_values = both[f"{month}_ANTERIOR"].fillna(0)
        new_values = both[f"{month}_NUEVO"].fillna(0)

        lost = both[(old_values > 0) & (new_values == 0)]

        if not lost.empty:
            raise ValueError(
                f"El snapshot actual perdió datos en {month} para "
                f"{len(lost)} registros: {_format_examples(lost)}"
            )

    previous_last = _last_period(previous)
    current_last = _last_period(current)

    if current_last < previous_last:
        raise ValueError(
            "El snapshot actual termina antes que el anterior "
            f"({_format_period(current_last)} < "
            f"{_format_period(previous_last)})."
        )


def summarize(audit: pd.DataFrame) -> pd.DataFrame:
    """Resume los cambios por tipo y columna para mostrarlos en consola."""
    if audit.empty:
        return pd.DataFrame(columns=["TIPO_CAMBIO", "COLUMNA", "CAMBIOS"])

    return (
        audit.groupby(["TIPO_CAMBIO", "COLUMNA"], dropna=False)
        .size()
        .reset_index(name="CAMBIOS")
    )
