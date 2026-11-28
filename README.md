# BP – Štatistická analýza futbalových dát

Bakalárska práca zameraná na využitie Pytagorovho očakávania pri predikcii konečného počtu bodov a umiestnenia futbalových tímov. Projekt porovnáva modely založené na strelených a inkasovaných góloch, očakávaných góloch (expected goals, xG) a referenčný model založený na bodovom priemere (points per game, PPG).

## Aktuálny stav

**Experimenty 01–08 sú implementované a ich výsledky sú uložené v repozitári.** Analýza bola postupne rozšírená z Premier League na päť futbalových líg, predikciu konečných tabuliek, optimalizáciu exponentu podľa fázy sezóny, štatistické vyhodnotenie a kontrolu robustnosti výsledkov.

| Experiment | Zameranie | Rozsah |
| --- | --- | --- |
| [01 – Pevný exponent](reports/experiment_01/report.md) | Góly a xG pri γ = 2, porovnanie s PPG | EPL, 10 sezón |
| [02 – Korekcia remíz](reports/experiment_02/report.md) | Historický podiel remíz pri γ = 2 | EPL, 9 testovaných sezón |
| [03 – Optimalizácia exponentu](reports/experiment_03/report.md) | 5-násobná validácia po celých sezónach (8 + 2) | EPL, 10 sezón |
| [04 – Porovnanie líg](reports/experiment_04/report.md) | Samostatná optimalizácia γ v každej lige | 5 líg, 50 ligových sezón |
| [05 – Konečné ligové tabuľky](reports/experiment_05/report.md) | Porovnanie predikovaného a skutočného poradia | 5 líg, 50 ligových sezón |
| [06 – Exponent podľa fázy sezóny](reports/experiment_06/report.md) | Fázy 25/50/75 %, shrinkage faktor | 5 líg, 3 fázy |
| [07 – Štatistické vyhodnotenie](reports/experiment_07/report.md) | Párové testy, Holmova korekcia, bootstrap intervaly | 25 porovnaní, 80 kombinácií kalibrácie |
| [08 – Robustnosť výsledkov](reports/experiment_08/report.md) | 2-fold vs. 5-fold, citlivosť na rozsah γ | 5 líg, 2 validačné schémy, 2 mriežky |

Podrobný stav projektu a splnenie úloh: [project_review.md](reports/project_review.md).

## Dáta a rozsah analýzy

