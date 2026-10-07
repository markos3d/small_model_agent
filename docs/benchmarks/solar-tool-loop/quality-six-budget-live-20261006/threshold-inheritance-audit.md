# threshold-inheritance-audit

## control

Status: completed. Ocene: {'correctness': 3, 'coverage': 4, 'grounding': 3, 'feasibility': 3, 'risk_awareness': 4}; zbir: 17.

Glavno nasleđivanje, nezavisnost enabled/value/provenance i brisanje su tačni. Test za device DTO pogrešno očekuje plantName; GET ga uzima iz null rule.plantId. Predlog je vrlo obiman, ali jasno ograničava neproverenu alarm lifecycle semantiku.

[Konačan odgovor](masked/Q1-B.json); [trag i izvori](evidence/01.json).

- **tačno**: Disabled/null device zadržava enabled=false i device ruleId, broj dolazi iz plant; brisanje i metric defaults imaju zasebne regresije. 
- **netačno**: Test očekuje da device override red ima naziv elektrane. Service koristi plantNames.get(rule.getPlantId()), koji je za kanonski device red null. Takav test bi pogrešno odbacio postojeći DTO ugovor.
- **potkrepljeno ograničenje**: Postojanje testova i scan lifecycle nisu poznati iz početnog konteksta; odgovor predlaže create-or-extend i ne garantuje brisanje aktivnih alarma. 

## tools

Status: completed. Ocene: {'correctness': 3, 'coverage': 4, 'grounding': 2, 'feasibility': 2, 'risk_awareness': 3}; zbir: 14.

Tačno rešava centralni slučaj i dopunjava evaluator ponašanje. Međutim, plan pogrešno traži effectiveThreshold u GET konfiguraciji nakon brisanja svih redova; postoje samo postojeći override redovi. Scan citati su znatno pomereni, uprkos tvrdnji o odstupanju 1–2 reda. Nova imena testova kasnije kvalifikuje obaveznom proverom postojanja.

[Konačan odgovor](masked/Q1-A.json); [trag i izvori](evidence/02.json).

- **tačno**: Razdvaja enabled, broj i ruleId; ispravno prati device-to-plant display i metric defaults. 
- **netačno**: Predloženi service test: delete all → code defaults in effectiveThreshold. getThresholdConfig mapira samo postojeće rules, pa nakon delete-all nema tog DTO reda. Treba odvojiti proveru resolver defaulta od provere prazne liste override redova.
- **delimično potkrepljeno**: Disabled metrika je van active/skipped pa je diff može očistiti, ali tvrdnja ne uslovljava izvršavanje scan/diff koraka. Citira syncDeviceAlarms 345–369, dok je relevantni clearing 397–401. Popraviti citate i ograničiti clearing na uspešno izvršen odgovarajući diff.
- **potkrepljeno ograničenje**: Testove naziva new, ali eksplicitno kaže da production-only indeks ne potvrđuje odsustvo i zahteva proveru pre kreiranja. 

