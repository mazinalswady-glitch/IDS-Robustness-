# External validation protocol • proposed before running the new dataset

This protocol follows inspection of RT and LYCOS. It is unregistered. No CICIoT2023 experimental results accompany the revision.

## Source and scope

Use the official [CICIoT2023 dataset](https://www.unb.ca/cic/datasets/iotdataset-2023.html) and report its citation, source filenames, release, extraction and SHA-256. Select a CSV or a fixed concatenation of complete CSV shards in a documented order before looking at performance. The current implementation loads a file in memory. A single shard only supports a scoped replication. Do not generalize it to the full corpus.

Use the original binary mapping BenignTraffic versus all other labeled records. Check the raw label counts in design.json against the provider taxonomy. The parser uses a predictor allowlist, removes duplicate vector/target pairs and groups identical numerical inputs, including conflicting labels, before splitting 60/20/20. It rejects non-finite inputs. This split does not guarantee independence across hosts, time or captures.

## Execution

Use Python 3.12 with requirements.txt. Substitute the locally verified hash and file location.

    python validate_ciciot.py INPUT.csv --sha256 SHA256 --out external_24k
    python validate_ciciot.py INPUT.csv --sha256 SHA256 --out external_6k --cap 6000

The two runs use the same split seeds. Caps are 24,000/6,000/12,000 and 6,000/1,500/3,000 for training, calibration and testing, respectively. Report actual sizes, class balance and warnings. A cap of zero retains all partition rows. A file too small for both budgets cannot establish sample-size stability. Runs vary four separate pseudorandom streams, paired across pipelines within a seed. Repeated splits remain dependent and do not decompose variance components.

## Estimands and comparisons

- Primary descriptive target for transfer is MLP_clean minus RF_median in the semantic-minus-uniform Macro-F1 contrast for IAT at threshold 0.5. Report all 12 seed values and their mean. IAT is one field in this schema. It is an analogy to the RT family and cannot validate the full interarrival mechanism. No correlation match exists for a singleton.
- Packet-length summaries and flag counters are secondary. No proxy is substituted for an absent activity family. Report the available predictor list, draw identities and matching discrepancies. Descriptors use training-only binned marginal mutual information, constant fraction and absolute rank correlation. The non-target pool can partially overlap target fields. Preserve poor matches.
- Use RF_median, Hist_native and MLP_clean. Compare MLP_repeat, MLP_mask, MLP_group and MLP_mix with exactly two training copies and 60 fixed epochs each. All use the same architecture, shuffling seed and batch size. MLP_clean uses one copy and is a reference, not the update-matched comparator.
- Each transformed copy uses a 30% independent median mask, one uniformly selected family per observation, or both followed by 10% proportional Gaussian noise on values differing from the training median. This mixed benchmark uses its own schedule. It is not a MaskAug reproduction.
- Report attack recall, false-positive rate, Macro-F1, AUROC, AP and Brier score for every family, alongside clean values. Report both the fixed threshold and the threshold chosen by Youden's index on the clean calibration split. Do not retune on corrupted test labels. Report class counts and all-benign failures.

Keep row indices, draw logs, seed means, model interactions and all negative outcomes. Do not pool the external results into the historical 48 or 120 tests. An additional time- or device-disjoint evaluation requires provenance fields absent from the numerical CSV and should be reported separately.
