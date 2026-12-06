# VIFC Green Bond Facility (VGBF) · IFM final project app

Interactive companion to the report (International Finance, VNP). English and Vietnamese, with an EN/VI button.
All numbers come from `assumptions.yaml` through `model.py`, the same engine used for the PDFs, the Excel model, the slides and the term sheet.

**Live app:** https://ifm-vgbf.streamlit.app/

## Run on your computer

```bash
pip install -r requirements.txt
streamlit run app.py
```

## What you can change

| Sidebar control | What it shows |
|---|---|
| US Treasury yield, VND funding cost, dealer margin | Covered interest parity: the US rate enters the coupon and leaves through the hedge |
| Guarantee on/off, spreads, guarantee fee | What the 30% first-loss guarantee is worth |
| Bank loan rate, VGB Bank margin | The baseline and the provider's margin |
| Contractor-tax exemption, pooled hedge target | The policy proposal and option 3 (the main FX design) |

## Files

| File | Purpose |
|---|---|
| `app.py` | The Streamlit app (4 tabs, 6 application sub-tabs) |
| `model.py` | Exact calculation engine (fractions; no silent rounding) |
| `assumptions.yaml` | Every input, labelled observed or assumption, with its source |
| `i18n/en.yaml`, `i18n/vi.yaml` | All interface text in English and Vietnamese |
| `data/scripts.yaml` | Speaker script shown in the Presentation tab (copied from `_build/scripts.yaml`) |
| `assets/` | Workflow diagrams (EN, VI), hero illustration, `links.yaml` (deck and hub links) |
| `materials/` | Put the PDFs, Excel and term sheet here to enable the download buttons online |

## Publish on Streamlit Community Cloud (free)

1. Create a **new** GitHub repository and upload this folder (copy the submitted files into `materials/` first if you want downloads online).
2. Commits must be authored only by the group member who owns the repository. Before pushing, check that
   `git log --format=%B | grep -i claude` prints nothing.
3. On share.streamlit.io choose *New app*, pick the repository, main file `app.py`, then *Deploy*.
4. In the app's settings set *Sharing* to public, so Thầy Vũ can open it without signing in.

VGB Bank, the guarantor, the TCX-type fund and the six projects are hypothetical; they are not presented as existing or licensed institutions.
