"""Write the Power BI project (PBIP) from the mart.

The data is stored inside the model, the same way Power BI's "Enter data" does
it, so the report opens on any machine without fixing file paths.
"""
import base64
import csv
import json
import shutil
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi"
NAME = "EmailExperiment"
MODEL = OUT / f"{NAME}.SemanticModel"
REPORT = OUT / f"{NAME}.Report"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
TABLE = "Experiment"
BLUE, ORANGE, GRAY, INK, MUTED = "#257DE0", "#F47230", "#8C8C8C", "#191919", "#666666"

# mart column -> (model name, TMDL type, M type, hidden)
COLUMNS = {
    "arm": ("Arm", "string", "type text", False),
    "past_spend_order": ("Past spend order", "int64", "Int64.Type", True),
    "past_spend_band": ("Past spend", "string", "type text", False),
    "past_category": ("Past category", "string", "type text", False),
    "customer_type": ("Customer type", "string", "type text", False),
    "channel": ("Channel", "string", "type text", False),
    "customers": ("customer_count", "int64", "Int64.Type", True),
    "visitors": ("visitor_count", "int64", "Int64.Type", True),
    "buyers": ("buyer_count", "int64", "Int64.Type", True),
    "revenue": ("revenue_total", "double", "type number", True),
    "spend_squared": ("spend_squared", "double", "type number", True),
}

PERCENT, POINTS = "0.00%", "+0.00%;-0.00%;0.00%"
DOLLARS, DOLLAR_CHANGE = r"\$0.00", r"+\$0.00;-\$0.00;\$0.00"
IS_EMAIL = "SELECTEDVALUE ( Experiment[Arm] ) IN { \"Mens email\", \"Womens email\" }"


def versus_control(body):
    """Measures that compare an email with control stay blank on every other row."""
    return f"IF (\n\t{IS_EMAIL},\n\t{body}\n)"


def for_arm(measure, arm):
    return f'CALCULATE ( [{measure}], Experiment[Arm] = "{arm}" )'


