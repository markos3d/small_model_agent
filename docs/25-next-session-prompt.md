# Sledeća sesija: proveri kvalitet pre daljeg razvoja

Nastavi rad u `C:/workspace/small_model_agent`. Komuniciraj na srpskom.
Korisnikov prioritet je da proverimo da li dosadašnji rad poboljšava kvalitet
odgovora. Uradi evaluaciju i sačuvaj dokaze; nemoj završiti samo predlogom plana.
Dalju optimizaciju i razvoj funkcionalnosti usmeri tek prema nalazima kvaliteta.
Sačuvaj postojeće izmene u radnom stablu. Commit, push i PR nisu deo zahteva.

## Prvo pročitaj

1. `git status`, dostupna uputstva repozitorijuma i `CONTEXT.md`.
2. `docs/benchmarks/solar-tool-loop/live-results-v2.md`: postojeće ocene,
   konkretne greške, izvori i ograničenja zaključaka.
3. `docs/benchmarks/solar-ai-evaluation/protocol.md` i
   `docs/benchmarks/solar-tool-loop/live-v2-evaluation-protocol.md`.
4. `docs/benchmarks/solar-tool-loop/read-reuse-v3.md` za poslednju izmenu.
   Za izvršavanje i granice pročitaj `docs/benchmarks/solar-tool-loop/README.md`.

## Šta stvarno znamo

Live v1 i v2 obuhvataju samo `threshold-inheritance-audit`. Retrospektivna AI
procena daje tools v1 **16/20**, tools v2 **15/20**, kontrolu **16/20**.
Kontrolni modelski tekst u v2 identičan je v1 tekstu: nije nezavisna potvrda.
Evaluator je znao oznake varijanti. Jedan zadatak i ove opisne ocene ne dokazuju
ni opštu korist alata ni uzročni pad kvaliteta zbog v2 izmene.

V2 preciznije opisuje granice `find_files` indeksa: prazne pretrage padaju sa
6 na 1, ali broj poziva ostaje 14, API tokeni rastu oko 40,1%, a odgovor sadrži
nove semantičke greške. Uspešan protokol i manje praznih pretraga nisu dokaz
boljeg odgovora.

V3 uvodi opciono `reuse_read_context`, podrazumevano **false**. Offline replay
v2 štedi 1,61% request bajtova, a v1 ništa. Nema novih modelskih odgovora ni
dokaza o kvalitetu v3. Replay fiksiranih odgovora ne može to da proceni.
V3 freeze i zahtev za jedan live par nisu već odobren benchmark.

## 1. Odmah proveri postojeći zaključak o kvalitetu

Proveri poreklo odgovora i relevantne Solar izvore. Napravi kratku tabelu važnih
tvrdnji: zahtev zadatka, tvrdnja odgovora, tačan izvor, ispravnost i posledica
greške. Posebno proveri inheritance/provenance, alarm lifecycle posle brisanja
pravila, preskočene/neuspele scan-ove, default vrednosti i pretpostavke o testovima.
Razlikuj dokaz koji je model dobio od dokaza koji evaluator naknadno čita.

Sačuvaj trenutni zaključak pre novih poziva. Ako koriguješ staru ocenu, napravi
odvojenu dopunu sa obrazloženjem; originalne ocene i artefakte ostavi sačuvane.
Za ovaj korak nije potreban live poziv niti čekanje ljudskog ocenjivanja.

## 2. Pripremi mali eksperiment koji meri kvalitet

Primarno pitanje: **da li alati popravljaju tačnost, pokrivenost i upotrebljivost
odgovora u odnosu na isti početni kontekst bez alata?** To ne meri samostalni
doprinos SMC retrieval-a; za njega postoje odvojena A–D poređenja. Njihove nalaze
po potrebi proveri, ali ne pripisuj rezultat ovog para celom SMC sistemu.

Pripremi šest zadataka: tri postojeća (`threshold-inheritance-audit`,
`availability-window-audit`, `threshold-write-failure-state`) i tri nova iz
drugih delova dozvoljenog produkcionog opsega. Nova pitanja izaberi iz stvarnog
koda, sa proverljivim odgovorima, pre generisanja rezultata. Označi stari
inheritance zadatak kao već korišćen za razvoj i rezultate novih zadataka prikaži
odvojeno. Ako izvorni opseg ne podržava taj izbor, dokumentuj uži skup i razlog.

