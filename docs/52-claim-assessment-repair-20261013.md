# Pouzdanija procena tvrdnji — 13. oktobar 2026.

Nastavak dorade rešava neispravne JSON procene i neslaganje između obrazloženja i
ocene. Provera tvrdnji ostaje opciona; ne daje semantičko odobrenje implementacije.

Auditor sada piše kratko obrazloženje pre ocene. Schema zadržava iste članove,
ali ih predstavlja tim redom. Nema heuristike koja automatski menja ocenu na
osnovu pojedinih reči u obrazloženju.

Neispravan ili skraćen odgovor može dobiti **jednu** popravku, uz isti izvorni
kontekst i identitete tvrdnji. Svaki pokušaj posebno čuva poruke, sirovi odgovor,
razlog odbijanja, tokenizovan budžet i stvarnu potrošnju. Ukupna potrošnja oba
pokušaja ulazi u rezultat planiranja. Pre popravke ponovo se proverava caller i
server limit; mrežna greška ne pokreće novu JSON popravku.

Prihvata se samo potpun, strogo validan niz ocena. Duplirani JSON članovi su
odbijeni umesto prihvatanja poslednje vrednosti. Dve neispravne procene, nedostatak
budžeta ili neuspešan zahtev zadržavaju blokiran status i originalni plan.

## Provere

Regresije pokrivaju neispravan JSON, nepotpun niz, duplirane članove, očuvanje
prvog odgovora, istih dokaza i identiteta, zbir tokena i nedovoljni repair budžet.
Konačne pune provere prolaze: **1.989 testova**, 15 Windows preskakanja, lint,
format, strogi tipovi i oba arhitektonska ugovora. Log je
`.smc/claim-repair-check-final-20261013.log`.

U `.smc/experiments/claim-repair-20261013` sačuvani su zahtevi, odgovori, otisci
i tačan izvorni kod merene verzije. Ranije neispravna procena sada je validna u prvom
pokušaju i označava tvrdnju o korišćenju oba formattera u legendi kao nedovoljno
potkrepljenu. Jedno obrazloženje komentara i dalje je nepotpuno, a opis granica
skaliranja ne precizira jednakost; validan JSON ne garantuje tačan tekst.

Stara kalibracija sada daje **8/8** poklapanja, uključujući odbijanje netačnih
95 slotova za dan od 23 sata. Novi skup od četiri tvrdnje o pozitivnom i negativnom
iznosu, nuli i nepotkrepljenom upisu u bazu daje **4/4**. Očekivanja novog skupa
su sačuvana pre modelskog poziva. To su mali dijagnostički skupovi, bez nezavisne
ili blind evaluacije, i nisu dokaz opšte semantičke ispravnosti.

Kompletan CLI tok takođe je izvršen: plan je validan, procena svih osam nalaza
potpuna u prvom pokušaju, a rezultat i sesija su sačuvani. Status ostaje
`blocked_missing_evidence` zbog nepotpunog formatter konteksta. Živi prolazi
nisu zahtevali JSON popravku; njen neuspeh/uspeh i limit provereni su regresijama.
Audit je `.smc/experiments/claim-repair-20261013/final-audit.json`.

Raniji prolazi sa 7/8, neispravnim JSON-om i svim odbijenim pokušajima ostaju
neizmenjeni. Nije izvršena izmena Solar izvora, konfiguracije ili ljudskih ocena.
