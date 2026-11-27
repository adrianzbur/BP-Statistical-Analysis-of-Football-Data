from itertools import permutations
import numpy as np
import pandas as pd
import pytest
from football_analysis.experiment_06 import (phase_cutoff, full_season_fit_rows, evaluate_league,
    metrics_by_group, summarize_gamma, paired_seasons, PHASES)
from football_analysis.understat_dataset import validate_team_matches, pair_team_matches, complete_seasons
from football_analysis.experiment_03 import run_experiment


@pytest.mark.parametrize('n,expected',[(38,(10,19,29)),(34,(9,17,26)),(30,(8,15,23))])
def test_phase_cutoffs(n,expected):
    assert tuple(phase_cutoff(n,p) for p in PHASES)==expected


def toy(change=False):
    rows=[];teams=['A','B','C'];ids={t:i+1 for i,t in enumerate(teams)}
    for year in range(2014,2024):
        for i,(home,away) in enumerate(permutations(teams,2)):
            hg,ag=2+(i+year)%3,1+i%2
            if change and year==2022 and i==5: hg,ag=1,4
            for team,venue,gf,ga in [(home,'h',hg,ag),(away,'a',ag,hg)]:
                w,d,l=int(gf>ga),int(gf==ga),int(gf<ga)
                rows.append(dict(id=ids[team],league='TEST',season=str(year),club_name=team,date=f'{year}-08-{i+1:02}',
                    home_away=venue,scored=gf,missed=ga,xG=gf+.5,xGA=ga+.5,wins=w,draws=d,loses=l,
                    result='w' if w else 'd' if d else 'l',pts=3*w+d))
    games=validate_team_matches(pd.DataFrame(rows));totals,audit=complete_seasons(games,pair_team_matches(games),'TEST',3)
    assert audit.included.all()
    return games,totals


def test_fit_and_phase_selection_and_half_equivalence():
    games,totals=toy();fit=full_season_fit_rows(totals)
    assert fit.observed_points.eq(0).all() and fit.observed_played.eq(0).all()
    pred,tuning,selected=evaluate_league(games,totals,(1.,2.))
    assert len(pred)==10*3*3*17
    assert len(tuning)==5*4*4*2
    assert len(selected)==5*4*3
    for _,g in tuning.groupby(['fold','kind','phase','scenario']):
        assert g.selected.sum()==1
        assert g.loc[g.selected,'mae'].item()==pytest.approx(g.mae.min())
    for _,g in selected.groupby(['fold','kind']):
        assert g.fit_gamma.nunique()==1
    assert np.allclose(selected.shrinkage, selected.gamma/selected.fit_gamma)
    half=pred.loc[pred.phase==50].set_index(['season','team','model'])
    for kind in ('xg_draw','goals_draw','xg_original','goals_original'):
        a=half.xs('phase_'+kind,level='model').sort_index()
        b=half.xs('half_'+kind,level='model').sort_index()
        np.testing.assert_allclose(a.predicted_points,b.predicted_points)
    old,*_=run_experiment(games,totals,cutoff=2,gamma_grid=(1.,2.))
    a=half.xs('phase_xg_draw',level='model').sort_index().predicted_points
    b=old.loc[old.model=='tuned_xg_draw'].set_index(['season','team']).sort_index().predicted_points
    np.testing.assert_allclose(a,b)
    s=metrics_by_group(pred,['league','season','fold','phase','model']);paired=paired_seasons(s)
    assert paired.loc[(paired.phase==50)&paired.reference.str.startswith('half_'),'mae_delta'].eq(0).all()
    assert len(summarize_gamma(selected))==12


def test_heldout_future_does_not_change_fitted_parameters_or_predictions():
    a=evaluate_league(*toy(),grid=(1.,2.));b=evaluate_league(*toy(True),grid=(1.,2.))
    pd.testing.assert_frame_equal(a[2].loc[a[2].fold==5].reset_index(drop=True),b[2].loc[b[2].fold==5].reset_index(drop=True))
    # 25% and 50% precede the altered last match; 75% rounds to 3 of 4 matches.
    x=a[0].loc[a[0].fold==5].reset_index(drop=True);y=b[0].loc[b[0].fold==5].reset_index(drop=True)
    pd.testing.assert_series_equal(x.predicted_points,y.predicted_points)
    assert not x.actual_points.equals(y.actual_points)
