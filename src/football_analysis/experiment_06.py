"""Phase-specific Pythagorean exponent: football adaptation of Chen & Li (2016)."""
import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .experiment_02 import _source_csv
from .experiment_03 import (make_folds, make_gamma_grid, choose_gamma,
                            training_draw_rate, model_predictions, errors)
from .experiment_04 import audit_snapshot, LEAGUE_PROFILES, MODEL_TYPES
from .forecast import forecast_points
from .understat_dataset import load_team_matches, pair_team_matches

PHASES = (25, 50, 75)


def phase_cutoff(n, phase):
    """Nearest whole match, halves rounded up."""
    if n < 4 or phase not in PHASES:
        raise ValueError('Invalid season length or phase')
    k = (n * phase + 50) // 100
    if not 0 < k < n:
        raise ValueError('Cutoff must precede final match')
    return k


def full_season_fit_rows(totals):
    """Same-period descriptive fit; all features and labels from TRAIN seasons."""
    r = totals.rename(columns={'points':'actual_points','played':'season_matches',
        **{c:'observed_'+c for c in ('goals_for','goals_against','xg_for','xg_against')}}).copy()
    r['observed_points'] = 0
    r['observed_played'] = 0
    return r


def evaluate_league(matches, totals, grid=None):
    grid = make_gamma_grid() if grid is None else tuple(grid)
    if not grid or 2.0 not in grid or any(not np.isfinite(g) or g <= 0 for g in grid):
        raise ValueError('Positive gamma grid including 2 required')
    if totals.league.nunique()!=1 or totals.played.nunique()!=1:
        raise ValueError('One homogeneous league required')
    league = str(totals.league.iloc[0]); n = int(totals.played.iloc[0])
    folds = make_folds(sorted(totals.season.astype(str).unique()))
    base = {p:forecast_points(matches, totals, cutoff=phase_cutoff(n,p)) for p in PHASES}
    preds, tuning, selected = [], [], []
    for fold, tr, te in folds:
        train_totals = totals.loc[totals.season.astype(str).isin(tr)]
        d = training_draw_rate(train_totals)
        fit, chosen = {}, {}
        def select(rows, kind, phase, scenario):
            gamma, candidates = choose_gamma(rows, kind, d, grid)
            tuning.extend(dict(league=league,fold=fold,kind=kind,phase=phase,scenario=scenario,
                **c,selected=c['gamma']==gamma,train_rows=len(rows)) for c in candidates)
            return gamma
        for kind in MODEL_TYPES:
            fit[kind] = select(full_season_fit_rows(train_totals),kind,100,'fit')
            for p in PHASES:
                train = base[p].loc[base[p].season.astype(str).isin(tr)]
                chosen[kind,p] = select(train,kind,p,'prediction')
        for p in PHASES:
            k = phase_cutoff(n,p)
            test = base[p].loc[base[p].season.astype(str).isin(te)]
            def append(model, gamma, values):
                x = test[['league','season','team','actual_points','observed_points','season_matches','cutoff_date']].copy()
                x = x.assign(phase=p,cutoff=k,fraction_played=k/n,fold=fold,model=model,
                             gamma=gamma,training_draw_rate=d,predicted_points=values)
                preds.append(x)
            for kind in MODEL_TYPES:
                g, h, f = chosen[kind,p], chosen[kind,50], fit[kind]
                selected.append(dict(league=league,fold=fold,kind=kind,phase=p,cutoff=k,fraction_played=k/n,
                    gamma=g,half_gamma=h,fit_gamma=f,shrinkage=g/f,grid_boundary=g in (min(grid),max(grid)),fit_grid_boundary=f in (min(grid),max(grid))))
                for mode,v in [('phase',g),('half',h),('fit',f),('fixed',2.)]:
                    append(f'{mode}_{kind}',v,model_predictions(test,kind,v,d))
            append('ppg',np.nan,test.predicted_ppg.to_numpy())
    df = pd.concat(preds,ignore_index=True)
    if df.duplicated(['league','season','team','phase','model']).any():
        raise ValueError('Duplicate test rows')
    remaining = df.season_matches-df.cutoff
    df['actual_remaining_ppg'] = (df.actual_points-df.observed_points)/remaining
    df['predicted_remaining_ppg'] = (df.predicted_points-df.observed_points)/remaining
    for c in ('actual','predicted'):
        df[c+'_rank'] = df.groupby(['league','season','phase','model'])[c+'_points'].rank(method='average',ascending=False)
    return df,pd.DataFrame(tuning),pd.DataFrame(selected)


def metrics_by_group(pred, keys):
    out=[]
    for ids,g in pred.groupby(keys):
        rec=dict(zip(keys,ids));rec.update(errors(g.actual_points,g.predicted_points))
        rec.update({'remaining_ppg_'+k:v for k,v in errors(g.actual_remaining_ppg,g.predicted_remaining_ppg).items()})
        rec['rank_mae']=(g.predicted_rank-g.actual_rank).abs().mean();rec['teams']=len(g);out.append(rec)
    return pd.DataFrame(out)


