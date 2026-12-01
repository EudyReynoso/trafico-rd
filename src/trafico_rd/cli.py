"""Interfaz de línea de comandos del pipeline."""

import argparse
from pathlib import Path

from . import config
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Limpia los datos de infracciones de tránsito de DIGESETT "
            "y genera el CSV listo para analizar."
        )
    )

    parser.add_argument(
        "--file",
        type=Path,
        default=config.DEFAULT_RAW_FILE,
        help="CSV crudo más reciente (por defecto: %(default)s).",
    )

    parser.add_argument(
        "--previous",
        type=Path,
        default=config.DEFAULT_PREVIOUS_FILE,
        help="CSV crudo de la versión anterior para auditar (por defecto: %(default)s).",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=config.DEFAULT_OUTPUT_FILE,
        help="Ruta del CSV procesado (por defecto: %(default)s).",
    )

    parser.add_argument(
        "--audit-output",
        type=Path,
        default=config.DEFAULT_AUDIT_FILE,
        help="Ruta del CSV de auditoría (por defecto: %(default)s).",
    )

    parser.add_argument(
        "--skip-audit",
        action="store_true",
        help="No compara con la versión anterior.",
    )

    return parser


def main() -> None:
    args = build_parser().parse_args()

    run_pipeline(
        raw_file=args.file,
        previous_file=args.previous,
        output_file=args.output,
        audit_file=args.audit_output,
        compare=not args.skip_audit,
    )
