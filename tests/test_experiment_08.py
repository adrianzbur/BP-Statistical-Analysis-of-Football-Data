"""Robustness checks for alternative CV and wider exponent grid."""
import numpy as np
import pandas as pd
import pytest

from football_analysis.experiment_08 import (
    GRIDS, blocked_folds, select_grid, evaluate_league,
    compare_designs, bootstrap_sensitivity, verify_baseline,
)
from football_analysis.experiment_03 import choose_gamma, training_draw_rate
from football_analysis.experiment_06 import PHASES, full_season_fit_rows, phase_cutoff
from football_analysis.forecast import forecast_points
from test_experiment_06 import toy


@pytest.mark.parametrize("cv",[2,5])
def test_blocked_folds_cover_each_season_once(cv):
    years=list(map(str,range(2014,2024)))
    folds=blocked_folds(years,cv)
    assert len(folds)==cv
    assert sorted(s for _,_,test in folds for s in test)==years
    for _,train,test in folds:
        assert not set(train)&set(test)
        assert len(test)==10//cv and len(train)==10-10//cv
    assert [i for i,tr,te in folds if max(tr)<min(te)]==[cv]


@pytest.mark.parametrize("cv",[1,3,10])
def test_invalid_cv(cv):
    with pytest.raises(ValueError):blocked_folds(range(10),cv)


def bases_for(games,totals):
    n=int(totals.played.iloc[0])
    bases={p:forecast_points(games,totals,cutoff=phase_cutoff(n,p)) for p in PHASES}
    bases[100]=full_season_fit_rows(totals)
    return bases


def test_vectorized_tuning_matches_existing_objective():
    games,t=toy();b=bases_for(games,t)
    for kind in ("goals_original","xg_draw"):
        for p in (25,50,100):
            d=training_draw_rate(t)
            g,mae=select_grid(b[p],kind,d,GRIDS["wide"])
            old,c=choose_gamma(b[p],kind,d,GRIDS["wide"])
            np.testing.assert_allclose(mae,[r["mae"] for r in c],atol=1e-12)
            assert mae[np.argmin(mae)]==pytest.approx(mae[list(GRIDS["wide"]).index(g)])
            assert g==old or mae[list(GRIDS["wide"]).index(old)]==pytest.approx(mae.min())


def test_alternative_cv_is_paired_and_no_duplicates():
    games,t=toy();b=bases_for(games,t)
    runs=[evaluate_league(b,t,cv,grid) for cv in (2,5) for grid in GRIDS]
    p=pd.concat([r[0] for r in runs])
    for a,s,f in runs:
        assert len(a)==10*3*3*17
        assert len(s)==len(f)*16
        half=a.loc[a.phase==50]
        for k in ("goals_draw","xg_draw"):
            np.testing.assert_allclose(half.loc[half.model=="phase_"+k,"predicted_points"],
                                       half.loc[half.model=="half_"+k,"predicted_points"])
    d=compare_designs(p)
    assert len(d)==4*10*3*17
    assert d.loc[d.model=="ppg","mae_delta"].eq(0).all()
    assert d.loc[d.model.str.startswith("fixed_")&d.comparison.str.startswith("wide_vs"),"mae_delta"].eq(0).all()
    verify_baseline(p,p.loc[(p.cv==5)&(p.grid=="standard")])
    bad=p.loc[(p.cv==5)&(p.grid=="standard")].copy();bad.iloc[0,bad.columns.get_loc("predicted_points")]+=1
    with pytest.raises(ValueError):verify_baseline(p,bad)


def test_chronological_predictions_ignore_future_test_match():
    def run(change):
        g,t=toy(change);return evaluate_league(bases_for(g,t),t,2,"wide")
    a,b=run(False),run(True)
    pd.testing.assert_frame_equal(a[1].loc[a[1].fold==2].reset_index(drop=True),b[1].loc[b[1].fold==2].reset_index(drop=True))
    x=a[0].loc[a[0].fold==2];y=b[0].loc[b[0].fold==2]
    np.testing.assert_allclose(x.predicted_points,y.predicted_points)
    assert not x.actual_points.equals(y.actual_points)


def test_paired_bootstrap_and_interval():
    games,t=toy();b=bases_for(games,t)
    counts=np.vstack([np.ones(10,dtype=int),np.random.default_rng(4).multinomial(10,np.full(10,.1),size=20)])
    summary,samples=bootstrap_sensitivity(b,t,counts)
    assert len(summary)==16 and len(samples)==320
    for r in summary.itertuples():
        x=samples.loc[(samples.kind==r.kind)&(samples.phase==r.phase)]
        assert r.changed_share==pytest.approx((x.standard_gamma!=x.wide_gamma).mean())
        np.testing.assert_array_equal([r.wide_ci_low,r.wide_ci_high],np.quantile(x.wide_gamma,[.025,.975],method="inverted_cdf"))
        assert r.below_old_bound_share==pytest.approx((x.wide_gamma<.5).mean())
    fit=samples.loc[samples.phase==100]
    assert fit.standard_shrinkage.eq(1).all() and fit.wide_shrinkage.eq(1).all()
