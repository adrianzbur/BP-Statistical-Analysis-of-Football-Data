# Experiment 06 – Pytagorov exponent podľa fázy sezóny

## Metodika

Motivácia: Chen, J., Li, T. (2016). The Shrinkage of the Pythagorean exponents. Journal of Sports Analytics 2, 37–48. DOI: 10.3233/JSA-160017. V NBA boli predikčné exponenty nižšie než exponent opisného fitu najmä na začiatku sezóny (obr. 4 a 6, tab. 7). Ide o futbalovú adaptáciu, nie reprodukciu ich regresie; basketbalové hodnoty nepreberáme.

Päť líg, 10 kompletných sezón 2014/15–2023/24, rovnaké 5-fold rozdelenie 8+2 ako Experiment 04. Fázy 25/50/75 %, zaokrúhlenie počtu zápasov na najbližšie celé číslo, polovice nahor. Tréningová MAE konečných bodov určuje γ samostatne pre každú fázu, ligu, fold a štyri varianty. Podiel remíz je iba z tréningových sezón.

Model predikcie = už získané body + faktor × zostávajúce zápasy × PE. Faktor = 3 − d pri korekcii, inak 3. Opisný fit využíva celosezónne góly/xG a body iba tréningových sezón: faktor × N × PE bez pripočítania už získaných bodov. Shrinkage = γ_pred / γ_fit, priemer pomerov jednotlivých foldov.

Porovnávame fázový exponent (`phase_*`), polsezónny exponent z rovnakého tréningového foldu (`half_*`), opisný fit exponent aplikovaný na predikciu (`fit_*`), pevný γ=2 (`fixed_*`) a PPG. Mriežka 0.5–3.0, krok 0.1. Hraničné optimum upozorňuje na potrebu širšej mriežky. Fázový a polsezónny model sú pri 50 % identické.

## Hlavné výsledky – xG s korekciou remíz

| Liga | Fáza | k | γ pred (priemer ± SD) | γ fit | Shrinkage | MAE fáza | MAE polsez. γ | MAE PPG | MAE budúceho PPG |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bundesliga | 25% | 9 | 0.98 ± 0.11 | 1.46 | 0.670 | 6.856 | 6.917 | 9.935 | 0.274 |
| Bundesliga | 50% | 17 | 1.26 ± 0.05 | 1.46 | 0.863 | 4.449 | 4.449 | 5.172 | 0.262 |
| Bundesliga | 75% | 26 | 1.06 ± 0.05 | 1.46 | 0.727 | 2.750 | 2.767 | 3.141 | 0.344 |
| EPL | 25% | 10 | 1.04 ± 0.05 | 1.50 | 0.693 | 7.767 | 8.031 | 9.855 | 0.277 |
| EPL | 50% | 19 | 1.32 ± 0.08 | 1.50 | 0.880 | 4.952 | 4.952 | 6.040 | 0.261 |
| EPL | 75% | 29 | 1.42 ± 0.08 | 1.50 | 0.947 | 3.608 | 3.592 | 3.942 | 0.401 |
| La liga | 25% | 10 | 1.00 ± 0.00 | 1.60 | 0.625 | 7.254 | 7.524 | 9.328 | 0.259 |
| La liga | 50% | 19 | 1.28 ± 0.08 | 1.60 | 0.800 | 5.027 | 5.027 | 5.755 | 0.265 |
| La liga | 75% | 29 | 1.18 ± 0.15 | 1.60 | 0.737 | 3.116 | 3.094 | 3.228 | 0.346 |
| RFPL | 25% | 8 | 0.74 ± 0.09 | 1.38 | 0.538 | 6.174 | 6.204 | 9.423 | 0.281 |
| RFPL | 50% | 15 | 0.90 ± 0.07 | 1.38 | 0.654 | 4.517 | 4.517 | 5.194 | 0.301 |
| RFPL | 75% | 23 | 1.30 ± 0.10 | 1.38 | 0.944 | 3.063 | 3.096 | 3.073 | 0.438 |
| Serie A | 25% | 10 | 1.06 ± 0.05 | 1.52 | 0.698 | 6.942 | 6.990 | 9.682 | 0.248 |
| Serie A | 50% | 19 | 1.20 ± 0.00 | 1.52 | 0.790 | 4.867 | 4.867 | 6.130 | 0.256 |
| Serie A | 75% | 29 | 0.98 ± 0.08 | 1.52 | 0.644 | 3.254 | 3.250 | 3.716 | 0.362 |

![Exponent](gamma_by_phase.png)

![Shrinkage](shrinkage_by_phase.png)

![Chyba budúceho PPG](remaining_ppg_mae.png)

## Chronologický holdout (fold 5)

| Liga | Fáza | γ | MAE fáza | MAE polsez. γ | MAE PPG |
| --- | ---: | ---: | ---: | ---: | ---: |
| EPL | 25% | 1.0 | 7.913 | 7.874 | 9.955 |
| EPL | 50% | 1.2 | 5.272 | 5.272 | 6.025 |
| EPL | 75% | 1.4 | 4.030 | 4.060 | 4.468 |
| La liga | 25% | 1.0 | 6.998 | 7.896 | 9.340 |
| La liga | 50% | 1.4 | 4.942 | 4.942 | 5.850 |
| La liga | 75% | 1.2 | 3.059 | 3.089 | 3.266 |
| Serie A | 25% | 1.1 | 7.893 | 8.079 | 10.260 |
| Serie A | 50% | 1.2 | 5.255 | 5.255 | 6.150 |
| Serie A | 75% | 1.0 | 3.034 | 3.146 | 3.595 |
| Bundesliga | 25% | 0.9 | 7.480 | 7.376 | 11.420 |
| Bundesliga | 50% | 1.3 | 4.399 | 4.399 | 4.444 |
| Bundesliga | 75% | 1.0 | 2.805 | 2.729 | 3.333 |
| RFPL | 25% | 0.7 | 7.008 | 6.825 | 9.688 |
| RFPL | 50% | 0.9 | 4.517 | 4.517 | 5.156 |
| RFPL | 75% | 1.3 | 3.425 | 3.432 | 3.273 |

## Obmedzenia

MAE konečných bodov môže klesať jednoducho preto, že zostáva menej zápasov. Preto hodnotíme aj MAE budúceho bodového priemeru: rozdiel budúcich bodov delený zostávajúcimi zápasmi. Trend exponentu nie je vynútený; shrinkage môže byť aj nad 1. Foldy 1–4 sú retrospektívne, iba fold 5 chronologický. SD nie je interval spoľahlivosti; prekrývajúce sa tréningové množiny nie sú nezávislé. Párové sezónne rozdiely sú pripravené na ďalšiu analýzu, bez testov významnosti. Historické xG môže byť revidované; body bez sankcií, poradie len podľa bodov. Ligue 1 je vylúčená z rovnakého dôvodu ako v Experimente 04.

Spustenie: `python -m football_analysis.experiment_06`. Výstupy: CSV predikcií, ladenia, vybraných γ, metrík, auditu a párových rozdielov, tri grafy a metadáta.
