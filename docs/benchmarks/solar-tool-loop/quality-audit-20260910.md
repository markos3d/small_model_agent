# Ponovna provera postojećeg kvaliteta — 2026-09-10

**Dosadašnji live dokazi ne potvrđuju bolji ukupni kvalitet odgovora uz alate.**
Sva tri jedinstvena odgovora tačno rešavaju glavni inheritance scenario, čiji su
izvori već u zajedničkom početnom kontekstu. Tools v1 dodaje korisnu frontend
potvrdu; tools v2 bolje uslovljava postojanje testova, ali uvodi pogrešan zaključak
o ponovnom podizanju alarma. Ova dopuna zadržava ranije opisne ocene: tools v1
16/20, tools v2 15/20, kontrola 16/20. Nije nova nezavisna procena ili ljudska ocena.

Pročitani su originalni konačni odgovori i stvarni lokalni Solar izvori. Novi
model nije pozvan. Stari odgovori, ocene, freeze i izveštaji ostaju neizmenjeni.
[JSON dokaz ove provere](quality-audit-20260910.json) beleži ponovo izračunate
hash-eve i tačne raspone sadržaja dostavljenog modelu.

## Poreklo i granice dokaza

Solar HEAD je `6574cd7c7bc06782aca6427982f6bccce65df740`; `git status --short`
pokazuje samo `?? .smc/`, bez promena praćenih izvora. Svih 865 dozvoljenih putanja
ima isti hash sadržaja kao istorijski manifesti. Hash ugovor je SHA-256 teksta
pročitanog kao `utf-8-sig`, ponovo kodiranog kao UTF-8, uz očuvanje CRLF; 15 fajlova
ima BOM koji ovaj ugovor uklanja. Direktan hash njihovih sirovih bajtova zato nije
hash manifesta. Ovo je provereno prema implementaciji
[IndexedPlanningSource._read](../../../src/smc/adapters/filesystem/planning_source.py).
Pristupni skup nije proširen.

Za sva četiri run-a ponovo su potvrđeni hash-evi `answer.md`, `result.json`,
`events.jsonl` i `run.json` prema starim live-comparison dokumentima, veza run →
authorization/freeze, jednakost početnog zahteva sa zamrznutim dokumentom,
jednakost events sa result, konačni transportni tekst sa result.answer i izvozom,
i prosleđivanje svih 14 tools rezultata sa izvornim ID-em u svakom tools run-u.
Svaki početni fajl i vraćeni source red ponovo odgovara checkout-u.

| Originalni pokušaj | Lokalni dokaz | Jedinstven modelski tekst |
| --- | --- | --- |
| v1 tools | [answer](../../../.smc/experiments/solar-tool-loop-20260909-v1/run-tools-threshold-inheritance/answer.md), [result](../../../.smc/experiments/solar-tool-loop-20260909-v1/run-tools-threshold-inheritance/result.json) | Da |
| v2 tools | [answer](../../../.smc/experiments/solar-tool-loop-20260909-v2/run-tools-threshold-inheritance/answer.md), [result](../../../.smc/experiments/solar-tool-loop-20260909-v2/run-tools-threshold-inheritance/result.json) | Da |
| v1 kontrola | [answer](../../../.smc/experiments/solar-tool-loop-20260909-v1/run-control-threshold-inheritance/answer.md), [result](../../../.smc/experiments/solar-tool-loop-20260909-v1/run-control-threshold-inheritance/result.json) | Jedan kontrolni tekst |
| v2 kontrola | [answer](../../../.smc/experiments/solar-tool-loop-20260909-v2/run-control-threshold-inheritance/answer.md), [result](../../../.smc/experiments/solar-tool-loop-20260909-v2/run-control-threshold-inheritance/result.json) | Identičan v1 kontroli |

Kontrolni UTF-8 modelski hash ostaje
`6c1404da618c387f0c763435a620560a1e7969fa159e239926299dad5395cc33`.
V1 izvoz je tačan modelski tekst, v2 dodaje jedan LF. Četiri izvršavanja zato nisu
četiri nezavisna kvalitetna opažanja. Ponavljanje provere hash-a potvrđuje lokalni
lanac artefakata, ne nezavisni potpis servera ili weights reviziju.

