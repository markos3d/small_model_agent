# threshold-write-failure-state

Grupa: `previous_pilot`.

Plan explicit failure feedback for alarm threshold edits in the Angular SignalStore. Preserve reloading server truth after both successful and failed writes, and keep unavailable data distinct from an empty thresholds list. Address company changes while requests are in flight and retry behavior. Identify the state, events, view bindings and regression tests to change, following the existing architecture. Cite concrete repository symbols, mark uncertainties, and do not implement the change.

## control — Q3-A

Status: `completed`. Ocene: 2, 2, 3, 2, 1 / **10/20**.

Tačno prati postojeći store, reload i VM granice, ali plan rešava samo stale failure. Void success i dalje briše grešku druge kompanije/operacije. Retry ponavlja mutacije bez razdvajanja nepoznatog ishoda, a pending/operation correlation nedostaju.

[Neutralni odgovor](masked/Q3-A.json).

| Zahtev / fact ID | Tvrdnja odgovora | Provera | Ozbiljnost i posledica | Izvori |
| --- | --- | --- | --- | --- |
| W1 | Generation proverava samo thresholdWriteFailed; success ostaje void i bezuslovno briše thresholdWriteError. | netačno | high: Ako A uspe kasno dok B ima novu grešku, A success briše B feedback. Isto važi za dve paralelne operacije u istoj kompaniji. Potrebni su company/epoch i operation ID za oba ishoda i pravilo lifetime-a. | `src/main/webapp/app/entities/alarms/store/alarms.store.ts:452–460`; `src/main/webapp/app/entities/alarms/store/alarms.events.ts:59–72` |
| W2 | loadThresholds$ ostaje na oba write ishoda sa switchMap; mutation mergeMap ostaje. | tačno | none: Ne gubi reload server truth-a i ne tvrdi da read switchMap otkazuje writes; ostaje potreba da se late company ishodi pravilno korelišu. | `src/main/webapp/app/entities/alarms/store/alarms.store.ts:552–640` |
| W3 | Poseban writeError opstaje posle uspešnog reloada; neuspešan read zadržava thresholds=null umesto []. | tačno | none: Dobar deo plana: neuspešna izmena se ne skriva iza uspešnog read-a i unavailable nije empty. | `src/main/webapp/app/entities/alarms/store/alarms.store.ts:431–436`; `src/main/webapp/app/entities/alarms/store/alarms.store.ts:552–568` |
| W4 | Feedback ide kroz thresholdsVm, presentational child outputs i shell dispatch; model/i18n/test detalji su označeni kao nedostavljeni. | tačno | none: Arhitekturne granice odgovaraju postojećem kodu i početnom kontekstu. | `src/main/webapp/app/entities/alarms/model/alarms-page.model.ts:78–93`; `src/main/webapp/app/entities/alarms/components/alarms-thresholds/alarms-thresholds.component.ts:118–125`; `src/main/webapp/app/entities/alarms/alarms.component.html:45–55` |
| W5 | Retry čuva i ponavlja sva četiri write intent-a preko istih shared funkcija. | nepotkrepljeno | high: Ne razdvaja read retry od mutacije sa nepoznatim commit ishodom. Posle izgubljenog uspešnog odgovora i reload-a, ponovno toggled čita novi row i može vratiti prethodno stanje; create može duplirati ili pasti na uniqueness. Potrebni su reconciliation i eksplicitna namera/bezbednost replay-a, ne generički Retry. | `src/main/webapp/app/entities/alarms/store/alarms.store.spec.ts:150–220`; `src/main/webapp/app/entities/alarms/store/alarms.store.ts:570–640` |
| W1, W5 | Predložena su error+generation polja, ali nema pending stanja niti testa reverse completion-a dve write operacije. | izostavljeno | medium: Ne može pouzdano definisati koji zahtevi traju, šta dugme Retry radi tokom zahteva i kome završni feedback pripada. | `src/main/webapp/app/entities/alarms/store/alarms.store.ts:452–460`; `src/main/webapp/app/entities/alarms/store/alarms.events.ts:59–72`; `src/main/webapp/app/entities/alarms/store/alarms.store.spec.ts:150–220`; `src/main/webapp/app/entities/alarms/store/alarms.store.ts:570–640` |

Dokaz koji je model dobio naspram naknadnog evaluator čitanja označen je po rasponima u [ai-scores.json](ai-scores.json); potpuni tool/source tragovi su u `evidence/`.

## tools — Q3-B

Status: `total_call_limit`. Ocene: —.

Nema konačnog odgovora. Posle šest modelskih koraka i 20 tool poziva runner je prekinuo batch zbog total_call_limit. Sačuvane su sve pretrage i poslednja dva neprosleđena rezultata; nema zamenskog pokušaja ni ocenjivanja privatnog rezonovanja.

[Neutralni odgovor](masked/Q3-B.json).

