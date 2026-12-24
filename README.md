# Telemetry outages and intrusion detector sensitivity

**0.9.0-rc1 · Mazin Mohammed Hamid · Northern Technical University**

How much does a random feature-loss benchmark misstate the effect of a particular telemetry outage? The study compares groups of interarrival, payload, activity and TCP flag measurements with equal-size random controls, then approximately matches training information and redundancy. These are simulated outages on laboratory data.

Baseline [ed76f08](https://github.com/mazinalswady-glitch/IDS-Robustness-/tree/ed76f08b95ac17985afbf85e41b30ed869474ecc) contains the historical Word documents and code. The baseline release manifest and numbered reference file refer to that earlier study. Use SHA256SUMS for this candidate. The revised manuscript and supplement are separate from the software. No archival DOI is claimed.

## Reproduce the new analysis offline

Use Python 3.12 in this directory. The first two commands use only the standard library. Keep assertions enabled.

    python evidence_audit.py
    python -m unittest -v test_evidence
    python reproduce.py

The third command previews the training sequence. The audit verifies the original supplement by SHA-256, exports its 12 tables, reconciles the 48 and 120 reported contrasts with S11 and S12, and checks all 60 Thursday confusion matrices against the test counts. Values in S01–S12 retain the original precision.

| File in evidence/ | Interpretation |
| --- | --- |
| S01.csv through S12.csv | Transcribed table cells from the original Word supplement |
| interaction_bounds.csv | 24 model contrasts × three outcomes. Only Macro-F1 has exploratory bounds on p-values |
| membership_pairs.csv | Paired contrasts by membership of two payload features in each seed |
| operating_audit.csv | Recalculated fixed-threshold performance and all-benign counts |

Define each contrast as the semantic score minus the average score across 20 controls. D is the MLP_clean contrast minus the RF_median contrast. A positive D is compatible with both models losing performance. For matching summaries see S03. Candidate subsets can overlap the semantic group.

The common corrected-resampling factor is sqrt(1/12 + 0.5). By the triangle inequality on centered seed vectors, the paired standard deviation cannot exceed the sum of the marginal standard deviations. For nondegenerate contrasts, summing the corrected marginal half-widths therefore bounds the paired half-width. We add 0.0001 for the rounding of the two half-widths and 0.0001 for that of the two means. An absolute t lower bound uses the smallest plausible absolute mean and largest plausible SE. Holm is applied to the resulting two-sided upper tail bounds across 24 post hoc comparisons. These are sensitivity bounds under the original approximate model. They cannot recover the missing covariance, address model selection or establish deployment-level inference.

Seven adjusted upper bounds are below 0.05. Four unadjusted upper bounds fall below 0.05/192 as a further sensitivity check. The original 4/48 and expanded 16/120 counts are based on printed adjusted tests. The 35,160 historical evaluation rows come from overlapping samples. Their raw logs, training warnings and split indices are absent in this snapshot.

## Regenerate scores from provider data

Use an isolated, fresh copy with network access and the pinned scientific stack. This is a potentially long CPU run. The full training workflow was not repeated for this revision.

    python -m venv .venv
    # Windows PowerShell
    .\.venv\Scripts\Activate.ps1
    # On Linux or macOS instead use source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m unittest -v test_evidence test_validation
    python reproduce.py --train

The runner checks for pre-existing outputs and stops on failure. It fetches original sources with fixed hashes, checks ZIP integrity, records archive metadata and uses run_controls_v2.py for BOTH datasets. Legacy run_controls.py, download_thursday.py and historical Word builders are not part of this path. The latter can replace the evidence documents, so use them only in a disposable copy. Keep provider terms in force. Do not upload original traffic or private credentials.

To audit a complete, unrounded ranking_contrasts_by_seed.csv independently, run

    python evidence_audit.py results/ranking_contrasts_by_seed.csv

This additionally writes evidence/interaction_paired.csv. It requires 12 matching seeds for each model, dataset, family and comparator. It uses paired differences with the historical corrected t approximation. Constant vectors receive p = 1 as a non-rejection convention. Check rerun means against S12 before replacing the bounds in a paper. Retain both runs and document every discrepancy.

## Prospective external check

See EXTERNAL_VALIDATION.md. The code includes independent, group and mixed masking baselines. No new CICIoT2023 scores, exact MaskAug reproduction, public release or independent network replication are claimed in this candidate.

## Literature relevant to the revision

- Di et al., [MaskAug](https://doi.org/10.1177/0926227X261487917), 2026. The public abstract describes three augmentation operators.
- Tahir et al., [missing-data imputation](https://doi.org/10.1016/j.csa.2024.100063), 2025.
- Abonomi, [observability-conditioned detection](https://doi.org/10.59992/IJSR.2026.v5n12p6), 2026.

The contribution is the comparator-dependent difference between fitted pipelines. Group outages and training with missing features have prior art.
