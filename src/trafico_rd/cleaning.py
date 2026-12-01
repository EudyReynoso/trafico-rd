"""Validación, normalización y transformación de los datos.

Flujo:
    CSV crudo (formato ancho)
        -> normalize_raw()
        -> to_long_format()
        -> trim_incomplete_year()
        -> validate_processed()
        -> CSV procesado (formato largo)
"""

import pandas as pd

from . import config


def _validate_raw_columns(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Verifica que el CSV tenga exactamente las columnas esperadas."""
    expected = set(config.RAW_COLUMNS)
    actual = set(df.columns)

    missing = expected - actual
    extra = actual - expected

    if missing or extra:
        details = []

        if missing:
            details.append(f"faltan {sorted(missing)}")

        if extra:
            details.append(f"sobran {sorted(extra)}")

        raise ValueError(
            f"{source}: estructura de columnas incorrecta "
            f"({'; '.join(details)})."
        )

    return df[config.RAW_COLUMNS].copy()


def normalize_raw(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Valida y convierte un CSV crudo a tipos seguros.

    - Limpia nombres de infracciones.
    - Convierte año y cantidades mensuales a enteros.
    - Rechaza valores vacíos, negativos, no numéricos o duplicados.
    """
    df = _validate_raw_columns(df, source)

    # --- Nombres de infracciones ---
    df["INFRACCIONES"] = (
        df["INFRACCIONES"]
        .astype("string")
        .str.strip()
    )

    if df["INFRACCIONES"].isna().any() or df["INFRACCIONES"].eq("").any():
        raise ValueError(f"{source}: hay infracciones sin nombre.")

    # --- Año ---
    df["AÑO"] = pd.to_numeric(df["AÑO"], errors="coerce")

    if df["AÑO"].isna().any():
        raise ValueError(f"{source}: hay registros con años inválidos.")

    if not df["AÑO"].mod(1).eq(0).all():
        raise ValueError(f"{source}: el campo AÑO contiene valores no enteros.")

    df["AÑO"] = df["AÑO"].astype("int64")

    # --- Cantidades mensuales ---
    for month in config.MONTHS:
        original = df[month]
        converted = pd.to_numeric(original, errors="coerce")

        invalid = original.notna() & converted.isna()

        if invalid.any():
            examples = original[invalid].head(5).tolist()
            raise ValueError(
                f"{source}: valores no numéricos en {month}: {examples}"
            )

        valid = converted.dropna()

        if (valid < 0).any():
            raise ValueError(
                f"{source}: hay cantidades negativas en {month}."
            )

        if not valid.mod(1).eq(0).all():
            raise ValueError(
                f"{source}: hay cantidades no enteras en {month}."
            )

        df[month] = converted.astype("Int64")

    # --- Clave única ---
    if df.duplicated(["INFRACCIONES", "AÑO"]).any():
        raise ValueError(
            f"{source}: hay combinaciones duplicadas de "
            "INFRACCIONES y AÑO."
        )

    return df


def to_long_format(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte el formato ancho (meses como columnas) a formato largo.

    Resultado: una fila por infracción, año y mes, con una fecha real.
    """
    long = df.melt(
        id_vars=["INFRACCIONES", "AÑO"],
        value_vars=config.MONTHS,
        var_name="MES",
        value_name="CANTIDAD",
    )

    long = long.rename(
        columns={
            "INFRACCIONES": "INFRACCION",
            "AÑO": "ANIO",
        }
    )

    long["MES_NUM"] = long["MES"].map(config.MONTH_TO_NUMBER).astype("int64")

    long["FECHA"] = pd.to_datetime(
        {
            "year": long["ANIO"],
            "month": long["MES_NUM"],
            "day": 1,
        },
        errors="coerce",
    )

    if long["FECHA"].isna().any():
        raise ValueError(
            "No se pudo construir la fecha para todos los registros."
        )

    long["CANTIDAD"] = long["CANTIDAD"].astype("Int64")

    long = long[config.OUTPUT_COLUMNS].copy()

    if long.duplicated(
        ["INFRACCION", "ANIO", "MES_NUM"]
    ).any():
        raise ValueError("Hay registros mensuales duplicados.")

    return long


def trim_incomplete_year(df: pd.DataFrame) -> pd.DataFrame:
    """Quita los meses finales del año más reciente que aún no tienen datos.

    Un mes se considera sin datos cuando la suma de todas las infracciones
    es cero. Solo se recortan los meses consecutivos al final del año más
    reciente: los ceros de años anteriores se conservan porque pueden ser
    datos reales.

    Ejemplo: si 2026 solo llega hasta octubre, se eliminan noviembre y
    diciembre de 2026, pero no los de 2018-2025.
    """
    if df.empty:
        return df

    last_year = int(df["ANIO"].max())

    totals = (
        df.loc[df["ANIO"] == last_year]
        .groupby("MES_NUM")["CANTIDAD"]
        .sum()
    )

    months_with_data = totals[totals > 0].index

    if months_with_data.empty:
        return df

    last_month_with_data = int(months_with_data.max())

    to_drop = (
        (df["ANIO"] == last_year)
        & (df["MES_NUM"] > last_month_with_data)
    )

    return df.loc[~to_drop].copy()


def sort_data(df: pd.DataFrame) -> pd.DataFrame:
    """Ordena cronológicamente por fecha y nombre de infracción."""
    return (
        df.sort_values(["FECHA", "INFRACCION"])
        .reset_index(drop=True)
    )


def validate_processed(df: pd.DataFrame) -> pd.DataFrame:
    """Valida el resultado final antes de exportarlo."""
    missing = set(config.OUTPUT_COLUMNS) - set(df.columns)

    if missing:
        raise ValueError(f"Faltan columnas en el resultado: {sorted(missing)}")

    key_columns = ["INFRACCION", "ANIO", "MES", "MES_NUM", "FECHA"]

    if df[key_columns].isna().any().any():
        raise ValueError("Hay valores nulos en columnas clave del resultado.")

    if df["CANTIDAD"].dropna().lt(0).any():
        raise ValueError("Hay cantidades negativas en el resultado.")

    if df.duplicated(["INFRACCION", "ANIO", "MES_NUM"]).any():
        raise ValueError("Hay registros duplicados en el resultado.")

    return df
