# Intelligent Cloud FinOps Platform — INFO49971 Term Project

Floci (local AWS emulator) + Python + Streamlit.
This repo currently contains **Module 1 – Cloud Service Pricing Explorer** and
**Module 3 – Infrastructure Configuration Builder**. Module 4 (Cost Estimator) builds on both.

## Project structure

```
finops-platform/
├── app.py                         # Home page  (streamlit run app.py)
├── pages/1_Pricing_Explorer.py    # Module 1 UI
├── pages/3_Infrastructure_Builder.py  # Module 3 UI
├── core/scenarios.py              # Scenario model, validation, save/load (Module 3)
├── core/pricing.py                # Floci Pricing API: connect, discover, retrieve, flatten
├── core/storage.py                # Saves prices to data/prices.csv (shared with Modules 4 & 5)
├── config.py                      # Endpoint, credentials, services, file paths
├── data/fallback_prices.csv       # Documented price assumptions (labelled in the app)
├── scripts/check_floci.py         # Tests which Pricing operations your Floci supports
├── scripts/build_fallback_prices.py
├── data/scenarios/*.json          # Saved scenarios (3 samples created on first run)
├── tests/                         # pytest, no Floci needed
└── docker-compose.yml             # Runs Floci on port 4566
```

## Setup (macOS)

```bash
cd finops-platform
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # dummy credentials; Floci doesn't check them
```

### Start Floci

Use whichever you used in the labs:

```bash
docker compose up -d              # or: docker run -d -p 4566:4566 floci/floci:latest
# or, with the Floci CLI:  floci start
```

(If you use Colima: `colima start` first.)

### Check what your Floci version supports

```bash
python scripts/check_floci.py
```

This lists the services, regions and price rows Floci returns. Note: Floci's
**bundled pricing snapshot is small** (EC2 t3.micro/m5.large/c5.large, S3 Standard and
Lambda requests in us-east-1). Everything else falls back to documented assumptions.

### Run the app

```bash
streamlit run app.py
```

Open the **Pricing Explorer** page in the sidebar.

### Run the tests

```bash
pytest -q
```

## How Module 1 works

1. **Connect** — Boto3 `pricing` client with `endpoint_url=http://localhost:4566`.
2. **Discover** — `describe_services` lists services; `get_attribute_values` fills the
   region and filter dropdowns (instance type, OS, storage class…).
3. **Retrieve** — `get_products` with `TERM_MATCH` filters; each `PriceList` item is a JSON
   string that gets decoded.
4. **Flatten** — one row per price dimension, for both `OnDemand` and `Reserved` terms.
5. **Store** — "Save" merges results into `data/prices.csv` (no duplicates).

## Data labelling (required by the brief)

Every price row has a `source` column:

| Source | Meaning |
|---|---|
| `Floci Pricing API` | Actual response from the emulator |
| `Documented assumption` | Approximate AWS public list price (us-east-1) from `data/fallback_prices.csv`, used only when Floci has no price. Shaded orange in the app. |

Assumption prices are approximate and for coursework only; check them against
the AWS pricing pages before quoting them in the report.

## Shared price format (for Modules 4 and 5)

`data/prices.csv` columns:

`service_code, region, sku, configuration, description, pricing_model (OnDemand|Reserved),
lease_term, purchase_option, unit (Hrs, GB-Mo, Requests…), price_per_unit_usd,
begin_range, end_range, attributes (JSON), source, retrieved_at`

Example: monthly EC2 cost = `price_per_unit_usd × 730 hrs × instance count`.

## Module 3: Infrastructure Configuration Builder

Pick a scenario (or "+ New scenario"), set its name, region, department and environment,
then add resources. Supported services and what you can set:

| Service | Settings |
|---|---|
| EC2 | instance type, OS, count, hours per month, EBS type and GB per instance |
| S3 | storage class, GB-month, PUT and GET requests |
| Lambda | invocations, average duration (ms), memory (MB) |
| DynamoDB | read and write requests, storage GB |
| RDS | instance class, engine, Single/Multi-AZ, count, hours, storage GB |
| Load Balancer | count, hours, LCUs per hour |

Buttons: **Create/Save scenario**, **Save as new scenario** (for "what if" variants),
**Download JSON**, **Import** a JSON file, and **Delete** (tick "Confirm delete" first).

On first run, three sample scenarios from the brief are created: the Module 3 example
environment, E-commerce production and Customer Services serverless.

### Scenario file format (read by Module 4)

```json
{
  "id": "brief-example-environment", "name": "Brief example environment",
  "region": "us-east-1", "department": "Development", "environment": "Development",
  "resources": [
    {"id": "a1b2c3", "service": "AmazonEC2", "name": "App servers",
     "config": {"instanceType": "t3.small", "operatingSystem": "Linux", "count": 3,
                "hoursPerMonth": 730, "ebsVolumeType": "gp3", "ebsGB": 100}}
  ]
}
```

Assumption: a month is **730 hours** (24 x 365 / 12), the AWS convention.

## Working on this as a team

**Module owners**

| Module | Owner | Page file |
|---|---|---|
| 1 Pricing Explorer | Harry | `pages/1_Pricing_Explorer.py` |
| 3 Infrastructure Builder | Harry | `pages/3_Infrastructure_Builder.py` |
| 4 Cost Estimator | Harry | `pages/4_Cost_Estimator.py` |
| 5 Pricing Model Comparison | _teammate_ | `pages/5_Pricing_Comparison.py` |
| _other modules_ | _teammates_ | `pages/<number>_<Name>.py` |

**Adding your module**

1. Put your page in `pages/` named `<module number>_<Name>.py`. Streamlit adds it to the sidebar in number order.
2. Put reusable logic in `core/<your_module>.py` and tests in `tests/test_<your_module>.py`.
3. Use the shared data instead of hard-coding prices:
   - prices: `from core import storage; storage.load_saved_prices()` (see "Shared price format")
   - scenarios: `from core import scenarios; scenarios.list_scenarios()` (see "Scenario file format")
4. Label any simulated or assumed data, as the brief requires (`config.SOURCE_FLOCI` / `config.SOURCE_ASSUMPTION`).

**Git workflow**

```bash
git pull                              # get the latest before you start
git checkout -b module-5-pricing      # one branch per module
# ...work, then run: pytest -q
git add pages/5_Pricing_Comparison.py core/pricing_models.py tests/test_pricing_models.py
git commit -m "Module 5: pricing comparison page"
git push -u origin module-5-pricing   # then open a Pull Request on GitHub
```

Avoid editing someone else's module files without telling them. Shared files
(`config.py`, `core/pricing.py`, `core/scenarios.py`) should change through a Pull Request.
