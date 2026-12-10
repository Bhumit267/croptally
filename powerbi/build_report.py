"""Recreate the Power BI Project report and its import model without Desktop."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "CropTally"
REPORT = ROOT / f"{NAME}.Report"
MODEL = ROOT / f"{NAME}.SemanticModel"
FABRIC = "https://developer.microsoft.com/json-schemas/fabric"
DEFINITION = f"{FABRIC}/item/report/definition"
DATA = "https://github.com/Bhumit267/croptally/releases/download/data-2026-04-20/monthly_prices.csv"
TABLE = "Market prices"


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_tmdl(name, contents):
    path = MODEL / "definition" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents.strip() + "\n", encoding="utf-8")


def column(name):
    return ("Column", name)


def measure(name):
    return ("Measure", name)


def visual(page, name, kind, bounds, roles):
    x, y, width, height = bounds
    query_state = {}
    for role, fields in roles.items():
        projections = []
        for field_type, field_name in fields:
            projections.append({
                "field": {field_type: {"Expression": {"SourceRef": {"Entity": TABLE}},
                                       "Property": field_name}},
                "queryRef": f"{TABLE}.{field_name}", "nativeQueryRef": field_name,
            })
        query_state[role] = {"projections": projections}
    visual_data = {"visualType": kind, "query": {"queryState": query_state},
                   "drillFilterOtherVisuals": True}
    if kind == "lineChart":
        visual_data["query"]["sortDefinition"] = {
            "sort": [{"field": query_state["Category"]["projections"][0]["field"],
                      "direction": "Ascending"}],
        }
    write_json(REPORT / "definition" / "pages" / page / "visuals" / name / "visual.json", {
        "$schema": f"{DEFINITION}/visualContainer/2.9.0/schema.json",
        "name": name, "position": {"x": x, "y": y, "z": 1000 + y, "height": height,
                                   "width": width, "tabOrder": y}, "visual": visual_data,
    })


def build():
    write_json(ROOT / f"{NAME}.pbip", {
        "$schema": f"{FABRIC}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": REPORT.name}}],
        "settings": {"enableAutoRecovery": True},
    })
    write_json(REPORT / "definition.pbir", {
        "$schema": f"{FABRIC}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{MODEL.name}"}},
    })
    write_json(REPORT / "definition" / "version.json", {
        "$schema": f"{DEFINITION}/versionMetadata/1.0.0/schema.json", "version": "2.0.0",
    })
    write_json(REPORT / "definition" / "report.json", {
        "$schema": f"{DEFINITION}/report/3.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU02", "type": "SharedResources",
            "reportVersionAtImport": {"visual": "2.9.0", "page": "2.0.0", "report": "3.0.0"}}},
    })
    pages = {"TrendAndSeasonality": "Price trends and seasonality", "MarketReporting": "Market reporting and volatility"}
    write_json(REPORT / "definition" / "pages" / "pages.json", {
        "$schema": f"{DEFINITION}/pagesMetadata/1.0.0/schema.json",
        "pageOrder": list(pages), "activePageName": next(iter(pages)),
    })
    for page, title in pages.items():
        write_json(REPORT / "definition" / "pages" / page / "page.json", {
            "$schema": f"{DEFINITION}/page/2.0.0/schema.json", "name": page,
            "displayName": title, "displayOption": "FitToPage", "height": 720, "width": 1280,
        })
        visual(page, "CommodityFilter", "slicer", (20, 18, 216, 130), {"Values": [column("Commodity")]})
        visual(page, "DistrictFilter", "slicer", (20, 162, 216, 252), {"Values": [column("District")]})
        visual(page, "MarketFilter", "slicer", (20, 428, 216, 268), {"Values": [column("Market")]})
        visual(page, "ReportingDays", "card", (255, 18, 312, 102), {"Values": [measure("Reporting observations")]})
        visual(page, "Markets", "card", (585, 18, 312, 102), {"Values": [measure("Reporting markets")]})
        visual(page, "WeightedPrice", "card", (915, 18, 345, 102), {"Values": [measure("Weighted modal price")]})
    visual("TrendAndSeasonality", "PriceTimeline", "lineChart", (255, 138, 1005, 328), {
        "Category": [column("Month")], "Series": [column("Commodity")], "Y": [measure("Weighted modal price")],
    })
    visual("TrendAndSeasonality", "SeasonalPrices", "columnChart", (255, 483, 1005, 213), {
        "Category": [column("Month of year")], "Series": [column("Commodity")], "Y": [measure("Weighted modal price")],
    })
    visual("MarketReporting", "MonthlyReporting", "lineChart", (255, 138, 1005, 260), {
        "Category": [column("Month")], "Series": [column("Commodity")], "Y": [measure("Reporting completeness")],
    })
    visual("MarketReporting", "MarketDetails", "tableEx", (255, 416, 1005, 280), {
        "Values": [column("District"), column("Market"), column("Commodity"), measure("Reporting observations"),
                   measure("Weighted modal price"), measure("Mean monthly volatility")],
    })
    write_json(MODEL / "definition.pbism", {
        "$schema": f"{FABRIC}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {},
    })
    write_tmdl("database.tmdl", "database\n\tcompatibilityLevel: 1601")
    write_tmdl("model.tmdl", "model Model\n\tculture: en-IN\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-IN\n\nref table 'Market prices'")
    measures = {
        "Weighted modal price": ("DIVIDE(SUMX('Market prices', 'Market prices'[Average modal] * 'Market prices'[Reporting days]), SUM('Market prices'[Reporting days]))", "₹#,##0.00"),
        "Reporting observations": ("SUM('Market prices'[Reporting days])", "#,##0"),
        "Reporting markets": ("DISTINCTCOUNT('Market prices'[Market key])", "#,##0"),
        "Reporting completeness": ("DIVIDE(SUM('Market prices'[Reporting days]), SUMX('Market prices', DAY(EOMONTH('Market prices'[Month], 0))))", "0.0%"),
        "Mean monthly volatility": ("AVERAGE('Market prices'[Volatility])", "₹#,##0.00"),
    }
    fields = {
        "District": ("district", "string"), "Market": ("market", "string"), "Commodity": ("commodity", "string"),
        "Variety": ("variety", "string"), "Grade": ("grade", "string"), "Month": ("month", "dateTime"),
        "Reporting days": ("reporting_days", "int64"), "Average modal": ("average_modal", "double"),
        "Median modal": ("median_modal", "double"), "Volatility": ("volatility", "double"),
        "Lowest price": ("lowest_price", "double"), "Highest price": ("highest_price", "double"),
        "Market key": ("market_key", "string"), "Month of year": ("month_label", "string"),
    }
    text = ["table 'Market prices'"]
    for name, (expression, style) in measures.items():
        text.extend(["", f"\tmeasure '{name}' = {expression}", f"\t\tformatString: {style}"])
    for name, (source, kind) in fields.items():
        text.extend(["", f"\tcolumn '{name}'", f"\t\tdataType: {kind}", f"\t\tsourceColumn: {source}",
                     "\t\tsummarizeBy: none"])
        if kind == "dateTime":
            text.append("\t\tformatString: MMM yyyy")
    text.extend(["", "\tpartition 'Market prices' = m", "\t\tmode: import", "\t\tsource =", "\t\t\tlet",
                 f'\t\t\t    Source = Csv.Document(Web.Contents("{DATA}"), [Delimiter=",", Columns=12, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
                 "\t\t\t    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
                 '\t\t\t    Types = Table.TransformColumnTypes(Headers, {{"month", type date}, {"reporting_days", Int64.Type}, {"average_modal", type number}, {"median_modal", type number}, {"volatility", type number}, {"lowest_price", type number}, {"highest_price", type number}}, "en-IN"),',
                 '\t\t\t    MarketKey = Table.AddColumn(Types, "market_key", each [district] & " / " & [market], type text),',
                 '\t\t\t    MonthLabel = Table.AddColumn(MarketKey, "month_label", each Date.ToText([month], "MM MMM", "en-IN"), type text)',
                 "\t\t\tin", "\t\t\t    MonthLabel"])
    write_tmdl("tables/Market prices.tmdl", "\n".join(text))


if __name__ == "__main__":
    build()
