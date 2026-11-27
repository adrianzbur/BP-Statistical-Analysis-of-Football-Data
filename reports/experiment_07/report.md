# Experiment 07 – štatistické porovnanie modelov a neistota exponentu

## Metodika

Päť líg, desať sezón 2014/15–2023/24. Párujeme predikcie na identickom tíme, sezóne a folde; najprv vypočítame sezónnu priemernú absolútnu chybu, potom priemer dvoch sezón v každom folde. Rozdiel = kandidát mínus referencia (záporný je lepší). Hlavné porovnanie: `tuned_xg_draw` vs `ppg` (Experiment 04). Doplnkové rodiny: pevné γ=2, poradie (Experiment 05), fázové γ vs polsezónne γ pri 25 % a 75 % (Experiment 06, chyba budúceho PPG).

Približný obojstranný párový t-test s korekciou Nadeau–Bengio: SE = SD(d) × sqrt(1/5 + 2/8), t = mean(d)/SE, df=4; 95 % interval mean(d) ± t(0.975,4) × SE. Ide o aproximáciu pre prekrývajúce sa tréningové množiny, nie presný test časovo závislých sezón. Holmova korekcia v každej rodine piatich líg; doplnkovo aj cez všetkých 25 porovnaní. Intervaly sú jednotlivé (nie simultánne). Sign-flip cez všetkých 32 kombinácií znamienok piatich foldov je len citlivostná analýza za predpokladu nezávislej symetrie, ktorý pri CV nie je zaručený. Minimálne obojstranné p pri piatich nenulových rozdieloch je 0.0625. Pri nulovom rozptyle nenulových rozdielov sa t-test nevykoná.

Zdroj metódy: Nadeau, C., Bengio, Y. (2003), Inference for the Generalization Error, Machine Learning 52, 239–281. DOI: 10.1023/A:1024068626366. Aplikácia na tento sezónne blokovaný dizajn je približná.

## Párové výsledky

| Rodina | Liga | Δ | 95 % dolná | 95 % horná | p | Holm p (rodina) | Lepšie foldy | Δ fold 5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| phase_25_vs_half | Bundesliga | -0.0024 | -0.0347 | +0.0299 | 0.8451 | 1.0000 | 2/5 | +0.0041 |
| phase_25_vs_half | EPL | -0.0094 | -0.0285 | +0.0096 | 0.2416 | 1.0000 | 4/5 | +0.0014 |
| phase_25_vs_half | La liga | -0.0096 | -0.0333 | +0.0140 | 0.3214 | 1.0000 | 5/5 | -0.0321 |
| phase_25_vs_half | RFPL | -0.0014 | -0.0205 | +0.0177 | 0.8512 | 1.0000 | 3/5 | +0.0083 |
| phase_25_vs_half | Serie A | -0.0017 | -0.0125 | +0.0091 | 0.6835 | 1.0000 | 3/5 | -0.0067 |
| phase_75_vs_half | Bundesliga | -0.0022 | -0.0173 | +0.0130 | 0.7119 | 1.0000 | 3/5 | +0.0095 |
| phase_75_vs_half | EPL | +0.0018 | -0.0047 | +0.0082 | 0.4906 | 1.0000 | 1/5 | -0.0034 |
| phase_75_vs_half | La liga | +0.0024 | -0.0075 | +0.0124 | 0.5353 | 1.0000 | 2/5 | -0.0034 |
| phase_75_vs_half | RFPL | -0.0048 | -0.0199 | +0.0104 | 0.4318 | 1.0000 | 4/5 | -0.0010 |
| phase_75_vs_half | Serie A | +0.0004 | -0.0264 | +0.0272 | 0.9687 | 1.0000 | 3/5 | -0.0125 |
| points_vs_fixed | Bundesliga | -0.6273 | -1.0407 | -0.2138 | 0.0136 | 0.0543 | 5/5 | -0.5829 |
| points_vs_fixed | EPL | -0.5781 | -1.1073 | -0.0488 | 0.0387 | 0.1160 | 5/5 | -0.1575 |
| points_vs_fixed | La liga | -0.3725 | -1.1923 | +0.4474 | 0.2757 | 0.2757 | 4/5 | -0.7115 |
| points_vs_fixed | RFPL | -1.0072 | -2.1552 | +0.1407 | 0.0715 | 0.1430 | 5/5 | -1.2068 |
| points_vs_fixed | Serie A | -0.9590 | -1.1724 | -0.7455 | 0.0002 | 0.0012 | 5/5 | -0.8193 |
| points_vs_ppg | Bundesliga | -0.7236 | -1.9100 | +0.4628 | 0.1656 | 0.4570 | 5/5 | -0.0452 |
| points_vs_ppg | EPL | -1.0875 | -2.1298 | -0.0452 | 0.0443 | 0.1770 | 5/5 | -0.7528 |
| points_vs_ppg | La liga | -0.7280 | -1.9206 | +0.4646 | 0.1653 | 0.4570 | 4/5 | -0.9078 |
| points_vs_ppg | RFPL | -0.6768 | -1.0690 | -0.2846 | 0.0087 | 0.0435 | 5/5 | -0.6397 |
| points_vs_ppg | Serie A | -1.2628 | -3.2493 | +0.7237 | 0.1523 | 0.4570 | 5/5 | -0.8953 |
| rank_vs_ppg | Bundesliga | +0.0722 | -0.3782 | +0.5227 | 0.6792 | 1.0000 | 2/5 | +0.3889 |
| rank_vs_ppg | EPL | -0.1900 | -0.5516 | +0.1716 | 0.2183 | 1.0000 | 4/5 | -0.1750 |
| rank_vs_ppg | La liga | -0.1350 | -0.6218 | +0.3518 | 0.4843 | 1.0000 | 3/5 | -0.2000 |
| rank_vs_ppg | RFPL | +0.0250 | -0.2267 | +0.2767 | 0.7964 | 1.0000 | 2/5 | -0.0312 |
| rank_vs_ppg | Serie A | -0.1100 | -0.4906 | +0.2706 | 0.4672 | 1.0000 | 4/5 | -0.0250 |

