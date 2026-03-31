"""
Iridium QA — Dual-Audience Report Generator
Produces a single HTML report with:
  - Executive Summary (for stakeholders / non-technical readers)
  - Technical Details  (for QA engineers / developers)

Usage:
    from src.reporting.report_generator import generate_report
    generate_report("reports/results.xml", "reports/report.html")
"""

import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path


def generate_report(xml_path: str, html_path: str) -> str:
    """
    Parse JUnit XML produced by pytest and generate a beautiful HTML report.
    Returns the path to the generated report.
    """
    tests = _parse_xml(xml_path)
    html = _render(tests)
    Path(html_path).parent.mkdir(parents=True, exist_ok=True)
    Path(html_path).write_text(html, encoding="utf-8")
    return html_path


def _parse_xml(xml_path: str) -> list[dict]:
    tests = []
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        for suite in ([root] if root.tag == "testsuite" else root.iter("testsuite")):
            for tc in suite.iter("testcase"):
                t = {
                    "name": tc.get("name", "unknown"),
                    "classname": tc.get("classname", ""),
                    "time": float(tc.get("time", 0)),
                    "status": "passed",
                    "message": "",
                }
                fail = tc.find("failure")
                err = tc.find("error")
                skip = tc.find("skipped")
                if fail is not None:
                    t["status"] = "failed"
                    t["message"] = (fail.get("message", "") or fail.text or "").strip()
                elif err is not None:
                    t["status"] = "error"
                    t["message"] = (err.get("message", "") or err.text or "").strip()
                elif skip is not None:
                    t["status"] = "skipped"
                    t["message"] = (skip.get("message", "") or skip.text or "").strip()
                tests.append(t)
    except Exception as exc:
        tests.append({
            "name": "report_parse_error",
            "classname": "",
            "time": 0,
            "status": "error",
            "message": f"Could not parse {xml_path}: {exc}",
        })
    return tests