Hlavným zdrojom je [Understat dataset na Kaggle](https://www.kaggle.com/datasets/codytipton/understat-data). Pôvodný archív obsahuje `game_stats.csv`, `player_stats.csv` a `understat.db`. Na výpočty sa používa predovšetkým `game_stats.csv`, v ktorom každý riadok predstavuje pohľad jedného tímu na zápas.

Adaptér `understat_dataset.py` validuje tímové záznamy, páruje domáce a hosťujúce pohľady na zápas a overuje úplnosť rozpisu doma/vonku. Pre Experimenty 04–08 bolo vybraných desať úplných sezón 2014/15–2023/24 v každej z piatich líg.

| Liga (identifikátor v datasete) | Tímy | Zápasy na tím | Hranica 25 % | Hranica 50 % | Hranica 75 % |
| --- | ---: | ---: | ---: | ---: | ---: |
| EPL | 20 | 38 | 10 | 19 | 29 |
| La liga | 20 | 38 | 10 | 19 | 29 |
| Serie A | 20 | 38 | 10 | 19 | 29 |
| Bundesliga | 18 | 34 | 9 | 17 | 26 |
| RFPL | 16 | 30 | 8 | 15 | 23 |

Hranice fáz sú zaokrúhlené na najbližší celý počet zápasov, polovice nahor. Spolu ide o 940 tímových sezón. Ligue 1 je súčasťou auditu, ale nie hlavného porovnania: v exporte má iba deväť úplných sezón, ročník 2019/20 nebol dokončený a v sezóne 2023/24 sa počet tímov zmenil z 20 na 18. Neúplný ročník 2024/25 sa nehodnotí.

Dokumentácia dát: [dátový slovník](data_dictionary.md), [pracovný postup](data_workflow.md), [analýza datasetu](reports/understat_dataset.md) a [audit líg](reports/experiment_04/league_audit.csv).

Pôvodné a spracované dáta zostávajú lokálne v `data/`; Git ich ignoruje. `football-data.co.uk` je voliteľný kontrolný zdroj, ktorý zatiaľ nebol využitý na nezávislé porovnanie výsledkov. Licenčné podmienky a presná verzia použitého Kaggle exportu zostávajú neoverené.

## Metodika

Pytagorov očakávaný podiel vychádza z pomeru strelených a inkasovaných gólov:

```text
PE = GF^γ / (GF^γ + GA^γ)
```

Pre xG variant sa `GF` a `GA` nahradia hodnotami `xGF` a `xGA`. Exponent `γ` riadi citlivosť modelu na pomer týchto vstupov.

Predikcia konečného počtu bodov:

```text
P_original = P_observed + 3 × (N − k) × PE
P_draw     = P_observed + (3 − d) × (N − k) × PE
P_PPG      = N × P_observed / k
```

- `N`: počet zápasov tímu v sezóne; `k`: počet už odohraných zápasov.
- `P_observed`: už získané body; `d`: podiel remíz z povolených kalibračných sezón.
- `γ`: pevný exponent 2 alebo exponent vybraný minimalizáciou tréningovej MAE.

Faktor `3 − d` je empirická ligová korekcia priemerného počtu bodov rozdelených v zápase, nie samostatný pravdepodobnostný model výhier a remíz. Predikčným cieľom sú body zo zápasov (3W + D), bez administratívnych odpočtov. Vstupy pochádzajú z prvých `k` chronologických zápasov každého tímu, nie zo spoločného kalendárneho dátumu.

### Validácia

- Experiment 01 používa pevný exponent; Experiment 02 odhaduje remízy výhradne z predchádzajúcich ukončených sezón.
- Experimenty 03, 04 a 06 používajú 5-fold CV po celých sezónach (8 tréningových + 2 testovacie); každý ročník je testovaný práve raz. Exponent a podiel remíz sa kalibrujú iba na tréningovej množine daného foldu.
- Experiment 08 pridáva 2-fold CV (5 + 5) a porovnáva mriežky γ = 0.5–3.0 a 0.1–3.0, obe s krokom 0.1.
- Prvé štyri foldy 5-fold CV a prvý fold 2-fold CV sú retrospektívne. Chronologický je posledný fold každej schémy; ich spoločné testovacie obdobie 2022/23–2023/24 sa porovnáva aj osobitne.

Metriky zahŕňajú MAE, RMSE, bias (predikcia mínus skutočnosť), MAE poradia, Spearmanovu koreláciu, symetrické Top-4/Bottom-3 prekrytie a ďalšie metriky umiestnenia. V rôznych fázach sezóny sa hodnotí aj MAE bodového priemeru zostávajúcich zápasov.

## Hlavné výsledky

### Experimenty 01–03: od pevného k optimalizovanému exponentu

| Experiment | Model | MAE (body) | RMSE (body) |
| --- | --- | ---: | ---: |
| 01 | Góly, γ = 2 | 7.365 | 9.338 |
| 01 | xG, γ = 2 | 6.040 | 7.738 |
| 01 | PPG | 6.040 | 7.537 |
| 02 | xG + remízy, γ = 2 | 5.454 | 7.113 |
| 02 | PPG | 5.983 | 7.470 |
| 03 | Optimalizované xG + remízy | 4.952 | 6.210 |
| 03 | PPG | 6.040 | 7.537 |

Experiment 02 používa iba 180 testovaných tímových sezón (2015/16–2023/24), kým Experimenty 01 a 03 používajú 200 (2014/15–2023/24). Výsledky treba porovnávať predovšetkým s referenciou na rovnakej vzorke.

### Experimenty 04 a 08: medziligové porovnanie a robustnosť

Hlavný model `tuned_xg_draw` sa porovnáva s PPG v polovici sezóny. Nižšia MAE znamená presnejšiu predikciu.

| Liga | MAE 5-fold | MAE PPG | Zlepšenie 5-fold | MAE 2-fold | Zlepšenie 2-fold |
| --- | ---: | ---: | ---: | ---: | ---: |
| EPL | 4.952 | 6.040 | 18.01 % | 5.009 | 17.07 % |
| La liga | 5.027 | 5.755 | 12.65 % | 5.054 | 12.18 % |
| Serie A | 4.867 | 6.130 | 20.60 % | 4.888 | 20.26 % |
| Bundesliga | 4.449 | 5.172 | 13.99 % | 4.438 | 14.19 % |
| RFPL | 4.517 | 5.194 | 13.03 % | 4.501 | 13.33 % |

Optimalizované xG s korekciou remíz má nižšiu súhrnnú MAE než PPG vo všetkých piatich ligách pri oboch validačných schémach. Ide o opisný výsledok; štatistická evidencia sa posudzuje samostatne v Experimente 07. Rozšírenie mriežky nezmenilo ani jedno z 560 validovaných optím, ale rozšírilo niektoré bootstrap intervaly gólových modelov RFPL na začiatku sezóny.

[Porovnanie líg](reports/experiment_04/mae_by_league.png) · [Porovnanie validácií](reports/experiment_08/cv_comparison.png) · [Citlivosť bootstrapu](reports/experiment_08/bootstrap_grid_sensitivity.png)

### Experiment 05: konečné ligové tabuľky

| Liga | MAE poradia xG + remízy | MAE poradia PPG | Top-4 xG + remízy | Top-4 PPG |
| --- | ---: | ---: | ---: | ---: |
| EPL | 1.790 | 1.980 | 88.0 % | 86.5 % |
| La liga | 1.840 | 1.975 | 90.0 % | 88.5 % |
| Serie A | 1.660 | 1.770 | 78.0 % | 71.2 % |
| Bundesliga | 1.722 | 1.650 | 83.0 % | 75.0 % |
| RFPL | 1.712 | 1.688 | 82.0 % | 78.5 % |

Hlavný model má nižšiu MAE poradia v troch z piatich líg a lepšie priemerné Top-4 prekrytie vo všetkých piatich. K dispozícii je 50 sezónnych Markdown tabuliek pre hlavný model a PPG, plus CSV pre všetkých deväť modelov. V príklade EPL 2023/24 model správne určil prvých päť umiestnení podľa bodov zo zápasov.

[Ukážka tabuľky EPL 2023/24](reports/experiment_05/tables/EPL_2023.md) · [Graf poradia](reports/experiment_05/epl_2023_rank_comparison.png) · [Všetky tabuľky](reports/experiment_05/tables/)

Tabuľky vznikajú deterministickým zoradením predikovaných bodov, nie simuláciou zostávajúcich zápasov metódou Monte Carlo. Pri rovnosti bodov sa používa priemerné poradie. Top-4/Bottom-3 prekrytie je prienik množín delený veľkosťou väčšej množiny vrátane tímov viazaných na hranici.

### Experiment 06: exponent podľa fázy sezóny

Priemerné optimálne exponenty z piatich foldov pre xG model s korekciou remíz:

| Liga | γ pri 25 % | γ pri 50 % | γ pri 75 % | γ opisného fitu |
| --- | ---: | ---: | ---: | ---: |
| EPL | 1.04 | 1.32 | 1.42 | 1.50 |
| La liga | 1.00 | 1.28 | 1.18 | 1.60 |
| Serie A | 1.06 | 1.20 | 0.98 | 1.52 |
| Bundesliga | 0.98 | 1.26 | 1.06 | 1.46 |
| RFPL | 0.74 | 0.90 | 1.30 | 1.38 |

Vo všetkých ligách je priemerný exponent pri 25 % sezóny nižší než pri 50 %. V EPL a RFPL rastie aj smerom k 75 %, v ostatných ligách nie. Fázový exponent má pri 25 % nižšiu súhrnnú MAE než polsezónny exponent vo všetkých piatich ligách, v chronologickom folde však iba v dvoch.

Shrinkage faktor je pomer `γ_pred / γ_fit`, počítaný v jednotlivých foldoch. Ide o futbalovú adaptáciu myšlienky z článku Chen a Li (2016), nie o priamu reprodukciu basketbalového modelu.

[Exponent podľa fázy](reports/experiment_06/gamma_by_phase.png) · [Shrinkage](reports/experiment_06/shrinkage_by_phase.png) · [Chyba budúceho PPG](reports/experiment_06/remaining_ppg_mae.png)

### Experiment 07: štatistická evidencia a neistota

Párové porovnania používajú približný obojstranný t-test s korekciou Nadeau–Bengio a Holmovu korekciu viacnásobného testovania. Z 25 porovnaní vyšli po korekcii v rámci jednotlivých rodín dva výsledky pod hladinou 0.05: RFPL (optimalizované xG + remízy vs. PPG, p = 0.043515) a Serie A (optimalizované vs. pevné γ = 2 pre xG + remízy, p = 0.001188). Po korekcii cez všetkých 25 porovnaní zostáva iba Serie A (p = 0.005939). Pri poradí a fázovej optimalizácii nebola významnosť preukázaná.

Bootstrap 2 000 opakovaní celých sezón umožňuje odhadnúť neistotu exponentu a shrinkage faktora. Exponenty kalibrované na celej vzorke nie sú priemery exponentov z foldov a neslúžia na nové testovacie predikcie.

[Štatistické testy](reports/experiment_07/statistical_tests.csv) · [Intervaly rozdielov MAE](reports/experiment_07/paired_mae_ci.png) · [Bootstrap intervaly γ](reports/experiment_07/gamma_bootstrap_ci.png)

## Spustenie projektu

Príkazy spúšťaj z koreňového priečinka repozitára. Na Windows v PowerShelli:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,analysis]"
```

Ak už virtuálne prostredie existuje, stačí ho aktivovať. Projekt deklaruje Python >= 3.10; metadáta posledného experimentu uvádzajú Python 3.14.3, pandas 3.1.1 a NumPy 2.5.4.

Priprav pôvodný archív `data/raw/Understat-data.zip` pre Experiment 01 a rozbalený súbor `data/raw/understat/game_stats.csv` pre ďalšie experimenty s raw vstupom. Postup spracovania dát je v [data_workflow.md](data_workflow.md).

```powershell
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