# name, DAX, format, description, hidden
MEASURES = [
    ("Customers", "SUM ( Experiment[customer_count] )", "#,0", "Customers assigned to the arm.", False),
    ("Visitors", "SUM ( Experiment[visitor_count] )", "#,0", "Customers who visited the site within two weeks.", False),
    ("Buyers", "SUM ( Experiment[buyer_count] )", "#,0", "Customers who bought within two weeks.", False),
    ("Revenue", "SUM ( Experiment[revenue_total] )", r"\$#,0", "Two-week spend.", False),
    ("Conversion rate", "DIVIDE ( [Buyers], [Customers] )", PERCENT, "PRIMARY. Buyers / customers assigned.", False),
    ("Revenue per customer", "DIVIDE ( [Revenue], [Customers] )", DOLLARS, "GUARDRAIL. Revenue / customers assigned.", False),
    ("Conversion per visitor", "DIVIDE ( [Buyers], [Visitors] )", "0.0%", "COUNTER. Falls if the email attracts clicks that do not buy.", False),
    ("Average order value", "DIVIDE ( [Revenue], [Buyers] )", DOLLARS, "COUNTER. Falls if extra orders are smaller.", False),
    ("Wilson low", """VAR z = 1.959964
VAR n = [Customers]
VAR p = [Conversion rate]
RETURN
	IF ( n > 0, ( p + z ^ 2 / ( 2 * n ) - z * SQRT ( p * ( 1 - p ) / n + z ^ 2 / ( 4 * n ^ 2 ) ) ) / ( 1 + z ^ 2 / n ) )""",
     PERCENT, "Lower 95% bound of one arm's conversion rate.", True),
    ("Wilson high", """VAR z = 1.959964
VAR n = [Customers]
VAR p = [Conversion rate]
RETURN
	IF ( n > 0, ( p + z ^ 2 / ( 2 * n ) + z * SQRT ( p * ( 1 - p ) / n + z ^ 2 / ( 4 * n ^ 2 ) ) ) / ( 1 + z ^ 2 / n ) )""",
     PERCENT, "Upper 95% bound of one arm's conversion rate.", True),
    ("Conversion lift", versus_control(f"[Conversion rate] - {for_arm('Conversion rate', 'Control')}"),
     POINTS, "Conversion rate minus control, in percentage points.", False),
    ("Lift low", versus_control(
        "[Conversion lift] - SQRT ( ( [Conversion rate] - [Wilson low] ) ^ 2 + "
        f"( {for_arm('Wilson high', 'Control')} - {for_arm('Conversion rate', 'Control')} ) ^ 2 )"),
     POINTS, "Lower 95% bound of the lift, Newcombe method.", False),
    ("Lift high", versus_control(
        "[Conversion lift] + SQRT ( ( [Wilson high] - [Conversion rate] ) ^ 2 + "
        f"( {for_arm('Conversion rate', 'Control')} - {for_arm('Wilson low', 'Control')} ) ^ 2 )"),
     POINTS, "Upper 95% bound of the lift, Newcombe method.", False),
    ("Revenue variance of mean", """VAR n = [Customers]
VAR m = [Revenue per customer]
RETURN
	DIVIDE ( DIVIDE ( SUM ( Experiment[spend_squared] ) - n * m ^ 2, n - 1 ), n )""",
     "0.000000", "Squared standard error of revenue per customer.", True),
    ("Revenue lift", versus_control(f"[Revenue per customer] - {for_arm('Revenue per customer', 'Control')}"),
     DOLLAR_CHANGE, "Revenue per customer minus control.", False),
    ("Revenue lift low", versus_control(
        "[Revenue lift] - 1.959964 * SQRT ( [Revenue variance of mean] + "
        f"{for_arm('Revenue variance of mean', 'Control')} )"),
     DOLLAR_CHANGE, "Lower 95% bound. The guardrail passes above -$0.10.", False),
    ("Verdict", versus_control("""SWITCH (
		TRUE (),
		[Lift low] > 0 && [Revenue lift low] > -0.10, "Better than no email",
		[Lift low] > 0, "Better, but revenue at risk",
		[Lift high] < 0, "Worse than no email",
		"No clear difference"
	)"""), None, "Based on uncorrected 95% intervals. Exploratory when a slicer is active.", False),
    ("Mens lift", for_arm("Conversion lift", "Mens email"), POINTS, "Men's email conversion lift over control.", False),
    ("Womens lift", for_arm("Conversion lift", "Womens email"), POINTS, "Women's email conversion lift over control.", False),
    ("Mens lift range", f'FORMAT ( {for_arm("Lift low", "Mens email")}, "+0.00%;-0.00%" ) & " to " & '
                        f'FORMAT ( {for_arm("Lift high", "Mens email")}, "+0.00%;-0.00%" )',
     None, "95% interval for the Men's email conversion lift.", False),
    ("Mens revenue lift", for_arm("Revenue lift", "Mens email"), DOLLAR_CHANGE, "Men's email revenue per customer over control.", False),
]


