# Experiment 08 – robustnosť validácie a rozsahu exponentu

## Metodika

Päť líg, 10 úplných sezón 2014/15–2023/24. Porovnávame štyri kombinácie: 5-fold (8+2) a 2-fold (5+5), každá na štandardnej mriežke 0.5–3.0 a rozšírenej 0.1–3.0 (krok 0.1). Fázy 25/50/75 % a opisný celosezónny fit sú rovnaké ako v Experimente 06. Každá sezóna je testovaná presne raz. Výber γ a odhad remíz používajú výlučne tréningové sezóny. Pri numerickej zhode MAE do 1e-12 vyberáme menšie γ.

2-fold: fold 1 trénuje na 2019/20–2023/24 a testuje 2014/15–2018/19 (retrospektívne); fold 2 trénuje na 2014/15–2018/19 a testuje 2019/20–2023/24 (chronologicky). Chronologické foldy 2-fold a 5-fold majú rôzne testovacie obdobia; osobitne uvádzame rovnaké posledné dve sezóny 2022/23–2023/24. Ani toto nie je nový nezávislý test, keďže údaje už boli analyzované.

## Hlavný model: xG + remízy v polovici sezóny

| Liga | 5-fold MAE | 2-fold MAE | 2-fold wide MAE | PPG MAE | 2-fold zlepšenie vs PPG |
| --- | ---: | ---: | ---: | ---: | ---: |
| EPL | 4.952 | 5.009 | 5.009 | 6.040 | 17.07% |
| La liga | 5.027 | 5.054 | 5.054 | 5.755 | 12.18% |
| Serie A | 4.867 | 4.888 | 4.888 | 6.130 | 20.26% |
| Bundesliga | 4.449 | 4.438 | 4.438 | 5.172 | 14.19% |
| RFPL | 4.517 | 4.501 | 4.501 | 5.194 | 13.33% |

![Porovnanie MAE](cv_comparison.png)

## Citlivosť exponentu na rozsah mriežky

| CV | Počet optím | Zmenené γ | γ < 0.5 na širšej mriežke |
| --- | ---: | ---: | ---: |
| 5-fold | 400 | 0 | 0 |
| 2-fold | 160 | 0 | 0 |

Bootstrap: 2000 replikácií celých sezón, rovnaké náhodné počty ako v Experimente 07 pre obe mriežky. V každej replikácii nanovo kalibrujeme podiel remíz aj exponent. Empirické 95 % percentilové intervaly sú podmienené malou vzorkou a mriežkou; nejde o interval budúcich bodov. Podiel odhadov pod pôvodnou hranicou ukazuje, do akej miery štandardná mriežka obmedzuje optimum.

| Liga | Model (25 %) | Pôvodný interval γ | Širší interval γ | Podiel γ < 0.5 |
| --- | --- | --- | --- | ---: |
| EPL | goals_original | [0.6; 0.8] | [0.6; 0.8] | 0.0% |
| EPL | goals_draw | [0.6; 0.9] | [0.6; 0.9] | 0.0% |
| La liga | goals_original | [0.6; 1.0] | [0.6; 1.0] | 0.0% |
| La liga | goals_draw | [0.6; 0.9] | [0.6; 0.9] | 0.0% |
| Serie A | goals_original | [0.6; 1.0] | [0.6; 1.0] | 0.0% |
| Serie A | goals_draw | [0.6; 1.0] | [0.6; 1.0] | 0.0% |
| Bundesliga | goals_original | [0.5; 0.7] | [0.5; 0.7] | 0.4% |
| Bundesliga | goals_draw | [0.5; 0.7] | [0.5; 0.7] | 0.1% |
| RFPL | goals_original | [0.5; 0.6] | [0.4; 0.6] | 32.1% |
| RFPL | goals_draw | [0.5; 0.6] | [0.4; 0.6] | 24.6% |

![Citlivosť bootstrapu](bootstrap_grid_sensitivity.png)

## Rovnaké chronologické testovacie sezóny (2022/23–2023/24)

| Liga | 5-fold MAE | 2-fold MAE | PPG MAE |
| --- | ---: | ---: | ---: |
| EPL | 5.272 | 5.269 | 6.025 |
| La liga | 4.942 | 5.038 | 5.850 |
| Serie A | 5.255 | 5.256 | 6.150 |
| Bundesliga | 4.399 | 4.400 | 4.444 |
| RFPL | 4.517 | 4.521 | 5.156 |

## Interpretácia a obmedzenia

Porovnania sú opisné a párované podľa rovnakých tímov a sezón. Dva foldy nepostačujú na spoľahlivý samostatný test významnosti; nepočítame nové p-hodnoty. Zmena CV mení veľkosť tréningovej množiny aj jej zloženie, preto nemožno rozdiel pripísať iba počtu foldov. Rozšírená mriežka je citlivostná analýza, nie dodatočný nezávislý dôkaz. Všetky predikcie používajú prvých k zápasov každého tímu, nie spoločný kalendárny dátum. Body bez sankcií, poradia len podľa bodov. Ligue 1 vylúčená podľa Experimentu 04.

## Reprodukcia

`python -m football_analysis.experiment_08` z koreňa projektu. Potrebné sú pôvodný CSV a výsledky Experimentov 06 a 07. Výstupy: metriky, párové sezónne rozdiely, vybrané exponenty, foldy, bootstrap vzorky a intervaly, predikcie, dva grafy a metadáta.