Poradie je dôležité: Experiment 05 potrebuje predikcie Experimentu 04, Experiment 07 potrebuje výstupy 04–06 a pôvodný CSV, Experiment 08 potrebuje výstupy 06–07 a pôvodný CSV. `pytest` spúšťa automatizované testy, nie automaticky všetky plné dátové experimenty. Výstupy a metadáta sa pri opätovnom spustení generujú znova.

## Štruktúra repozitára

```text
data/
  raw/                    Pôvodné lokálne dáta
  interim/                Medzivýsledky
  processed/              Spracované dáta
notebooks/                Priestor na prieskumnú analýzu
reports/
  experiment_01/          Pevný exponent
  experiment_02/          Korekcia remíz
  experiment_03/          5-fold optimalizácia v EPL
  experiment_04/          Porovnanie líg
  experiment_05/          Konečné tabuľky (vrátane tables/)
  experiment_06/          Fázy sezóny a shrinkage
  experiment_07/          Testy významnosti a bootstrap
  experiment_08/          Robustnosť a citlivostná analýza
  project_review.md       Podrobný stav projektu
  understat_dataset.md    Analýza datasetu
src/football_analysis/   Dátové adaptéry, modely a experimenty
tests/                   Automatizované testy
data_dictionary.md       Dátový slovník
data_workflow.md         Postup spracovania dát
pyproject.toml           Konfigurácia projektu
```

