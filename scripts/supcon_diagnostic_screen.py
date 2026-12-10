#!/usr/bin/env python3
"""Supcon friction-data admission screen. No raw rows or third-party data published.

Download/inspect only within Actions runner. JSON outputs contain aggregate
per-file metrics and no measured signal traces. Do not infer physical stick-slip
or sampling frequency from row order alone.
"""
from __future__ import annotations
import csv, io, json, urllib.request, zipfile, hashlib, statistics, math
from collections import Counter
from pathlib import Path
import re

URL="https://raw.githubusercontent.com/2280254168/supcon-valve-fault-datasets/main/datasets/supcon_apl_valve_fault_dataset.zip"
def cls(n):
    b=n.lower()
    if "largefriction" in b:return "F1 severe friction (reported)"
    if "mediumfriction" in b:return "F2 medium friction (reported)"
    if "normal" in b:return "F0 normal (reported)"
    if "supply" in b:return "air-supply fault (not stiction)"
    return "other"
def decode(b):
    for enc in ("utf-8-sig","gb18030","utf-16"):
        try:
            a=b.decode(enc)
            if "\x00" not in a[:100]:return a
        except UnicodeError:pass
    raise ValueError("unsupported encoding")
def sgn(v,eps=0.025):
    return 1 if v>eps else (-1 if v< -eps else 0)
def screen(name, raw):
    text=decode(raw)
    reader=csv.DictReader(io.StringIO(text), delimiter=",")
    fields=reader.fieldnames or []
    assert "设定点" in fields and "行程" in fields,(name,fields)
    a,b=[],[]
    for row in reader:
        try:
            a.append(float(row["设定点"].strip()))
            b.append(float(row["行程"].strip()))
        except (TypeError,ValueError):continue
    assert len(a)==len(b)
    n=len(a)
    da=[a[i]-a[i-1] for i in range(1,n)]
    db=[b[i]-b[i-1] for i in range(1,n)]
    nz=[sgn(x) for x in da if sgn(x)!=0]
    turns=sum(v!=w for v,w in zip(nz,nz[1:]))
    moving=[(u,v) for u,v in zip(da,db) if abs(u)>0.025]
    holds=sum(abs(v)<0.025 for u,v in moving)
    # This is a descriptive mismatch, not physical friction size.
    dev=[abs(x-y) for x,y in zip(a,b)]
    uniqs=len(set(a))
    return dict(file=name.split("/")[-1], group=cls(name),rows=n,
        setpoint_distinct=uniqs,
        command_range=round(max(a)-min(a),5) if a else None,
        travel_range=round(max(b)-min(b),5) if b else None,
        command_change_fraction=round(len(moving)/max(1,n-1),4),
        moving_cmd_position_hold_fraction=round(holds/max(1,len(moving)),4),
        demand_direction_reversals=turns,
        median_absolute_command_travel_gap=round(statistics.median(dev),5) if dev else None,
        max_absolute_command_travel_gap=round(max(dev),5) if dev else None,
        physical_stick_slip_label_verified=False,
        time_field_present=False)
def main():
    dst=Path("screened"); dst.mkdir(exist_ok=True)
    req=urllib.request.Request(URL,headers={"User-Agent":"56H7-source-gate-audit/1.0"})
    with urllib.request.urlopen(req,timeout=120) as f: data=f.read()
    srcsha=hashlib.sha256(data).hexdigest()
    assert srcsha=="91e0132ef81238c72f70b14ff03128006fe25a061489aaee1a1b570e7286394b",srcsha
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        rows=[screen(n,z.read(n)) for n in z.namelist() if n.lower().endswith(".csv")]
    assert len(rows)==50
    groups={}
    for k in sorted({r["group"] for r in rows}):
        v=[r for r in rows if r["group"]==k]
        groups[k]=dict(files=len(v),total_rows=sum(r["rows"] for r in v),
          files_with_command_reversal=sum(r["demand_direction_reversals"]>0 for r in v),
          files_with_two_or_more_reversals=sum(r["demand_direction_reversals"]>=2 for r in v),
          med_distinct_command=statistics.median(r["setpoint_distinct"] for r in v),
          median_command_change_fraction=round(statistics.median(r["command_change_fraction"] for r in v),4),
          median_hold_while_command_moves=round(statistics.median(r["moving_cmd_position_hold_fraction"] for r in v),4),
          median_abs_command_travel_gap=round(statistics.median(r["median_absolute_command_travel_gap"] for r in v),4),
          median_command_range=round(statistics.median(r["command_range"] for r in v),4))
    output=dict(dataset="Supcon APL valve fault dataset (public source, experimental F0-F4 per source description)",
      source_url="https://github.com/2280254168/supcon-valve-fault-datasets",
      source_sha256=srcsha,rows=len(rows),total_csv_samples=sum(r["rows"] for r in rows),
      classes=groups, audited_file_metadata=rows,
      classification="CANDIDATE: physical fault class and signal labels according to source. No independent stiction/stick-slip authentication, sample timestamps, excitation metadata, or validated redistribution license.",
      use_in_manuscript="HOLD until independent metadata and behavior checks. Do not infer sampling time from 225 rows.",
      raw_data_redistributed=False)
    (dst/"candidate_diagnostic_aggregate.json").write_text(json.dumps(output,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in output.items() if k!="audited_file_metadata"},indent=2))
if __name__=="__main__":main()
