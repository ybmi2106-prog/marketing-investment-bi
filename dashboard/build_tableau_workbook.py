"""
build_tableau_workbook.py

Packages our gold tables into a Tableau workbook (dashboard/marketing_investment.twbx)
so you can open it in Tableau Desktop with every table already connected.

What's inside the .twbx (it's just a zip file):
    marketing_investment.twb   the workbook: data connections plus empty, named sheets
    Data/*.csv                 copies of the gold tables from data/gold/

The sheets are named after the charts in our dashboard plan (dashboard/README.md),
so you drag fields onto them in Tableau, which is quicker and more reliable
than generating chart XML by hand.

Run it after the pipeline:
    python run_pipeline.py
    python dashboard/build_tableau_workbook.py
"""

import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = PROJECT_ROOT / "data" / "gold"
OUTPUT = PROJECT_ROOT / "dashboard" / "marketing_investment.twbx"

# The tables Tableau gets, with the friendly name shown in Tableau's Data pane.
TABLES = {
    "kpi_channel_scorecard": "Channel scorecard",
    "kpi_channel_scorecard_revenue_campaigns": "Channel scorecard (sales & lead campaigns)",
    "kpi_market_scorecard": "Market scorecard",
    "kpi_channel_by_economic_climate": "Channels by economic climate",
    "kpi_channel_by_market_tier": "Channels by market tier",
    "kpi_monthly_trend": "Monthly trend",
    "quality_report": "Data quality: row reconciliation",
    "quality_quarantine_reasons": "Data quality: rows set aside",
}

# Empty sheets, one per chart in the dashboard plan, grouped by page.
SHEETS = [
    "P1 Revenue per $1 by channel",
    "P1 Monthly spend vs revenue",
    "P1 KPI cards",
    "P2 Budget share vs return",
    "P2 Sales & lead campaigns only",
    "P2 Channels by economic climate",
    "P2 Markets that pay back",
    "P3 Row reconciliation",
    "P3 Rows set aside",
]


def tableau_type(dtype):
    """Map a pandas column type to the type Tableau expects."""
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    if pd.api.types.is_integer_dtype(dtype):
        return "integer"
    if pd.api.types.is_float_dtype(dtype):
        return "real"
    return "string"


def datasource_xml(table, caption):
    """One Tableau data source that reads one CSV from the packaged Data folder."""
    df = pd.read_csv(GOLD_DIR / f"{table}.csv", nrows=500)
    columns = "\n".join(
        f"            <column datatype='{tableau_type(dtype)}' name={quoteattr(col)} ordinal='{i}' />"
        for i, (col, dtype) in enumerate(df.dtypes.items())
    )
    return f"""    <datasource caption={quoteattr(caption)} inline='true' name='federated.{table}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='{table}' name='textscan.{table}'>
            <connection class='textscan' directory='Data' filename='{table}.csv' password='' server='' />
          </named-connection>
        </named-connections>
        <relation connection='textscan.{table}' name='{table}.csv' table='[{table}#csv]' type='table'>
          <columns character-set='UTF-8' header='yes' locale='en_US' separator=','>
{columns}
          </columns>
        </relation>
      </connection>
      <aliases enabled='yes' />
    </datasource>"""


def worksheet_xml(name):
    """An empty worksheet, in the same shape Tableau saves a blank sheet."""
    return f"""    <worksheet name={quoteattr(name)}>
      <table>
        <view>
          <datasources />
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
          </pane>
        </panes>
        <rows />
        <cols />
      </table>
    </worksheet>"""


def window_xml(name):
    """The panel layout Tableau shows around a sheet (Filters, Marks, Rows, Columns)."""
    return f"""    <window class='worksheet' name={quoteattr(name)}>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='31'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
    </window>"""


def main():
    # Step 1: Check the gold tables exist.
    missing = [t for t in TABLES if not (GOLD_DIR / f"{t}.csv").exists()]
    if missing:
        raise SystemExit(f"Missing gold tables {missing}. Run `python run_pipeline.py` first.")

    # Step 2: Write the workbook XML: data sources, then sheets.
    datasources = "\n".join(datasource_xml(t, c) for t, c in TABLES.items())
    worksheets = "\n".join(worksheet_xml(s) for s in SHEETS)
    windows = "\n".join(window_xml(s) for s in SHEETS)
    workbook = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2023.1.0 (20231.23.0310.1045)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <preferences />
  <datasources>
{datasources}
  </datasources>
  <worksheets>
{worksheets}
  </worksheets>
  <windows source-height='30'>
{windows}
  </windows>
</workbook>
"""

    # Step 3: Zip the workbook and the CSVs together into a .twbx.
    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("marketing_investment.twb", workbook)
        for table in TABLES:
            z.write(GOLD_DIR / f"{table}.csv", f"Data/{table}.csv")

    print(f"Wrote {OUTPUT.relative_to(PROJECT_ROOT)} with {len(TABLES)} tables and {len(SHEETS)} sheets")


if __name__ == "__main__":
    main()
