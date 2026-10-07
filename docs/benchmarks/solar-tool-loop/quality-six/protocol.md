# Provera kvaliteta: šest uparenih zadataka

Status: offline priprema; novi live skup nije odobren niti izmeren.
Primarno pitanje je da li dostupnost repository alata uz isti početni kontekst
poboljšava tačnost, pokrivenost i upotrebljivost konačnog odgovora. Ovo nije A–D
poređenje i ne izdvaja doprinos SMC retrieval-a celom sistemu.

## Uzorak i početni kontekst

Tri postojeća zadatka zadržavaju tačne `linked-no-tools` request bajtove iz
`solar-linked-context-20260909-v1`. `threshold-inheritance-audit` je razvojni
zadatak, sa poznatim v1/v2 odgovorima. Druga dva su ranije korišćena u A–D
pilotima: ni njih ne predstavljati kao nova pitanja. Tri nova pitanja dolaze
iz drugih produkcionih oblasti i predstavljaju zasebnu grupu u izveštaju.

Novi početni kontekst pravi postojeći `prepare_linked_repository_context`,
iz pitanja i postojećeg indeksa/grafa: najviše 10 fajlova, 131.072 legacy
tokena sa rezervom 32.768. Nema ručnog dopunjavanja posle pregleda pogodaka.
Referentne činjenice i predloženi seed fajlovi nisu retrieval ulaz. Isti
supporting sections/output contract preuzimaju se iz starog inheritance
zahteva; prompt se menja samo za nova pitanja. Hash lokalnog Qwen3.5
tokenizatora se proverava; njegova procena nije serving Qwen3.8 chat-template
tokenizacija. Tačan broj serijalizovanih bajtova proverava se zasebno.

Svaki par ima isti zadatak, početne izvore i generacione postavke. Kontrola
dobija postojeću eksplicitnu instrukciju bez alata, tools postojeći `GUIDANCE`,
tool schemas i dodatne dinamičke rezultate. Te razlike protokola su deo
tretmana. `reuse_read_context=false` u obe varijante. Ne menjati prompt,
retrieval, tool opise, konfiguraciju ili izvore između pokušaja.

## Izvršavanje i greške

Tačan redosled je u `schedule.json`: šest parova, po jedan pokušaj varijante,
sa smenjivanjem koja varijanta ide prva u paru (tri control-first, tri
tools-first). Nema istovremenih live pokušaja. To je 12 pokušaja i najviše
54 HTTP zahteva: šest kontrolnih i do 48 tools zahteva. Redosled nije
nasumičan; balans ublažava, ali ne uklanja efekte serving stanja i vremena.

Endpoint: `http://192.168.30.64:8080/v1/chat/completions`;
model: `unsloth/Qwen3.8-27B-NVFP4`. Request postavke: temperature 0,
max_tokens 32.768, enable_thinking true; ostala polja tačno prema freeze-u.
Serving weights/checkpoint i server-side defaults nisu nezavisno potvrđeni.

Tools: najviše 8 modelskih koraka, 20 poziva alata, 8 istog alata,
2 identična poziva, 4 governor neuspeha, 360 s po pokušaju/fazi,
131.072 B po tool rezultatu, 2.097.152 B po HTTP odgovoru,
1.048.576 B po zahtevu, 4.194.304 B kumulativnih zahteva,
524.288 prijavljenih API tokena pre odluke o nastavku. Kontrola: jedan
modelski korak bez alata, ostali odgovarajući limiti isti. Token prag se
proverava posle odgovora i može biti prekoračen poslednjim zahtevom;
360 s nije tvrda preemptivna CPU granica za lokalni handler.

Nema automatskih ponavljanja ni izbora najboljeg odgovora. Sačuvati failure,
timeout i delimične tragove; nastaviti sledeći planirani pokušaj posle
lokalnog neuspeha. Ako je transport/endpoint nedostupan ili freeze provera
padne, zaustaviti preostali skup i označiti ga neizmerenim, bez zamenskih
pokušaja. Posebno odobren nastavak sme izvršiti samo još nezapočete stavke
istog nepromenjenog freeze-a. Novi pokušaj već započetog zadatka pripada
novom protokolu, nikada ne prepisuje rezultat.

