# V3: reference na već dostavljene linije — offline rezultat

Implementirana je mala, podrazumevano isključena opcija `reuse_read_context` u
eksperimentalnoj petlji. Sveže čitanje može vratiti referencu na identične linije
koje su još u razgovoru. U ponavljanju istorijske v2 putanje štedi **9.982 request
bajta, odnosno 1,61%**; na v1 putanji nema uštede. To je ograničen rezultat,
nedovoljan za tvrdnju o značajnoj optimizaciji ili boljem odgovoru modela.

Nije pozvan novi model. [Poslednji stvarni v2 rezultat](live-results-v2.md), njegove
ocene, odgovori i svi stariji artefakti ostaju neizmenjeni. Solar ostaje samo za
čitanje na reviziji `6574cd7c7bc06782aca6427982f6bccce65df740`.

## Nalaz i odluka

V2 pozivi 13 i 14 čitaju `AlarmThresholdService.java`:60–179 i :180–274. Svih
215 redova već je u prvom sistemskom kontekstu. Postoji i delimično preklapanje
drugih čitanja, ali potpuno ponavljanje daje uži i proverljiv početni slučaj.

Izabrano ponašanje čuva ceo traženi opseg ili daje jednu direktnu referencu na
identičan opseg u postojećoj poruci. Ne sastavlja delimične opsege, ne skraćuje
search rezultate i ne uklanja istoriju. Time se izbegava dodatna logika spajanja
izvora i gubitak konteksta oko novih linija. Broj koraka, poziva i dozvoljeni izvori
ne menjaju se runtime pravilom ove opcije.

Greške u v2 zaključcima o re-raise-u i filterima ne mogu se rešiti uklanjanjem
duplikata. Te greške ostaju zabeležene i ova izmena ih ne predstavlja kao rešene.

## Implementacija i ugovor

- `src/smc/application/experimental_tool_runner.py`: novi konfiguracioni flag,
  podrazumevano false, i obrada samo uspešnih `read_file` rezultata.
- Governor uvek prvo izvršava stvarno čitanje, validaciju putanje, fingerprint i
  limite. Promenjen ili nedostupan izvor ostaje greška. Ovo nije cache čitanja.
- Traže se ista putanja, broj linija celog fajla i identičan ceo traženi opseg.
  Podržani su ceo fajl u sistemskom `experimental_lexical_linked_context_v1`
  dokumentu i raniji tool rezultat sa stvarnim `lines` nizom. Za druge početne
  formate nema specijalnog prepoznavanja. User/assistant tekst nije izvor reference.
- Model dobija `path`, `start_line`, `total_lines`, `line_count` i
  `content_reference` sa nultim indeksom poruke i JSON pointer-om. Za tool poruku
  zadržava se i njen ID. Referenca ne pokazuje na drugu referencu.
- Zamena se prihvata samo ako je kraća i posle JSON escaping-a tool sadržaja u
  sledećem zahtevu. Kratka, prazna, delimično preklopljena ili neproverljiva čitanja
  ostaju neizmenjena. Ne menja se postojeća provera ukupnih request bajtova.
- Događaj `read_context_reused` čuva tačan izvorni rezultat, referentni rezultat i
  ID poziva. Sledeći `tool_result` beleži stvarnu poruku poslatu modelu. Governor
  trace opisuje originalno izvršavanje i njegov rezultat; nije hash projekcije.
- `scripts/experimental_tool_loop.py prepare --reuse-read-context` zamrzava flag
  u tools konfiguraciji; kontrola ga eksplicitno drži na false. Sve početne poruke,
  šeme i bajtovi ostaju isti kao v2. Model dobija objašnjenje reference tek u samom
  referentnom rezultatu.

Kanonski A–D runner-i i zajednički RepositoryTools/ToolGovernor nisu menjani ovom
izmenom. Ne menja se proizvodni retrieval, pristupni skup, SQL/test eligibility ili
Solar kod. Oslanjanje na prethodnu poruku važi zato što runner čuva celu istoriju;
buduće izbacivanje poruka moralo bi prvo rešiti ove reference.

