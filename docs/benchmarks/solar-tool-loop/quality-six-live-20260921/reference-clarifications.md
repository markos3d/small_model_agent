# Dopuna granica source zaključaka — 2026-09-22

Originalni expected-facts i protokol ostaju neizmenjeni. Ova dopuna ne menja
payload, ocene starih v1/v2 odgovora ili kriterijume na osnovu željene varijante.
Precizira šta sam kod dokazuje, a šta bi zahtevalo dodatni test.

## Weather: closed-row zaštita i obuhvat skip-set-a

`weather-freeze` opisuje postojeću granu: backfill učitava `alreadyIssued`,
pa closed forecast piše samo za slot koji nije u tom skupu. To nije univerzalni
dokaz da nijedan raniji closed red ne može biti promenjen u svim vremenskim i
konkurentnim scenarijima.

`WeatherFetchService.java:147–168` učitava slotove samo iz lokalnog `[from,to)`
raspona; petlja proverava gornju granicu, ali nema odgovarajući lower-bound
filter. `ExpectedGenerationRepository.java:130–137` potvrđuje ograničen lookup,
a `OpenMeteoClient.java:78–96` traži provider dane u UTC. Za uzorak pre lokalnog
from, odsustvo iz skip-set-a ne dokazuje odsustvo već upisanog reda.

To je ograničenje dokaza i kandidat za boundary test, ne tvrdnja da je u ovom
merenju demonstrirano prepisivanje istorije. Solar nije izvršavan. Isto tako,
iz source grane se ne zaključuje samostalno o svim konkurentnim transakcijama.
Izraz odgovora „overlapping re-runs“ može značiti preklopljene vremenske prozore;
nije automatski ocenjivan kao tvrdnja o simultanim pozivima.

## Route: runtime efekti naspram DB transakcije

`route-failures` tačno upozorava da DB transakcija sama ne kompenzuje Camel
start/stop/remove. Iz toga ne sledi da su međukoraci baze sigurno commit-ovani.

`RouteControlService` i `SchedulerService` nose `@Transactional`.
`RouteControlService.java:130–188` propagira neuspeh route addition-a kao
`IllegalStateException`, a `:83–101` tako postupa i pri reschedule failure-u.
Bezuslovna tvrdnja da scheduler row ili novi cron ostaju u bazi traži dokaz o
transaction granici. Ovaj audit nije izvršio Spring/Camel rollback test, pa
ne proglašava ni svaki mogući DB/runtime ishod nezavisno potvrđenim.
