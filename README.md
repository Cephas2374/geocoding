# Graph-Based Geocoding for Africa — QGIS Plugin & Python Pipeline

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![QGIS 3.x](https://img.shields.io/badge/QGIS-3.x-green.svg)](https://qgis.org/)

Automated geocoding and structured address generation for African cities using
graph-based street network topology, trained on European reference cities and
progressively adapted to sub-Saharan Africa.

---

## Paper

This repository accompanies:

> **Graph-Based Geocoding and Address Generation for Africa: A QGIS-Integrated Approach
> Using Street Network Topology Trained on European Reference Cities**
> Mwimangire C.B., Zephania A.E., Mutabesha E., Rawiel P., Schroder D.
> *ISPRS International Journal of Geo-Information (MDPI), 2025 (under review)*

### Key results

| Metric | V1 baseline | V5 final | Improvement |
|--------|------------|----------|-------------|
| EU–Africa quality gap | 0.214 | 0.098 | −54.2% |
| Named-street coverage (Africa) | 38.7% | 71.3% | +84.2% |
| Address completeness score | 0.521 | 0.683 | +31.1% |

---

## What this code does

1. Downloads street networks and building footprints from OpenStreetMap, Google Open Buildings, and Microsoft Building Footprints
2. Constructs primal graph G_p=(V_p, E_p) and dual graph G_d=(V_d, E_d)
3. Runs the Intersection Continuity Negotiation (ICN) algorithm for stroke detection
4. Applies four supervised ML classifiers (GBDT connectivity, Random Forest road-type, GBRT quality scoring)
5. Generates quality-scored addresses compliant with UPU S42 and ISO 19160-1:2015
6. Exports to OpenStreetMap XML, GeoJSON/GeoPackage, CSV

---

## Repository structure

```
urban_address_manager.py    Main CLI entry point
requirements.txt
core/
  address_assigner.py       Building-to-street assignment (GBDT)
  batch_processor.py        Multi-city batch pipeline
  cache_manager.py          OSM data caching
  config.py                 Configuration and constants
  database_manager.py       SQLite address database
  external_db_connector.py  PostGIS / external DB export
  format_converter.py       GeoJSON, OSM XML, CSV export
  logger.py                 Structured logging
  models.py                 ML classifier wrappers (GBDT, RF, GBRT)
  settings_manager.py       User settings persistence
  topology_corrector.py     Graph connectivity error correction
  undo_redo.py              Edit history manager
gui/
  main_dialog.py            QGIS PyQGIS plugin dialog
utils/
  geometry_utils.py         Shapely geometry helpers
  layer_utils.py            QGIS layer utilities
  validation.py             Address quality validation (Q formula)
examples/
  example_workflow.py       End-to-end usage example
tests/
  test_plugin.py            Unit tests
  test_improvements.py      V1-V5 regression tests
```

---

## Installation

```bash
git clone https://github.com/Cephas2374/geocoding.git
cd geocoding
pip install -r requirements.txt
```

Python 3.10+ required. See [INSTALL.md](INSTALL.md) for QGIS plugin setup.

---

## Quick start

```python
from core.batch_processor import BatchProcessor

proc = BatchProcessor(city='nairobi', country='Kenya')
proc.run_full_pipeline()
proc.export(format='geojson', output_path='nairobi_addresses.geojson')
```

See [examples/example_workflow.py](examples/example_workflow.py) for a full walkthrough.

---

## Pre-trained models

Model artefacts are too large for Git (the Random Forest classifier is 202 MB).
Download from the [Releases](https://github.com/Cephas2374/geocoding/releases) page:

| File | Size | Description |
|------|------|-------------|
| `connectivity_classifier.joblib` | 664 KB | GBDT — dead-end vs. connectivity error |
| `quality_regressor.joblib` | 952 KB | GBRT — address quality Q(A) |
| `roadtype_classifier.joblib` | 202 MB | Random Forest — 5-class road type |

Place downloaded files in `core/models/`.

---

## Study cities

| City | Country | Role | Buildings | Street edges |
|------|---------|------|-----------|--------------|
| Stuttgart | Germany | Training | 86,604 | 12,746 |
| Paris | France | Training | 102,206 | 14,812 |
| Bern | Switzerland | Training | 23,991 | 3,403 |
| Kigali | Rwanda | Training | 295,133 | 25,678 |
| Dakar | Senegal | Training | 185,646 | 26,288 |
| Kampala | Uganda | Training | 537,241 | 65,789 |
| Dar es Salaam | Tanzania | Test | 915,254 | 138,334 |
| Nairobi | Kenya | Test | 569,600 | 88,688 |
| Kinshasa | DRC | Test | 212,402 | 52,252 |
| Lagos | Nigeria | Test | 287,593 | 39,391 |

---

## Validation database

A cross-validation set of **1,000 verifiable addresses** of known organisations across
7 African cities (Nairobi, Lagos, Dar es Salaam, Kampala, Kigali, Dakar, Kinshasa) is
included as supplementary data and deposited on Zenodo (DOI assigned upon acceptance).

---

## Address quality formula

The quality score for a building address A_j is:

```
Q(A_j) = w1 * C(e_k) + w2 * T(e_k) + w3 * N(e_k) + w4 * H(b_j, e_k)
```

where C = connectivity, T = road-type, N = naming, H = geometric alignment,
and weights w1..w4 are learned from the European training cities.

---

## License

MIT. See [LICENSE](LICENSE).

---

## Citation

```bibtex
@article{mwimangire2025geocoding,
  title   = {Graph-Based Geocoding and Address Generation for Africa},
  author  = {Mwimangire, Cephas B. and Zephania, Albamo E. and
             Mutabesha, Eliel and Rawiel, Paul and Schr{\"o}der, Dietrich},
  journal = {ISPRS International Journal of Geo-Information},
  year    = {2025},
  publisher = {MDPI}
}
```

---

## Contact

Cephas B. Mwimangire · 42mwbi1mpg@hft-stuttgart.de  
HFT Stuttgart, Centre of Geodesy and Geoinformatics  
Universit&eacute; Evanglique en Afrique (UEA), Bukavu, DRC