## Regresije i merenje

Pre implementacije nova grupa imala je **3 neuspeha, 6 prolaza**: dve očekivane
reference nisu postojale i nedostajao je opt-in konfiguracioni flag. Konačni testovi
pokrivaju početni kontekst, prethodno čitanje i odsustvo lanaca referenci, nov
fingerprint neuspeh posle čitanja, output limit pre projekcije, delimične opsege,
kratke/prazne rezultate, nepoznat kontekst i nepromenjeno default/control ponašanje.

[Offline replay](offline-read-reuse-v3.json) koristi istorijske sirove odgovore
modela kao fiksiran simulirani transport, a stvarni runtime i dozvoljene Solar
izvore za pozive. Za svaku referencu provereno je da se originalne linije tačno
rekonstruišu iz poruke koja je prisutna u svakom odgovarajućem zahtevu. Svi ostali
rezultati zadržavaju originalni dokaz.

| Fiksirana putanja poziva | Bez referenci | Sa referencama | Ušteda | Reference |
| --- | ---: | ---: | ---: | ---: |
| V1, uz aktuelne v2 scope poruke | 429.579 B | 429.579 B | 0 B / 0% | 0 |
| V2 | 619.584 B | 609.602 B | 9.982 B / 1,61% | 2 |

Za v2 rekonstruisani zahtevi bez projekcije identični su originalnim live wire
bajtovima. V1 baseline ovde uključuje novije scope opise/rezultate, pa nije
identičan istorijskih 422.949 bajtova; poređenje pre/posle drži te v2 promene istim.
V1 ostaje 5 koraka/14 poziva, a v2 7 koraka/14 poziva, po konstrukciji replay-a.

Sačuvani istorijski usage unutar simuliranih odgovora nije novo API merenje.
Nema tvrdnje o broju ušteđenih tokena, kraćem realnom vremenu ili kvalitetu odgovora.
Simulirani završni odgovor je unapred fiksiran, pa se ne ocenjuje ponovo.
Reference mogu otežati modelu pronalaženje dokaza čak i kada ih host bez gubitka
rekonstruiše; to ostaje neprovereno bez stvarnog modela.

## Provere i novi freeze

- Ciljane provere, uključujući kanonske runner ugovore: **149 prolazi, 1 preskočen**.
- `uv run --no-sync python scripts/check.py`: **1.768 prolazi, 15 preskočeno**;
  pytest 180,63 s. Ruff lint/format, mypy i oba import ugovora prolaze.
- Dodato je 15 test-slučajeva u odnosu na prethodnih 1.753. Preskakanja su zbog
  Windows symlink dozvola.
- [Validation](validation-v3.json) vezuje logove, testirane fajlove, replay, freeze
  i proveru 456 prethodnih artefakata.

Novi paket je `.smc/experiments/solar-tool-loop-20260909-v3/`;
[freeze](freeze-v3.json) ima SHA-256
`f1803b60cd807227647e50ebbedde14fdaa3324e7773bfd39af2585fa4ba11de`.
Svih šest početnih datoteka je bajt-identično v2. Manifest ostaje isti skup od
865 dozvoljenih fajlova. Promena je vezana konfiguracijom i implementacionim
hash-evima; tools flag je true, control false. Status je `offline_not_run`.

[Pripremljeni eventualni live opseg](live-approval-request-v3.md) obuhvata samo
jedan novi tools/control par. Nije pokrenut niti odobren: postoje samo predlog
ovlašćenja i zamrznuti ulazi. Ranije potvrde pokrivaju završene v1/v2 parove.

Zadržati opciju isključenu podrazumevano. Ušteda je mala, a dokaz modelskog
razumevanja referenci nedostaje. Prioritet sledećeg rada na kvalitetu ostaje
provera da li zaključak sledi iz pročitanog uslova i životnog ciklusa; ponavljanje
live benchmarka samo zbog ove uštede nije dovoljan razlog za promenu default-a.
Nema commit-a, push-a, PR-a, novih ljudskih/AI ocena ili rešenja pet retrieval regresija.
