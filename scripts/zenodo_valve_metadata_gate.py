#!/usr/bin/env python3
"""Metadata-only gate for a third-party Zenodo valve supplementary archive.
Do not publish or redistribute original third-party files, individual samples,
or extracted experiment traces. The report is descriptive; no data admission.
"""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.request

URLS = (
    "https://zenodo.org/api/records/14790612/files/CodeValveCEP.rar/content",
    "https://zenodo.org/records/14790612/files/CodeValveCEP.rar?download=1",
)
EXPECTED_MD5="aed856a7440809d8a7c3a3b855a5f061"

def download():
    errors=[]
    for url in URLS:
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"56H7-source-admission-screen/1.0"})
            with urllib.request.urlopen(req,timeout=50) as response:
                data=response.read(300000)
            if hashlib.md5(data).hexdigest()==EXPECTED_MD5:
                return data,url
            errors.append("Downloaded bytes did not match the published MD5 for URL "+url)
        except Exception as e:
            errors.append(type(e).__name__+": "+str(e)[:180])
    raise RuntimeError("; ".join(errors))

def text_summary(path):
    b=path.read_bytes()
    if b.count(b"\x00")>len(b)*.01:
        return {"kind":"binary","text_parse":"not_attempted"}
    try:
        s=b.decode("utf-8-sig")
    except UnicodeError:
        try: s=b.decode("latin-1")
        except UnicodeError: return {"kind":"binary","text_parse":"failed"}
    lines=[l.strip() for l in s.splitlines() if l.strip()]
    sig=(r"^[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?$")
    count=collections.Counter()
    numeric_rows=0
    for line in lines:
        toks=re.split(r"[\s,;\t]+",line)
        count[len(toks)]+=1
        if toks and all(re.match(sig,x) for x in toks):
            numeric_rows+=1
    lower=s.lower()
    signals=[v for v in ("op","mv","stem","position","setpoint","time","flow","simulation","experimental","simulink") if re.search(r"\b"+v+r"\b",lower)]
    return {"kind":"text","nonempty_lines":len(lines),"numeric_rows":numeric_rows,
            "column_width_frequencies":dict(count.most_common(8)),"keyword_presence":signals}

def scan():
    body,url=download()
    report={"source":"Zenodo record 14790612: supplementary files to Stiction compensation for low-cost electric valves",
            "doi":"10.5281/zenodo.14790612","downloaded_url":url,
            "archive_bytes":len(body),"md5":hashlib.md5(body).hexdigest(),
            "sha256":hashlib.sha256(body).hexdigest(),
            "license_record":"CC BY 4.0 (Zenodo record; verify scope for each included third-party file)",
            "status":"HOLD: content inspection is not independent validation of measured OP/stem/time and stick-slip"}
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        inp=base/"CodeValveCEP.rar";inp.write_bytes(body)
        dest=base/"extracted";dest.mkdir()
        command=["unar","-quiet","-o",str(dest),str(inp)]
        proc=subprocess.run(command,capture_output=True,text=True,timeout=120)
        report["extract_ok"]=proc.returncode==0
        if proc.returncode!=0:
            report["extract_error"]=proc.stderr[-600:]
            return report
        files=[]
        for p in dest.rglob("*"):
            if not p.is_file():continue
            rel=p.relative_to(dest).as_posix()
            if ".." in p.parts:raise RuntimeError("Unsafe archive path")
            b=p.read_bytes()
            entry={"name":rel,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
                   "extension":p.suffix.lower()}
            if p.suffix.lower() in (".dat",".csv",".txt",".m",".mat",".slx"):
                entry["metadata"]=text_summary(p)
            if p.suffix.lower()==".mat":
                try:
                    from scipy.io import whosmat
                    entry["mat_variables"]=[{"name":name,"shape":list(shape),"type":kind}
                                            for name,shape,kind in whosmat(str(p))]
                except Exception as exc:
                    entry["mat_variables_error"]=type(exc).__name__+": "+str(exc)[:200]
            if p.suffix.lower()==".slx":
                import zipfile
                try:
                    with zipfile.ZipFile(p) as z:
                        entry["slx_package_components"]=len(z.namelist())
                except Exception:
                    entry["slx_package_components"]=None
            files.append(entry)
        report["inventory"]=files
        report["file_count"]=len(files)
    return report

if __name__=="__main__":
    try:out=scan()
    except Exception as e:
        out={"status":"HOLD: retrieval or processing error","error":type(e).__name__+": "+str(e)[:500]}
    Path("source_gate_output").mkdir(exist_ok=True)
    Path("source_gate_output/zenodo_14790612_metadata.json").write_text(
        json.dumps(out,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
    print(json.dumps(out,indent=2))
