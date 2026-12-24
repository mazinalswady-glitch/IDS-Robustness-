"""One entry point for historical runs. Run only in a fresh copy."""
from pathlib import Path
import subprocess
import sys
import os
root=Path(__file__).resolve().parent
commands=[
    "fetch_data.py","prepare_temporal.py","run_semantic.py","run_temporal.py",
    "prepare_thursday.py","run_controls_v2.py --dataset rt","run_controls_v2.py --dataset thursday",
    "analyze_semantic.py","analyze_temporal.py","analyze_controls.py",
    "run_mechanism.py","analyze_mechanism.py","analyze_payload_membership.py",
    "audit_thursday_operating_point.py","analyze_ranking_contrasts.py",
    "make_supplement.py","audit_release.py",
    "evidence_audit.py results/ranking_contrasts_by_seed.csv"
]
if __name__=="__main__":
    if sys.argv[1:]!=["--train"]:
        print("Dry run. Use --train to download, fit, and audit in a clean directory.")
        print("\n".join(commands))
        sys.exit(0)
    for folder in ["grouped_results","temporal_results","control_results","thursday_controls",
                   "thursday_results","mechanism_results","figures","results","supplement"]:
        if (root/folder).exists():sys.exit(f"Preserve prior outputs. Use a fresh copy without {folder}.")
    env=dict(os.environ,PYTHONUTF8="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
    for line in commands:
        print("Running",line,flush=True)
        subprocess.run([sys.executable,*line.split()],cwd=root,check=True,env=env)
