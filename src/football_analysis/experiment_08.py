"""Experiment 08: season-blocked 2-fold CV and exponent-grid sensitivity."""
import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .experiment_02 import _source_csv
from .experiment_03 import make_gamma_grid, model_predictions, training_draw_rate
from .experiment_04 import audit_snapshot, LEAGUE_PROFILES, MODEL_TYPES
from .experiment_06 import PHASES, phase_cutoff, full_season_fit_rows
from .experiment_07 import gamma_bootstrap
from .forecast import forecast_points
from .understat_dataset import load_team_matches, pair_team_matches

GRIDS = {"standard": make_gamma_grid(), "wide": make_gamma_grid(.1, 3., .1)}
KEYS = ["league", "season", "team", "phase", "model"]


def blocked_folds(seasons, n_folds):
    years = sorted(str(s) for s in seasons)
    if len(years) != 10 or len(set(years)) != 10 or n_folds not in (2, 5):
        raise ValueError("Ten distinct seasons and 2 or 5 folds required")
    k = 10 // n_folds
    return [(i+1, tuple(s for s in years if s not in years[i*k:(i+1)*k]),
             tuple(years[i*k:(i+1)*k])) for i in range(n_folds)]


def select_grid(rows, kind, d, grid):
    """Same train MAE objective as Exp03; vectorize predictions across gamma."""
    prefix = "xg" if kind.startswith("xg") else "goals"
    a = rows[f"observed_{prefix}_for"].to_numpy(float)
    b = rows[f"observed_{prefix}_against"].to_numpy(float)
    scale = np.maximum(a, b)
    grid = np.asarray(grid, dtype=float)
    if len(rows) == 0 or (scale <= 0).any() or (np.minimum(a,b)<0).any() or not np.isfinite(scale).all():
        raise ValueError("Invalid training inputs")
    aa = (a[:, None]/scale[:, None])**grid
    bb = (b[:, None]/scale[:, None])**grid
    pe = aa/(aa+bb)
    pred = rows.observed_points.to_numpy(float)[:,None] + (3-d if kind.endswith("_draw") else 3) * (
        rows.season_matches-rows.observed_played).to_numpy(float)[:,None]*pe
    mae = np.mean(np.abs(pred-rows.actual_points.to_numpy(float)[:,None]), axis=0)
    # Match Exp07 numerical tie convention, smaller gamma wins.
    best = int(np.flatnonzero(mae <= mae.min()+1e-12)[0])
    return float(grid[best]), mae


def evaluate_league(bases, totals, n_folds, grid_name):
    grid = GRIDS[grid_name]
    league = str(totals.league.iloc[0])
    n = int(totals.played.iloc[0])
    folds = blocked_folds(totals.season.astype(str).unique(), n_folds)
    pred, selected, splits = [], [], []
    for fold, train, test in folds:
        tr = totals.loc[totals.season.astype(str).isin(train)]
        d = training_draw_rate(tr)
        info = dict(league=league, cv=n_folds, grid=grid_name, fold=fold)
        splits.append(dict(**info, train_seasons=",".join(train), test_seasons=",".join(test),
                           train_season_count=len(train), test_season_count=len(test),
                           draw_rate=d, chronological=max(train)<min(test)))
        fit, chosen = {}, {}
        for kind in MODEL_TYPES:
            for phase in (*PHASES, 100):
                rows = bases[phase].loc[bases[phase].season.astype(str).isin(train)]
                g, mae = select_grid(rows, kind, d, grid)
                chosen[kind,phase] = g
                selected.append(dict(**info, kind=kind, phase=phase, gamma=g,
                    train_mae=float(mae[np.where(np.asarray(grid)==g)[0][0]]),
                    lower_boundary=g==grid[0], upper_boundary=g==grid[-1]))
        for phase in PHASES:
            rows = bases[phase].loc[bases[phase].season.astype(str).isin(test)]
            k = phase_cutoff(n,phase)
            def append(model, gamma, values):
                x = rows[["league","season","team","actual_points","observed_points","season_matches"]].copy()
                pred.append(x.assign(cv=n_folds,grid=grid_name,fold=fold,phase=phase,cutoff=k,
                    model=model,gamma=gamma,predicted_points=values))
            for kind in MODEL_TYPES:
                for mode,g in [("phase",chosen[kind,phase]),("half",chosen[kind,50]),
                               ("fit",chosen[kind,100]),("fixed",2.)]:
                    append(f"{mode}_{kind}",g,model_predictions(rows,kind,g,d))
            append("ppg",np.nan,rows.predicted_ppg.to_numpy())
    out = pd.concat(pred,ignore_index=True)
    if out.duplicated(KEYS).any():
        raise ValueError("Duplicate held-out rows")
    for c in ("actual","predicted"):
        out[c+"_rank"] = out.groupby(["league","season","phase","model"])[c+"_points"].rank(
            method="average",ascending=False)
    out["point_abs_error"] = (out.predicted_points-out.actual_points).abs()
    out["remaining_ppg_abs_error"] = out.point_abs_error/(out.season_matches-out.cutoff)
    out["rank_abs_error"] = (out.predicted_rank-out.actual_rank).abs()
    return out,pd.DataFrame(selected),pd.DataFrame(splits)


