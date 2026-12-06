"""
evaluation/compare_labels.py - how often the judge agrees with hand labels.

Reads results/labeling/labels_<dataset>.csv (filled in by you) and judge_key_<dataset>.csv.
In my_correctness and my_faithfulness write 1 (pass) or 0 (fail); blank rows are skipped.

Usage (from backend/):
    .venv/bin/python evaluation/compare_labels.py
"""
import argparse
from pathlib import Path

import pandas as pd

WORDS = {"1": True, "1.0": True, "true": True, "0": False, "0.0": False, "false": False}


def read(path: Path) -> pd.DataFrame:
    # Excel may save with ";" as the separator, depending on the system's region settings
    return pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig", dtype=str, keep_default_na=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="bg")
    dataset = parser.parse_args().dataset
    folder = Path(__file__).resolve().parent / "results" / "labeling"
    rows = read(folder / f"labels_{dataset}.csv").merge(
        read(folder / f"judge_key_{dataset}.csv"), on="item", validate="one_to_one"
    )

    for metric in ("correctness", "faithfulness"):
        mine = rows[f"my_{metric}"].str.strip().str.lower()
        unknown = sorted(set(mine) - set(WORDS) - {""})
        if unknown:
            raise SystemExit(f"my_{metric}: use 1 or 0, not {unknown}")
        labelled = rows[mine != ""]
        if labelled.empty:
            print(f"{metric}: nothing labelled yet")
            continue
        you = mine[mine != ""].map(WORDS)
        judge = labelled[metric].str.strip().str.lower().map(WORDS)
        lenient = labelled["item"][judge & ~you]
        harsh = labelled["item"][~judge & you]
        print(f"{metric}: agreed on {int((judge == you).sum())} of {len(labelled)}")
        print(f"  judge passed, you failed (too lenient): {len(lenient)} of {int((~you).sum())} you failed. "
              f"Items: {', '.join(lenient) or '-'}")
        print(f"  judge failed, you passed (too harsh):   {len(harsh)} of {int(you.sum())} you passed. "
              f"Items: {', '.join(harsh) or '-'}")


if __name__ == "__main__":
    main()