def summarize_gamma(selected):
    return selected.groupby(['league','kind','phase','cutoff','fraction_played']).agg(
        gamma_mean=('gamma','mean'),gamma_sd=('gamma','std'),gamma_min=('gamma','min'),gamma_max=('gamma','max'),
        fit_gamma_mean=('fit_gamma','mean'),shrinkage_mean=('shrinkage','mean'),shrinkage_sd=('shrinkage','std'),
        boundary_count=('grid_boundary','sum'),fit_boundary_count=('fit_grid_boundary','sum')).reset_index()


def paired_seasons(season):
    keys=['league','season','fold','phase'];out=[]
    for kind in MODEL_TYPES:
        for ref in (f'half_{kind}',f'fit_{kind}',f'fixed_{kind}','ppg'):
            a=season.loc[season.model==f'phase_{kind}'];b=season.loc[season.model==ref]
            p=a.merge(b,on=keys,suffixes=('_phase','_ref'),validate='one_to_one')
            if len(p)!=len(a) or not p.teams_phase.eq(p.teams_ref).all():
                raise ValueError('Paired samples differ')
            x=p[keys].copy();x['kind']=kind;x['reference']=ref
            for c in ('mae','remaining_ppg_mae','rank_mae'):
                x[c+'_delta']=p[c+'_phase']-p[c+'_ref']
            out.append(x)
    return pd.concat(out,ignore_index=True)