def _render(tests: list[dict]) -> str:
    passed = sum(1 for t in tests if t["status"] == "passed")
    failed = sum(1 for t in tests if t["status"] in ("failed", "error"))
    skipped = sum(1 for t in tests if t["status"] == "skipped")
    total = len(tests)
    total_time = sum(t["time"] for t in tests)
    rate = int(passed / total * 100) if total > 0 else 0

    if failed == 0:
        health = "Healthy"
        health_color = "#22c55e"
        health_icon = "&#10003;"
        risk = "Low Risk"
        risk_color = "#22c55e"
        summary_text = "All tests passed. Your application is functioning as expected."
    elif failed <= 2:
        health = "Needs Attention"
        health_color = "#f59e0b"
        health_icon = "&#9888;"
        risk = "Medium Risk"
        risk_color = "#f59e0b"
        summary_text = f"{failed} test(s) failed. Some areas of the application may have issues."
    else:
        health = "Critical Issues"
        health_color = "#ef4444"
        health_icon = "&#10007;"
        risk = "High Risk"
        risk_color = "#ef4444"
        summary_text = f"{failed} test(s) failed. Multiple areas of the application are broken."

    # Categorize by area
    areas: dict[str, dict] = {}
    for t in tests:
        cls = t["classname"] or "General"
        area = cls.split(".")[-1].replace("Test", "").replace("test_", "").strip() or "General"
        if area not in areas:
            areas[area] = {"passed": 0, "failed": 0, "skipped": 0}
        if t["status"] == "passed":
            areas[area]["passed"] += 1
        elif t["status"] in ("failed", "error"):
            areas[area]["failed"] += 1
        else:
            areas[area]["skipped"] += 1

    now = datetime.now().strftime("%B %d, %Y at %H:%M")

    # ── Build area cards HTML ──
    area_cards = ""
    for area_name, counts in areas.items():
        a_total = counts["passed"] + counts["failed"] + counts["skipped"]
        if counts["failed"] > 0:
            dot = f'<span style="color:#ef4444;font-size:20px">&#9679;</span>'
            status_word = "Issues Found"
        elif counts["skipped"] == a_total:
            dot = f'<span style="color:#f59e0b;font-size:20px">&#9679;</span>'
            status_word = "Skipped"
        else:
            dot = f'<span style="color:#22c55e;font-size:20px">&#9679;</span>'
            status_word = "Passed"
        area_cards += f"""
        <div style="background:#f9fafb;border:1px solid #e5e7eb;border-radius:8px;padding:14px 18px;min-width:140px">
            <div style="display:flex;align-items:center;gap:8px">
                {dot}
                <span style="font-weight:600;color:#1f2937">{area_name}</span>
            </div>
            <div style="color:#6b7280;font-size:13px;margin-top:4px">{status_word} &middot; {counts['passed']}/{a_total}</div>
        </div>"""

    # ── Build test rows HTML ──
    test_rows = ""
    for t in tests:
        if t["status"] == "passed":
            badge = '<span style="background:#dcfce7;color:#166534;padding:2px 10px;border-radius:12px;font-size:12px;font-weight:600">PASSED</span>'
        elif t["status"] in ("failed", "error"):
            badge = '<span style="background:#fee2e2;color:#991b1b;padding:2px 10px;border-radius:12px;font-size:12px;font-weight:600">FAILED</span>'
        else:
            badge = '<span style="background:#fef9c3;color:#854d0e;padding:2px 10px;border-radius:12px;font-size:12px;font-weight:600">SKIPPED</span>'

        msg_html = ""
        if t["message"]:
            escaped_msg = t["message"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            msg_html = f'<div style="background:#f9fafb;border:1px solid #e5e7eb;border-radius:6px;padding:10px;margin-top:6px;font-family:monospace;font-size:12px;white-space:pre-wrap;color:#6b7280;max-height:160px;overflow:auto">{escaped_msg}</div>'

        test_rows += f"""
        <tr style="border-bottom:1px solid #f3f4f6">
            <td style="padding:12px 14px">
                <div style="font-weight:500;color:#1f2937">{t['name']}</div>
                <div style="font-size:12px;color:#9ca3af">{t['classname']}</div>
                {msg_html}
            </td>
            <td style="padding:12px 14px;text-align:center">{badge}</td>
            <td style="padding:12px 14px;text-align:right;color:#6b7280;font-family:monospace">{t['time']:.2f}s</td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Iridium QA Report &mdash; {now}</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:#f3f4f6; color:#1f2937; }}
  .container {{ max-width:960px; margin:0 auto; padding:24px 16px; }}
  h1 {{ font-size:22px; }}
  h2 {{ font-size:17px; margin-bottom:12px; color:#374151; }}
  .header {{ background:linear-gradient(135deg,#1e293b,#0f172a); color:white; padding:32px 0; }}
  .header .container {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px; }}
  .card {{ background:white; border-radius:12px; box-shadow:0 1px 3px rgba(0,0,0,.08); padding:24px; margin-bottom:20px; }}
  .metric {{ text-align:center; }}
  .metric .number {{ font-size:36px; font-weight:700; }}
  .metric .label {{ font-size:13px; color:#6b7280; margin-top:2px; }}
  table {{ width:100%; border-collapse:collapse; }}
  th {{ text-align:left; padding:10px 14px; background:#f9fafb; color:#6b7280; font-size:12px; text-transform:uppercase; letter-spacing:.5px; }}
  .footer {{ text-align:center; color:#9ca3af; font-size:12px; padding:24px 0; }}
  @media print {{ body {{ background:white; }} .card {{ box-shadow:none; border:1px solid #e5e7eb; }} }}
</style>
</head>
<body>

<!-- ═══════════════════════════════════════════════ -->
<!-- HEADER                                          -->
<!-- ═══════════════════════════════════════════════ -->
<div class="header">
<div class="container">
    <div>
        <h1>&#11042; Iridium QA Report</h1>
        <div style="color:#94a3b8;margin-top:4px">{now}</div>
    </div>
    <div style="display:flex;align-items:center;gap:10px;font-size:28px;font-weight:700;color:{health_color}">
        <span>{health_icon}</span> {health}
    </div>
</div>
</div>

<div class="container">

<!-- ═══════════════════════════════════════════════ -->
<!-- SECTION 1: EXECUTIVE SUMMARY (for everyone)     -->
<!-- ═══════════════════════════════════════════════ -->
<div class="card">
    <h2>Executive Summary</h2>
    <p style="color:#4b5563;margin-bottom:16px">{summary_text}</p>

    <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:20px">
        <div class="metric" style="flex:1;min-width:100px;background:#f0fdf4;border-radius:8px;padding:16px">
            <div class="number" style="color:#16a34a">{passed}</div>
            <div class="label">Passed</div>
        </div>
        <div class="metric" style="flex:1;min-width:100px;background:#fef2f2;border-radius:8px;padding:16px">
            <div class="number" style="color:#dc2626">{failed}</div>
            <div class="label">Failed</div>
        </div>
        <div class="metric" style="flex:1;min-width:100px;background:#fffbeb;border-radius:8px;padding:16px">
            <div class="number" style="color:#d97706">{skipped}</div>
            <div class="label">Skipped</div>
        </div>
        <div class="metric" style="flex:1;min-width:100px;background:#f0f9ff;border-radius:8px;padding:16px">
            <div class="number" style="color:#2563eb">{rate}%</div>
            <div class="label">Pass Rate</div>
        </div>
    </div>

    <div style="display:flex;justify-content:space-between;align-items:center;background:#f9fafb;border-radius:8px;padding:12px 18px;flex-wrap:wrap;gap:8px">
        <span style="color:#6b7280">Risk Level: <strong style="color:{risk_color}">{risk}</strong></span>
        <span style="color:#6b7280">Total Time: <strong>{total_time:.1f}s</strong></span>
        <span style="color:#6b7280">Tests Run: <strong>{total}</strong></span>
    </div>
</div>

<!-- ─── Area breakdown ─── -->
<div class="card">
    <h2>Areas Tested</h2>
    <div style="display:flex;gap:12px;flex-wrap:wrap">
        {area_cards}
    </div>
</div>

<!-- ═══════════════════════════════════════════════ -->
<!-- SECTION 2: TECHNICAL DETAILS (for engineers)    -->
<!-- ═══════════════════════════════════════════════ -->
<div class="card">
    <h2>Technical Details</h2>
    <table>
        <thead>
            <tr>
                <th>Test</th>
                <th style="text-align:center">Status</th>
                <th style="text-align:right">Duration</th>
            </tr>
        </thead>
        <tbody>
            {test_rows}
        </tbody>
    </table>
</div>

</div><!-- /container -->

<div class="footer">
    Generated by Iridium QA &middot; AI-Powered Test Automation
</div>
</body>
</html>"""