def tag(*parts):
    """Stable ids, so rebuilding does not create noise in version control."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join((NAME, *parts))))


def quoted(name):
    return name if name.replace("_", "").isalnum() else f"'{name}'"


def indent(text, tabs):
    return "\n".join("\t" * tabs + line for line in text.splitlines())


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content, indent=2) + "\n")


# --- semantic model -------------------------------------------------------

def power_query(rows):
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = packer.compress(json.dumps(rows, separators=(",", ":")).encode()) + packer.flush()
    names = ", ".join(f'"{c[0]}"' for c in COLUMNS.values())
    types = ", ".join(f'{{"{c[0]}", {c[2]}}}' for c in COLUMNS.values())
    return (f'let\n\tRows = Json.Document(Binary.Decompress(Binary.FromText("{base64.b64encode(packed).decode()}", '
            f'BinaryEncoding.Base64), Compression.Deflate)),\n\tSource = Table.FromRows(Rows, {{{names}}}),\n'
            f'\tTyped = Table.TransformColumnTypes(Source, {{{types}}}, "en-US")\nin\n\tTyped')


def table_tmdl(rows):
    blocks = [f"/// Randomised email test, summed to one row per arm and customer profile.\n"
              f"table {TABLE}\n\tlineageTag: {tag(TABLE)}"]
    for name, dax, fmt, description, hidden in MEASURES:
        lines = [f"\t/// {description}"]
        if "\n" in dax:
            lines += [f"\tmeasure {quoted(name)} =", indent(dax, 3)]
        else:
            lines.append(f"\tmeasure {quoted(name)} = {dax}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        if hidden:
            lines.append("\t\tisHidden")
        lines.append(f"\t\tlineageTag: {tag('measure', name)}")
        blocks.append("\n".join(lines))
    for name, kind, _, hidden in COLUMNS.values():
        lines = [f"\tcolumn {quoted(name)}", f"\t\tdataType: {kind}"]
        if hidden:
            lines.append("\t\tisHidden")
        lines += [f"\t\tlineageTag: {tag('column', name)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {name}"]
        if name == "Past spend":
            lines.append("\t\tsortByColumn: 'Past spend order'")
        blocks.append("\n".join(lines))
    blocks.append(f"\tpartition {TABLE} = m\n\t\tmode: import\n\t\tsource =\n{indent(power_query(rows), 4)}")
    return "\n\n".join(blocks) + "\n"


def write_model(rows):
    write(MODEL / "definition.pbism", {"version": "4.2", "settings": {}})
    write(MODEL / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    write(MODEL / "definition" / "model.tmdl",
          "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
          "\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
          f"annotation __PBI_TimeIntelligenceEnabled = 0\n\nref table {TABLE}\n")
    write(MODEL / "definition" / "tables" / f"{TABLE}.tmdl", table_tmdl(rows))


# --- report ---------------------------------------------------------------

def literal(value):
    if isinstance(value, bool):
        text = str(value).lower()
    elif isinstance(value, (int, float)):
        text = f"{value}D"
    else:
        text = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def solid(color):
    return {"solid": {"color": literal(color)}}


def field(name):
    kind = "Measure" if name in {m[0] for m in MEASURES} else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": TABLE}}, "Property": name}}


def projections(names, labels=None):
    items = []
    for name in names:
        item = {"field": field(name), "queryRef": f"{TABLE}.{name}", "nativeQueryRef": name}
        if labels and name in labels:
            item["displayName"] = labels[name]
        items.append(item)
    return {"projections": items}


def prop(**properties):
    return [{"properties": properties}]


def title(text):
    return prop(show=literal(True), text=literal(text), fontSize=literal(11), bold=literal(True),
                fontColor=solid(INK), titleWrap=literal(True))


def visual(name, kind, box, query=None, objects=None, heading=None, sort=None):
    x, y, width, height = box
    body = {"visualType": kind}
    if query:
        body["query"] = {"queryState": query}
        if sort:
            body["query"]["sortDefinition"] = {"sort": [{"field": field(sort), "direction": "Ascending"}]}
    if objects:
        body["objects"] = objects
    if heading:
        body["visualContainerObjects"] = {"title": title(heading)}
    body["drillFilterOtherVisuals"] = True
    return name, {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.7.0/schema.json", "name": name,
                  "position": {"x": x, "y": y, "z": 1000, "width": width, "height": height, "tabOrder": 0},
                  "visual": body}


def textbox(name, box, runs):
    paragraphs = [{"textRuns": [{"value": text, "textStyle": {"fontSize": size, "color": color, **extra}}]}
                  for text, size, color, extra in runs]
    return visual(name, "textbox", box, objects={"general": [{"properties": {"paragraphs": paragraphs}}]})


def slicer(name, column, x):
    return visual(name, "slicer", (x, 82, 300, 66), {"Values": projections([column])},
                  {"data": prop(mode=literal("Dropdown")), "header": prop(show=literal(False))}, column)


def card(name, measure, x, heading):
    return visual(name, "card", (x, 156, 300, 92), {"Values": projections([measure])},
                  {"labels": prop(fontSize=literal(22), color=solid(INK)), "categoryLabels": prop(show=literal(False))},
                  heading)


def bar_objects(points, legend):
    return {"dataPoint": points, "labels": prop(show=literal(True), color=solid(INK)),
            "legend": prop(show=literal(legend), position=literal("Top")),
            "valueAxis": prop(show=literal(False)),
            "categoryAxis": prop(showAxisTitle=literal(False))}


def lift_chart(name, column, x, heading):
    points = [{"properties": {"fill": solid(color)}, "selector": {"metadata": f"{TABLE}.{measure}"}}
              for measure, color in (("Mens lift", BLUE), ("Womens lift", ORANGE))]
    return visual(name, "clusteredBarChart", (x, 256, 400, 238),
                  {"Category": projections([column]),
                   "Y": projections(["Mens lift", "Womens lift"], {"Mens lift": "Men's", "Womens lift": "Women's"})},
                  bar_objects(points, True), heading, column)


def page_visuals():
    arm_points = [{"properties": {"fill": solid(color)}, "selector": {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": field("Arm"), "Right": {"Literal": {"Value": f"'{arm}'"}}}}}]}}
        for arm, color in (("Control", GRAY), ("Mens email", BLUE), ("Womens email", ORANGE))]
    table_columns = ["Arm", "Customers", "Conversion rate", "Conversion lift", "Lift low", "Lift high",
                     "Revenue per customer", "Revenue lift", "Revenue lift low", "Conversion per visitor",
                     "Average order value", "Verdict"]
    return [
        textbox("headline", (24, 8, 1248, 70), [
            ("Send the Men's email: it more than doubled conversion against no email", "20pt", INK, {"fontWeight": "bold"}),
            ("64,000 customers, randomised to three arms, measured for two weeks. The headline describes all customers; "
             "slicers recalculate every number below.", "10pt", MUTED, {})]),
        slicer("slicerCustomerType", "Customer type", 24),
        slicer("slicerPastCategory", "Past category", 340),
        slicer("slicerChannel", "Channel", 656),
        slicer("slicerPastSpend", "Past spend", 972),
        card("cardMensLift", "Mens lift", 24, "Men's conversion lift (points)"),
        card("cardMensRange", "Mens lift range", 340, "95% interval"),
        card("cardMensRevenue", "Mens revenue lift", 656, "Men's extra revenue per customer"),
        card("cardWomensLift", "Womens lift", 972, "Women's conversion lift (points)"),
        visual("conversionByArm", "clusteredBarChart", (24, 256, 400, 238),
               {"Category": projections(["Arm"]), "Y": projections(["Conversion rate"])},
               bar_objects(arm_points, False), "Conversion rate by arm", "Arm"),
        lift_chart("liftByCustomerType", "Customer type", 440, "Lift over no email, by customer type"),
        lift_chart("liftByPastCategory", "Past category", 856, "Lift over no email, by past category"),
        visual("scorecard", "tableEx", (24, 502, 1248, 156), {"Values": projections(table_columns)},
               {"total": prop(totals=literal(False))}, "Scorecard: primary, guardrail and counter-metrics", "Arm"),
        textbox("footnote", (24, 662, 1248, 50), [
            ("Intervals are 95% and not corrected for multiple comparisons, so treat sliced results as ideas to test. After "
             "correcting 18 segment tests, only the Women's email difference by customer type holds. "
             "Unsubscribes and margin were not recorded.", "9pt", MUTED, {})]),
    ]


def write_report():
    versions = {"visual": "2.7.0", "report": "3.2.0", "page": "2.1.0"}
    theme = "CY24SU10"
    write(REPORT / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write(REPORT / "definition" / "version.json",
          {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write(REPORT / "definition" / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/3.2.0/schema.json",
        "themeCollection": {"baseTheme": {"name": theme, "reportVersionAtImport": versions, "type": "SharedResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [
            {"name": theme, "path": f"BaseThemes/{theme}.json", "type": "BaseTheme"}]}]})
    shutil.copy(OUT / "assets" / f"{theme}.json",
                make_folder(REPORT / "StaticResources" / "SharedResources" / "BaseThemes") / f"{theme}.json")
    pages = REPORT / "definition" / "pages"
    write(pages / "pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                 "pageOrder": ["decision"], "activePageName": "decision"})
    write(pages / "decision" / "page.json", {
        "$schema": f"{SCHEMA}/item/report/definition/page/2.1.0/schema.json", "name": "decision",
        "displayName": "Email test decision", "displayOption": "FitToPage", "width": 1296, "height": 720})
    for order, (name, body) in enumerate(page_visuals()):
        body["position"]["z"] = body["position"]["tabOrder"] = order * 1000
        write(pages / "decision" / "visuals" / name / "visual.json", body)


def make_folder(path):
    path.mkdir(parents=True, exist_ok=True)
    return path


def platform(kind):
    return {"$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": kind, "displayName": NAME},
            "config": {"version": "2.0", "logicalId": tag("platform", kind)}}


def main():
    with open(ROOT / "outputs" / "tables" / "powerbi_mart.csv", newline="") as f:
        rows = [[r[c] if spec[1] == "string" else float(r[c]) if spec[1] == "double" else int(r[c])
                 for c, spec in COLUMNS.items()] for r in csv.DictReader(f)]
    for folder in (MODEL, REPORT):
        shutil.rmtree(folder, ignore_errors=True)
    write_model(rows)
    write_report()
    write(MODEL / ".platform", platform("SemanticModel"))
    write(REPORT / ".platform", platform("Report"))
    write(OUT / f"{NAME}.pbip", {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                 "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                 "settings": {"enableAutoRecovery": True}})
    print(f"{len(rows)} mart rows, {len(MEASURES)} measures, {len(page_visuals())} visuals")


if __name__ == "__main__":
    main()