## Obmedzenia a ďalší postup

- Historické xG údaje mohli byť spätne revidované. Predikcie neobsahujú silu zostávajúcich súperov, prestupy ani vývoj formy.
- Poradie je založené iba na bodoch zo zápasov, nie na oficiálnych pomocných kritériách či sankciách. Bottom-3 nie je automaticky skutočný zostup.
- Výsledky CV sú prevažne retrospektívne; opakované tímy, časová závislosť sezón a prekrývajúce sa tréningové množiny obmedzujú inferenciu.
- Päť foldov a desať sezón na ligu poskytujú obmedzenú štatistickú silu. Približné testy a bootstrap intervaly treba interpretovať opatrne; intervaly exponentu nie sú intervalmi budúcich bodov.
- 2-fold validácia je citlivostná analýza na rovnakých historických dátach, nie nové nezávislé potvrdenie výsledkov.

Doteraz diskutované experimentálne úlohy sú pokryté Experimentmi 01–08. Ďalšou etapou je syntéza výsledkov pre konzultanta, spracovanie metodiky a diskusie v bakalárskej práci a finálna kontrola reprodukovateľnosti. Prípadné ďalšie rozšírenia závisia od požiadaviek konzultanta.

## Odborné zdroje

- Chen, J., Li, T. (2016). *The Shrinkage of the Pythagorean exponents*. Journal of Sports Analytics, 2, 37–48. [DOI: 10.3233/JSA-160017](https://doi.org/10.3233/JSA-160017).
- Nadeau, C., Bengio, Y. (2003). *Inference for the Generalization Error*. Machine Learning, 52, 239–281. [DOI: 10.1023/A:1024068626366](https://doi.org/10.1023/A:1024068626366).
