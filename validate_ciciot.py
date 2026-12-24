"""Prospective CICIoT2023 sensitivity experiment. No validation results ship with this file."""
import argparse
import hashlib
import json
from pathlib import Path
import warnings
import numpy as np
import pandas as pd

GROUPS={
    "interarrival":["IAT"],
    "length":["Tot sum","Min","Max","AVG","Std","Tot size","Variance"],
    "flags":["fin_flag_number","syn_flag_number","rst_flag_number","psh_flag_number",
             "ack_flag_number","ece_flag_number","cwr_flag_number","ack_count","syn_count","fin_count","rst_count"]
}
# Strict feature allowlist excludes labels, IDs, addresses, ports and accidental row numbers.
FEATURES=("flow_duration|Header_Length|Protocol Type|Duration|Rate|Srate|Drate|HTTP|HTTPS|DNS|"
          "Telnet|SMTP|SSH|IRC|TCP|UDP|DHCP|ARP|ICMP|IPv|LLC|Number|Magnitue|Radius|Covariance|"
          "Weight").split("|")+sum(GROUPS.values(),[])
METHODS=("RF_median","Hist_native","MLP_clean","MLP_repeat","MLP_mask","MLP_group","MLP_mix")


def load_frame(path):
    df=pd.read_csv(path)
    df.columns=df.columns.str.strip()
    if df.columns.duplicated().any() or "label" not in df: raise ValueError("Ambiguous schema")
    missing=set(sum(GROUPS.values(),[]))-set(df)
    if missing: raise ValueError(f"Missing features: {missing}")
    label=df.label.astype("string").str.strip().str.lower()
    if label.isna().any() or (label=="").any(): raise ValueError("Unlabeled samples")
    if "benigntraffic" not in set(label): raise ValueError("Expected benign label BenignTraffic")
    cols=[c for c in FEATURES if c in df]
    if len(cols)<22: raise ValueError("Incomplete CICIoT schema")
    a=df[cols].apply(pd.to_numeric,errors="raise").astype(float)
    if not np.isfinite(a.to_numpy()).all(): raise ValueError("Non-finite input needs a documented policy")
    a[a==0]=0.0
    y=(label!="benigntraffic").astype(int)
    keep=~a.assign(target=y).duplicated()
    x=a.loc[keep].to_numpy()
    return x,y[keep].to_numpy(),cols,keep.to_numpy().nonzero()[0],label.value_counts().to_dict()


