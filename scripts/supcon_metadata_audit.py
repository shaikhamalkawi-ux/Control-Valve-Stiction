#!/usr/bin/env python3
"""Source-level screening only for a third-party public valve dataset.

This code downloads nothing; point --zip at an authorized source copy.
Only aggregates, headers, lengths and hashes leave the runner.
No raw samples, individual signals or third-party archive are redistributed.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, re, zipfile
from pathlib import Path
from collections import Counter, defaultdict

def digest(b: bytes)->str:
    return hashlib.sha256(b).hexdigest()

def text_decode(b):
    for enc in ("utf-8-sig","gb18030","utf-16","latin-1"):
        try:
            text=b.decode(enc)
            if "\x00" not in text[:200]: return text,enc
        except UnicodeError: continue
    return None,None

def classify(name):
    lower=name.lower()
    if "mediumfriction" in lower or "中等摩擦" in name: return "F2_medium_friction_candidate"
    if "largefriction" in lower or "severefriction" in lower or "严重摩擦" in name: return "F1_severe_friction_candidate"
    if "normal" in lower or "正常" in name: return "F0_normal_candidate"
    if "supply" in lower or "气压" in name: return "air_supply_candidate"
    if "leak" in lower or "漏" in name: return "leakage_candidate"
    return "unclassified"

def numeric(v):
    try:
        x=float(v)
        return x if x==x and abs(x)!=float("inf") else None
    except (ValueError,TypeError):
        return None

def scan_csv(path, b):
    s,encoding = text_decode(b)
    base = dict(name=path,bytes=len(b),sha256=digest(b),kind="csv",
                encoding=encoding,class_from_filename=classify(path))
    if s is None: return dict(base,status="HOLD_decode")
    try:
        sample=s[:4000]
        dialect=csv.Sniffer().sniff(sample,delimiters=",;\t|")
        reader=csv.reader(io.StringIO(s),dialect)
        headers=next(reader)
        rows=0; nonempty=Counter(); values=defaultdict(list); widths=Counter()
        for row in reader:
            if not any(x.strip() for x in row):continue
            rows+=1; widths[len(row)]+=1
            for k,v in enumerate(row[:len(headers)]):
                if v.strip():nonempty[k]+=1
                n=numeric(v)
                if n is not None and len(values[k])<500_000:values[k].append(n)
        keys=[x.strip() for x in headers]
        summaries=[]
        for i,k in enumerate(keys):
            nums=values[i]
            summaries.append(dict(field=k,nonblank_rows=nonempty[i],numeric_seen=len(nums),
                                  min=min(nums) if nums else None,max=max(nums) if nums else None))
        ntime = any(re.search(r"(^time$|time_|timestamp|时间|采样时间|日期)",k,re.I) for k in keys)
        setpoint = any("设定点" in k or re.search("set.?point|command|demand",k,re.I) for k in keys)
        travel = any("行程" in k or re.search("travel|stem.?position|actual.?position",k,re.I) for k in keys)
        return dict(base,status="screened",rows=rows,header=keys,has_time_column=ntime,
                has_setpoint_label=setpoint,has_actual_travel_label=travel,
                row_width_variants=dict(widths),fields=summaries)
    except Exception as e:
        return dict(base,status="HOLD_csv_parse",error=str(e)[:200])

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--zip",required=True)
    ap.add_argument("--output",required=True)
    a=ap.parse_args()
    zpath=Path(a.zip)
    o=Path(a.output);o.mkdir(parents=True,exist_ok=True)
    b=zpath.read_bytes()
    z=zipfile.ZipFile(io.BytesIO(b))
    bad=z.testzip()
    members=[]
    for m in z.infolist():
        if m.is_dir():continue
        name=m.filename
        if name.lower().endswith(".csv"):
            members.append(scan_csv(name,z.read(m)))
        else:
            members.append(dict(name=name,bytes=m.file_size,kind=name.rsplit(".",1)[-1].lower(),
                class_from_filename=classify(name),status="metadata_only"))
    counts=Counter(x.get('class_from_filename','unclassified') for x in members if x['kind']=='csv')
    csvs=[x for x in members if x['kind']=='csv']
    summary=dict(source="2280254168/supcon-valve-fault-datasets, GitHub public repository",
     source_path="datasets/supcon_apl_valve_fault_dataset.zip",source_sha256=digest(b),
     source_bytes=len(b),zip_crc="PASS" if bad is None else f"FAIL:{bad}",
     archive_entries=len(members),csv_files=len(csvs),csv_rows=sum(x.get('rows',0) for x in csvs),
     grouped_csv_counts=dict(counts),
     csv_with_named_setpoint_and_actual_travel=sum(x.get('has_setpoint_label',False) and x.get('has_actual_travel_label',False) for x in csvs),
     csv_with_explicit_time_column=sum(x.get('has_time_column',False) for x in csvs),
     advisory="CANDIDATE ONLY: source author, experimental labels, acquisition timing, integrity relative to publication and use rights must be confirmed. Label friction increase is not independent stick-slip certification.",
     redistributable_raw_data=False)
    (o/'archive_screen_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    (o/'member_schema_inventory.json').write_text(json.dumps(members,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