V hlavnom porovnaní po Holmovej korekcii dosiahlo približné p < 0.05 **1 z 5 líg**. Nepotvrdenie významnosti nepreukazuje rovnosť modelov. Fold 5 uvádzame opisne; iba dva chronologické ročníky nestačia na spoľahlivý samostatný test.

![Párové rozdiely](paired_mae_ci.png)

## Bootstrap exponentu

Nezávisle od CV kalibrujeme exponent na všetkých desiatich sezónach (opisná kalibrácia, nie nové testovacie predikcie). V každej z 2000 replikácií vzorkujeme desať celých sezón s opakovaním, prepočítame podiel remíz a znovu minimalizujeme tréningovú MAE na mriežke 0.5–3.0, krok 0.1. Pri numerickej rovnosti do 10⁻¹² bodu vyhráva menšie γ. Uvádzame empirické percentily 2.5 a 97.5 %; rovnaké bootstrap vzorky naprieč fázami umožňujú vypočítať aj interval pomeru γ_pred/γ_fit. Širšia mriežka 0.1–3.0 je doplnková kontrola celovzorkového optima (neprepisuje Experiment 06).

Intervaly sú približné a podmienené empirickým rozdelením desiatich sezón, ich zameniteľnosťou, zvolenou stratou a diskrétnou mriežkou. Pri hraničnom optime alebo nespojitom argmin nie je zaručené nominálne 95 % pokrytie. Nejde o interval vypočítaný z piatich prekrývajúcich sa foldov, ani o interval budúcich bodov.

| Liga | Fáza | γ celá vzorka | 95 % bootstrap γ | Shrinkage | 95 % bootstrap shrinkage |
| --- | ---: | ---: | ---: | ---: | ---: |
| EPL | 25% | 1.00 | [0.90; 1.10] | 0.667 | [0.600; 0.786] |
| EPL | 50% | 1.30 | [1.20; 1.50] | 0.867 | [0.800; 1.000] |
| EPL | 75% | 1.40 | [1.10; 1.60] | 0.933 | [0.714; 1.143] |
| La liga | 25% | 1.00 | [0.90; 1.20] | 0.625 | [0.533; 0.706] |
| La liga | 50% | 1.30 | [0.90; 1.60] | 0.812 | [0.562; 1.000] |
| La liga | 75% | 1.20 | [0.80; 1.60] | 0.750 | [0.500; 1.000] |
| Serie A | 25% | 1.10 | [1.00; 1.20] | 0.733 | [0.625; 0.800] |
| Serie A | 50% | 1.20 | [1.10; 1.30] | 0.800 | [0.733; 0.867] |
| Serie A | 75% | 1.00 | [0.80; 1.30] | 0.667 | [0.533; 0.857] |
| Bundesliga | 25% | 0.90 | [0.70; 1.20] | 0.600 | [0.500; 0.800] |
| Bundesliga | 50% | 1.20 | [1.10; 1.30] | 0.800 | [0.750; 0.929] |
| Bundesliga | 75% | 1.10 | [1.00; 1.20] | 0.733 | [0.625; 0.800] |
| RFPL | 25% | 0.70 | [0.60; 1.00] | 0.500 | [0.429; 0.769] |
| RFPL | 50% | 0.90 | [0.70; 1.10] | 0.643 | [0.500; 0.846] |
| RFPL | 75% | 1.30 | [0.80; 1.70] | 0.929 | [0.571; 1.250] |

Rozšírenie mriežky zmenilo 0 z 80 celovzorkových optim; nejde o opätovné vyhodnotenie jednotlivých foldov. Hranice bootstrap odhadov sú v stĺpci `bootstrap_boundary_share`.

![Bootstrap exponentov](gamma_bootstrap_ci.png)

## Obmedzenia a reprodukcia

Sezóny a foldy môžu byť závislé (opakované tímy, spoločné ligové šoky). Päť foldov dáva nízku silu testu; všetky inferenčné závery sú prieskumné. Nevyužívame jednotlivé tímy ako nezávislé replikácie, nemiešame ligy do umelo veľkej vzorky. Foldy 1–4 sú retrospektívne. Oficiálne bodové odpočty a pomocné kritériá poradia nie sú modelované. 2-fold (5+5) zostáva samostatná budúca citlivostná analýza; nebola tu vykonaná.

Spustenie: `python -m football_analysis.experiment_07`. Potrebné sú výsledky Experimentov 04–06 a pôvodný CSV. Výstupy: `paired_season_differences.csv`, `paired_fold_differences.csv`, `statistical_tests.csv`, `gamma_bootstrap_intervals.csv`, `gamma_bootstrap_samples.csv`, dva grafy a `metadata.json`.
