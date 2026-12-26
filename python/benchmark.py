"""Write measured per-image results (not a real-world accuracy estimate)."""
import csv
import argparse
from pathlib import Path
from test_anpr import evaluate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("output/python_benchmark.csv"))
    args=p.parse_args()
    rows=evaluate()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"{sum(r['exact'] for r in rows)}/{len(rows)} fixture checks passed; {args.out}")

if __name__=="__main__":
    main()