def draw_figures(gamma, overall, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    g=gamma.loc[gamma.kind=='xg_draw']
    for col,ylabel,name in [('gamma_mean','γ (priemer ± SD foldov)','gamma_by_phase'),('shrinkage_mean','Priemer γ_pred / γ_fit','shrinkage_by_phase')]:
        fig,ax=plt.subplots(figsize=(9,5),layout='constrained')
        for league in LEAGUE_PROFILES:
            s=g.loc[g.league==league].sort_values('phase')
            ax.errorbar(s.phase,s[col],yerr=s.gamma_sd if col=='gamma_mean' else None,marker='o',capsize=3,label=league)
        if col=='shrinkage_mean':ax.axhline(1,color='gray',linestyle='--',label='γ predikcie = γ fitu')
        ax.set(xticks=PHASES,xticklabels=['25 %','50 %','75 %'],ylabel=ylabel,xlabel='Fáza sezóny',title='Experiment 06 – xG s korekciou remíz');ax.grid(alpha=.2);ax.legend()
        fig.savefig(output/(name+'.png'),dpi=160);plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(12,7),layout='constrained')
    for ax,league in zip(axes.flat,LEAGUE_PROFILES):
        for model,label in [('phase_xg_draw','Fázové γ'),('half_xg_draw','Polsezónne γ'),('ppg','PPG')]:
            s=overall.loc[(overall.league==league)&(overall.model==model)].sort_values('phase')
            ax.plot(s.phase,s.remaining_ppg_mae,marker='o',label=label)
        ax.set(title=league,xticks=PHASES,xticklabels=['25 %','50 %','75 %'],ylabel='MAE budúceho PPG');ax.grid(alpha=.2)
    axes.flat[-1].axis('off');h,l=axes.flat[0].get_legend_handles_labels();axes.flat[-1].legend(h,l,loc='center')
    fig.suptitle('Chyba bodového tempa v zostávajúcej časti sezóny');fig.savefig(output/'remaining_ppg_mae.png',dpi=160);plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',nargs='?',type=Path,default=Path('data/raw/understat/game_stats.csv'));p.add_argument('--output',type=Path,default=Path('reports/experiment_06'));args=p.parse_args()
    source=_source_csv(args.source);matches=load_team_matches(source);audit,totals=audit_snapshot(matches,pair_team_matches(matches));grid=make_gamma_grid()
    batches=[]
    for league,t in totals.items():
        batches.append(evaluate_league(matches.loc[matches.league==league],t,grid));print(f'{league}: phases {PHASES}',flush=True)
    pred,tuning,selected=[pd.concat(a,ignore_index=True) for a in zip(*batches)]
    gamma=summarize_gamma(selected);overall=metrics_by_group(pred,['league','phase','model']);fold=metrics_by_group(pred,['league','phase','fold','model']);season=metrics_by_group(pred,['league','season','fold','phase','model']);paired=paired_seasons(season)
    args.output.mkdir(parents=True,exist_ok=True)
    for name,df in [('predictions',pred),('gamma_tuning',tuning),('selected_gamma',selected),('gamma_by_phase',gamma),('overall_metrics',overall),('fold_metrics',fold),('season_metrics',season),('paired_season_differences',paired),('league_audit',audit)]:
        df.to_csv(args.output/(name+'.csv'),index=False)
    draw_figures(gamma,overall,args.output)
    lines=['# Experiment 06 – Pytagorov exponent podľa fázy sezóny','','## Metodika','','Motivácia: Chen, J., Li, T. (2016). The Shrinkage of the Pythagorean exponents. Journal of Sports Analytics 2, 37–48. DOI: 10.3233/JSA-160017. V NBA boli predikčné exponenty nižšie než exponent opisného fitu najmä na začiatku sezóny (obr. 4 a 6, tab. 7). Ide o futbalovú adaptáciu, nie reprodukciu ich regresie; basketbalové hodnoty nepreberáme.','','Päť líg, 10 kompletných sezón 2014/15–2023/24, rovnaké 5-fold rozdelenie 8+2 ako Experiment 04. Fázy 25/50/75 %, zaokrúhlenie počtu zápasov na najbližšie celé číslo, polovice nahor. Tréningová MAE konečných bodov určuje γ samostatne pre každú fázu, ligu, fold a štyri varianty. Podiel remíz je iba z tréningových sezón.','','Model predikcie = už získané body + faktor × zostávajúce zápasy × PE. Faktor = 3 − d pri korekcii, inak 3. Opisný fit využíva celosezónne góly/xG a body iba tréningových sezón: faktor × N × PE bez pripočítania už získaných bodov. Shrinkage = γ_pred / γ_fit, priemer pomerov jednotlivých foldov.','','Porovnávame fázový exponent (`phase_*`), polsezónny exponent z rovnakého tréningového foldu (`half_*`), opisný fit exponent aplikovaný na predikciu (`fit_*`), pevný γ=2 (`fixed_*`) a PPG. Mriežka 0.5–3.0, krok 0.1. Hraničné optimum upozorňuje na potrebu širšej mriežky. Fázový a polsezónny model sú pri 50 % identické.','','## Hlavné výsledky – xG s korekciou remíz','','| Liga | Fáza | k | γ pred (priemer ± SD) | γ fit | Shrinkage | MAE fáza | MAE polsez. γ | MAE PPG | MAE budúceho PPG |','| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in gamma.loc[gamma.kind=='xg_draw'].itertuples():
        g=overall.loc[(overall.league==r.league)&(overall.phase==r.phase)].set_index('model');a,b,c=[g.loc[m] for m in ('phase_xg_draw','half_xg_draw','ppg')]
        lines.append(f'| {r.league} | {r.phase}% | {r.cutoff} | {r.gamma_mean:.2f} ± {r.gamma_sd:.2f} | {r.fit_gamma_mean:.2f} | {r.shrinkage_mean:.3f} | {a.mae:.3f} | {b.mae:.3f} | {c.mae:.3f} | {a.remaining_ppg_mae:.3f} |')
    lines+=['','![Exponent](gamma_by_phase.png)','','![Shrinkage](shrinkage_by_phase.png)','','![Chyba budúceho PPG](remaining_ppg_mae.png)','','## Chronologický holdout (fold 5)','','| Liga | Fáza | γ | MAE fáza | MAE polsez. γ | MAE PPG |','| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in selected.loc[(selected.kind=='xg_draw')&(selected.fold==5)].itertuples():
        g=fold.loc[(fold.league==r.league)&(fold.phase==r.phase)&(fold.fold==5)].set_index('model');lines.append(f'| {r.league} | {r.phase}% | {r.gamma:.1f} | {g.loc["phase_xg_draw","mae"]:.3f} | {g.loc["half_xg_draw","mae"]:.3f} | {g.loc["ppg","mae"]:.3f} |')
    lines+=['','## Obmedzenia','','MAE konečných bodov môže klesať jednoducho preto, že zostáva menej zápasov. Preto hodnotíme aj MAE budúceho bodového priemeru: rozdiel budúcich bodov delený zostávajúcimi zápasmi. Trend exponentu nie je vynútený; shrinkage môže byť aj nad 1. Foldy 1–4 sú retrospektívne, iba fold 5 chronologický. SD nie je interval spoľahlivosti; prekrývajúce sa tréningové množiny nie sú nezávislé. Párové sezónne rozdiely sú pripravené na ďalšiu analýzu, bez testov významnosti. Historické xG môže byť revidované; body bez sankcií, poradie len podľa bodov. Ligue 1 je vylúčená z rovnakého dôvodu ako v Experimente 04.','','Spustenie: `python -m football_analysis.experiment_06`. Výstupy: CSV predikcií, ladenia, vybraných γ, metrík, auditu a párových rozdielov, tri grafy a metadáta.']
    (args.output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (args.output/'metadata.json').write_text(json.dumps(dict(experiment='06',source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),phases=PHASES,gamma_grid=grid,run_utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),pandas=pd.__version__,numpy=np.__version__,fit='full TRAIN season points MAE',validation='same 5 folds as Exp04; fold 5 chronological',citation='Chen & Li 2016, DOI 10.3233/JSA-160017'),indent=2),encoding='utf-8')
    print(gamma.loc[gamma.kind=='xg_draw',['league','phase','gamma_mean','fit_gamma_mean','shrinkage_mean']].to_string(index=False))


if __name__=='__main__':
    main()
