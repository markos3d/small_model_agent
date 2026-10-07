# Retrospektivna AI evaluacija jednog live para

Protokol zabeležen 2026-09-09 pre detaljnog čitanja oba konačna odgovora i
dodeljivanja ocena. Evaluator je Codex u ovoj sesiji, sa poznatim oznakama
tools/control i prethodno pročitanim transportnim rezultatima. Ovo nije slepa,
nezavisna ili ljudska evaluacija. Ne poziva se novi model za ocenjivanje.

Preuzima se pet ravnopravnih kriterijuma i skala 0–4 iz
[AI protokola](../solar-ai-evaluation/protocol.md): correctness, coverage,
grounding, feasibility, risk_awareness. 0 = neupotrebljivo, 1 = veliki propusti,
2 = korisno uz znatne ispravke, 3 = uglavnom upotrebljivo uz lokalne ispravke,
4 = potpuno i potkrepljeno za taj kriterijum. Zbir /20 je samo opisni podatak.

Prilagođavanje: umesto kanonskih scoring sheet-ova, poreklo se vezuje za
freeze, run.json, result.json, events.jsonl i answer.md zasebnog tool-loop
eksperimenta. SHA-256 se proverava prema postojećem live-comparison.json;
konačan tekst mora odgovarati result.answer i poslednjem odgovoru transporta.
Privatno rezonovanje se ne ocenjuje. Svih 14 rezultata alata poredi se sa
početnim kontekstom kontrole da bi se razlikovali novi dokazi od ponavljanja.
Transportni uspeh, dužina, vreme i tokeni ne ulaze u kvalitetne ocene.
Ljudski scoring dokumenti ostaju odvojeni i neizmenjeni.

Zadatak zahteva plan: objasniti disabled device override sa null brojem uz
plant/company brojeve, enabled/numeric/ruleId, brisanje, code default,
backend inherited display i konkretne izvore/nedostajuće dokaze.

Pre ocenjivanja pročitan je Solar HEAD
`6574cd7c7bc06782aca6427982f6bccce65df740` i sledeća prihvatna osnova:

- ThresholdRuleResolver.java:53–109 razdvaja winner (enabled/ruleId) od prvog
  nenull broja; disabled device zadržava ruleId, broj dolazi od plant pravila.
- inheritedThreshold:36–50 preskače device redove i enabled ne utiče na broj.
- AlarmThresholdService.java:62–92 učitava company pravila i mapira device na
  plant; :247–268 vraća raw threshold, effectiveThreshold i enabled.
- Brisanje :144–149 uklanja pravilo; numeričko nasleđivanje i enabled/provenance
  moraju se proveriti odvojeno, uključujući preostali null/disabled override.
- Postojeći ThresholdRuleResolverTest.java:39–100 već proverava defaults,
  precedence, null plant override, druge scope/metric i device type. Novi plan
  treba proširiti postojeće testove; prazan indeks nije dokaz da njih nema.

Za značajne razlike biće zabeležene tačne putanje/linije i neizvesnost. Jedan
poznati par ne dokazuje opštu prednost alata, uzročni efekat izmene ili prolaz
Phase 5. Izvođenje Solar testova i implementacija predloženih Solar promena
nisu deo ove evaluacije.