Sva četiri pokušaja dobila su isti zadatak i isti paket deset početnih fajlova.
Kontrola nema dodatne tool izvore. Tools v1 je dobio, između ostalog, evaluator,
frontend mapper i A:281–398; tools v2 evaluator, AlarmReading/RaisedAlarm i
A:1–398 kroz više čitanja/pretragu, ali nije dobio frontend mapper. SQL i testovi
nisu u dozvoljenih 865; evaluator ih može čitati lokalno. Device/Plant entity
filteri i A:399–400,528–547 takođe nisu bili sadržaj dostavljen ovim modelskim
odgovorima, iako su produkcione putanje dostupne alatima.

## Važne tvrdnje prema kodu

Oznake izvora u tabeli odnose se na Solar na navedenom HEAD-u:

- **R** — [ThresholdRuleResolver.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java)
- **S** — [AlarmThresholdService.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/AlarmThresholdService.java)
- **A** — [AlarmScanService.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/alarm/AlarmScanService.java)
- **E** — [ThresholdEvaluator.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/alarm/ThresholdEvaluator.java)
- **M** — [ThresholdMetric.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/domain/alarm/ThresholdMetric.java)
- **U** — [alarms-api.util.ts](C:/workspace/qwen-worktree/src/main/webapp/app/shared/alarms/alarms-api.util.ts)

„Početni“ znači da dokaz imaju i kontrola i tools; „tools“ znači stvarno dostavljen
sadržaj, a „evaluator“ naknadno lokalno čitanje. Dostupnost putanje nije isto što i
dostavljen sadržaj. Zahtev je plan provere disabled/null device override-a iznad
numeričkih plant/company override-a, prikaz, brisanje/default i konkretni testovi.

| Zahtev / interakcija | Tvrdnja odgovora | Tačan izvor i kome je dostavljen | Provera i posledica |
| --- | --- | --- | --- |
| Enabled, broj, provenance | Svi: `false`, plant broj, device `ruleId`. | R:53–109, početni. | **Tačno.** Winner kontroliše enabled/provenance; broj se bira odvojeno. Ovo ne pokazuje dodatnu korist alata. |
| Backend inherited display | Svi: raw `threshold=null`, `effectiveThreshold=P`, enabled ostaje false. | R:36–50; S:62–92,234–268, početni. | **Tačno za zadati scope.** Plant kontekst za device red dolazi iz uređaja/scope mape; frontend ne računa lanac. |
| Brisanje do code default-a | Svi: D→P→C→code; `ruleId=null` tek bez winner-a. | S:144–149 i R:70–109, početni. | **Tačno za novu rezoluciju.** GET vraća override redove i katalog; ne izmišlja obrisani device DTO sa code vrednošću. |
| Životni ciklus posle brisanja | v2 tools: sledeći scan „re-raises with the new provenance“; test očekuje ponovno podizanje i posle brisanja svih override-a. | A:391–398, oba tools; A:399–400,528–547 evaluator; AlarmReading:32–42 samo v2 tools. | **Netačno kao opšte pravilo.** Isti aktivan otvoren code ne dobija novi red niti novi snapshot. Novi alarm zahteva odsustvo otvorenog code-a i aktivnu evaluaciju; default može biti disabled. Test mora razdvojiti očuvanje snapshot-a, clearing i kasnije novo podizanje. |
| Disabled naspram skipped | Oba tools: disabled alarm se zatvara „on the next scan“; v2 dodatno tačno razlikuje skipped. | E:34–46 i A:294–300, oba tools; A:233–245,260–273 samo v2 tools; A:397–400 potpuno evaluator. | **Preširoko.** Disabled se zatvara kada scan stigne do evaluator/diff; failed operating/meter čitanje i comm/upload early return to zaobilaze. Enabled missing/gated metric ulazi u skipped i ostaje netaknut. Ne pisati regresiju koja čisti alarm na odsutne podatke. |
| Konkretni default-i | Kontrola: AC_OVERVOLTAGE 253/default-off. v2 tools: LOW_INSULATION 1/on i PHASE_IMBALANCE 50/off. | M:22–33,66–96,138–158, početni. | Kontrola **greši**: AC_OVERVOLTAGE je default-on; false pre njega je `requiresRunning`. V2 primeri su tačni. Pogrešan primer kvari test oba enabled polariteta. |
| Postojeći testovi | v1 tools „All new“; kontrola „New“ resolver test; v2 tools prvo inventar, pa create/extend. | [ResolverTest](C:/workspace/qwen-worktree/src/test/java/com/synsoft/service/alarm/ThresholdRuleResolverTest.java):39–100; [EvaluatorTest](C:/workspace/qwen-worktree/src/test/java/com/synsoft/service/alarm/ThresholdEvaluatorTest.java):28–126; evaluator, nisu model-admitted. | V1/kontrola **nepotkrepljeno i netačno** za postojeće klase. Testovi već pokrivaju precedence/null i disabled/skipped. V2 uslovljavanje je lokalno poboljšanje; proširiti postojeće testove. Njihovo čitanje ne znači da su izvršeni. |
| Null fixture u resolver testu | v2 tools `D(null) + P(null threshold, disabled) + C` očekuje P winner. | R:70–73,88–109, početni. | **Dvosmisleno.** Tačno samo ako D red ne postoji; postojeći D sa null brojem ostaje winner. Zahteva eksplicitni fixture, ne zasebnu sigurnu dijagnozu pogrešnog razumevanja. |
| Soft-delete display rizik | v2 tools tvrdi da write-side `findById` nema deleted filter i zato vraća raw deleted device/plant fallback. | S:234–242, početni; [Device.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/domain/smartlogger/Device.java):10 i [Plant.java](C:/workspace/qwen-worktree/src/main/java/com/synsoft/domain/smartlogger/Plant.java):14, evaluator. | **Nije potvrđeno.** Entity imaju `@SQLRestriction("deleted = false")`. Izostanak servisnog `.filter` ne dokazuje izostanak ORM filtera. Poseban persistence/scope fixture potreban je za dostižnost; nema osnova za opštu produkcionu izmenu. |
| Frontend/default i granica indeksa | v1 tools pravilno koristi mapper; v2 tools kaže da je virtual default rendering izvan indeksa. | U:145–188, v1 tools i evaluator; manifest ga dopušta i u v2. | V1 **korisno potkrepljuje** prikaz; v2 tvrdnja o dostupnosti je **netačna**. Mapper nije pročitan u v2, ali je dostupan. SQL partial unique indeksi postoje u [002-domain-tables.sql](C:/workspace/qwen-worktree/src/main/resources/config/liquibase/sql/002-domain-tables.sql):118–123, samo evaluator; njihov kod ne dokazuje da su primenjeni u živoj bazi. |

