# Cross-Network Intrusion Detection

CS434 Data Science project, MedTech, Computer System Engineering.

Can one detector protect different networks? We learn from **five public datasets (112 million rows)** recorded in five
network environments, detect cyberattacks, name their type, explain every decision, and measure what still works on a
network the model has never seen. The project follows the CRISP-DM process.

**Start here:** [project report (PDF)](report/complete/cross_network_intrusion_report.pdf) · [notebooks](notebooks/README.md) · [dashboard](#dashboard)

![Dashboard: a detected attack and the reasons of the decision](docs/images/dashboard_detect.png)

## Research questions and answers

**Main question:** how can traffic collected from different network environments be used to detect cyberattacks and identify
their type reliably, including on networks the detection model has never seen?

| Question | Answer |
|---|---|
| **SQ1.** What reveals an attack? | The service used (port) and the connection flags. The size of the packets then tells which type it is. |
| **SQ2.** Does the same attack behave the same way everywhere? | No. A detector of one network scores 0.88 to 1.00 (macro-F1) at home and 0.20 to 0.74 on the other networks. |
| **SQ3.** How accurate is the model? | Accurate on the networks it learned (table below). Not reliable on a new network: macro-F1 falls to 0.18 to 0.62. |

Final model, a random forest chosen on the validation part, on the test part:

| Data | Attacks caught | Normal traffic flagged | Correct attack / normal | Correct type |
|---|---|---|---|---|
| NetFlow (4 networks merged) | 98.8 % | 5.7 % | 95.7 % | 95.6 % |
| CICIoT2023 (smart devices) | 96.9 % | 19.7 % | 96.1 % | 93.9 % |

## Team

| Member | Responsible for |
|---|---|
| Ahmed Hamouda | Business understanding; UNSW-NB15 and CSE-CIC-IDS2018; cleaning, merge, exploratory analysis and features of the NetFlow data; modelling; dashboard |
| Cyrine Chabbar | Understanding and quality checks of ToN-IoT and BoT-IoT; comparison of the datasets |
| Yassine Mtibaa | CICIoT2023: understanding, cleaning, exploratory analysis and feature engineering |

## Phases

| # | Phase |
|---|---|
| 1 | Business understanding — context, problem, research questions, success criteria |
| 2 | Data understanding — rows and columns, data types and units, problems, solutions (without code) |
| 3 | Data preprocessing — handle every problem with code, outliers, merging / integration decisions |
| 4 | Exploratory data analysis — descriptive statistics and plots, correlations, relationships, hypothesis tests |
| 5 | Feature engineering — selection, extraction / creation / encoding, scaling / transformation, final feature set |
| 6 | Presentation |
| 7 | Report |
| 8 | Modelling — baselines, random forest, gradient boosting, test on unseen networks and unseen attack types |
| 9 | Deployment — interactive dashboard that detects attacks and explains each decision |

## Project documents

| Document | Content |
|---|---|
| [**Project report (PDF)**](report/complete/cross_network_intrusion_report.pdf) | **The complete project, from the question to the dashboard** |
| [Datasets](docs/datasets.md) | Description, provenance, size and known issues of each dataset |
| [Attack taxonomy](docs/attack_taxonomy.md) | All 54 attacks described and grouped into 9 families |
| [Phase 1 — Business understanding](docs/phase1_business_understanding.md) | Context, problem, research questions, success criteria |
| [Phase 2 — Data understanding](docs/phase2_data_understanding.md) | Checks 2.1–2.5 for every dataset, cross-dataset comparison |
| [NetFlow data problems (PDF)](report/data_problems/phase2_data_problems.pdf) | Every NetFlow problem with evidence and the approved decision, before and after the merge |
| [NetFlow feature dictionary](docs/netflow_feature_dictionary.md) | The 53 NetFlow v3 features: meaning, unit, type, what happened to each |
| [CICIoT2023 feature dictionary](docs/ciciot_feature_dictionary.md) | The 39 CICIoT2023 features |
| [Phase 4 — EDA, NetFlow](docs/phase4_eda_netflow.md) · [report (PDF)](report/eda/phase4_eda_report.pdf) | Statistics, plots, correlation, hypothesis tests of the merged NetFlow data |
| [Phase 5 — Feature engineering, NetFlow](docs/phase5_features_netflow.md) · [report (PDF)](report/features/phase5_features_report.pdf) · [explained (PDF)](report/features/phase5_explained.pdf) | Creation, encoding, scaling, selection, final 44 features |
| [Decision log](docs/decision_log.md) | Every cleaning, integration, EDA and feature decision |
| [Notebook guide](notebooks/README.md) | Every notebook, its owner and the run order |

## Datasets

| Key | Dataset | Network | Flows | Owner |
|---|---|---|---|---|
| `UNSW` | NF-UNSW-NB15-v3 | Mixed lab | 2,365,424 | Ahmed Hamouda |
| `CIC18` | NF-CSE-CIC-IDS2018-v3 | Enterprise / office | 20,115,529 | Ahmed Hamouda |
| `ToN` | NF-ToN-IoT-v3 | IoT / industrial | 27,520,260 | Cyrine Chabbar |
| `BoT` | NF-BoT-IoT-v3 | IoT botnet | 16,933,808 | Cyrine Chabbar |
| `IoT23` | CICIoT2023 | Real IoT devices | 45,019,243 packet windows | Yassine Mtibaa |

The four NetFlow v3 datasets are merged into one. CICIoT2023 has different features, so it is
analysed separately and linked through the shared taxonomy. Details in [datasets.md](docs/datasets.md).

**The data is not stored in this repository** (GitHub rejects files over 100 MB). Download it from
the official sources and put the files in `data/raw/` with the names listed in `src/config.py`:

- NetFlow v3 (University of Queensland): https://staff.itee.uq.edu.au/marius/NIDS_datasets/ — use the **v3** links
- CICIoT2023 (Canadian Institute for Cybersecurity): https://www.unb.ca/cic/datasets/iotdataset-2023.html — the `MERGED_CSV` folder only, into `data/raw/CICIoT2023/`

Then rebuild the processed files by running the notebooks in the order given in [notebooks/README.md](notebooks/README.md).

## Repository structure

```
├── src/                     Shared code: config.py (cleaning rules and attack families), redundancy.py (feature selection),
│                            inference.py (raw traffic → explained prediction), build_dashboard_assets.py (final models),
│                            new_attack_test.py (test on unseen attack types)
├── notebooks/               The analysis, numbered in run order (see notebooks/README.md)
├── dashboard/               Streamlit dashboard, one file per page in views/
├── models/                  Description of the final models (the model files are over 1 GB and are rebuilt, see Dashboard)
├── data/                    raw/ and processed/: downloaded and rebuilt files, not in the repository
├── tables/                  Quality reports and result tables (CSV)
├── figures/                 Plots
├── docs/                    Dataset and attack descriptions, phase write-ups, decision log
└── report/                  Project report and phase reports (PDF)
```

## Setup

Python 3.12, about 16 GB of memory for the full data.

```bash
git clone https://github.com/Ahmed-Hammoda/cross-network-intrusion-analysis.git
cd cross-network-intrusion-analysis
pip install -r requirements.txt
```

The notebooks can be read on GitHub with all their outputs. To run them again, download the datasets (see above) and follow
the [run order](notebooks/README.md#run-order-to-rebuild-the-data).

## Dashboard

```bash
python -m src.build_dashboard_assets   # once, after the notebooks: trains and saves the final models (about 10 minutes)
streamlit run dashboard/app.py         # opens http://localhost:8501
```

| Page | What it does |
|---|---|
| Overview | Main scores and workflow |
| Load data | Open the test traffic or your own CSV file, with automatic checks |
| Train and test | Train a model with your settings, hide a network or an attack type, and see the scores |
| Detect and explain | Decision of the final model, its reasons, and the effect of changing a value |
| Live monitor | Replay traffic and control the alert level |
| Results | Answers to the research questions |

`python -m dashboard.check` verifies the models on raw files and that every explanation adds up to the prediction.

## Method rules

1. Every dataset goes through the same functions of `src/config.py`, so differences between networks come from the traffic, not from the cleaning.
2. Identical feature vectors always stay in the same part (70 % training, 15 % validation, 15 % test).
3. The model is chosen on the validation part, before the test part is opened.
4. IP addresses, times and lab settings are never features.
5. Every decision is written in the [decision log](docs/decision_log.md).

## References

- Luay, M. et al. (2025). *Temporal Analysis of NetFlow Datasets for Network Intrusion Detection Systems*. arXiv:2503.04404.
- Neto, E.C.P. et al. (2023). *CICIoT2023: A Real-Time Dataset and Benchmark for Large-Scale Attacks in IoT Environment*. Sensors 23(13), 5941.
