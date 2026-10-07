# threshold-write-failure-state

## control

Status: completed. Ocene: {'correctness': 2, 'coverage': 2, 'grounding': 3, 'feasibility': 2, 'risk_awareness': 2}; zbir: 11.

Dobro čuva reload na oba ishoda, null/empty i VM/presentational granice. Međutim, success ostavlja void i tvrdi da je cross-company clearing bezbedan: kasni A success može obrisati B grešku. Nema opId/pending modela, a opciono ponavljanje create nije dovoljno zaštićeno.

[Konačan odgovor](masked/Q3-A.json); [trag i izvori](evidence/05.json).

- **tačno**: Zadržava reload na success/failure, zaseban write error koji read success ne briše, null/empty razliku i postojeći VM/shell binding. 
- **netačno**: Keep thresholdWriteSucceeded void: clearing is safe cross-company. A success nakon prelaska na B može obrisati B failure; computed company guard to ne sprečava. Feedback može lažno izgledati uspešno za novu kompaniju; oba ishoda moraju nositi korelaciju.
- **izostavljeno**: Nema operation-id i pending/success state; concurrent success koji briše raniji failure proglašava prihvatljivim bez korelacije. Obrnuti redosled više operacija gubi važan failure feedback.
- **nedovoljno zaštićeno**: Osnovna politika nema automatski retry, ali opciona retry poslednjeg intent-a nema idempotency/reconciliation zaštitu za ambiguously applied create. Company/row guard sam ne rešava nepoznat serverski ishod.

## tools

Status: completed. Ocene: {'correctness': 3, 'coverage': 2, 'grounding': 3, 'feasibility': 3, 'risk_awareness': 2}; zbir: 13.

Dodatno istraživanje nalazi stvarni toast obrazac i read-only retry, ali toast-only predlog izostavlja zahtevano pending/success/failure stanje i korelaciju operacija. Guard je naveden za failure, ne i optional success. Per-stream exhaustMap ne rešava sve paralelne operacije i može odbaciti akciju nove kompanije.

[Konačan odgovor](masked/Q3-B.json); [trag i izvori](evidence/06.json).

- **tačno**: Čuva reload na oba ishoda, null/empty i presentational izlaz; retry radi samo GET. Toast obrazac zaista postoji u administrator.store.ts. 
- **izostavljeno**: Eksplicitno ne uvodi write state/VM stanje. ToastService.error traje 6000ms; plan ne definiše trajanje/potvrdu greške vezanu za operaciju. Nema trajnog pending/failure modela niti tačnog praćenja više upisa.
- **nedovoljno**: Čuva void ishode i proverava company samo pri failure toast-u; optional success toast nema isti guard. ExhaustMap je odvojen po handleru, pa različite vrste upisa ostaju paralelne. Late success može biti prikazan nad drugom kompanijom; opId i reverse-order testovi nedostaju.
- **nepotkrepljeno**: Navodi MatSnackBar stacks by default bez dokaza iz lokalnog ToastService; servis samo poziva open sa fiksnim trajanjem. Toast konkurentnost mora biti proverena, ne pretpostavljena.

