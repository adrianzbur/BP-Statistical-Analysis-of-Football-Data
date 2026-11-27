# Experiment 05 – simulácia konečných ligových tabuliek

## Metodika

Z existujúcich out-of-fold predikcií Experimentu 04 zostavujeme deterministické tabuľky pre každú ligu, sezónu a model. Nejde o Monte Carlo simuláciu zápasov: predikované body sú očakávané hodnoty a nemusia vytvoriť realizovateľný spoločný rozpis výsledkov. Žiadne nové ladenie parametrov.

Poradie podľa nezaokrúhlených bodov, pri rovnosti priemerné poradie. Abecedné zoradenie je iba prezentačné. Skutočné body sú body zo zápasov (3W+D), bez sankcií a oficiálnych pomocných kritérií. Predikcia je po polovici zápasov každého tímu, nie k spoločnému dátumu.

Spearmanovo rho je Pearsonova korelácia priemerných poradí. Top-4 a Bottom-3 používajú prienik / veľkosť väčšej množiny vrátane remíz na hranici. Bottom-3 nie je tvrdenie o skutočnom zostupe. Presný majster sa hodnotí len pri jednoznačnom prvom mieste v oboch tabuľkách. Presné poradie zahŕňa aj zhodné priemerné poradie pri remíze.

## Výsledky – priemery po sezónach

| Rozsah | Liga | Model | MAE poradia | Spearman | Top-4 | Bottom-3 | Presné poradie | Jednoznačný majster (úspech) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| all_cv | Bundesliga | ppg | 1.650 | 0.885 | 75.0% | 67.3% | 21.7% | 78% (9/10 hodnotených) |
| all_cv | Bundesliga | tuned_xg_draw | 1.722 | 0.898 | 83.0% | 63.3% | 23.9% | 67% (9/10 hodnotených) |
| all_cv | EPL | ppg | 1.980 | 0.887 | 86.5% | 68.3% | 20.0% | 67% (9/10 hodnotených) |
| all_cv | EPL | tuned_xg_draw | 1.790 | 0.905 | 88.0% | 70.0% | 24.0% | 70% (10/10 hodnotených) |
| all_cv | La liga | ppg | 1.975 | 0.884 | 88.5% | 66.5% | 17.5% | 88% (8/10 hodnotených) |
| all_cv | La liga | tuned_xg_draw | 1.840 | 0.899 | 90.0% | 55.3% | 21.0% | 100% (10/10 hodnotených) |
| all_cv | RFPL | ppg | 1.688 | 0.867 | 78.5% | 66.7% | 17.5% | 80% (10/10 hodnotených) |
| all_cv | RFPL | tuned_xg_draw | 1.712 | 0.856 | 82.0% | 62.5% | 24.4% | 90% (10/10 hodnotených) |
| all_cv | Serie A | ppg | 1.770 | 0.908 | 71.2% | 68.3% | 17.0% | 60% (10/10 hodnotených) |
| all_cv | Serie A | tuned_xg_draw | 1.660 | 0.920 | 78.0% | 70.0% | 20.5% | 70% (10/10 hodnotených) |
| chronological | Bundesliga | ppg | 1.222 | 0.947 | 83.3% | 62.5% | 22.2% | 100% (1/2 hodnotených) |
| chronological | Bundesliga | tuned_xg_draw | 1.611 | 0.917 | 87.5% | 70.8% | 19.4% | 0% (1/2 hodnotených) |
| chronological | EPL | ppg | 1.850 | 0.903 | 100.0% | 66.7% | 25.0% | 0% (2/2 hodnotených) |
| chronological | EPL | tuned_xg_draw | 1.675 | 0.915 | 100.0% | 66.7% | 30.0% | 50% (2/2 hodnotených) |
| chronological | La liga | ppg | 1.850 | 0.899 | 90.0% | 66.7% | 15.0% | 100% (1/2 hodnotených) |
| chronological | La liga | tuned_xg_draw | 1.650 | 0.905 | 87.5% | 66.7% | 25.0% | 100% (2/2 hodnotených) |
| chronological | RFPL | ppg | 1.594 | 0.886 | 80.0% | 62.5% | 18.8% | 50% (2/2 hodnotených) |
| chronological | RFPL | tuned_xg_draw | 1.562 | 0.883 | 87.5% | 62.5% | 31.2% | 50% (2/2 hodnotených) |
| chronological | Serie A | ppg | 1.775 | 0.925 | 70.8% | 54.2% | 10.0% | 100% (2/2 hodnotených) |
| chronological | Serie A | tuned_xg_draw | 1.750 | 0.922 | 62.5% | 41.7% | 10.0% | 100% (2/2 hodnotených) |

![Chyba poradia](rank_mae_by_league.png)

![Chyba podľa sezón](rank_mae_by_season.png)

## Ukážka – EPL 2023/24

| Tím | Pred. body | Skut. body | Pred. poradie | Skut. poradie | Rozdiel poradia |
| --- | ---: | ---: | ---: | ---: | ---: |
| Manchester City | 78.46 | 91 | 1 | 1 | +0 |
| Arsenal | 77.47 | 89 | 2 | 2 | +0 |
| Liverpool | 75.95 | 82 | 3 | 3 | +0 |
| Aston Villa | 69.75 | 68 | 4 | 4 | +0 |
| Tottenham | 62.46 | 66 | 5 | 5 | +0 |
| Newcastle United | 62.17 | 60 | 6 | 7.5 | -1.5 |
| Brighton | 58.05 | 48 | 7 | 12 | -5 |
| Chelsea | 56.98 | 63 | 8 | 6 | +2 |
| West Ham | 56.30 | 52 | 9 | 9 | +0 |
| Everton | 55.32 | 48 | 10 | 12 | -2 |
| Manchester United | 54.20 | 60 | 11 | 7.5 | +3.5 |
| Brentford | 49.64 | 39 | 12 | 16 | -4 |
| Bournemouth | 49.54 | 48 | 13 | 12 | +1 |
| Wolverhampton Wanderers | 46.45 | 46 | 14 | 15 | -1 |
| Fulham | 41.99 | 47 | 15 | 14 | +1 |
| Crystal Palace | 41.64 | 49 | 16 | 10 | +6 |
| Nottingham Forest | 38.90 | 36 | 17 | 17 | +0 |
| Luton | 30.76 | 26 | 18 | 18 | +0 |
| Burnley | 27.53 | 24 | 19 | 19 | +0 |
| Sheffield United | 21.99 | 16 | 20 | 20 | +0 |

![Porovnanie poradia](epl_2023_rank_comparison.png)

## Obmedzenia a výstupy

`all_cv` je retrospektívna validácia, iba `chronological` (fold 5) má tréning pred testom. Párové rozdiely po sezónach sú opisné, nie nezávislé testy významnosti. Tabuľky v `tables/` obsahujú všetkých 50 ligových sezón pre hlavný model a PPG; `standings.csv` zahŕňa všetkých deväť modelov. Ďalšie súbory: `season_metrics.csv`, `league_metrics.csv`, `paired_season_differences.csv`.

Spustenie: `python -m football_analysis.experiment_05`.