Solar je read-only na `6574cd7c7bc06782aca6427982f6bccce65df740`; samo
postojećih 865 podobnih produkcionih fajlova. Testovi, SQL i druga isključena
građa ne dodaju se modelu. Evaluator ih može lokalno čitati uz oznaku
evaluator-only. Nema Solar write/build/test, novog indeksa ili named verification.

## Ocena i odluka

Pre odgovora zamrzavaju se zadaci, `expected-facts.json`, ovaj protokol,
redosled, maskirano mapiranje, svi početni zahtevi, konfiguracija, manifest
izvora i implementation hash-evi. Naknadni tool zahtevi ne mogu se unapred
zamrznuti jer zavise od modela; beleže se tačni wire bajtovi i events pre/posle
svakog poziva. Proveriti veze freeze/run/authorization/result/events, svaki
tool-call ID i tačan završni tekst; sačuvati i sirovi hash i hash teksta.

Primena pet kriterijuma iz [postojeće rubrike](../../solar-ai-evaluation/protocol.md):
correctness, coverage, grounding, feasibility, risk_awareness, svaki ceo broj 0–4.
0 = neupotrebljivo, 1 = veliki propusti, 2 = znatne potrebne ispravke,
3 = lokalne potrebne ispravke, 4 = potpuno i potkrepljeno za kriterijum.
Ocene su AI procena, bez upisa u ljudske scoring sheets. Timeout ili prekid
bez konačnog odgovora ima null kvalitetne ocene; konačni tekst koji samo
traži neizvršive alate bez dostavljenog rada ima nule. Ne ocenjuje se privatno
rezonovanje. Delimičan konačni odgovor ocenjuje se prema dostavljenom radu.

Za svaki odgovor navesti tabelu: zahtev/fact ID, tvrdnja, tačan izvor i redovi,
ispravnost (tačno/netačno/nepotkrepljeno/izostavljeno), ozbiljnost i praktična
posledica. Razlikovati dokaz u početnom kontekstu, novi dokaz iz stvarnog tool
rezultata i naknadni evaluator dokaz. Broj pogodaka, dužina i zbir /20 ne mogu
zameniti ovu proveru. Svi ozbiljni propusti iz reference ostaju vidljivi i kada
je zbir viši. Referenca je proverljiva prihvatna osnova, ne jedini validan odgovor;
ispravnu alternativu prihvatiti, a grešku reference ispraviti odvojenom dopunom.

Pregledni materijal sadrži samo task prompt i konačne tekstove pod unapred
zadanim neutralnim oznakama iz `review-map.json`, u tom redosledu; ne sadrži
mode, run putanju, usage ili tools trace. Mapiranje se čuva zasebno. Evaluator
ove sesije već zna istorijske rezultate i priprema konfiguraciju/mapiranje;
maskiranje nije nezavisna slepa procena, a stil odgovora može otkriti varijantu.
Identične odgovore grupisati samo unutar istog zadatka uz očuvanje svih pokušaja;
ne tretirati ih kao nezavisnu potvrdu.

Rezultate prikazati po zadatku i odvojeno za razvojni inheritance, preostala
dva stara i tri nova zadatka. Navesti dobit/gubitak konkretnih činjenica i
ozbiljnih grešaka, svih pet ocena i neizmerene pokušaje. Trošak, vreme,
API usage i bajtovi su sekundarni; bez cene endpointa nema izmišljene novčane
procene. Najviše 72 minuta nominalnih attempt budžeta plus lokalni overhead.
Mali namenski izabran uzorak bez ponavljanja ne daje statistički dokaz.

Ako nema potvrde boljeg kvaliteta, to reći direktno. Sledeću izmenu vezati za
konkretan uzrok: nedostajući dokaz, pogrešno tumačenje pročitanog uslova,
preuranjen zaključak o nedostupnim testovima ili neuspešan protokol.
Ne menjati podrazumevano ponašanje na osnovu samog pada praznih pretraga.

## Zasebna opcija v3

Ovaj skup ne meri reference. Eventualni tools false/true eksperiment mora
imati isti početni kontekst i šest zadataka, zaseban freeze i odobrenje:
12 dodatnih pokušaja, do 96 HTTP zahteva, do 240 tool poziva, nominalno
72 minuta budžeta. Nije uključen u osnovni zahtev; true naspram no-tools
ne bi izdvojio efekat reference.