Osnovne varijante su kontrola bez alata i tools sa `reuse_read_context=false`.
Zadrži iste početne izvore, zadatak, model i zajednička generation podešavanja;
zabeleži neizbežne razlike protokola i limite petlje. Zamrzni redosled izvršavanja
sa smenjivanjem varijanti, sve zahteve, konfiguraciju, source i implementation
hash-eve. Šest zadataka sa dve varijante znači 12 pokušaja, ne 12 HTTP poziva.

V3 nije obavezni sledeći kandidat. Ako posebno procenjuješ reference, potreban je
upareni tools false/true eksperiment na istim zadacima: tools true naspram
kontrole bez alata ne izdvaja efekat reference. Prikaži dodatni opseg i trošak
kao zasebnu opciju, bez automatskog proširivanja osnovnog eksperimenta.

Pre modelskih odgovora zamrzni očekivane činjenice, važne uslove, ozbiljne greške
i kriterijume ocenjivanja svakog zadatka. Koristi postojeću rubriku pet kriterijuma
0–4, uz tabelu konkretnih netačnih/nepotkrepljenih tvrdnji i pokrivenih zahteva.
Referentne odgovore čuvaj samo za evaluaciju. Zbirna ocena i prosečna ocena nisu
dovoljni bez objašnjenja ozbiljnih grešaka. Trošak, vreme i bajtovi su sekundarni.

Gde je izvodljivo, maskiraj oznake u materijalu za ocenjivanje i sačuvaj mapiranje.
Tačno navedi šta je evaluator već znao; maskiranje nije nezavisna slepa procena.
AI i ljudske ocene ostaju odvojene. Mali uzorak ne predstavlja statistički dokaz.

## 3. Izvrši odobreni opseg, oceni odgovore i donesi odluku

Endpoint je kompanijski `http://192.168.30.64:8080/v1/chat/completions`, model
`unsloth/Qwen3.8-27B-NVFP4`. Proveri postojeća ovlašćenja pre slanja izvora.
Sačuvana odobrenja v1/v2 pokrivaju njihove završene parove. Ovaj prompt traži
pripremu evaluacije i nije dodatno odobrenje novog live skupa.

Ako novi skup nije već izričito odobren u sesiji, prvo završi offline pripremu,
pa traži jedno konkretno odobrenje: zadaci, varijante, broj pokušaja, sadržaj koji
se šalje, endpoint i limiti. Po odobrenju nastavi izvršavanje, proveru izvora i
ocenjivanje do izveštaja. Sačuvaj i neuspehe; ponavljanja odredi unapred umesto
biranja najboljih odgovora. Ako model nije dostupan, jasno označi šta nije mereno.

Izveštaj treba da omogući odluku: gde alati popravljaju odgovor, gde uvode greške,
koje izmene imaju dokaz koristi, a koje ostaju eksperimentalne. Prikaži rezultate
po zadatku, bitne source provere i ograničenja. Ako nema potvrde boljeg kvaliteta,
reci to direktno i predloži sledeći korak prema konkretnom uzroku grešaka.

## Granice i završetak

Solar `C:/workspace/qwen-worktree` koristi samo za čitanje; očekivani HEAD je
`6574cd7c7bc06782aca6427982f6bccce65df740`. Proveri reviziju i promene izvora.
Sačuvaj postojeći opseg 865 podobnih produkcionih fajlova i runtime limite.
Evaluator može čitati dodatne lokalne izvore za proveru istinitosti; to ne menja
šta model sme da dobije. Solar write/build/test i širenje indeksa nisu deo zadatka.

Poslednja kompletna implementaciona provera bila je 1.768 prolaza i 15 preskakanja;
to je istorijski rezultat. Ako menjaš evaluacioni kod, proveri relevantno ponašanje
i izvrši potrebne repo provere. Dokumentaciona priprema ne zahteva pun test suite.

Završetak znači sačuvan zaključak o postojećim dokazima, proverljiv protokol i
zamrznut novi skup, a posle live odobrenja i stvarni rezultati sa source procenom
i odlukom. Ako odobrenje još nedostaje, jasno navedi preostalo merenje; priprema
eksperimenta sama po sebi nije odgovor da je kvalitet poboljšan.
