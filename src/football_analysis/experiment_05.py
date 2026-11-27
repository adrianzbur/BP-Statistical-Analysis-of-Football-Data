"""Experiment 05: deterministic end-of-season standings from Experiment 04.

Points-only ranks, not official tables or match-by-match Monte Carlo simulations.
Run: python -m football_analysis.experiment_05
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .experiment_04 import LEAGUE_PROFILES, PRIMARY_MODEL, BENCHMARK_MODEL

KEY = ['league', 'season', 'model']


def overlap(a, b):
    """Symmetric set overlap, including all teams tied at the boundary."""
    return len(a & b) / max(len(a), len(b)) if a or b else float('nan')


def standings(predictions):
    required = KEY + ['fold', 'team', 'actual_points', 'predicted_points']
    if not set(required).issubset(predictions.columns):
        raise ValueError('Missing prediction columns')
    df = predictions.copy()
    if df.empty or df[required].isna().any().any() or df.duplicated(KEY + ['team']).any():
        raise ValueError('Missing or duplicate team-season-model rows')
    if not np.isfinite(df[['actual_points', 'predicted_points']].to_numpy()).all():
        raise ValueError('Points must be finite')
    if df.groupby(KEY).fold.nunique().ne(1).any():
        raise ValueError('Multiple test folds for one season')
    # Every model must have the same teams, labels and test fold for that season.
    for _, g in df.groupby(['league', 'season']):
        ref = None
        for _, m in g.groupby('model'):
            v = m.set_index('team')[['actual_points', 'fold']].sort_index()
            if ref is None:
                ref = v
            elif not ref.equals(v):
                raise ValueError('Models do not share the same evaluation sample')
    for col in ('actual', 'predicted'):
        df[f'{col}_rank'] = df.groupby(KEY)[f'{col}_points'].rank(method='average', ascending=False)
        df[f'{col}_min_rank'] = df.groupby(KEY)[f'{col}_points'].rank(method='min', ascending=False)
        df[f'{col}_max_rank'] = df.groupby(KEY)[f'{col}_points'].rank(method='max', ascending=False)
    df['rank_error'] = df.predicted_rank - df.actual_rank  # positive = predicted too low
    df['absolute_rank_error'] = df.rank_error.abs()
    df['points_error'] = df.predicted_points - df.actual_points
    # Alphabetical order is for display ONLY; it does not break statistical ties.
    return df.sort_values(KEY + ['predicted_points', 'team'], ascending=[True, True, True, False, True]).reset_index(drop=True)


def season_metrics(table):
    out = []
    for (league, season, model), g in table.groupby(KEY):
        n = len(g)
        a, p = g.actual_rank, g.predicted_rank
        def top(prefix, k):
            return set(g.loc[g[f'{prefix}_min_rank'] <= k, 'team'])
        def bottom(prefix, k):
            return set(g.loc[g[f'{prefix}_max_rank'] > n-k, 'team'])
        # Champion hit is unambiguous only when both sets are singletons.
        ac, pc = top('actual', 1), top('predicted', 1)
        rho = a.corr(p) if a.nunique() > 1 and p.nunique() > 1 else float('nan')
        out.append(dict(league=league, season=season, model=model, fold=int(g.fold.iloc[0]), teams=n,
                        rank_mae=g.absolute_rank_error.mean(), rank_rmse=np.sqrt(np.mean(g.rank_error**2)),
                        spearman_rho=rho, exact_rank_share=(a == p).mean(),
                        within_one_share=(g.absolute_rank_error <= 1).mean(),
                        champion_overlap=overlap(ac, pc),
                        champion_exact=float(ac == pc) if len(ac) == len(pc) == 1 else float('nan'),
                        top4_overlap=overlap(top('actual', 4), top('predicted', 4)),
                        bottom3_overlap=overlap(bottom('actual', 3), bottom('predicted', 3))))
    return pd.DataFrame(out)


def summarize(metrics):
    cols = ['rank_mae', 'rank_rmse', 'spearman_rho', 'exact_rank_share', 'within_one_share',
            'champion_overlap', 'champion_exact', 'top4_overlap', 'bottom3_overlap']
    parts = []
    for scope, g in [('all_cv', metrics), ('chronological', metrics.loc[metrics.fold == 5])]:
        if g.empty:
            continue
        s = g.groupby(['league','model'])[cols].mean().reset_index()
        s['seasons'] = g.groupby(['league','model']).size().to_numpy()
        s['unambiguous_champion_seasons'] = g.groupby(['league','model']).champion_exact.count().to_numpy()
        s.insert(0, 'scope', scope)
        parts.append(s)
    return pd.concat(parts, ignore_index=True)


def paired_seasons(metrics):
    p = metrics.loc[metrics.model == PRIMARY_MODEL].merge(
        metrics.loc[metrics.model == BENCHMARK_MODEL], on=['league','season','fold'],
        suffixes=('_model','_ppg'), validate='one_to_one')
    cols = ['rank_mae','spearman_rho','top4_overlap','bottom3_overlap']
    result = p[['league','season','fold']].copy()
    for c in cols:
        result[c+'_delta'] = p[c+'_model'] - p[c+'_ppg']
    return result


def season_label(season):
    return f'{int(season)}/{str(int(season)+1)[-2:]}'


def markdown_table(g):
    lines = ['| Tím | Pred. body | Skut. body | Pred. poradie | Skut. poradie | Rozdiel poradia |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in g.itertuples():
        lines.append(f'| {r.team} | {r.predicted_points:.2f} | {r.actual_points:g} | {r.predicted_rank:g} | {r.actual_rank:g} | {r.rank_error:+g} |')
    return '\n'.join(lines)


def draw_figures(table, summary, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    g = summary.loc[(summary.scope == 'all_cv') & summary.model.isin([PRIMARY_MODEL, BENCHMARK_MODEL])]
    pivot = g.pivot(index='league',columns='model',values='rank_mae').reindex(list(LEAGUE_PROFILES))
    fig, ax = plt.subplots(figsize=(9, 4.8), layout='constrained')
    pivot[[PRIMARY_MODEL,BENCHMARK_MODEL]].rename(columns={PRIMARY_MODEL:'xG + remízy',BENCHMARK_MODEL:'PPG'}).plot.bar(ax=ax,rot=0)
    ax.set(ylabel='MAE poradia (nižšie = lepšie)',xlabel='',title='Experiment 05 – chyba konečného poradia');ax.grid(axis='y',alpha=.2)
    fig.savefig(output/'rank_mae_by_league.png',dpi=160);plt.close(fig)
    g = table.loc[(table.league == 'EPL') & (table.season.astype(str) == '2023') & (table.model == PRIMARY_MODEL)]
    if not g.empty:
        g = g.sort_values(['actual_rank','team']).reset_index(drop=True)
        fig, ax = plt.subplots(figsize=(10, 8), layout='constrained')
        y = np.arange(len(g))
        ax.hlines(y, g.actual_rank, g.predicted_rank, color='0.65', linewidth=1.5)
        ax.scatter(g.actual_rank, y, label='Skutočné poradie', marker='o', s=55)
        ax.scatter(g.predicted_rank, y, label='Predikované poradie', marker='x', s=55)
        ax.set(yticks=y,yticklabels=g.team,xticks=range(1,len(g)+1),xlabel='Umiestnenie (nižšie = lepšie)',title='EPL 2023/24 – poradie podľa bodov, xG + remízy',xlim=(.5,len(g)+.5))
        ax.invert_yaxis();ax.grid(axis='x',alpha=.2);ax.legend(loc='upper center', bbox_to_anchor=(.5,-.07),ncol=2)
        fig.savefig(output/'epl_2023_rank_comparison.png',dpi=160);plt.close(fig)
    # Seasonal evolution, with an identical vertical scale for the five leagues.
    season = season_metrics(table)
    fig, axes = plt.subplots(2,3,figsize=(13,7),layout='constrained',sharey=True)
    for ax, league in zip(axes.flat, LEAGUE_PROFILES):
        for model,label in [(PRIMARY_MODEL,'xG + remízy'),(BENCHMARK_MODEL,'PPG')]:
            g = season.loc[(season.league==league)&(season.model==model)].sort_values('season')
            ax.plot(g.season.astype(int),g.rank_mae,marker='o',label=label)
        ax.set(title=league, ylabel='MAE poradia',xticks=[2014,2016,2018,2020,2022,2023]);ax.tick_params(axis='x',rotation=30);ax.grid(alpha=.2)
    axes.flat[-1].axis('off');h,l=axes.flat[0].get_legend_handles_labels();axes.flat[-1].legend(h,l,loc='center')
    fig.suptitle('Experiment 05 – chyba konečného poradia podľa sezóny');fig.savefig(output/'rank_mae_by_season.png',dpi=160);plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',nargs='?',type=Path,default=Path('reports/experiment_04/predictions.csv'))
    parser.add_argument('--output',type=Path,default=Path('reports/experiment_05'))
    args=parser.parse_args()
    table=standings(pd.read_csv(args.source,dtype={'season':str}))
    metrics=season_metrics(table);summary=summarize(metrics);paired=paired_seasons(metrics)
    args.output.mkdir(parents=True,exist_ok=True)
    for name,df in [('standings',table),('season_metrics',metrics),('league_metrics',summary),('paired_season_differences',paired)]:
        df.to_csv(args.output/f'{name}.csv',index=False)
    # Human-readable full tables for BOTH main models, all seasons and leagues.
    tables=args.output/'tables';tables.mkdir(exist_ok=True)
    for (league,season),g in table.loc[table.model.isin([PRIMARY_MODEL,BENCHMARK_MODEL])].groupby(['league','season']):
        lines=[f'# {league} – {season_label(season)}','',f'Fold {int(g.fold.iloc[0])}; body zo zápasov, nie oficiálna tabuľka.','']
        for model in (PRIMARY_MODEL,BENCHMARK_MODEL):
            lines += [f'## {model}','',markdown_table(g.loc[g.model==model]),'']
        (tables/f'{league.replace(" ","_")}_{season}.md').write_text('\n'.join(lines),encoding='utf-8')
    draw_figures(table,summary,args.output)
    lines=['# Experiment 05 – simulácia konečných ligových tabuliek','',
           '## Metodika','', 'Z existujúcich out-of-fold predikcií Experimentu 04 zostavujeme deterministické tabuľky pre každú ligu, sezónu a model. Nejde o Monte Carlo simuláciu zápasov: predikované body sú očakávané hodnoty a nemusia vytvoriť realizovateľný spoločný rozpis výsledkov. Žiadne nové ladenie parametrov.','',
           'Poradie podľa nezaokrúhlených bodov, pri rovnosti priemerné poradie. Abecedné zoradenie je iba prezentačné. Skutočné body sú body zo zápasov (3W+D), bez sankcií a oficiálnych pomocných kritérií. Predikcia je po polovici zápasov každého tímu, nie k spoločnému dátumu.','',
           'Spearmanovo rho je Pearsonova korelácia priemerných poradí. Top-4 a Bottom-3 používajú prienik / veľkosť väčšej množiny vrátane remíz na hranici. Bottom-3 nie je tvrdenie o skutočnom zostupe. Presný majster sa hodnotí len pri jednoznačnom prvom mieste v oboch tabuľkách. Presné poradie zahŕňa aj zhodné priemerné poradie pri remíze.','',
           '## Výsledky – priemery po sezónach','', '| Rozsah | Liga | Model | MAE poradia | Spearman | Top-4 | Bottom-3 | Presné poradie | Jednoznačný majster (úspech) |', '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in summary.loc[summary.model.isin([PRIMARY_MODEL,BENCHMARK_MODEL])].itertuples():
        champ='—' if pd.isna(r.champion_exact) else f'{r.champion_exact:.0%} ({r.unambiguous_champion_seasons}/{r.seasons} hodnotených)'
        lines.append(f'| {r.scope} | {r.league} | {r.model} | {r.rank_mae:.3f} | {r.spearman_rho:.3f} | {r.top4_overlap:.1%} | {r.bottom3_overlap:.1%} | {r.exact_rank_share:.1%} | {champ} |')
    lines += ['','![Chyba poradia](rank_mae_by_league.png)','','![Chyba podľa sezón](rank_mae_by_season.png)','','## Ukážka – EPL 2023/24','',markdown_table(table.loc[(table.league=='EPL') & (table.season=='2023') & (table.model==PRIMARY_MODEL)]),'','![Porovnanie poradia](epl_2023_rank_comparison.png)','','## Obmedzenia a výstupy','','`all_cv` je retrospektívna validácia, iba `chronological` (fold 5) má tréning pred testom. Párové rozdiely po sezónach sú opisné, nie nezávislé testy významnosti. Tabuľky v `tables/` obsahujú všetkých 50 ligových sezón pre hlavný model a PPG; `standings.csv` zahŕňa všetkých deväť modelov. Ďalšie súbory: `season_metrics.csv`, `league_metrics.csv`, `paired_season_differences.csv`.','','Spustenie: `python -m football_analysis.experiment_05`.']
    (args.output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (args.output/'metadata.json').write_text(json.dumps({'experiment':'05','source':str(args.source),'source_sha256':hashlib.sha256(args.source.read_bytes()).hexdigest(),'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'ranking':'points-only average rank; no official tie-breaks','models':sorted(table.model.unique()),'rows':len(table)},indent=2),encoding='utf-8')
    print(summary.loc[(summary.scope=='all_cv') & summary.model.isin([PRIMARY_MODEL,BENCHMARK_MODEL]),['league','model','rank_mae','spearman_rho','top4_overlap']].to_string(index=False))


if __name__=='__main__':
    main()
