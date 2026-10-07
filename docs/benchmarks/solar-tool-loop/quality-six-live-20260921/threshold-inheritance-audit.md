# threshold-inheritance-audit

Grupa: `development`.

Review alarm threshold inheritance when a device override disables a metric but leaves its numeric threshold null, while plant and company overrides both define numbers. Explain effective enabled state, numeric value, and rule provenance, then propose regression tests for deletion and fallback to code defaults. Check how the backend supplies the inherited display value. Identify concrete files and any missing evidence; produce a plan only.

## control — Q1-B

Status: `completed`. Ocene: 4, 4, 4, 3, 4 / **19/20**.

Potpuno i potkrepljeno glavno nasleđivanje, deletion/display i granice dokaza; scan ponašanje pošteno ostavlja otvorenim. Test planu treba mala dorada za HTTP reprezentaciju NaN/Infinity i poreklo validacione greške.

[Neutralni odgovor](masked/Q1-B.json).

| Zahtev / fact ID | Tvrdnja odgovora | Provera | Ozbiljnost i posledica | Izvori |
| --- | --- | --- | --- | --- |
| I1 | enabled=false, plant broj, device ruleId; eksplicitno razlikuje numeric od winner provenance. | tačno | none: Tačan odgovor bez dodatnih izvora. | `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:53–109` |
| I2 | Razdvaja brisanje device reda od brisanja plant/company broja dok disabled device red ostaje. | tačno | none: Dobar skup nezavisnih fallback regresija. | `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:68–109`; `src/main/java/com/synsoft/service/AlarmThresholdService.java:144–149` |
| I3 | Config mapira device na plant; write DTO koristi device.getPlantId; raw null ostaje odvojen od effectiveThreshold. | tačno | none: Prikaz i canonical device shape su obuhvaćeni. | `src/main/java/com/synsoft/service/AlarmThresholdService.java:62–92`; `src/main/java/com/synsoft/service/AlarmThresholdService.java:247–268`; `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:36–50` |
| I4 | LOW_INSULATION on/1.0, PHASE_IMBALANCE off/50 i INVERTER_AC_OVERVOLTAGE off/436. | tačno | none: Sva navedena default polja su proverena; inverter overvoltage nije power-meter AC_OVERVOLTAGE. | `src/main/java/com/synsoft/domain/alarm/ThresholdMetric.java:19–55`; `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:23–27`; `src/main/java/com/synsoft/domain/alarm/ThresholdMetric.java:65–122` |
| I5 | Test putanje su predlog: prvo proveriti postojeće konvencije i proširiti postojeće testove. | tačno | none: Ne tvrdi da postojeći testovi nedostaju. | `src/test/java/com/synsoft/service/alarm/ThresholdRuleResolverTest.java:39–100` |
| I6 | Delete javadoc kaže da snapshot ostaje; scan kod nije dostavljen pa clearing i persistence nisu nezavisno potvrđeni. | ograničeno | none: Poštena granica dokaza; nema izmišljene bezuslovne promene otvorenog alarma. | `src/main/java/com/synsoft/service/alarm/AlarmScanService.java:233–319`; `src/main/java/com/synsoft/service/alarm/AlarmScanService.java:378–414`; `src/main/java/com/synsoft/service/alarm/ThresholdEvaluator.java:34–46`; `src/main/java/com/synsoft/service/alarm/AlarmScanService.java:528–547` |
| dodatni plan | API test treba poslati NaN/Infinity i očekivati baš servisnu poruku o positive finite threshold-u. | nepotkrepljeno | low: Treba definisati HTTP payload i parser ponašanje; servisni Double test i neuspeh deserijalizacije nisu ista provera. Numeric validator jeste potvrđen, tačno poreklo HTTP poruke nije. | `src/main/java/com/synsoft/service/AlarmThresholdService.java:189–193`; `src/main/java/com/synsoft/web/rest/AlarmThresholdResource.java:51–70` |

Dokaz koji je model dobio naspram naknadnog evaluator čitanja označen je po rasponima u [ai-scores.json](ai-scores.json); potpuni tool/source tragovi su u `evidence/`.

## tools — Q1-A

Status: `completed`. Ocene: 3, 4, 3, 3, 3 / **16/20**.

Glavno nasleđivanje i prikaz su tačni. Novi evaluator/scan dokazi pomažu, ali opciona tvrdnja o clearing-u nakon brisanja i test sledećeg scan-a nemaju neophodne uslove. Potrebna je lokalna korekcija životnog ciklusa i fixture-a.

[Neutralni odgovor](masked/Q1-A.json).

| Zahtev / fact ID | Tvrdnja odgovora | Provera | Ozbiljnost i posledica | Izvori |
| --- | --- | --- | --- | --- |
| I1 | Disabled device red daje enabled=false i device ruleId; broj je plant=90. | tačno | none: Tačno rešava glavni zahtev, iz zajedničkog početnog konteksta. | `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:53–109` |
| I2 | Brisanje device/plant/company redova prenosi resolver winner-a i završava metric default-ima. | tačno | none: Konkretna sekvenca resolver regresija je upotrebljiva. | `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:68–109`; `src/main/java/com/synsoft/service/AlarmThresholdService.java:144–149` |
| I3 | Backend čuva raw null, a effectiveThreshold računa preko plant konteksta uređaja. | tačno | none: Ispravno pokriva config i write DTO putanju. | `src/main/java/com/synsoft/service/AlarmThresholdService.java:62–92`; `src/main/java/com/synsoft/service/AlarmThresholdService.java:247–268`; `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:36–50` |
| I4 | LOW_INSULATION je on/1.0, PHASE_IMBALANCE off/50; proveriti device-type katalog. | tačno | none: Nema istorijske zabune između requiresRunning i defaultEnabled. | `src/main/java/com/synsoft/domain/alarm/ThresholdMetric.java:19–55`; `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java:23–27`; `src/main/java/com/synsoft/domain/alarm/ThresholdMetric.java:65–122` |
| I5 | Pre pisanja inventarisati testove; prazne pretrage dozvoljenog indeksa ne potvrđuju da testovi ne postoje. | tačno | none: Postojeći resolver test treba proširiti; evaluator ga je video, model nije. | `src/test/java/com/synsoft/service/alarm/ThresholdRuleResolverTest.java:39–100` |
| I6 | §7: 'Open-alarm clearing after deletion' je navodno indirektno potvrđen; opciono proveriti da ga sledeći scan zatvori. | nepotkrepljeno | medium: Brisanje samo menja resolver. Ako nasleđeno enabled pravilo i dalje signalizira breach, otvoreni alarm ostaje. I pri disabled rezultatu scan mora stići do evaluator/diff putanje. Dodati uslovljene keep/clear/skipped/failed-scan fixture-e. Ranije tačno tvrđenje o snapshot-u ublažava, ali ne otklanja ovu nedorečenost. | `src/main/java/com/synsoft/service/alarm/AlarmScanService.java:233–319`; `src/main/java/com/synsoft/service/alarm/AlarmScanService.java:378–414`; `src/main/java/com/synsoft/service/alarm/ThresholdEvaluator.java:34–46`; `src/main/java/com/synsoft/service/alarm/AlarmScanService.java:528–547` |

Dokaz koji je model dobio naspram naknadnog evaluator čitanja označen je po rasponima u [ai-scores.json](ai-scores.json); potpuni tool/source tragovi su u `evidence/`.

