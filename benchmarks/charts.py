"""Render the dashboard figure from measured medians, without an external chart service."""
import json
from scripts.validate import ROOT
from benchmarks.run import CASES
# These are stored campaign medians. No chart-producing wizard is making new results.
NAMES=["Normal · 1×","5× load","10× load","Write outage","Worker pause","Duplicates"]

# Draw the evidence, not a sales brochure for async.
def figure(data):
    chart=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="338" viewBox="0 0 1000 338" role="img">',
           '<title>Median results by architecture and workload</title>',
           '<rect width="1000" height="338" fill="#f3f7fa"/>']
    def label(x,y,t,size=13,bold=400,color="#142e43"):
        chart.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{bold}" fill="{color}">{t}</text>')
    colors=["#305486","#078578"]
    lookup={(d["scenario"],d["mode"]):d for d in data}
    for i,name in enumerate(("Direct","Buffered")):
        x=18+100*i
        chart.append(f'<rect x="{x}" y="14" width="12" height="12" fill="{colors[i]}"/>')
        label(x+17,25,name)
    label(760,25,"Median of paired trials",12)
    for i,name in enumerate(NAMES):
        label(18,92+i*42,name,14,600)
    for col,(metric,title) in enumerate([("eps","Final writes/s"),("commit_p95","P95 final delay (ms)"),("complete","Complete by cutoff (%)")]):
        x=160+col*280
        label(x,54,title,15,600)
        maxval=100 if metric=="complete" else max(d[metric] or 0 for d in data) or 1
        for i,case in enumerate(CASES):
            for m,mode in enumerate(("sync","async")):
                v=lookup[case,mode][metric]
                y=74+i*42+m*15
                if v is not None:
                    chart.append(f'<rect x="{x}" y="{y}" width="{188*v/maxval:.2f}" height="10" fill="{colors[m]}"/>')
                label(x+195,y+10,"—" if v is None else f"{v:,.1f}",12)
    label(18,328,"Both paths use the same two-second input window and two-second recovery allowance. The direct path has no worker.",12)
    return "".join(chart+["</svg>"])

# Rebuild the SVG only when the saved baseline is the intended one.
if __name__=="__main__":
    rows=json.loads((ROOT/"results/summary.json").read_text())
    (ROOT/"frontend/comparison.svg").write_text(figure(rows),encoding="utf-8")