def aggregate(pred, keys):
    return pred.groupby(keys,as_index=False).agg(
        mae=("point_abs_error","mean"), remaining_ppg_mae=("remaining_ppg_abs_error","mean"),
        rank_mae=("rank_abs_error","mean"), teams=("team","size"))


def compare_designs(pred):
    """Pair test rows by identity (fold numbers differ across designs)."""
    out=[]
    keys=KEYS
    cols=["actual_points","observed_points","point_abs_error","remaining_ppg_abs_error","rank_abs_error"]
    for name,a,b in [
        ("2fold_vs_5fold_standard",(2,"standard"),(5,"standard")),
        ("2fold_vs_5fold_wide",(2,"wide"),(5,"wide")),
        ("wide_vs_standard_5fold",(5,"wide"),(5,"standard")),
        ("wide_vs_standard_2fold",(2,"wide"),(2,"standard"))]:
        left=pred.loc[(pred.cv==a[0])&(pred.grid==a[1]),keys+cols]
        right=pred.loc[(pred.cv==b[0])&(pred.grid==b[1]),keys+cols]
        x=left.merge(right,on=keys,how="outer",suffixes=("_a","_b"),validate="one_to_one",indicator=True)
        if not x._merge.eq("both").all() or any(not np.allclose(x[c+"_a"],x[c+"_b"]) for c in cols[:2]):
            raise ValueError("Comparison targets differ")
        for c in cols[2:]:
            x[c+"_delta"]=x[c+"_a"]-x[c+"_b"]
        g=x.groupby(["league","season","phase","model"],as_index=False).agg(
            mae_delta=("point_abs_error_delta","mean"),remaining_ppg_mae_delta=("remaining_ppg_abs_error_delta","mean"),
            rank_mae_delta=("rank_abs_error_delta","mean"))
        out.append(g.assign(comparison=name))
    return pd.concat(out,ignore_index=True)


def bootstrap_sensitivity(bases, totals, counts, prior_samples=None):
    """Paired season resampling using exactly the same counts for both grids."""
    rows=[]; samples=[]
    league=str(totals.league.iloc[0])
    for kind in MODEL_TYPES:
        vals={}
        for phase,base in bases.items():
            narrow=gamma_bootstrap(base,totals,kind,GRIDS["standard"],counts)
            wide=gamma_bootstrap(base,totals,kind,GRIDS["wide"],counts)
            vals[phase]=(narrow,wide)
        for phase,(narrow,wide) in vals.items():
            a,b=narrow[1:],wide[1:]
            sa=a/vals[100][0][1:]; sb=b/vals[100][1][1:]
            if prior_samples is not None:
                old=prior_samples.loc[(prior_samples.league==league)&(prior_samples.kind==kind)&(prior_samples.phase==phase)].sort_values("replicate")
                if len(old)!=len(a) or not np.array_equal(old.gamma.to_numpy(),a):
                    raise ValueError("Standard bootstrap does not reproduce Exp07")
            quant=lambda x:np.quantile(x,[.025,.975],method="inverted_cdf")
            al,ah=quant(a); bl,bh=quant(b); sl,sh=quant(sb)
            rows.append(dict(league=league,kind=kind,phase=phase,standard_gamma=narrow[0],wide_gamma=wide[0],
                standard_ci_low=al,standard_ci_high=ah,wide_ci_low=bl,wide_ci_high=bh,
                standard_lower_share=np.mean(a==GRIDS["standard"][0]),wide_lower_share=np.mean(b==GRIDS["wide"][0]),
                standard_upper_share=np.mean(a==3),wide_upper_share=np.mean(b==3),changed_share=np.mean(a!=b),
                below_old_bound_share=np.mean(b<.5),wide_shrinkage_low=sl,wide_shrinkage_high=sh,
                repetitions=len(a)))
            samples.append(pd.DataFrame(dict(league=league,kind=kind,phase=phase,replicate=np.arange(1,len(a)+1),
                standard_gamma=a,wide_gamma=b,standard_shrinkage=sa,wide_shrinkage=sb)))
    return pd.DataFrame(rows),pd.concat(samples,ignore_index=True)


