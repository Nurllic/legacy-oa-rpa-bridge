# Legacy OA System Data Integration — Architecture, Key Interface & Feasibility Proof

> This repository is **not** a production-ready large-scale RPA product. Instead, it documents the **architecture, the key integration interface, and a feasibility proof** of how to integrate business data out of a legacy OA system that exposes no open API.
>
> The full production version (multi-account polling, containerized scheduling, backfill rollback, message push, etc.) is intentionally excluded. This repository keeps only the most reusable, most valuable, and easiest-to-reproduce core.

## Background & Approach

Many enterprise-internal OA systems provide no external open API, yet all business data is already presented in the web frontend. The approach is therefore straightforward:

**Use browser automation (RPA) to simulate human interaction, extract page data into structured records, and synchronize them to a programmatically accessible collaboration platform (e.g. an enterprise multi-dimensional table service).**

End-to-end data pipeline:

```
Legacy business system (web frontend, no open API)
    │  Headless browser automation (key challenge: nested document structure localization)
    ▼
Structured records (JSON, incrementally deduplicated by a unique business key)
    │  Standard HTTP interface
    ▼
Target collaboration platform's multi-dimensional table (queryable / shareable)
    │  Notification (Webhook)
    ▼
Business alert push
```

### Three Key Technical Highlights (where the real value lies)

1. **Target pages widely use multi-level nested document structures (iframes)**
   The "dynamic table container" of a list and the "nested field elements" of a detail view both live inside child documents (frames), so locating them directly in the main document fails.
   **Solution: iterate the browser context's `frames` collection and use "whether a target element exists inside this frame" as the criterion to dynamically lock onto the data-bearing child document.** See `find_frame_by_element()` in `oa_extract_min.py`.

2. **Session persistence**
   Use a persistent browser context (Persistent Context) that maintains an isolated local profile directory per account, keeping session credentials valid long-term; on session expiry it automatically detects and falls back to a standard login flow to reconnect.

3. **Incremental extraction + field-level merge**
   Deduplicate by a unique business key (e.g. a ticket number); when a critical field is still empty (the business owner has not yet filled in a conclusion), automatically backfill on the next run with a field-level merge that never loses historical data.

## One Interface: Collaboration Platform Multi-dimensional Table Sync (`table_sync.py`)

The "last mile" from a no-API system to a collaborative table relies on the target platform's public **multi-dimensional table record API**. It exposes only four core operations:

| Action | Method | Description |
|--------|--------|-------------|
| Get access token | `POST /oauth2/accessToken` | `app_key` + `app_secret` |
| List records | `GET /v1/{base}/{sheet}/records` | Paginated; builds a `business key → recordId` mapping |
| Append | `POST .../records` | Append if not present |
| Update | `PUT .../records` | Update if already present (no duplicates) |

Before syncing, pull the full table to build the mapping: existing business key → update, otherwise → append. Thus it never produces duplicate rows, no matter how many times it runs.

```python
from table_sync import CollaborationTableClient

client = CollaborationTableClient(app_key, app_secret, base_id, sheet_id, operator_id)
client.sync(
    records,                           # list of structured records
    key_field="Business ID",           # unique business key
    field_map={"Business ID": "Business ID", "Supplier": "Supplier", ...},
    dry_run=True,                      # preview first
)
```

## One Feasibility Proof (`demo_sync.py`)

`demo_sync.py` uses a desensitized sample dataset `sample_records.json` to exercise the full "structured record → collaboration platform multi-dimensional table" sync logic:

```bash
# No credentials needed; preview what would be written (proves the pipeline logic)
python demo_sync.py --dry-run

# After filling in config.yaml, actually write to the target platform
python demo_sync.py
```

`--dry-run` prints whether each record is an "append" or an "update", along with the specific fields — proving the entire pipeline can be validated without a real business-system environment.

> The extraction part (`oa_extract_min.py`) depends on your own system address, account, and browser environment, so it cannot run publicly; but it fully demonstrates the **nested document structure localization technique** and can be used directly as a starting point for your own environment.

## File Structure

```
.
├── README.md            # Architecture write-up (Chinese)
├── README.en.md         # Architecture write-up (English)
├── table_sync.py        # One interface: collaboration platform table sync client
├── demo_sync.py         # One feasibility proof: sync with sample data
├── sample_records.json  # Desensitized sample data
├── oa_extract_min.py    # Minimal extraction snippet (shows nested-document localization)
├── config.yaml.example  # Configuration template
├── requirements.txt
├── LICENSE
└── .gitignore
```

## Quick Start

```bash
pip install -r requirements.txt
cp config.yaml.example config.yaml   # fill in target platform parameters
python demo_sync.py --dry-run        # preview first
python demo_sync.py                  # actual sync
```

## Security & Compliance

- `config.yaml`, browser profiles, and `data/` are never committed (see `.gitignore`).
- This repository contains no real accounts, session credentials, or business data.
- Documentation and code are desensitized: no specific commercial product names, and no internal page DOM signatures; all element identifiers exist only as placeholders to be replaced per your own environment.
- This solution only simulates human operations already performed within your own systems — it falls within standard automated UI testing and data integration practices.

## License

MIT
