# Kontrola projektu a aktuálny stav bakalárskej práce

**Stav k 28. 11. 2026:** Experimenty 01–08 sú implementované a ich kód, testy, reporty, grafy a výsledkové tabuľky sú uložené v pracovnom GitHub repozitári. Tento prehľad vychádza zo stavu vetvy `main` po commite `8fcddc9` (Experiment 08). Nahrádza prehľad vytvorený po Experimente 03.

Cieľom práce je overiť využiteľnosť Pytagorovho očakávania pri predikcii konečného počtu bodov a poradia tímov, porovnať góly s xG a preskúmať vplyv korekcie remíz, optimalizácie exponentu, ligy a fázy sezóny.

## 1. Splnenie požiadaviek konzultanta

| Úloha | Stav | Realizácia |
| --- | --- | --- |
| Preskúmať Understat dataset a použiteľnosť údajov | Splnené | [Analýza datasetu](understat_dataset.md), [dátový slovník](../data_dictionary.md), audit Experimentu 01 |
| Nastaviť pevný exponent pre góly aj xG a vyhodnotiť jednu ligu | Splnené | [Experiment 01](experiment_01/report.md) |
| Vysvetliť a použiť referenčný bodový priemer | Splnené | PPG vo všetkých predikčných experimentoch |
| Zohľadniť remízy | Splnené ako empirická korekcia | [Experiment 02](experiment_02/report.md) |
| Optimalizovať exponent po ligách pomocou 5-fold CV (8 + 2 sezóny) | Splnené pre päť líg | [Experiment 03](experiment_03/report.md), [Experiment 04](experiment_04/report.md) |
| Zostaviť konečné tabuľky podľa predikovaných bodov a porovnať umiestnenia | Splnené v rozsahu bodového modelu | [Experiment 05](experiment_05/report.md) |
| Preskúmať exponent podľa fázy sezóny, využiť myšlienku shrinkage | Splnené ako futbalová adaptácia článku | [Experiment 06](experiment_06/report.md) |
| Štatisticky vyhodnotiť rozdiely modelov | Splnené v rozsahu dostupnej vzorky | [Experiment 07](experiment_07/report.md) |
| Uviesť exponenty a intervaly spoľahlivosti | Splnené | Experimenty 04, 06, 07, 08 |
| Preveriť alternatívnu 2-fold validáciu (5 + 5 sezón) | Splnené | [Experiment 08](experiment_08/report.md) |
| Preveriť citlivosť na spodnú hranicu exponentu | Splnené v rámci dvoch mriežok | Experiment 08 |

Pokrytie požiadaviek neznamená automaticky potvrdenie všetkých hypotéz ani finálne schválenie práce konzultantom. Konečné tabuľky sú odvodené z bodov zo zápasov, nie oficiálne tabuľky so sankciami a pomocnými kritériami.

## 2. Dataset a spracovanie

