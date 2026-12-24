"""Regenerate the revision evidence using Python 3.10+ and the original S1-S12."""
import csv
import hashlib
import math
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence"
T = 2.200985160082949
K = math.sqrt(1/12 + 0.5)
MODELS = ("MLP_clean", "RF_median")
SOURCE = ROOT / "IDS_Robustness_Supplement_S1_S12.docx"


def save(name, header, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def extract():
    # Avoid any office automation or third-party packages.
    import zipfile
    import xml.etree.ElementTree as ET
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != "181534d47b23347c2bbb1f664c3314afd75bddc37f436c9d65a7e21c4c232011":
        raise ValueError("Unexpected supplement. Check the original source version.")
    with zipfile.ZipFile(SOURCE) as z:
        x = ET.fromstring(z.read("word/document.xml"))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    tables = {}
    for i, table in enumerate(x.iter(w+"tbl"), 1):
        rows = [["".join(t.text or "" for t in c.iter(w+"t"))
                 for c in r.findall(w+"tc")] for r in table.findall(w+"tr")]
        save(f"S{i:02}.csv", rows[0], rows[1:])
        tables[i] = rows[1:]
    assert list(map(len, tables.values())) == [48,120,32,12,68,16,32,40,24,60,48,120]
    return tables


def p11(t):
    # Exact two-sided Student tail at 11 df via the integral of cos(theta)^10.
    # Positive Simpson quadrature avoids cancellation for small tails.
    def integral(a):
        h = (math.pi/2-a)/512
        return h/3*math.fsum((1 if i in (0,512) else 2 if i%2==0 else 4) *
                             math.cos(a+i*h)**10 for i in range(513))
    return integral(math.atan(abs(t)/math.sqrt(11)))/integral(0)


def holm(rows):
    assert len(rows)==24
    prev = 0
    for j, r in enumerate(sorted(rows, key=lambda a:a[-2])):
        prev = min(1, max(prev,(24-j)*r[-2]))
        r[-1] = prev


def parse(s):
    m,l,u = map(float, re.findall(r"-?\d+\.\d+", s.replace("−","-")))
    assert abs(m-(l+u)/2) <= .000101 and u>=l
    return m,l,u


def summarize(values):
    assert len(values)==12
    m = st.mean(values)
    h = T*K*st.stdev(values)
    return [m,m-h,m+h]


def audit(b):
    assert abs(p11(T)-.05)<1e-10 and p11(0)==1
    for i in (1,2):
        print("Holm < .05 in printed table",i, sum(float(r[-1])<.05 for r in b[i]),"/",len(b[i]))
        keylen = 2 if i==1 else 4
        check = {tuple(r[:keylen]):list(map(float,r[keylen:keylen+3])) for r in b[i]}
        assert len(check)==len(b[i])
        for r in b[i+10]:
            assert max(abs(x-y) for x,y in zip(check[tuple(r[:keylen])],parse(r[keylen])))<=.000101
    index=defaultdict(dict)
    for d,m,f,c,*cols in b[12]:
        if m in MODELS:
            for metric,s in zip(["macro_f1","auroc","ap"],cols):
                index[d,f,c,metric][m]=parse(s)
    rows=[]
    for key, pair in sorted(index.items()):
        (a,l,u),(b0,v,w)=[pair[m] for m in MODELS]
        diff=round(a-b0,4)
        # Sum of half-widths bounds the paired half-width by the norm triangle inequality.
        # Allow 0.00005 rounding for each half-width and 0.0001 for the difference.
        h=(u-l+w-v)/2+.0001
        p=p11(T*max(0,abs(diff)-.0001)/h) if key[-1]=="macro_f1" else ""
        rows.append([*key,a,b0,diff,round(diff-h-.0001,6),round(diff+h+.0001,6),p,""])
    assert len(rows)==72
    f1=[r for r in rows if r[3]=="macro_f1"]
    holm(f1)
    save("interaction_bounds.csv",["dataset","family","control","metric",*MODELS,"D","lower_outer","upper_outer","p_upper","holm_upper"],rows)
    print("Pointwise exclude 0 / Holm upper below .05",sum(r[7]*r[8]>0 for r in f1),sum(r[-1]<.05 for r in f1))
    for r in f1:
        if r[1]=="interarrival" or r[-1]<.05: print(*r)
    groups=defaultdict(dict)
    test={r[0]:list(map(int,r[-3:])) for r in b[4]}
    for s,c,tn,fp,fn,tp,f,rec in b[10]:
        tn,fp,fn,tp=map(int,(tn,fp,fn,tp))
        assert tn+fp==test[s][0] and fn+tp==sum(test[s][1:]) and s not in groups[c]
        score=tp/(2*tp+fp+fn)+tn/(2*tn+fp+fn)
        recall=tp/(tp+fn)
        assert abs(score-float(f))<=.00005001 and abs(recall-float(rec))<=.00005001
        groups[c][s]=(score,recall,fp/(tn+fp),int(tp+fp==0),tp,fp)
    assert len(groups)==5 and all(set(g)==set(test) for g in groups.values())
    audit_rows=[]
    for c,g in groups.items():
        f,r,a,z,tp,fp=zip(*g.values())
        audit_rows.append([c,len(g),st.mean(f),st.mean(r),st.mean(a),sum(z),sum(tp),sum(fp)])
        print(*audit_rows[-1])
    save("operating_audit.csv",["condition","n","macro_f1","recall","fpr","all_benign","sum_tp","sum_fp"],audit_rows)
    paired=defaultdict(dict)
    for s,flag,n,u,sem,d in b[9]:
        assert abs(float(sem)-float(u)-float(d))<.00016
        paired[s][flag]=(int(n),float(d),float(sem))
    delta=[]
    for s, pair in sorted(paired.items()):
        (n,a,x),(k,y,z)=pair["True"],pair["False"]
        assert x==z and n+k==20 and n*k>0
        delta.append([s,n,k,a,y,round(a-y,4)])
    v=[r[-1] for r in delta]
    print("Membership, printed S9, mean & interval, min, max, positive",summarize(v),min(v),max(v),sum(k>0 for k in v))
    save("membership_pairs.csv",["seed","n_in","n_out","contrast_in","contrast_out","in_minus_out"],delta)


def by_seed(path):
    """Use unrounded per-seed differences if available. Do not infer individual values from summaries."""
    idx=defaultdict(lambda:defaultdict(dict))
    with path.open(encoding="utf-8-sig",newline="") as src:
        for r in csv.DictReader(src):
            d,m = r["component"],r["method"]
            if d not in ("expanded_RT","Thursday") or m not in MODELS or r["metric"]!="macro_f1":
                continue
            a=idx[d,r["family"],r["control"]][m]
            value=float(r["difference"])
            if r["seed"] in a or not math.isfinite(value) or abs(float(r["semantic"])-float(r["comparator"])-value)>1e-8:
                raise ValueError("Invalid or duplicate record")
            a[r["seed"]]=value
    import itertools
    keys=set(itertools.product(["expanded_RT","Thursday"],["activity","flags","payload","interarrival"],
                              ["uniform","importance","importance_correlation"]))
    if set(idx)!=keys: raise ValueError("Incomplete comparison family")
    out=[]
    for key, models in sorted(idx.items()):
        a,b=[models[m] for m in MODELS]
        if set(a)!=set(b) or len(a)!=12: raise ValueError("Unpaired seeds")
        v=[a[s]-b[s] for s in sorted(a)]
        mean,l,u=summarize(v)
        # No parametric test for a degenerate sample. Count as non-rejection in Holm.
        p=p11(mean/(K*st.stdev(v))) if st.stdev(v)>0 else 1.
        out.append([*key,mean,l,u,st.stdev(v),p,""])
    holm(out)
    save("interaction_paired.csv",["component","family","control","D","lower","upper","sd","p","holm"],out)


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    audit(extract())
    if len(sys.argv)>1: by_seed(Path(sys.argv[1]))