def verify_baseline(pred, previous):
    a=pred.loc[(pred.cv==5)&(pred.grid=="standard")]
    cols=KEYS+["actual_points","predicted_points","gamma"]
    left=a[cols].copy(); right=previous[cols].copy()
    left["season"]=left.season.astype(str); right["season"]=right.season.astype(str)
    x=left.merge(right,on=KEYS,how="outer",suffixes=("_new","_old"),validate="one_to_one",indicator=True)
    if not x._merge.eq("both").all() or any(not np.allclose(x[c+"_new"],x[c+"_old"],rtol=0,atol=1e-9,equal_nan=True)
        for c in ("actual_points","predicted_points","gamma")):
        raise ValueError("Standard 5-fold predictions differ from Experiment 06; check source and versions")


def report(summary, chronological, selected, boot, reps):
    lines=["# Experiment 08 – robustnosť validácie a rozsahu exponentu","",
        "## Metodika","",
        "Päť líg, 10 úplných sezón 2014/15–2023/24. Porovnávame štyri kombinácie: 5-fold (8+2) a 2-fold (5+5), každá na štandardnej mriežke 0.5–3.0 a rozšírenej 0.1–3.0 (krok 0.1). Fázy 25/50/75 % a opisný celosezónny fit sú rovnaké ako v Experimente 06. Každá sezóna je testovaná presne raz. Výber γ a odhad remíz používajú výlučne tréningové sezóny. Pri numerickej zhode MAE do 1e-12 vyberáme menšie γ.","",
        "2-fold: fold 1 trénuje na 2019/20–2023/24 a testuje 2014/15–2018/19 (retrospektívne); fold 2 trénuje na 2014/15–2018/19 a testuje 2019/20–2023/24 (chronologicky). Chronologické foldy 2-fold a 5-fold majú rôzne testovacie obdobia; osobitne uvádzame rovnaké posledné dve sezóny 2022/23–2023/24. Ani toto nie je nový nezávislý test, keďže údaje už boli analyzované.","",
        "## Hlavný model: xG + remízy v polovici sezóny","",
        "| Liga | 5-fold MAE | 2-fold MAE | 2-fold wide MAE | PPG MAE | 2-fold zlepšenie vs PPG |","| --- | ---: | ---: | ---: | ---: | ---: |"]
    for league in LEAGUE_PROFILES:
        a=summary.loc[(summary.league==league)&(summary.phase==50)]
        get=lambda cv,grid,model:float(a.loc[(a.cv==cv)&(a.grid==grid)&(a.model==model),"mae"].iloc[0])
        old=get(5,"standard","phase_xg_draw"); new=get(2,"standard","phase_xg_draw"); w=get(2,"wide","phase_xg_draw"); p=get(2,"standard","ppg")
        lines.append(f"| {league} | {old:.3f} | {new:.3f} | {w:.3f} | {p:.3f} | {100*(p-new)/p:.2f}% |")
    lines += ["","![Porovnanie MAE](cv_comparison.png)","","## Citlivosť exponentu na rozsah mriežky","",
              "| CV | Počet optím | Zmenené γ | γ < 0.5 na širšej mriežke |","| --- | ---: | ---: | ---: |"]
    for cv in (5,2):
        x=selected.loc[selected.cv==cv].pivot(index=["league","fold","kind","phase"],columns="grid",values="gamma")
        lines.append(f"| {cv}-fold | {len(x)} | {int(x.standard.ne(x.wide).sum())} | {int((x.wide<.5).sum())} |")
    lines+=["",f"Bootstrap: {reps} replikácií celých sezón, rovnaké náhodné počty ako v Experimente 07 pre obe mriežky. V každej replikácii nanovo kalibrujeme podiel remíz aj exponent. Empirické 95 % percentilové intervaly sú podmienené malou vzorkou a mriežkou; nejde o interval budúcich bodov. Podiel odhadov pod pôvodnou hranicou ukazuje, do akej miery štandardná mriežka obmedzuje optimum.","",
             "| Liga | Model (25 %) | Pôvodný interval γ | Širší interval γ | Podiel γ < 0.5 |","| --- | --- | --- | --- | ---: |"]
    for r in boot.loc[(boot.phase==25)&(boot.kind.str.startswith("goals"))].itertuples():
        lines.append(f"| {r.league} | {r.kind} | [{r.standard_ci_low:.1f}; {r.standard_ci_high:.1f}] | [{r.wide_ci_low:.1f}; {r.wide_ci_high:.1f}] | {r.below_old_bound_share:.1%} |")
    lines+=["","![Citlivosť bootstrapu](bootstrap_grid_sensitivity.png)","","## Rovnaké chronologické testovacie sezóny (2022/23–2023/24)","",
             "| Liga | 5-fold MAE | 2-fold MAE | PPG MAE |","| --- | ---: | ---: | ---: |"]
    for league in LEAGUE_PROFILES:
        x=chronological.loc[(chronological.league==league)&(chronological.phase==50)&(chronological.grid=="standard")]
        get=lambda cv,m:float(x.loc[(x.cv==cv)&(x.model==m),"mae"].iloc[0])
        lines.append(f"| {league} | {get(5,'phase_xg_draw'):.3f} | {get(2,'phase_xg_draw'):.3f} | {get(2,'ppg'):.3f} |")
    lines+=["","## Interpretácia a obmedzenia","",
        "Porovnania sú opisné a párované podľa rovnakých tímov a sezón. Dva foldy nepostačujú na spoľahlivý samostatný test významnosti; nepočítame nové p-hodnoty. Zmena CV mení veľkosť tréningovej množiny aj jej zloženie, preto nemožno rozdiel pripísať iba počtu foldov. Rozšírená mriežka je citlivostná analýza, nie dodatočný nezávislý dôkaz. Všetky predikcie používajú prvých k zápasov každého tímu, nie spoločný kalendárny dátum. Body bez sankcií, poradia len podľa bodov. Ligue 1 vylúčená podľa Experimentu 04.","",
        "## Reprodukcia","","`python -m football_analysis.experiment_08` z koreňa projektu. Potrebné sú pôvodný CSV a výsledky Experimentov 06 a 07. Výstupy: metriky, párové sezónne rozdiely, vybrané exponenty, foldy, bootstrap vzorky a intervaly, predikcie, dva grafy a metadáta."]
    return "\n".join(lines)+"\n"


