"""Paired inference for experiments 04–06 and season-bootstrap gamma calibration.

Run: python -m football_analysis.experiment_07
No new dependencies beyond numpy, pandas and the analysis extra.
"""
import argparse
import hashlib
import itertools
import json
import math
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .experiment_02 import _source_csv
from .experiment_03 import make_gamma_grid
from .experiment_04 import LEAGUE_PROFILES, MODEL_TYPES, audit_snapshot
from .experiment_06 import PHASES, phase_cutoff, full_season_fit_rows
from .forecast import forecast_points
from .understat_dataset import load_team_matches, pair_team_matches

# Two-sided 95% t quantile with 4 degrees of freedom (five folds).
T95_DF4 = 2.7764451051977987
CV_FACTOR = 1 / 5 + 2 / 8


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def holm_adjust(pvalues):
    """Holm step-down familywise correction, preserving input order."""
    p = np.asarray(pvalues, dtype=float)
    if p.ndim != 1 or not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise ValueError('Invalid p-values')
    order = np.argsort(p, kind='stable')
    adjusted = np.empty(len(p))
    adjusted[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adjusted


def paired_cv_test(differences):
    """Approximate corrected 5-fold t test, plus fold sign-flip sensitivity.

    Fold differences must use the identical two test seasons in both models.
    Correction is heuristic for season-blocked CV, not a guarantee of independence.
    Constant differences have no estimable variance: return NaN (unless all zero).
    """
    d = np.asarray(differences, dtype=float)
    if d.shape != (5,) or not np.isfinite(d).all():
        raise ValueError('Exactly five finite paired fold differences required')
    mean = float(d.mean()); sd = float(d.std(ddof=1)); se = math.sqrt(CV_FACTOR) * sd
    if sd <= 1e-12:
        t = p = lo = hi = float('nan')
        if abs(mean) <= 1e-12:
            t, p = 0., 1.
    else:
        t = mean / se
        # Exact two-sided t(4) survival, expressed stably without SciPy.
        x = abs(t) / math.hypot(t, 2)
        p = .5 * (1 - x)**2 * (2 + x)
        lo, hi = mean - T95_DF4 * se, mean + T95_DF4 * se
    perm = np.array(list(itertools.product((-1., 1.), repeat=5))) @ d / 5
    p_flip = float(np.mean(np.abs(perm) >= abs(mean) - 1e-12))
    return dict(delta_mean=mean, delta_sd=sd, corrected_se=se, t_stat=t,
                ci95_low=lo, ci95_high=hi, p_corrected=p, p_fold_signflip=p_flip,
                better_folds=int((d < -1e-12).sum()), n_folds=5)


def paired_team_differences(pred, candidate, reference, *, metric, phase, family, source):
    """Pair by league/season/fold/team before aggregation; reject incomplete pairs."""
    keys = ['league', 'season', 'fold', 'team']
    if 'phase' in pred:
        pred = pred.loc[pred.phase == phase]
    if metric == 'rank_mae':
        label, estimate = 'actual_rank', 'predicted_rank'
    elif metric == 'remaining_ppg_mae':
        label, estimate = 'actual_remaining_ppg', 'predicted_remaining_ppg'
    elif metric == 'mae':
        label, estimate = 'actual_points', 'predicted_points'
    else:
        raise ValueError('Unknown loss metric')
    a = pred.loc[pred.model == candidate, keys + [label, estimate]]
    b = pred.loc[pred.model == reference, keys + [label, estimate]]
    if a.empty or b.empty:
        raise ValueError('Missing comparison model')
    paired = a.merge(b, on=keys, how='outer', suffixes=('_a', '_b'), validate='one_to_one', indicator=True)
    if not paired._merge.eq('both').all():
        raise ValueError('Unmatched team-season predictions')
    vals = paired[[label+'_a', label+'_b', estimate+'_a', estimate+'_b']].to_numpy(dtype=float)
    if not np.isfinite(vals).all() or not np.allclose(vals[:, 0], vals[:, 1], rtol=0, atol=1e-10):
        raise ValueError('Nonfinite or inconsistent targets')
    paired['candidate_loss'] = abs(vals[:, 2] - vals[:, 0])
    paired['reference_loss'] = abs(vals[:, 3] - vals[:, 1])
    g = paired.groupby(keys[:3], as_index=False).agg(candidate_loss=('candidate_loss','mean'),
        reference_loss=('reference_loss','mean'), teams=('team','size'))
    g['delta'] = g.candidate_loss - g.reference_loss
    return g.assign(family=family, source=source, metric=metric, phase=phase,
                    candidate=candidate, reference=reference)


def build_comparisons(p04, p05, p06):
    out = [paired_team_differences(p04, 'tuned_xg_draw','ppg', metric='mae',phase=50,
                                   family='points_vs_ppg',source='04'),
           paired_team_differences(p04, 'tuned_xg_draw','fixed_xg_draw',metric='mae',phase=50,
                                   family='points_vs_fixed',source='04'),
           paired_team_differences(p05, 'tuned_xg_draw','ppg',metric='rank_mae',phase=50,
                                   family='rank_vs_ppg',source='05')]
    for phase in (25, 75):
        out.append(paired_team_differences(p06,'phase_xg_draw','half_xg_draw',metric='remaining_ppg_mae',
                   phase=phase,family=f'phase_{phase}_vs_half',source='06'))
    return pd.concat(out,ignore_index=True)


def summarize_tests(seasons):
    keys = ['family','source','metric','phase','candidate','reference','league']
    results, fold_rows = [], []
    for ids, g in seasons.groupby(keys, sort=True):
        info = dict(zip(keys,ids))
        if len(g) != 10 or set(g.season.astype(int)) != set(range(2014,2024)) or g.teams.nunique()!=1:
            raise ValueError('Expected ten balanced team-seasons per comparison')
        if not (g.fold.astype(int) == (g.season.astype(int)-2014)//2+1).all():
            raise ValueError('Unexpected season-fold assignment')
        fold = g.groupby('fold',as_index=False).agg(delta=('delta','mean'), seasons=('season','size'))
        if list(fold.fold) != list(range(1,6)) or not fold.seasons.eq(2).all():
            raise ValueError('Expected two seasons in each of five folds')
        fold_rows.append(fold.assign(**info))
        r = paired_cv_test(fold.delta)
        results.append(dict(**info, **r, candidate_mean=g.candidate_loss.mean(),
            reference_mean=g.reference_loss.mean(), better_seasons=int((g.delta < -1e-12).sum()),
            chrono_delta=float(fold.loc[fold.fold==5,'delta'].iloc[0]), n_seasons=10))
    out = pd.DataFrame(results)
    out['p_holm_family'] = np.nan
    for _, g in out.groupby('family'):
        # Missing variance makes p undefined; include that comparison as p=1 in adjustment.
        adjusted = holm_adjust(g.p_corrected.fillna(1))
        out.loc[g.index,'p_holm_family'] = np.where(g.p_corrected.notna(),adjusted,np.nan)
    adjusted_all = holm_adjust(out.p_corrected.fillna(1))
    out['p_holm_all'] = np.where(out.p_corrected.notna(),adjusted_all,np.nan)
    out['reject_family_05'] = out.p_holm_family < .05
    return out, pd.concat(fold_rows,ignore_index=True)


def gamma_bootstrap(rows, totals, kind, grid, counts):
    """Refit gamma for each bootstrap sample of entire seasons, with multiplicity.

    Recalibrate draw share per replicate; ties choose smaller gamma. A first row
    of all-one counts represents the full-sample descriptive calibration.
    """
    seasons = sorted(totals.season.astype(str).unique())
    counts = np.asarray(counts, dtype=int)
    if counts.ndim!=2 or counts.shape[1]!=len(seasons) or (counts<0).any() or not np.all(counts.sum(axis=1)==len(seasons)):
        raise ValueError('Invalid season-bootstrap multiplicities')
    if kind not in MODEL_TYPES:
        raise ValueError('Unknown model kind')
    if len(rows)!=len(totals) or rows.duplicated(['season','team']).any():
        raise ValueError('Invalid calibration rows')
    grid = np.asarray(grid,dtype=float)
    if grid.ndim!=1 or len(grid)<2 or not np.isfinite(grid).all() or (grid<=0).any() or not np.all(np.diff(grid)>0):
        raise ValueError('Gamma grid must be sorted, unique and positive')
    loc = {s:i for i,s in enumerate(seasons)}
    idx = rows.season.astype(str).map(loc).to_numpy(dtype=int)
    tg = totals.assign(_s=totals.season.astype(str)).groupby('_s').agg(draws=('draws','sum'),played=('played','sum')).reindex(seasons)
    rates = (counts @ tg.draws.to_numpy(dtype=float))/(counts @ tg.played.to_numpy(dtype=float))
    prefix = 'xg' if kind.startswith('xg') else 'goals'
    a = rows[f'observed_{prefix}_for'].to_numpy(dtype=float)
    b = rows[f'observed_{prefix}_against'].to_numpy(dtype=float)
    scale = np.maximum(a,b)
    if not np.isfinite(a).all() or not np.isfinite(b).all() or (np.minimum(a,b)<0).any() or (scale==0).any():
        raise ValueError('Invalid goal totals')
    aa=(a[:,None]/scale[:,None])**grid; bb=(b[:,None]/scale[:,None])**grid
    pe = aa/(aa+bb)
    remaining = (rows.season_matches-rows.observed_played).to_numpy(dtype=float)
    base = rows.observed_points.to_numpy(dtype=float)-rows.actual_points.to_numpy(dtype=float)
    contribution = remaining[:,None]*pe
    out=[]
    for start in range(0,len(counts),64):
        c=counts[start:start+64]; w=c[:,idx]; r=rates[start:start+64]
        factor=3-r if kind.endswith('_draw') else np.full(len(c),3.)
        loss=np.abs(base[None,:,None]+factor[:,None,None]*contribution[None,:,:])
        objective=np.einsum('bt,btg->bg',w,loss)/w.sum(axis=1)[:,None]
        minimum = objective.min(axis=1, keepdims=True)
        # Treat numerical ties within 1e-12 points as equal; smaller gamma wins.
        out.extend(grid[np.argmax(objective <= minimum + 1e-12, axis=1)])
    return np.array(out)


def calibration_intervals(matches, totals_by_league, *, repetitions=2000, seed=20261127):
    if repetitions<200:
        raise ValueError('Use at least 200 bootstrap repetitions')
    rng=np.random.default_rng(seed); grid=make_gamma_grid(); wide=make_gamma_grid(.1,3,.1)
    records=[]; replicate_rows=[]
    for league, totals in totals_by_league.items():
        n=int(totals.played.iloc[0]); seasons=sorted(totals.season.astype(str).unique())
        if len(seasons)!=10: raise ValueError('Need 10 calibration seasons')
        # Shared draws across phases and variants preserve paired shrinkage ratios.
        counts=np.vstack([np.ones(10,dtype=int),rng.multinomial(10,np.full(10,.1),size=repetitions)])
        base={p:forecast_points(matches.loc[matches.league==league],totals,cutoff=phase_cutoff(n,p)) for p in PHASES}
        base[100]=full_season_fit_rows(totals)
        for kind in MODEL_TYPES:
            gammas={p:gamma_bootstrap(r,totals,kind,grid,counts) for p,r in base.items()}
            for p, values in gammas.items():
                # Sensitivity of the full-data optimum to extending the lower grid bound.
                wider=gamma_bootstrap(base[p],totals,kind,wide,counts[:1])[0]
                boot=values[1:]; lo,hi=np.quantile(boot,[.025,.975],method='inverted_cdf')
                shrink=values/gammas[100]
                slo,shi=np.quantile(shrink[1:],[.025,.975],method='inverted_cdf')
                records.append(dict(league=league,kind=kind,phase=p,scenario='fit' if p==100 else 'prediction',
                    full_sample_gamma=values[0],bootstrap_mean=boot.mean(),bootstrap_sd=boot.std(ddof=1),
                    ci95_low=lo,ci95_high=hi,wide_grid_gamma=wider,
                    bootstrap_boundary_share=np.mean((boot==grid[0])|(boot==grid[-1])),
                    full_sample_shrinkage=shrink[0],shrinkage_ci95_low=slo,shrinkage_ci95_high=shi,
                    bootstrap_repetitions=repetitions))
                replicate_rows.extend(dict(league=league,kind=kind,phase=p,replicate=i+1,gamma=v,shrinkage=s)
                                      for i,(v,s) in enumerate(zip(boot,shrink[1:])))
        print(f'{league}: bootstrap calibration completed',flush=True)
    return pd.DataFrame(records),pd.DataFrame(replicate_rows)


def draw_figures(tests, gamma, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    main=tests.loc[tests.family=='points_vs_ppg'].set_index('league').reindex(LEAGUE_PROFILES)
    fig,ax=plt.subplots(figsize=(8.6,4.4),layout='constrained')
    y=np.arange(len(main)); m=main.delta_mean.to_numpy()
    ax.errorbar(m,y,xerr=np.vstack([m-main.ci95_low,main.ci95_high-m]),fmt='o',capsize=4)
    ax.axvline(0,linestyle='--',color='gray'); ax.set(yticks=y,yticklabels=main.index,
        xlabel='Rozdiel MAE (xG + remízy mínus PPG, body)',title='Párové rozdiely a približné 95 % intervaly (korekcia CV)')
    ax.invert_yaxis();ax.grid(axis='x',alpha=.25);fig.savefig(output/'paired_mae_ci.png',dpi=160);plt.close(fig)
    g=gamma.loc[(gamma.kind=='xg_draw')&(gamma.phase!=100)]
    fig,axes=plt.subplots(1,3,figsize=(12,4.8),sharey=True,layout='constrained')
    for ax,phase in zip(axes,PHASES):
        q=g.loc[g.phase==phase].set_index('league').reindex(LEAGUE_PROFILES); y=np.arange(len(q))
        ax.hlines(y,q.ci95_low,q.ci95_high,linewidth=2);ax.plot(q.full_sample_gamma,y,'o')
        ax.set(title=f'{phase} % sezóny',xlabel='Exponent γ',yticks=y,yticklabels=q.index);ax.grid(axis='x',alpha=.25)
        ax.set_xlim(.4,3.1)
    axes[0].invert_yaxis();fig.suptitle('Kalibrácia xG + remízy: plná vzorka a 95 % bootstrap intervaly')
    fig.savefig(output/'gamma_bootstrap_ci.png',dpi=160);plt.close(fig)


def markdown_report(tests,gamma,reps):
    lines=['# Experiment 07 – štatistické porovnanie modelov a neistota exponentu','','## Metodika', '',
        'Päť líg, desať sezón 2014/15–2023/24. Párujeme predikcie na identickom tíme, sezóne a folde; najprv vypočítame sezónnu priemernú absolútnu chybu, potom priemer dvoch sezón v každom folde. Rozdiel = kandidát mínus referencia (záporný je lepší). Hlavné porovnanie: `tuned_xg_draw` vs `ppg` (Experiment 04). Doplnkové rodiny: pevné γ=2, poradie (Experiment 05), fázové γ vs polsezónne γ pri 25 % a 75 % (Experiment 06, chyba budúceho PPG).', '',
        'Približný obojstranný párový t-test s korekciou Nadeau–Bengio: SE = SD(d) × sqrt(1/5 + 2/8), t = mean(d)/SE, df=4; 95 % interval mean(d) ± t(0.975,4) × SE. Ide o aproximáciu pre prekrývajúce sa tréningové množiny, nie presný test časovo závislých sezón. Holmova korekcia v každej rodine piatich líg; doplnkovo aj cez všetkých 25 porovnaní. Intervaly sú jednotlivé (nie simultánne). Sign-flip cez všetkých 32 kombinácií znamienok piatich foldov je len citlivostná analýza za predpokladu nezávislej symetrie, ktorý pri CV nie je zaručený. Minimálne obojstranné p pri piatich nenulových rozdieloch je 0.0625. Pri nulovom rozptyle nenulových rozdielov sa t-test nevykoná.', '',
        'Zdroj metódy: Nadeau, C., Bengio, Y. (2003), Inference for the Generalization Error, Machine Learning 52, 239–281. DOI: 10.1023/A:1024068626366. Aplikácia na tento sezónne blokovaný dizajn je približná.', '',
        '## Párové výsledky', '', '| Rodina | Liga | Δ | 95 % dolná | 95 % horná | p | Holm p (rodina) | Lepšie foldy | Δ fold 5 |', '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in tests.itertuples():
        lines.append(f'| {r.family} | {r.league} | {r.delta_mean:+.4f} | {r.ci95_low:+.4f} | {r.ci95_high:+.4f} | {r.p_corrected:.4f} | {r.p_holm_family:.4f} | {r.better_folds}/5 | {r.chrono_delta:+.4f} |')
    main=tests.loc[tests.family=='points_vs_ppg']; n=int(main.reject_family_05.sum())
    lines += ['',f'V hlavnom porovnaní po Holmovej korekcii dosiahlo približné p < 0.05 **{n} z 5 líg**. Nepotvrdenie významnosti nepreukazuje rovnosť modelov. Fold 5 uvádzame opisne; iba dva chronologické ročníky nestačia na spoľahlivý samostatný test.', '', '![Párové rozdiely](paired_mae_ci.png)', '', '## Bootstrap exponentu', '',
        f'Nezávisle od CV kalibrujeme exponent na všetkých desiatich sezónach (opisná kalibrácia, nie nové testovacie predikcie). V každej z {reps} replikácií vzorkujeme desať celých sezón s opakovaním, prepočítame podiel remíz a znovu minimalizujeme tréningovú MAE na mriežke 0.5–3.0, krok 0.1. Pri numerickej rovnosti do 10⁻¹² bodu vyhráva menšie γ. Uvádzame empirické percentily 2.5 a 97.5 %; rovnaké bootstrap vzorky naprieč fázami umožňujú vypočítať aj interval pomeru γ_pred/γ_fit. Širšia mriežka 0.1–3.0 je doplnková kontrola celovzorkového optima (neprepisuje Experiment 06).', '',
        'Intervaly sú približné a podmienené empirickým rozdelením desiatich sezón, ich zameniteľnosťou, zvolenou stratou a diskrétnou mriežkou. Pri hraničnom optime alebo nespojitom argmin nie je zaručené nominálne 95 % pokrytie. Nejde o interval vypočítaný z piatich prekrývajúcich sa foldov, ani o interval budúcich bodov.', '',
        '| Liga | Fáza | γ celá vzorka | 95 % bootstrap γ | Shrinkage | 95 % bootstrap shrinkage |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in gamma.loc[(gamma.kind=='xg_draw')&(gamma.phase!=100)].itertuples():
        lines.append(f'| {r.league} | {r.phase}% | {r.full_sample_gamma:.2f} | [{r.ci95_low:.2f}; {r.ci95_high:.2f}] | {r.full_sample_shrinkage:.3f} | [{r.shrinkage_ci95_low:.3f}; {r.shrinkage_ci95_high:.3f}] |')
    wide_changes=gamma.loc[gamma.full_sample_gamma.ne(gamma.wide_grid_gamma)]
    lines += ['', f'Rozšírenie mriežky zmenilo {len(wide_changes)} z {len(gamma)} celovzorkových optim; nejde o opätovné vyhodnotenie jednotlivých foldov. Hranice bootstrap odhadov sú v stĺpci `bootstrap_boundary_share`.', '', '![Bootstrap exponentov](gamma_bootstrap_ci.png)', '', '## Obmedzenia a reprodukcia', '',
        'Sezóny a foldy môžu byť závislé (opakované tímy, spoločné ligové šoky). Päť foldov dáva nízku silu testu; všetky inferenčné závery sú prieskumné. Nevyužívame jednotlivé tímy ako nezávislé replikácie, nemiešame ligy do umelo veľkej vzorky. Foldy 1–4 sú retrospektívne. Oficiálne bodové odpočty a pomocné kritériá poradia nie sú modelované. 2-fold (5+5) zostáva samostatná budúca citlivostná analýza; nebola tu vykonaná.', '',
        'Spustenie: `python -m football_analysis.experiment_07`. Potrebné sú výsledky Experimentov 04–06 a pôvodný CSV. Výstupy: `paired_season_differences.csv`, `paired_fold_differences.csv`, `statistical_tests.csv`, `gamma_bootstrap_intervals.csv`, `gamma_bootstrap_samples.csv`, dva grafy a `metadata.json`.']
    return '\n'.join(lines)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',nargs='?',type=Path,default=Path('data/raw/understat/game_stats.csv'))
    p.add_argument('--reports',type=Path,default=Path('reports'));p.add_argument('--output',type=Path,default=Path('reports/experiment_07'))
    p.add_argument('--bootstrap',type=int,default=2000);p.add_argument('--seed',type=int,default=20261127);a=p.parse_args()
    source=_source_csv(a.source)
    inputs={n:a.reports/f'experiment_{n}'/f for n,f in [('04','predictions.csv'),('05','standings.csv'),('06','predictions.csv')]}
    hashes={n:sha256(path) for n,path in inputs.items()}
    m04=json.loads((inputs['04'].parent/'metadata.json').read_text(encoding='utf-8'))
    m05=json.loads((inputs['05'].parent/'metadata.json').read_text(encoding='utf-8'))
    m06=json.loads((inputs['06'].parent/'metadata.json').read_text(encoding='utf-8'))
    if sha256(source)!=m04['source_sha256'] or sha256(source)!=m06['source_sha256']:
        raise ValueError('Raw dataset differs from earlier experiments')
    if hashes['04']!=m05['source_sha256']:
        raise ValueError('Experiment 05 was not generated from these Experiment 04 predictions; rerun Experiment 05')
    p04,p05,p06=[pd.read_csv(inputs[n]) for n in ('04','05','06')]
    # Ensure the two prior experiments use identical predictions and half-season baseline.
    keys=['league','season','fold','team','model']; cols=['actual_points','predicted_points','actual_rank','predicted_rank']
    def verify(left,right):
        x=left[keys+cols].merge(right[keys+cols],on=keys,how='outer',suffixes=('_a','_b'),validate='one_to_one',indicator=True)
        if not x._merge.eq('both').all() or any(not np.allclose(x[c+'_a'],x[c+'_b'],rtol=0,atol=1e-9) for c in cols):
            raise ValueError('Earlier prediction outputs are inconsistent')
    verify(p04,p05)
    half=p06.loc[(p06.phase==50)&(p06.model.str.startswith(('phase_','fixed_'))|p06.model.eq('ppg'))].copy()
    half['model']=half.model.str.replace('phase_','tuned_',regex=False);verify(p04,half)
    seasons=build_comparisons(p04,p05,p06);tests,folds=summarize_tests(seasons)
    if len(tests)!=25 or set(tests.league)!=set(LEAGUE_PROFILES) or not all(set(g.league)==set(LEAGUE_PROFILES) for _,g in tests.groupby('family')):
        raise ValueError('Expected five leagues in each of five comparison families')
    if not seasons.teams.eq(seasons.league.map(LEAGUE_PROFILES)).all():
        raise ValueError('Unexpected number of paired teams')
    matches=load_team_matches(source);_,totals=audit_snapshot(matches,pair_team_matches(matches))
    gamma,rep=calibration_intervals(matches,totals,repetitions=a.bootstrap,seed=a.seed)
    a.output.mkdir(parents=True,exist_ok=True)
    for name,df in [('paired_season_differences',seasons),('paired_fold_differences',folds),('statistical_tests',tests),('gamma_bootstrap_intervals',gamma),('gamma_bootstrap_samples',rep)]:
        df.to_csv(a.output/(name+'.csv'),index=False)
    draw_figures(tests,gamma,a.output)
    (a.output/'report.md').write_text(markdown_report(tests,gamma,a.bootstrap),encoding='utf-8')
    meta=dict(experiment='07',source=str(source),source_sha256=sha256(source),input_sha256=hashes,code_sha256=sha256(__file__),
        dependency_sha256={n:sha256(Path(__file__).with_name(n+'.py')) for n in ['experiment_03','experiment_04','experiment_06','forecast','understat_dataset','pythagorean']},
        seed=a.seed,bootstrap_repetitions=a.bootstrap,bootstrap_unit='whole season, re-fit gamma and draws',gamma_grid=make_gamma_grid(),
        cv_variance_factor=CV_FACTOR,confidence_level=.95,correction='Holm within five leagues per family and across all 25',
        run_utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),pandas=pd.__version__,numpy=np.__version__)
    (a.output/'metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    print('\nEXPERIMENT 07: primary comparison');print(tests.loc[tests.family=='points_vs_ppg',['league','delta_mean','ci95_low','ci95_high','p_corrected','p_holm_family']].to_string(index=False));print(f'Outputs: {a.output.resolve()}')


if __name__=='__main__':
    main()
