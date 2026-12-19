# Intelligent Cloud FinOps Platform — INFO49971 Term Project

Floci (local AWS emulator) + Python + Streamlit.
This repo contains **Module 1 – Cloud Service Pricing Explorer**, **Module 3 – Infrastructure
Configuration Builder** and **Module 4 – Infrastructure Cost Estimator**.

## Project structure

```
finops-platform/
├── app.py                         # Home page  (streamlit run app.py)
├── pages/1_Pricing_Explorer.py    # Module 1 UI
├── pages/3_Infrastructure_Builder.py  # Module 3 UI
├── pages/4_Cost_Estimator.py      # Module 4 UI
├── core/scenarios.py              # Scenario model, validation, save/load (Module 3)
├── core/estimator.py              # Cost calculation per service (Module 4)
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

## Module 4: Infrastructure Cost Estimator

Pick a scenario from Module 3 and a pricing model (On-Demand, or Reserved 1 yr No Upfront
for EC2/RDS). The page shows estimated **hourly, daily, monthly and annual** cost, a
breakdown **by service** and **by resource**, every line item with its price source, and a
comparison of all scenarios. Results download as CSV or JSON.

Click **Refresh prices from Floci** in the sidebar so EC2, S3 and Lambda use actual Floci
prices instead of assumptions.

### How each service is priced

| Service | Components | Quantity |
|---|---|---|
| EC2 | instance hours, EBS storage | count x hours; count x GB |
| S3 | storage, PUT and GET requests | GB-month; requests |
| Lambda | requests, compute duration | invocations; invocations x seconds x GB memory |
| DynamoDB | read units, write units, storage | requests (1 unit each); GB |
| RDS | instance hours, storage | count x hours (x2 Multi-AZ); GB (x2 Multi-AZ) |
| Load Balancer | LB hours, LCU hours | count x hours; x average LCUs |

`monthly = quantity x unit price`, `hourly = monthly / 730`, `daily = monthly / 30.42`,
`annual = monthly x 12`. Worked example from the brief: 3 x $0.05/h x 730 h = **$109.50/month**
(this exact case is a unit test in `tests/test_estimator.py`).

**Assumptions** (also shown on the page): 730-hour month; us-east-1 USD list prices; data
transfer, taxes, free tier and discounts excluded; Multi-AZ RDS = 2x Single-AZ; other regions
use us-east-1 prices as a proxy (flagged on each line). Components with no known price are
shown in red and counted as $0, never hidden.

### For Module 5 (Pricing Model Comparison)

```python
from core import estimator, scenarios
s = scenarios.load_scenario("e-commerce-production")
on_demand = estimator.estimate_scenario(s, pricing_model="OnDemand")
reserved  = estimator.estimate_scenario(s, pricing_model="Reserved")
savings   = on_demand.monthly - reserved.monthly
on_demand.to_frame()   # line items as a DataFrame
```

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