def figures(summary,boot,output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    a=summary.loc[(summary.phase==50)&(summary.model=="phase_xg_draw")]
    fig,ax=plt.subplots(figsize=(10,5),layout="constrained")
    x=np.arange(len(LEAGUE_PROFILES))
    for i,(cv,grid) in enumerate([(5,"standard"),(2,"standard"),(2,"wide")]):
        y=a.loc[(a.cv==cv)&(a.grid==grid)].set_index("league").reindex(LEAGUE_PROFILES).mae
        ax.bar(x+(i-1)*.24,y,width=.23,label=f"{cv}-fold {grid}")
    ax.set(xticks=x,xticklabels=list(LEAGUE_PROFILES),ylabel="MAE (body)",title="xG + remízy – 50 % sezóny");ax.legend();ax.grid(axis="y",alpha=.2)
    fig.savefig(output/"cv_comparison.png",dpi=160);plt.close(fig)
    q=boot.loc[(boot.phase==25)&boot.kind.str.startswith("goals")]
    fig,ax=plt.subplots(figsize=(9,5.5),layout="constrained"); y=np.arange(len(q))
    ax.barh(y,q.below_old_bound_share*100);ax.set(yticks=y,yticklabels=q.league+" – "+q.kind,
        xlabel="Podiel bootstrap odhadov γ < 0.5 (%)",title="Citlivosť spodnej hranice – 25 % sezóny",xlim=(0,100));ax.invert_yaxis();ax.grid(axis="x",alpha=.2)
    fig.savefig(output/"bootstrap_grid_sensitivity.png",dpi=160);plt.close(fig)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",nargs="?",type=Path,default=Path("data/raw/understat/game_stats.csv"))
    p.add_argument("--reports",type=Path,default=Path("reports"));p.add_argument("--output",type=Path,default=Path("reports/experiment_08"))
    a=p.parse_args(); source=_source_csv(a.source)
    m6=a.reports/"experiment_06"/"metadata.json";m7=a.reports/"experiment_07"/"metadata.json"
    meta6=json.loads(m6.read_text(encoding="utf-8"));meta7=json.loads(m7.read_text(encoding="utf-8"))
    if any(m["source_sha256"]!=sha(source) for m in (meta6,meta7)):
        raise ValueError("Different dataset from Experiments 06/07")
    old6=a.reports/"experiment_06"/"predictions.csv";old7=a.reports/"experiment_07"/"gamma_bootstrap_samples.csv"
    prior=pd.read_csv(old7); reps=int(meta7["bootstrap_repetitions"]);seed=int(meta7["seed"])
    rng=np.random.default_rng(seed)
    matches=load_team_matches(source);_,totals=audit_snapshot(matches,pair_team_matches(matches))
    pp=[];ss=[];ff=[];bb=[];bs=[]
    for league,t in totals.items():
        n=int(t.played.iloc[0]);g=matches.loc[matches.league==league]
        bases={phase:forecast_points(g,t,cutoff=phase_cutoff(n,phase)) for phase in PHASES};bases[100]=full_season_fit_rows(t)
        for cv in (5,2):
            for grid in GRIDS:
                x,y,z=evaluate_league(bases,t,cv,grid);pp.append(x);ss.append(y);ff.append(z)
        counts=np.vstack([np.ones(10,dtype=int),rng.multinomial(10,np.full(10,.1),size=reps)])
        x,y=bootstrap_sensitivity(bases,t,counts,prior);bb.append(x);bs.append(y)
        print(f"{league}: 5-fold, 2-fold and paired bootstrap done",flush=True)
    pred,sel,fold,boot,samples=[pd.concat(x,ignore_index=True) for x in (pp,ss,ff,bb,bs)]
    verify_baseline(pred,pd.read_csv(old6))
    overall=aggregate(pred,["league","cv","grid","phase","model"])
    fold_metrics=aggregate(pred,["league","cv","grid","fold","phase","model"])
    chron=aggregate(pred.loc[pred.season.astype(int)>=2022],["league","cv","grid","phase","model"])
    paired=compare_designs(pred)
    a.output.mkdir(parents=True,exist_ok=True)
    tables={"predictions":pred,"selected_gamma":sel,"folds":fold,"overall_metrics":overall,"fold_metrics":fold_metrics,
            "common_chronological_metrics":chron,"paired_season_differences":paired,"bootstrap_grid_intervals":boot,"bootstrap_grid_samples":samples}
    for name,df in tables.items():df.to_csv(a.output/(name+".csv"),index=False)
    figures(overall,boot,a.output)
    (a.output/"report.md").write_text(report(overall,chron,sel,boot,reps),encoding="utf-8")
    metadata=dict(experiment="08",source=str(source),source_sha256=sha(source),code_sha256=sha(__file__),
        input_sha256={str(x.name):sha(x) for x in (old6,old7)},dependency_sha256={n:sha(Path(__file__).with_name(n+".py")) for n in
        ("experiment_03","experiment_04","experiment_06","experiment_07","forecast","understat_dataset","pythagorean")},
        grids=GRIDS,fold_counts=[5,2],phases=PHASES,seed=seed,bootstrap_repetitions=reps,
        run_utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
        baseline_verified=True,bootstrap_baseline_verified=True)
    (a.output/"metadata.json").write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding="utf-8")
    print(overall.loc[(overall.phase==50)&(overall.model=="phase_xg_draw"),["league","cv","grid","mae"]].to_string(index=False))
    print(f"Outputs: {a.output.resolve()}")


if __name__=="__main__":
    main()