Zdrojom je [Understat dataset na Kaggle](https://www.kaggle.com/datasets/codytipton/understat-data). Archív obsahuje `game_stats.csv`, `player_stats.csv` a `understat.db`. Dátový audit Experimentu 01 uvádza 41 722 tímových zápasových riadkov, 20 861 jedinečných zápasov a 35 076 hráčskych záznamov; dostupné dátumy zápasov sú od augusta 2014 do septembra 2024.

`game_stats.csv` obsahuje dva tímové pohľady na každý zápas. Adaptér `understat_dataset.py` kontroluje schému a konzistenciu údajov, páruje záznamy a vyberá úplné ročníky s korektným rozpisom domácich a vonkajších zápasov. Hráčske údaje nie sú vstupom hlavného modelu.

| Liga | Tímov | Zápasov na tím | Úplných sezón v exporte | Zahrnutie do hlavnej CV |
| --- | ---: | ---: | ---: | --- |
| EPL | 20 | 38 | 10 | Áno |
| La liga | 20 | 38 | 10 | Áno |
| Serie A | 20 | 38 | 10 | Áno |
| Bundesliga | 18 | 34 | 10 | Áno |
| RFPL | 16 | 30 | 10 | Áno |
| Ligue 1 | 20 / 18 | 38 / 34 | 9 | Nie, odlišná štruktúra sezón |

Hlavná vzorka Experimentov 04–08 zahŕňa 50 ligových sezón a 940 tímových sezón, 2014/15–2023/24. Ligue 1 nie je zahrnutá do identickej schémy 8 + 2 pre neúplný ročník 2019/20 a zmenu počtu tímov v 2023/24. Ročník 2024/25 je neúplný a vylúčený.

Audit je dostupný v [league_audit.csv](experiment_04/league_audit.csv). SHA-256 pôvodného CSV je zaznamenaný v metadátach; Experiment 08 uvádza `51e8d0579dee5a8c3961681ee6afd23535e69ceb89ce2932113126017bd655b5`. Originálne dáta zostávajú mimo Gitu.

## 3. Spoločná metodika a metriky

Pytagorov podiel `PE = GF^γ / (GF^γ + GA^γ)` používa strelené/inkasované góly alebo ich xG varianty. Predikcia je súčtom už získaných bodov a odhadu bodov v zostávajúcich zápasoch.

```text
P_original = P_observed + 3 × (N − k) × PE
P_draw     = P_observed + (3 − d) × (N − k) × PE
P_PPG      = N × P_observed / k
```

PPG extrapoluje aktuálne tempo získavania bodov. Pri 19 z 38 zápasov jednoducho zdvojnásobuje už získané body. Korekcia `3 − d` zohľadňuje historický priemerný počet bodov rozdelených v zápase: rozhodnutý zápas rozdeľuje tri body, remíza dva. Nie je to explicitný model výsledkov jednotlivých zápasov ani záruka realizovateľného spoločného ligového súčtu bodov.

MAE vyjadruje priemernú absolútnu chybu, RMSE viac penalizuje veľké chyby a bias (predikcia mínus skutočnosť) meria systematické nadhodnotenie alebo podhodnotenie. Pre poradia sa používa MAE poradia, Spearmanova korelácia priemerných poradí, symetrické prekrytia Top-4 a Bottom-3 a doplnkové metriky. Pri fázach sezóny sa hodnotí aj chyba budúceho PPG, aby sa zohľadnila rozdielna dĺžka zostávajúceho horizontu.

Cieľové body sú `3W + D` bez administratívnych sankcií. Každý tím používa prvých `k` vlastných chronologických zápasov; nejde o spoločný dátum predikcie celej ligy. Konečné body testovaných sezón slúžia na vyhodnotenie, nie na ladenie parametrov.

## 4. Experiment 01 – pevný exponent

**Stav:** dokončený. EPL, 10 sezón, 3 800 zápasov, 200 tímových sezón. Exponent γ = 2 je rovnaký pre góly aj xG. Oddeľuje sa celosezónny opisný odhad od skutočnej predikčnej úlohy po prvých 19 zápasoch.

| Predikcia po 19 zápasoch | MAE | RMSE | Bias |
| --- | ---: | ---: | ---: |
| Góly | 7.365 | 9.338 | +1.218 |
| xG | 6.040 | 7.738 | +1.466 |
| PPG | 6.040 | 7.537 | -0.110 |

xG znižuje MAE oproti gólom približne o 18 %, ale pri pevnom exponente bez korekcie remíz neprekonáva PPG. Celosezónny opisný odhad (MAE góly 7.923, xG 8.267) využíva iné dostupné informácie, a preto sa nesmie interpretovať ako predikcia z polovice sezóny.

[Report](experiment_01/report.md) · [Graf predikovaných a skutočných bodov](experiment_01/predicted_vs_actual.png)

## 5. Experiment 02 – korekcia remíz

**Stav:** dokončený. Pevné γ = 2 a hranica po 19 zápasoch. Podiel remíz sa počíta iba z úplných predchádzajúcich sezón EPL. Sezóna 2014/15 slúži na prvú kalibráciu, testované je obdobie 2015/16–2023/24 (180 tímových sezón).

| Model | MAE | RMSE | Bias |
| --- | ---: | ---: | ---: |
| Góly bez korekcie | 7.317 | 9.294 | +1.264 |
| Góly s korekciou | 6.715 | 8.549 | -0.978 |
| xG bez korekcie | 6.023 | 7.756 | +1.494 |
| xG s korekciou | 5.454 | 7.113 | -0.768 |
| PPG | 5.983 | 7.470 | -0.061 |

xG s korekciou dosahuje o 8.85 % nižšiu MAE než PPG na rovnakej vzorke. Oproti pôvodnému xG modelu znižuje MAE o 9.45 %. Korekcia mení smer priemerného biasu na mierne podhodnocovanie. Výsledky za deväť sezón nie sú priamo zameniteľné s metrikami za desať sezón v Experimentoch 01 a 03.

[Report](experiment_02/report.md) · [Kalibrácia](experiment_02/calibration.csv)

## 6. Experiment 03 – optimalizácia exponentu v EPL

**Stav:** dokončený. Päť foldov po celých sezónach, osem sezón na tréning a dve na test. Každá sezóna je testovaná práve raz. Pre štyri varianty (góly/xG × bez korekcie/s korekciou remíz) sa vyberá γ s najnižšou tréningovou MAE na mriežke 0.5–3.0 s krokom 0.1. Podiel remíz sa odhaduje len z tréningových sezón daného foldu.

| Model | MAE | RMSE | MAE poradia |
| --- | ---: | ---: | ---: |
| `tuned_xg_draw` | 4.952 | 6.210 | 1.790 |
| `tuned_xg_original` | 5.203 | 6.458 | 1.800 |
| `tuned_goals_draw` | 5.328 | 6.633 | 1.910 |
| `fixed_xg_draw` | 5.531 | 7.132 | 1.825 |
| `tuned_goals_original` | 5.613 | 6.890 | 1.920 |
| `ppg` | 6.040 | 7.537 | 1.980 |
| `fixed_xg_original` | 6.040 | 7.738 | 1.835 |
| `fixed_goals_draw` | 6.820 | 8.625 | 1.950 |
| `fixed_goals_original` | 7.365 | 9.338 | 1.960 |

Najnižšiu MAE aj MAE poradia dosiahol optimalizovaný xG model s korekciou remíz. Symetrické Top-4 prekrytie je 88.0 % oproti 86.5 % pre PPG. Top-4 metrika delí prienik množín veľkosťou väčšej množiny, pričom zahrnie aj tímy s rovnosťou bodov na hranici štvrtého miesta.

Prvé štyri foldy môžu trénovať na časovo neskorších sezónach; iba fold 5 je chronologický (tréning 2014/15–2021/22, test 2022/23–2023/24). V tomto folde má hlavný model γ = 1.2 a MAE 5.272 oproti 6.025 pre PPG.

[Report](experiment_03/report.md) · [Mriežka ladenia](experiment_03/gamma_tuning.csv) · [Rozdelenie foldov](experiment_03/folds.csv)

## 7. Experiment 04 – medziligová optimalizácia

**Stav:** dokončený. Experiment 03 je rozšírený na päť líg. Exponent a remízový faktor sa kalibrujú samostatne pre každú ligu a fold. Hranica je polovica zápasov tímu (19/17/15), nie rovnaký počet zápasov pre všetky ligy. Hlavné porovnanie je `tuned_xg_draw` vs. `ppg`.

| Liga | MAE xG + remízy | MAE PPG | Zlepšenie MAE | γ priemer ± SD | γ fold 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EPL | 4.952 | 6.040 | 18.01 % | 1.32 ± 0.08 | 1.2 |
| La liga | 5.027 | 5.755 | 12.65 % | 1.28 ± 0.08 | 1.4 |
| Serie A | 4.867 | 6.130 | 20.60 % | 1.20 ± 0.00 | 1.2 |
| Bundesliga | 4.449 | 5.172 | 13.99 % | 1.26 ± 0.05 | 1.3 |
| RFPL | 4.517 | 5.194 | 13.03 % | 0.90 ± 0.07 | 0.9 |

Hlavný model prekonáva PPG podľa súhrnnej MAE vo všetkých ligách. Priemer γ je opisný priemer piatich hodnôt, nie exponent aplikovaný na všetky testovacie sezóny. Rozdiely medzi ligami samy osebe nepreukazujú štatistickú významnosť rozdielov exponentov. Párové rozdiely foldov sú podkladom pre Experiment 07.

[Report](experiment_04/report.md) · [Súhrn líg](experiment_04/league_summary.csv) · [Exponenty podľa líg](experiment_04/gamma_by_league.png)

## 8. Experiment 05 – simulácia konečných ligových tabuliek

**Stav:** dokončený. Z existujúcich out-of-fold predikcií Experimentu 04 vznikajú deterministické tabuľky bez nového ladenia parametrov. `standings.csv` obsahuje 8 460 riadkov pre deväť modelov, päť líg a desať sezón. Priečinok `tables/` obsahuje 50 Markdown tabuliek pre hlavný model a PPG.

Poradie sa určuje podľa nezaokrúhlených bodov, pri rovnosti sa používa priemerné poradie. Abecedné zoradenie pri rovnosti je iba prezentačné. Spearmanovo rho je Pearsonova korelácia priemerných poradí. Top-4 a Bottom-3 používajú prienik delený veľkosťou väčšej množiny. Úspešnosť jednoznačného majstra sa hodnotí iba pri jednoznačnom prvom mieste v oboch tabuľkách; počet hodnotených sezón sa preto môže medzi modelmi líšiť.

| Liga | MAE poradia xG | MAE poradia PPG | Spearman xG | Spearman PPG | Top-4 xG | Top-4 PPG |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EPL | 1.790 | 1.980 | 0.905 | 0.887 | 88.0 % | 86.5 % |
| La liga | 1.840 | 1.975 | 0.899 | 0.884 | 90.0 % | 88.5 % |
| Serie A | 1.660 | 1.770 | 0.920 | 0.908 | 78.0 % | 71.2 % |
| Bundesliga | 1.722 | 1.650 | 0.898 | 0.885 | 83.0 % | 75.0 % |
| RFPL | 1.712 | 1.688 | 0.856 | 0.867 | 82.0 % | 78.5 % |

Nižšia chyba bodov nezaručuje nižšiu chybu poradia: hlavný model vyhráva podľa MAE poradia iba v troch ligách. Lepšie Top-4 prekrytie dosahuje vo všetkých piatich pri súhrnnej CV; nie je to tvrdenie o každej jednotlivej sezóne ani o chronologickom folde.

### Ukážka EPL 2023/24 (chronologický fold)

| Tím | Predikované body | Skutočné body | Predikované poradie | Skutočné poradie |
| --- | ---: | ---: | ---: | ---: |
| Manchester City | 78.46 | 91 | 1 | 1 |
| Arsenal | 77.47 | 89 | 2 | 2 |
| Liverpool | 75.95 | 82 | 3 | 3 |
| Aston Villa | 69.75 | 68 | 4 | 4 |
| Tottenham | 62.46 | 66 | 5 | 5 |

Model správne určil prvých päť miest podľa bodov zo zápasov, napriek podhodnoteniu bodov viacerých tímov. Úplná tabuľka: [EPL 2023/24](experiment_05/tables/EPL_2023.md).

Nejde o Monte Carlo simuláciu zápasov, oficiálnu ligovú tabuľku po sankciách ani odhad pravdepodobnosti zostupu. Ide o zostavenie očakávaného poradia z predikovaných bodov, ako bolo požadované v tejto etape práce.

[Report](experiment_05/report.md) · [Všetky tabuľky](experiment_05/tables/) · [Graf poradia](experiment_05/epl_2023_rank_comparison.png)

## 9. Experiment 06 – exponent podľa fázy sezóny a shrinkage

**Stav:** dokončený. Motiváciou je článok Chen, J., Li, T. (2016), *The Shrinkage of the Pythagorean exponents*, Journal of Sports Analytics 2, 37–48 ([DOI](https://doi.org/10.3233/JSA-160017)). Autori v NBA skúmali nižší predikčný exponent oproti opisnému fitu, najmä na začiatku sezóny. Futbalový experiment adaptuje túto myšlienku, ale nepreberá basketbalové hodnoty ani ich regresnú metodiku.

Pre každú ligu, fold, štyri varianty a fázu 25/50/75 % sa γ optimalizuje minimalizáciou tréningovej MAE konečných bodov. Porovnáva sa fázový exponent (`phase_*`), polsezónny exponent (`half_*`), exponent celosezónneho opisného fitu aplikovaný na predikciu (`fit_*`), pevný exponent (`fixed_*`) a PPG. Celosezónny fit používa iba tréningové sezóny. Shrinkage sa počíta v každom folde ako γ_pred / γ_fit; súhrn je priemer týchto pomerov.

| Liga | γ 25 % | γ 50 % | γ 75 % | γ fit | Shrinkage 25 % | Shrinkage 50 % | Shrinkage 75 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EPL | 1.04 | 1.32 | 1.42 | 1.50 | 0.693 | 0.880 | 0.947 |
| La liga | 1.00 | 1.28 | 1.18 | 1.60 | 0.625 | 0.800 | 0.737 |
| Serie A | 1.06 | 1.20 | 0.98 | 1.52 | 0.698 | 0.790 | 0.644 |
| Bundesliga | 0.98 | 1.26 | 1.06 | 1.46 | 0.670 | 0.863 | 0.727 |
| RFPL | 0.74 | 0.90 | 1.30 | 1.38 | 0.538 | 0.654 | 0.944 |

Hodnoty pre xG s korekciou remíz sú priemery z piatich foldov. Pri 25 % je priemerný exponent nižší ako pri 50 % vo všetkých ligách. Trend do 75 % však nie je univerzálne rastúci. Ani hodnota shrinkage pod 1 nie je v modeli vynútená.

| Liga | MAE fázového γ pri 25 % | MAE polsezónneho γ pri 25 % | MAE PPG pri 25 % |
| --- | ---: | ---: | ---: |
| EPL | 7.767 | 8.031 | 9.855 |
| La liga | 7.254 | 7.524 | 9.328 |
| Serie A | 6.942 | 6.990 | 9.682 |
| Bundesliga | 6.856 | 6.917 | 9.935 |
| RFPL | 6.174 | 6.204 | 9.423 |

Pri súhrnnej CV je fázový exponent na začiatku sezóny presnejší vo všetkých ligách, ale v chronologickom folde len v La lige a Serie A. Pri 50 % sú fázový a polsezónny exponent identické. Pri 75 % sú výsledky zmiešané. V Experimente 07 sa štatistická významnosť fázového zlepšenia nepotvrdila.

Pri porovnaní fáz treba rozlišovať MAE konečných bodov a MAE budúceho PPG. Napríklad v EPL MAE konečných bodov klesá z 7.767 pri 25 % na 3.608 pri 75 %, ale MAE budúceho PPG rastie z 0.277 na 0.401. Kratší zostávajúci horizont teda sám o sebe môže znížiť absolútnu chybu bodov.

[Report](experiment_06/report.md) · [Exponenty](experiment_06/gamma_by_phase.png) · [Shrinkage faktor](experiment_06/shrinkage_by_phase.png)

## 10. Experiment 07 – štatistické porovnanie a intervaly spoľahlivosti

**Stav:** dokončený. Predikcie sa párujú podľa tímu, sezóny a foldu; rozdiel kandidát mínus referencia sa najprv agreguje na sezónu a potom na fold. Záporný rozdiel znamená nižšiu chybu kandidáta. Nezávislosť jednotlivých tímových pozorovaní sa nepredpokladá.

Používa sa približný obojstranný párový t-test s korekciou Nadeau–Bengio pre prekrývajúce sa tréningové množiny (SE = SD rozdielov × sqrt(1/5 + 2/8), df = 4). P-hodnoty sa korigujú Holmovou metódou v každej rodine piatich líg a doplnkovo cez všetkých 25 porovnaní. Uvedené 95 % intervaly rozdielov sú individuálne, nie simultánne. Sign-flip test je iba doplnková citlivostná analýza; predpoklad nezávislosti a symetrie foldov nie je zaručený.

### Hlavné porovnanie: optimalizované xG + remízy vs. PPG

| Liga | Δ MAE | Individuálny 95 % interval | p | Holm p (rodina) |
| --- | ---: | --- | ---: | ---: |
| EPL | -1.088 | [-2.130; -0.045] | 0.0443 | 0.1770 |
| La liga | -0.728 | [-1.921; 0.465] | 0.1653 | 0.4570 |
| Serie A | -1.263 | [-3.249; 0.724] | 0.1523 | 0.4570 |
| Bundesliga | -0.724 | [-1.910; 0.463] | 0.1656 | 0.4570 |
| RFPL | -0.677 | [-1.069; -0.285] | 0.0087 | 0.0435 |

Pri α = 0.05 je v hlavnej rodine významný iba RFPL. Pri porovnaní s pevným γ = 2 (rovnaký xG model s korekciou) je významná Serie A, Holm p = 0.001188. Po korekcii naprieč všetkými 25 porovnaniami zostáva iba Serie A, Holm p = 0.005939. Pri poradí a fázových porovnaniach nevyšli významné výsledky. Nepreukázanie významnosti nie je dôkaz rovnosti modelov. Ide o prieskumnú inferenciu, nie presný test časovo závislých sezón.

### Bootstrap exponentu

Na celej vzorke desiatich sezón v každej lige sa vykoná 2 000 bootstrap opakovaní celých sezón s opakovaním. V každej replikácii sa opätovne kalibruje podiel remíz a exponent; rovnaké vzorky naprieč fázami umožňujú odhadnúť interval shrinkage. Uvádza sa 80 kombinácií kalibrácie (päť líg × štyri varianty × tri fázy a opisný fit), spolu 160 000 bootstrap odhadov.

| Liga | γ na celej vzorke, 50 % | Približný 95 % bootstrap interval γ | Shrinkage | Interval shrinkage |
| --- | ---: | --- | ---: | --- |
| EPL | 1.30 | [1.20; 1.50] | 0.867 | [0.800; 1.000] |
| La liga | 1.30 | [0.90; 1.60] | 0.812 | [0.562; 1.000] |
| Serie A | 1.20 | [1.10; 1.30] | 0.800 | [0.733; 0.867] |
| Bundesliga | 1.20 | [1.10; 1.30] | 0.800 | [0.750; 0.929] |
| RFPL | 0.90 | [0.70; 1.10] | 0.643 | [0.500; 0.846] |

Hodnoty patria xG modelu s korekciou remíz; nejde o priemery exponentov z validačných foldov. Intervaly sú empirické percentily, podmienené malou vzorkou, predpokladom zameniteľnosti sezón a diskrétnou mriežkou. Nevyjadrujú interval budúcich bodov a nezaručujú nominálne 95 % pokrytie.

[Report](experiment_07/report.md) · [Testy](experiment_07/statistical_tests.csv) · [Bootstrap intervaly](experiment_07/gamma_bootstrap_intervals.csv)

## 11. Experiment 08 – alternatívna validácia a citlivostná analýza

**Stav:** dokončený. Porovnávajú sa štyri kombinácie: 5-fold a 2-fold, každá so štandardnou mriežkou 0.5–3.0 a širšou 0.1–3.0 (krok 0.1). Fázy a opisný fit sú rovnaké ako v Experimente 06. Pri numerickej zhode MAE do 10⁻¹² vyhráva menší exponent.

| Schéma | Tréning | Test | Časová interpretácia |
| --- | --- | --- | --- |
| 2-fold, fold 1 | 2019/20–2023/24 | 2014/15–2018/19 | Retrospektívna |
| 2-fold, fold 2 | 2014/15–2018/19 | 2019/20–2023/24 | Chronologická |
| 5-fold, fold 5 | 2014/15–2021/22 | 2022/23–2023/24 | Chronologická |

V každej schéme je každá sezóna testovaná raz. Tréningová množina sa mení veľkosťou aj zložením, preto rozdiely nemožno pripísať len počtu foldov.

| Liga | MAE 5-fold | MAE 2-fold | MAE PPG | Zlepšenie 2-fold |
| --- | ---: | ---: | ---: | ---: |
| EPL | 4.952 | 5.009 | 6.040 | 17.07 % |
| La liga | 5.027 | 5.054 | 5.755 | 12.18 % |
| Serie A | 4.867 | 4.888 | 6.130 | 20.26 % |
| Bundesliga | 4.449 | 4.438 | 5.172 | 14.19 % |
| RFPL | 4.517 | 4.501 | 5.194 | 13.33 % |

Pre hlavný xG model s korekciou remíz v polovici sezóny pretrváva nižšia MAE než PPG vo všetkých ligách aj pri alternatívnej validácii. Na rovnakých chronologických testovacích sezónach 2022/23–2023/24 sú výsledky 5-fold a 2-fold tiež veľmi podobné (pozri [common_chronological_metrics.csv](experiment_08/common_chronological_metrics.csv)). Nejde o nový nezávislý test.

### Citlivosť mriežky

Širšia mriežka nezmenila žiadne z 400 optím pri 5-fold ani zo 160 optím pri 2-fold. Pri bootstrape sa však niektoré optimá dostali pod pôvodnú hranicu γ = 0.5. Pri gólových modeloch RFPL vo fáze 25 % klesla dolná hranica 95 % intervalov z 0.5 na 0.4 (horná zostala 0.6), pričom odhady pod 0.5 tvorili približne 32.1 % bez korekcie a 24.6 % s korekciou remíz.

Bootstrap používa rovnaké prevzorkované sezóny ako Experiment 07, aby sa dal izolovať vplyv zmeny mriežky. Výsledok podporuje robustnosť predikcií voči skúmanému rozšíreniu rozsahu, ale upozorňuje na citlivosť intervalov pri hraničných optimách. Dva foldy nestačia na nový spoľahlivý test štatistickej významnosti; Experiment 08 preto neuvádza nové p-hodnoty.

[Report](experiment_08/report.md) · [Porovnanie CV](experiment_08/cv_comparison.png) · [Citlivosť bootstrapu](experiment_08/bootstrap_grid_sensitivity.png)

## 12. Implementácia, reprodukcia a overenie

| Modul | Účel |
| --- | --- |
| `understat_dataset.py` | Validácia a párovanie tímových zápasov, výber úplných sezón |
| `pythagorean.py` | Výpočet Pytagorovho podielu |
| `forecast.py` | Predikcia z prvých k zápasov tímu |
| `experiment.py`, `pilot.py` | Experiment 01 a audit dát |
| `experiment_02.py`, `experiment_02_reporting.py` | Korekcia remíz, reportovanie |
| `experiment_03.py` | 5-fold optimalizácia exponentu a poradia |
| `experiment_04.py` | Audit a samostatná validácia líg |
| `experiment_05.py` | Konečné tabuľky a metriky poradia |
| `experiment_06.py` | Fázové exponenty, opisný fit a shrinkage |
| `experiment_07.py` | Párové testy, korekcie a bootstrap |
| `experiment_08.py` | Alternatívna CV a širšia mriežka |

Moduly sú v `src/football_analysis/`, automatizované testy v `tests/`. Testovanie pokrýva dátové kontroly, predikčné výpočty, oddelenie tréningových a testovacích sezón, spracovanie rovnosti bodov, výber parametrov a štatistické výpočty.

V repozitári sú dostupné výsledkové súbory všetkých ôsmich experimentov. Po Experimente 04 bol doložený lokálny úspešný beh 76 testov; finálny výpis celej sady po Experimente 08 nie je súčasťou výsledkových reportov. Pri tomto dokumentačnom prehľade neboli testy znovu spustené. GitHub nemá evidované spustenia GitHub Actions, preto sa úspech finálnej testovacej sady nemá odvodzovať len z commitu.

Reprodukcia z koreňa projektu (vo virtuálnom prostredí, s lokálnymi dátami):

```powershell
python -m pip install -e ".[dev,analysis]"
python -m pytest -v
python -m football_analysis.pilot data/raw/Understat-data.zip
python -m football_analysis.experiment_02
python -m football_analysis.experiment_03
python -m football_analysis.experiment_04
python -m football_analysis.experiment_05
python -m football_analysis.experiment_06
python -m football_analysis.experiment_07
python -m football_analysis.experiment_08
```

Predpokladaný raw CSV je `data/raw/understat/game_stats.csv`. Experiment 05 používa predikcie Experimentu 04, Experiment 07 potrebuje výsledky 04–06 a raw CSV, Experiment 08 potrebuje výsledky 06–07 a raw CSV. Metadáta obsahujú parametre, kontrolné hashe a podľa experimentu verzie knižníc, náhodný seed či hashe závislostí. Pokyny na prípravu dát a štruktúru repozitára sú v [README.md](../README.md) a [data_workflow.md](../data_workflow.md).

## 13. Syntéza výsledkov a metodické obmedzenia

Hlavné zistenia:

1. Pri pevnom exponente bez korekcie xG prekonáva góly, ale v EPL neprekonáva PPG (Experiment 01).
2. Historická korekcia remíz a optimalizácia exponentu znižujú predikčnú chybu na hodnotených vzorkách (Experimenty 02–04).
3. Hlavný optimalizovaný xG model má nižšiu súhrnnú MAE než PPG v každej z piatich líg pri 5-fold aj 2-fold validácii (Experimenty 04 a 08).
4. Lepšia predikcia bodov nezaručuje lepšie poradie. Hlavný model má nižšiu MAE poradia v troch ligách a vyššie Top-4 prekrytie v piatich ligách pri súhrnnej CV (Experiment 05).
5. Nižší priemerný exponent na začiatku sezóny oproti polovici sa pozoruje vo všetkých piatich ligách, no rast do konca sezóny nie je univerzálny. Ide o čiastočnú podporu myšlienky shrinkage, nie o potvrdenie všetkých basketbalových zistení (Experiment 06).
6. Štatistická evidencia je užšia než opisné zlepšenia. Po korekcii cez všetkých 25 porovnaní zostáva významná iba výhoda optimalizovaného oproti pevnému xG exponentu v Serie A (Experiment 07, približný test).
7. Širšia mriežka nezmenila validované optimá, ale zmenila intervaly niektorých gólových modelov RFPL (Experiment 08).

Zásadné obmedzenia:

- Historický export xG mohol byť revidovaný; nie je potvrdené, že všetky hodnoty boli v rovnakej podobe dostupné v čase predikcie.
- Model explicitne nezohľadňuje zostávajúcich súperov, domáce prostredie, zmeny zostáv ani vývoj sily tímov. Korekcia remíz je empirická.
- Predikcia po prvých k zápasoch každého tímu nie je predikcia celej ligy k jedinému dátumu. Tabuľky predstavujú očakávané poradie podľa bodov bez sankcií a oficiálnych tie-breakov.
- Retrospektívna CV umožňuje tréning na sezónach neskorších než testovacie. Ani chronologické podmnožiny už analyzovanej vzorky nepredstavujú nové prospektívne overenie.
- Opakované tímy, spoločné ligové šoky a časová závislosť sezón obmedzujú predpoklady testov a bootstrapu. Päť foldov poskytuje nízku silu testu; výsledky inferencie sú prieskumné.
- Rozdielne dĺžky sezón a predikčné horizonty ovplyvňujú absolútnu MAE; dôležité je porovnanie s rovnakým ligovým PPG a chyba budúceho bodového priemeru.
- Ligue 1 nie je zahrnutá do hlavnej CV. Presná verzia a licenčné podmienky Kaggle exportu ešte vyžadujú potvrdenie. Nezávislé porovnanie s `football-data.co.uk` nebolo vykonané.

## 14. Odporúčané pokračovanie

Hlavné experimentálne požiadavky sú pokryté. Pred ďalším rozširovaním je vhodné:

1. Spustiť finálnu testovaciu sadu a reprodukovať výstupy z čistého pracovného prostredia s pôvodnými dátami; zaznamenať skutočný výsledok testov a verzie závislostí.
2. Pripraviť stručný súhrn výsledkov a vybrané grafy/tabuľky pre konzultanta, najmä porovnanie piatich líg, tabuľku EPL 2023/24, vývoj γ počas sezóny, štatistické testy a citlivostnú analýzu.
3. Spracovať kapitoly bakalárskej práce: teoretické východiská, dataset, metodika, experimenty, výsledky, diskusia, obmedzenia a záver. Overiť bibliografiu, licenciu a zdrojové metadáta datasetu.
4. Až po spätnej väzbe konzultanta rozhodnúť o prípadných ďalších experimentoch (napríklad oficiálne ligové tabuľky, spoločný predikčný dátum, zápasová simulácia alebo nezávislá chronologická vzorka).

Nie je potrebné automaticky zavádzať Experiment 09. Prioritou je zrozumiteľná interpretácia a obhájiteľnosť existujúcich výsledkov.

## Odborné zdroje využité v Experimentoch 06–08

- Chen, J., Li, T. (2016). *The Shrinkage of the Pythagorean exponents*. Journal of Sports Analytics, 2, 37–48. [DOI: 10.3233/JSA-160017](https://doi.org/10.3233/JSA-160017).
- Nadeau, C., Bengio, Y. (2003). *Inference for the Generalization Error*. Machine Learning, 52, 239–281. [DOI: 10.1023/A:1024068626366](https://doi.org/10.1023/A:1024068626366).
