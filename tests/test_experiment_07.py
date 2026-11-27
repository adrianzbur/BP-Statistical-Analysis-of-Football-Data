"""Paired inference and clustered recalibration tests (synthetic; no raw data)."""
import numpy as np
import pandas as pd
import pytest

from football_analysis.experiment_03 import choose_gamma, training_draw_rate
from football_analysis.experiment_07 import (
    CV_FACTOR, T95_DF4, gamma_bootstrap, holm_adjust, paired_cv_test,
    paired_team_differences, summarize_tests,
)


def test_holm_preserves_order_and_monotonicity():
    np.testing.assert_allclose(holm_adjust([.04,.01,.03,.2]), [.09,.04,.09,.2])
    with pytest.raises(ValueError):
        holm_adjust([.3,-.01])


def test_corrected_t_test_and_interval():
    d=np.array([-1.,-2.,-.5,-1.5,-.4]);r=paired_cv_test(d)
    se=d.std(ddof=1)*np.sqrt(.45)
    assert CV_FACTOR==pytest.approx(.45)
    assert r['corrected_se']==pytest.approx(se)
    assert r['ci95_low']==pytest.approx(d.mean()-T95_DF4*se)
    assert r['ci95_high']==pytest.approx(d.mean()+T95_DF4*se)
    assert r['p_fold_signflip']==pytest.approx(2/32)
    assert paired_cv_test(-d)['p_corrected']==pytest.approx(r['p_corrected'])
    assert r['better_folds']==5


def test_t4_known_quantile():
    # Construct mean / corrected SE exactly equal to t_0.975,4.
    d=np.array([-2.,-1.,0.,1.,2.]);d+=T95_DF4*d.std(ddof=1)*np.sqrt(CV_FACTOR)
    assert paired_cv_test(d)['p_corrected']==pytest.approx(.05,abs=1e-10)


def test_degenerate_cv_and_bad_shape():
    assert paired_cv_test(np.zeros(5))['p_corrected']==1
    assert np.isnan(paired_cv_test(np.ones(5))['p_corrected'])
    with pytest.raises(ValueError):
        paired_cv_test([1,2])


def toy_pairs():
    rows=[]
    for s in range(2014,2024):
        for model,delta in [('a',1),('b',2)]:
            for team in ['A','B']:
                rows.append(dict(league='EPL',season=s,fold=(s-2014)//2+1,team=team,model=model,
                                 actual_points=30,predicted_points=30+delta+(s%2 if model=='a' else 0)))
    return pd.DataFrame(rows)


def compare(p):
    return paired_team_differences(p,'a','b',metric='mae',phase=50,family='toy',source='04')


def test_pairing_and_aggregation_are_order_invariant():
    p=toy_pairs();g=compare(p.sample(frac=1,random_state=3))
    assert len(g)==10
    assert g.delta.mean()==pytest.approx(-.5)
    assert g.teams.eq(2).all()
    r,f=summarize_tests(g)
    assert r.delta_mean.item()==pytest.approx(-.5)
    assert len(f)==5


@pytest.mark.parametrize('bad',['missing','duplicate','label'])
def test_reject_invalid_pairs(bad):
    p=toy_pairs()
    if bad=='missing':p=p.iloc[1:]
    elif bad=='duplicate':p=pd.concat([p,p.iloc[:1]])
    else:p.loc[0,'actual_points']=99
    with pytest.raises(ValueError):compare(p)


def test_reject_wrong_fold_assignment():
    g=compare(toy_pairs());g.loc[0,'fold']=5
    with pytest.raises(ValueError):summarize_tests(g)


def test_bootstrap_refits_draw_rate_and_weights_against_explicit_resampling():
    totals=pd.DataFrame({'season':['2014','2014','2015','2015'],'team':['A','B','A','B'],
                         'draws':[0,0,2,2],'played':[4,4,4,4]})
    rows=totals[['season','team']].copy().assign(observed_goals_for=[5,1,4,2],observed_goals_against=[1,5,2,4],
        observed_points=[4,1,3,2],observed_played=2,season_matches=4,actual_points=[9,3,7,3])
    counts=np.array([[1,1],[2,0],[0,2]]);grid=(.5,1.,1.5,2.,3.)
    got=gamma_bootstrap(rows,totals,'goals_draw',grid,counts)
    expected=[]
    for cnt in counts:
        r=pd.concat([rows.loc[rows.season==s] for s,n in zip(['2014','2015'],cnt) for _ in range(n)])
        t=pd.concat([totals.loc[totals.season==s] for s,n in zip(['2014','2015'],cnt) for _ in range(n)])
        expected.append(choose_gamma(r,'goals_draw',training_draw_rate(t),grid)[0])
    np.testing.assert_array_equal(got,expected)


def test_bootstrap_rejects_invalid_counts():
    totals=pd.DataFrame({'season':['2014','2015'],'team':['A','A'],'draws':[0,0],'played':[4,4]})
    with pytest.raises(ValueError):gamma_bootstrap(totals,totals,'goals_draw',[.5,1.],[[1,0]])
