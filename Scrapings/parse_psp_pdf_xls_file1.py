"""
Parser for the reports in Dataset/Raw/File1_Raw (historical PDFs and early XLS files).

They use the same formats as File2_Raw, so this reuses that parser. It stays a script of
its own because Pipeline/build_all.py runs the two raw folders as separate steps.

Usage: same as parse_psp_pdf_xls_file2.py
"""

from parse_psp_pdf_xls_file2 import _reconcile_daily, build_dataset, main, parse_file

__all__ = ["_reconcile_daily", "build_dataset", "main", "parse_file"]

if __name__ == "__main__":
    main()
