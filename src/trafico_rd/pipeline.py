"""Orquestación del pipeline de datos de tránsito.

Fases:
    1. Cargar el CSV crudo más reciente.
    2. Validar y normalizar el crudo.
    3. Auditar contra la versión anterior (opcional).
    4. Transformar a formato largo y recortar meses incompletos.
    5. Exportar el CSV procesado.
    6. Cargar a base de datos (pendiente, fuera de alcance por ahora).
"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import audit as audit_module
from . import cleaning, config, io


@dataclass(frozen=True)
class PipelineResult:
    """Resultado de una ejecución del pipeline."""

    processed: pd.DataFrame
    audit: pd.DataFrame | None
    output_path: Path
    audit_path: Path | None


def run_pipeline(
    raw_file: str | Path = config.DEFAULT_RAW_FILE,
    previous_file: str | Path = config.DEFAULT_PREVIOUS_FILE,
    output_file: str | Path = config.DEFAULT_OUTPUT_FILE,
    audit_file: str | Path = config.DEFAULT_AUDIT_FILE,
    compare: bool = True,
) -> PipelineResult:
    """Ejecuta todas las fases de limpieza y deja los datos listos."""
    raw_file = Path(raw_file)
    previous_file = Path(previous_file)
    output_file = Path(output_file)
    audit_file = Path(audit_file)

    print("=" * 60)
    print("PIPELINE TRAFICO RD")
    print("=" * 60)

    # --------------------------------------------------------
    # FASE 1 y 2: cargar y normalizar el archivo más reciente
    # --------------------------------------------------------
    print(f"\n[1/4] Cargando datos: {raw_file.name}")

    raw = io.load_raw_csv(raw_file)
    current = cleaning.normalize_raw(raw, source=raw_file.name)

    print(f"      Registros crudos: {len(current)}")
    print(f"      Infracciones: {current['INFRACCIONES'].nunique()}")
    print(f"      Años: {int(current['AÑO'].min())} - {int(current['AÑO'].max())}")

    # --------------------------------------------------------
    # FASE 3: auditar contra la versión anterior (opcional)
    # --------------------------------------------------------
    audit_df: pd.DataFrame | None = None

    if compare:
        print(f"\n[2/4] Auditando contra: {previous_file.name}")

        previous_raw = io.load_raw_csv(previous_file)
        previous = cleaning.normalize_raw(
            previous_raw,
            source=previous_file.name,
        )

        audit_df = audit_module.compare_versions(previous, current)

        io.save_csv(audit_df, audit_file)

        print(f"      Cambios detectados: {len(audit_df)}")

        summary = audit_module.summarize(audit_df)

        if not summary.empty:
            print(summary.to_string(index=False))

        print(f"      Auditoría: {audit_file}")
    else:
        print("\n[2/4] Auditoría omitida (--skip-audit)")
        audit_file = None

    # --------------------------------------------------------
    # FASE 4: transformar y limpiar
    # --------------------------------------------------------
    print("\n[3/4] Transformando a formato largo...")

    processed = cleaning.to_long_format(current)
    processed = cleaning.trim_incomplete_year(processed)
    processed = cleaning.sort_data(processed)
    processed = cleaning.validate_processed(processed)

    print(f"      Registros procesados: {len(processed)}")
    print(f"      Columnas: {list(processed.columns)}")

    # --------------------------------------------------------
    # FASE 5: exportar
    # --------------------------------------------------------
    io.save_csv(
        processed,
        output_file,
        date_format=config.OUTPUT_DATE_FORMAT,
    )

    print(f"\n[4/4] CSV procesado: {output_file}")

    # --------------------------------------------------------
    # FASE 6: carga a base de datos (pendiente)
    # --------------------------------------------------------
    # Cuando se implemente la carga, esta sería la última fase:
    #
    #     from . import database
    #     database.load_infracciones(processed)
    #
    # Por ahora el pipeline termina dejando el CSV listo para analizar.

    print("\n" + "=" * 60)
    print("PIPELINE FINALIZADO CORRECTAMENTE")
    print("=" * 60)

    return PipelineResult(
        processed=processed,
        audit=audit_df,
        output_path=output_file,
        audit_path=audit_file,
    )
