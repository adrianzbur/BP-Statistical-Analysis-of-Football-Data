import pandas as pd
import pytest
from football_analysis.experiment_05 import standings, season_metrics, summarize, overlap, paired_seasons


def sample():
    return pd.DataFrame(dict(league=['TEST']*5,season=['2023']*5,fold=[5]*5,model=['tuned_xg_draw']*5,
        team=list('ABCDE'),actual_points=[80,70,60,50,40],predicted_points=[80,70,60,50,50]))


def test_tied_ranks_and_top4():
    g=standings(sample());m=season_metrics(g).iloc[0]
    assert g.predicted_rank.tolist()==[1,2,3,4.5,4.5]
    assert m.rank_mae==pytest.approx(.2)
    assert m.top4_overlap==pytest.approx(.8)
    assert m.champion_exact==1
    assert m.exact_rank_share==pytest.approx(.6)
    assert m.bottom3_overlap==1


def test_tied_champion_not_arbitrarily_selected():
    df=sample();df.loc[1,'predicted_points']=80
    row=season_metrics(standings(df)).iloc[0]
    assert pd.isna(row.champion_exact)
    assert row.champion_overlap==.5


def test_duplicate_and_unmatched_model_rejected():
    x=sample()
    with pytest.raises(ValueError,match='duplicate'):
        standings(pd.concat([x,x]))
    with pytest.raises(ValueError,match='same evaluation sample'):
        standings(pd.concat([x,x.iloc[:-1].assign(model='ppg')]))


def test_paired_metrics_and_chronological_scope():
    a=sample();b=a.assign(model='ppg',predicted_points=a.actual_points)
    m=season_metrics(standings(pd.concat([a,b])))
    assert set(summarize(m).scope)=={'all_cv','chronological'}
    assert paired_seasons(m).iloc[0].rank_mae_delta==pytest.approx(.2)
    assert overlap({'A','B'},{'A'})==.5