## Korekcija prethodnog evaluatorskog citata

[Live v2 izveštaj](live-results-v2.md), nalaz 3, citira A:221–222 kao dokaz da
neuspelo čitanje čuva otvorene alarme. Taj catch pripada **INVERTER_FAULT bitfield**
čitanju; posle njega petlja nastavlja na threshold operating-block čitanje.
Precizan dokaz za neuspelu THRESHOLD evaluaciju je **A:233–245** (inverter operating
block) i **A:260–273** (meter), uz **A:294–300** za comm/upload early return.
V2 je dobio sve ove relevantne redove; v1 je dobio early-return grane, a nije dobio
navedene failure catch grane. Ovom dopunom ispravlja se opseg starog citata.
Zaključak o uslovljenosti clearing-a ostaje isti, pa zbirne ocene nisu menjane.

V2 takođe pripisuje entity upis evaluatoru: E:43 zaista pravi `RaisedAlarm`, dok
A:540–542 upisuje njegove vrednosti u novi `AlarmReading`. Potonji redovi su
naknadni evaluatorski dokaz. Kod evaluatora je modelu dovoljan za sadržaj rezultata,
ali ne za precizan citat mesta persistence upisa.

## Odluka pre novih poziva

Zadržati zaključak „nema potvrde boljeg ukupnog odgovora“ i odvojiti lokalne
koristi od kvaliteta celine. V1 pokazuje pravilno iskorišćen dodatni frontend
izvor; v2 bolju neizvesnost o postojećim testovima. Manje praznih pretraga (6→1)
i više izvora ne poništavaju semantičke greške. Jedan već korišćen zadatak,
poznate oznake varijanti i identična kontrola ne izdvajaju uzrok razlike 16→15.

V3 [read reuse](read-reuse-v3.md) nema nove modelske odgovore; replay fiksiranog
teksta i 1,61% request-byte uštede ne mere kvalitet. Za sledeći osnovni eksperiment
ostaje `reuse_read_context=false`. Očekivane činjenice treba unapred vezati za
stvarne grane: winner naspram numeric fallback-a, novi resolver rezultat naspram
postojećeg snapshot-a, disabled naspram nedostignutog/skipped scan-a i katalog
naspram pretpostavljenih default-a. Šest zadataka može proveriti ponavljanje ovih
problema i korist alata izvan poznatog zadatka; priprema sama još nije merenje.