def partition(x,y,seed,cap):
    # Identical vectors retain one group even if their labels conflict.
    _,g=np.unique(x,axis=0,return_inverse=True)
    g=g.ravel()
    rng=np.random.default_rng(seed)
    groups=rng.permutation(g.max()+1)
    sets=np.split(groups,[int(len(groups)*.6),int(len(groups)*.8)])
    result=[]
    for ix,n in zip(sets,[cap,cap//4,cap//2]):
        rows=np.flatnonzero(np.isin(g,ix))
        if n and len(rows)>n:
            n1=round(n*float(y[rows].mean()))
            rows=rng.permutation(np.r_[rng.choice(rows[y[rows]==1],n1,replace=False),
                                      rng.choice(rows[y[rows]==0],n-n1,replace=False)])
        if np.bincount(y[rows],minlength=2).min()<10: raise ValueError("Too few observations from one class")
        result.append(rows)
    assert not any(set(g[a])&set(g[b]) for i,a in enumerate(result) for b in result[i+1:])
    return result


def draw_sets(a,y,cols,seed,draws):
    def mutual_info_score(labels,bins):
        joint=np.zeros((2,int(bins.max())+1),dtype=float)
        np.add.at(joint,(labels,bins),1.)
        joint/=len(labels)
        independent=joint.sum(1)[:,None]*joint.sum(0)
        pos=joint>0
        return float(np.sum(joint[pos]*np.log(joint[pos]/independent[pos])))
    rng=np.random.default_rng(seed)
    mi=np.array([mutual_info_score(y,np.searchsorted(np.unique(np.quantile(col,np.linspace(0,1,11))),col,side="right")) for col in a.T])
    corr=np.nan_to_num(abs(pd.DataFrame(a).corr(method="spearman").to_numpy()))
    const=(np.ptp(a,axis=0)==0)
    yield "none","clean",0,[],[]
    for name,fields in GROUPS.items():
        target=np.sort([cols.index(c) for c in fields])
        k=len(target)
        def descriptors(ix):
            cv=np.zeros(len(ix))
            if k>1:
                i,j=np.triu_indices(k,1)
                cv=corr[ix[:,i],ix[:,j]].mean(1)
            return np.c_[mi[ix].sum(1),const[ix].mean(1),cv]
        pool=np.arange(len(cols))[:,None] if k==1 else np.unique(np.sort(
             np.argsort(rng.random((20000,len(cols))),axis=1)[:,:k],axis=1),axis=0)
        pool=pool[~np.all(pool==target,axis=1)]
        if len(pool)<draws: raise ValueError("Insufficient matched sets")
        stats=descriptors(pool)
        error=(stats-descriptors(target[None,:]))/np.maximum(stats.std(0),1e-8)
        yield name,"semantic",0,target.tolist(),[0.,0.,0.]
        selections={"uniform":rng.choice(len(pool),draws,replace=False),
                    "info":np.argsort((error[:,:2]**2).sum(1),kind="stable")[:draws]}
        # A singleton has no pairwise correlation. Do not duplicate the info comparison.
        if k>1:selections["joint"]=np.argsort((error**2).sum(1),kind="stable")[:draws]
        for control,which in selections.items():
            for j,i in enumerate(which):
                yield name,control,j,pool[i].tolist(),error[i].tolist()


def augment(a,med,cols,seed,method):
    rng=np.random.default_rng(seed)
    b=a.copy()
    if method in ("MLP_mask","MLP_mix"):
        b=np.where(rng.random(a.shape)<.30,med,b)
    if method in ("MLP_group","MLP_mix"):
        selection=rng.integers(0,len(GROUPS),len(a))
        for i,fields in enumerate(GROUPS.values()):
            ix=[cols.index(c) for c in fields]
            b[np.ix_(selection==i,ix)]=med[ix]
    if method=="MLP_mix":
        # Independent design. Perturb only observed values, never the median sentinel.
        b=np.where(b!=med,b*(1+rng.normal(0,.10,b.shape)),b)
    return np.vstack([a,b])


def run(args):
    from sklearn.ensemble import RandomForestClassifier,HistGradientBoostingClassifier
    from sklearn.neural_network import MLPClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import confusion_matrix,f1_score,roc_auc_score,average_precision_score,brier_score_loss,roc_curve
    import sklearn
    path=args.csv
    out=args.out
    with path.open("rb") as fp: digest=hashlib.file_digest(fp,"sha256").hexdigest()
    if digest.lower()!=args.sha256.lower():raise ValueError("Input SHA-256 differs from supplied digest")
    x,y,cols,ids,labels=load_frame(path)
    out.mkdir(parents=True,exist_ok=False)
    info=dict(sha256=digest,features=cols,groups=GROUPS,raw_labels=labels,retained=len(x),seeds=args.seeds,
              draws=args.draws,cap=args.cap,sklearn=sklearn.__version__,numpy=np.__version__,pandas=pd.__version__)
    (out/"design.json").write_text(json.dumps(info,indent=2,default=int))
    for j in range(args.seeds):
        seeds=dict(split=41000+j,fit=51000+j,augment=61000+j,draw=71000+j)
        train,cal,test=partition(x,y,seeds["split"],args.cap)
        a=x[train]
        med=np.median(a,axis=0)
        scale=StandardScaler().fit(a)
        trials=list(draw_sets(a,y[train],cols,seeds["draw"],args.draws))
        np.savez(out/f"rows_{j}.npz",train=ids[train],cal=ids[cal],test=ids[test])
        (out/f"draws_{j}.json").write_text(json.dumps(dict(seeds=seeds,trials=trials)))
        rows=[]
        for method in METHODS:
            fit=seeds["fit"]
            if method=="RF_median":
                model=RandomForestClassifier(n_estimators=60,max_depth=18,random_state=fit,n_jobs=2)
            elif method=="Hist_native":
                model=HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=15,early_stopping=False,random_state=fit)
            else:
                model=MLPClassifier(hidden_layer_sizes=(64,32),max_iter=60,batch_size=256,
                                    early_stopping=False,tol=0,n_iter_no_change=61,random_state=fit)
            neural=method.startswith("MLP")
            duplicate=neural and method!="MLP_clean"
            data=augment(a,med,cols,seeds["augment"],method) if duplicate else a
            transform=scale.transform if neural else lambda b:b
            with warnings.catch_warnings(record=True) as log:
                warnings.simplefilter("always")
                model.fit(transform(data),np.tile(y[train],2 if duplicate else 1))
            if neural: assert model.n_iter_==60
            (out/f"warnings_{j}_{method}.txt").write_text("\n".join(str(w.message) for w in log),encoding="utf8")
            pc=model.predict_proba(transform(x[cal]))[:,1]
            fa,hit,th=roc_curve(y[cal],pc)
            eligible=np.flatnonzero(np.isfinite(th))
            tau=th[eligible[np.argmax((hit-fa)[eligible])]]
            z=y[test]
            for family,control,rep,ix,_ in trials:
                b=x[test].copy()
                b[:,ix]=np.nan if method=="Hist_native" else med[ix]
                prob=model.predict_proba(transform(b))[:,1]
                for rule,cut in [("fixed",.5),("clean_youden",tau)]:
                    pred=prob>=cut
                    tn,fp,fn,tp=confusion_matrix(z,pred,labels=[0,1]).ravel()
                    rows.append(dict(seed=j,model=method,family=family,control=control,draw=rep,rule=rule,
                        threshold=cut,macro_f1=f1_score(z,pred,average="macro"),auroc=roc_auc_score(z,prob),
                        ap=average_precision_score(z,prob),brier=brier_score_loss(z,prob),recall=tp/(tp+fn),
                        fpr=fp/(fp+tn),tn=tn,fp=fp,fn=fn,tp=tp))
        pd.DataFrame(rows).to_csv(out/f"scores_{j}.csv",index=False)
    frame=pd.concat(pd.read_csv(out/f"scores_{i}.csv") for i in range(args.seeds))
    metrics=["macro_f1","recall","fpr","auroc","ap","brier"]
    keys=["seed","model","family","rule"]
    means=frame.groupby(keys+["control"])[metrics].mean().reset_index()
    means.to_csv(out/"seed_means.csv",index=False)
    c=means[~means.control.isin(["semantic","clean"])].merge(means[means.control=="semantic"],on=keys,
             suffixes=("","_semantic"),validate="many_to_one")
    for metric in metrics:c["delta_"+metric]=c[metric+"_semantic"]-c[metric]
    c.to_csv(out/"contrasts.csv",index=False)
    dip=c.pivot(index=["seed","family","rule","control"],columns="model",values="delta_macro_f1")
    dip["D"]=dip["MLP_clean"]-dip["RF_median"]
    dip.to_csv(out/"model_interactions.csv")
    print("Completed",len(frame),"evaluation rows including both threshold policies")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--seeds",type=int,default=12)
    parser.add_argument("--draws",type=int,default=20)
    parser.add_argument("--cap",type=int,default=24000,help="Training cap. Zero retains all partition rows.")
    args=parser.parse_args()
    if args.draws<1 or args.seeds<1 or (args.cap!=0 and args.cap<100):parser.error("Invalid study dimensions")
    run(args)
