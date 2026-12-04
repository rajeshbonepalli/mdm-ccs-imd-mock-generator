# MDM / CCS Interval Data (IMD) Mock Payload Generator

A configurable CLI and Web UI tool for Oracle Utilities Meter Data Management (MDM) and Customer to Meter (C2M / CCS) QA engineers and developers. Generate realistic, properly formatted **Initial Measurement Data (IMD)** XML and JSON payloads with targeted VEE (Validation, Editing, and Estimation) edge cases.

## Features

- **Meter Types & Read Modes**: Supports **Interval** (5, 15, 30, 60-minute SPI) and **Scalar** (Register / TOU) meter configurations.
- **UOM & TOU Support**: Pre-configured for standard utility Units of Measure (`KWH`, `KW`, `KVARH`, `CCF`, `THERM`) and Time of Use periods (`ONPK`, `OFFPK`, `SHLDR`, or blank).
- **VEE Anomaly Injection**:
  - `clean`: Normal baseline consumption curve (diurnal residential/commercial profile).
  - `outage_4hr`: Simulates a 4-hour power outage (missing intervals or zero-read blocks with power-fail condition codes).
  - `spike`: Injects a high-consumption spike (e.g., 5x–10x normal threshold) to trigger High/Low VEE checks.
  - `negative`: Injects negative consumption values (reverse energy flow / net metering fault).
  - `missing_intervals`: Drops random or contiguous intervals to test gap detection and estimation rules.
  - `stale_read`: Repeats identical non-zero consumption values across intervals to trigger static/stuck meter checks.
- **Output Formats**:
  - **Oracle MDM/CCS IMD XML (`D1-InitialLoadIMD` / `IMDSeeder` schema style)** ready for batch file drop or Inbound Web Service (IWS) testing.
  - **JSON** representation for REST/API-based integration testing.
- **Zero External Dependencies**: Built purely with the Python 3 standard library (`http.server`, `xml.etree.ElementTree`, `json`, `argparse`).

## Quick Start

### 1. Run the Web UI (Recommended)
```bash
python3 app.py --ui
```
Open `http://localhost:8080` in your browser to configure parameters, preview the generated XML/JSON payload, and download files directly.

### 2. Run via CLI
Generate a 15-minute interval XML payload with a 4-hour outage:
```bash
python3 app.py \
  --device-id "MTR-987654321" \
  --mc-id "MC-1001" \
  --meter-type interval \
  --spi 15 \
  --uom KWH \
  --start "2026-12-01T00:00:00" \
  --end "2026-12-02T00:00:00" \
  --anomaly outage_4hr \
  --format xml \
  --output sample_outage.xml
```

Generate a Scalar TOU payload in JSON format:
```bash
python3 app.py \
  --device-id "MTR-SCALAR-01" \
  --mc-id "MC-2001" \
  --meter-type scalar \
  --uom KWH \
  --tou ONPK \
  --start "2026-11-01T00:00:00" \
  --end "2026-12-01T00:00:00" \
  --anomaly spike \
  --format json \
  --output scalar_spike.json
```

## Project Structure

```text
imd-mock-generator/
├── app.py              # Main entry point (CLI + built-in Web UI server)
├── generator.py        # Core IMD data engine, anomaly injectors, XML/JSON serializers
├── index.html          # Standalone web interface served by app.py --ui
├── tests/
│   └── test_generator.py # Unit tests covering interval math and VEE edge cases
└── README.md
```

## License
MIT License
