"""Punto de entrada del pipeline.

Uso:
    python main.py
    python main.py --skip-audit
    python main.py --file data/raw/otro_archivo.csv
"""

from src.trafico_rd.cli import main

if __name__ == "__main__":
    main()
