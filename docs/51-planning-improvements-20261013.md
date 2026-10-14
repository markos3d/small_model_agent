# Dorade planiranja — 13. oktobar 2026.

Implementirane su precizna dopuna deklaracija, opciona provera podrške za
tvrdnje, jasnije serverske greške i ograničeno ponavljanje, sačuvani profil i
dodatni evaluacioni zadaci. Automatsko odobrenje implementacije nije uvedeno.

## Precizniji dohvat

`planning.follow_up_declarations` podrazumevano je uključen. Dopunski upit daje
prednost tačno imenovanim Java/TypeScript metodama, funkcijama i prepoznatim
event pipeline deklaracijama, umesto mestima poziva. Njihova tela imaju limit
400 redova po fajlu. Veća tela i neispravan parse zadržavaju postojeći bounded
dohvat. Budžet, limit 16 fajlova, fingerprint provera i ograničenja izvora važe.

Već tražen naziv može ponovo da se koristi ako model prijavi nedostajuće telo.
Provera stvarno novih redova zaustavlja dalji modelski prolaz ako dokazi nisu
prošireni. Regresija proverava metod sa 110 redova tela čiji povratak nije bio
u početnom odlomku. Početni lexical profil nije zamenjen syntax profilom.

## Provera tvrdnji

`planning.verify_claims` podrazumevano je **isključen**. Može se uključiti profilom
ili sa `--verify-claims`; `--no-verify-claims` ga isključuje za jedan poziv.
Odvojeni modelski zahtev ocenjuje finalne nalaze i njihov stvarni ponuđeni
kontekst. Svaki nalaz nosi eksplicitan indeks od 0. Prihvata se samo potpun niz
bez ponovljenih, preskočenih ili promenjenih indeksa.

Ocene su `supported`, `insufficient` i `contradicted`. Ako provera ne uspe ili
nalaz nije podržan, prikaz izostavlja nepotkrepljene nalaze i implementacione
instrukcije, uz `blocked_claim_support`. Originalni odgovor i proposal ostaju
neizmenjeni; procena, poruke, tokeni i razlog neuspeha ostaju u
`claim_support_assessment`. Podržani nalazi nisu semantičko odobrenje.

Provera koristi isti interni model u odvojenom prolazu. Nije nezavisna, slepa ili
ljudska recenzija. Ocenjuje nalaze, ne sve hipoteze i preporuke. U tri ponovljene
kalibracije isti skup od osam unapred zadatih tvrdnji daje 7/8 poklapanja.
Pogrešnih 95 quarter-hour slotova za dan od 23 sata označeno je kao podržano,
iako obrazloženje računa 92. Auditor zato ostaje opciona pomoć pri pregledu.

## Server i sačuvani profil

Planiranje razlikuje `server_timeout`, `server_rejected`, `server_busy` i
`server_unavailable`. `request_retries` dozvoljava 0–2 dodatna pokušaja,
podrazumevano 0. Ponavljaju se transportne greške i HTTP 429/502/503/504; HTTP
400, autentikacione greške i neispravni odgovori se ne ponavljaju. Svi pokušaji
jednog logičkog zahteva dele isti timeout, uz kratko ograničeno čekanje.
Sanitizovani `transport_events` čuvaju redosled, ishod i HTTP status i pri
konačnoj grešci. Response body i zaglavlja ne ulaze u poruku greške.

Profil se čuva u postojećem `.smc/config.yaml`, pod `planning`:

```yaml
planning:
  maximum_tokens: 65536
  maximum_output: 8192
  evidence_rounds: 2
  thinking: false
  repair_attempts: 1
  request_retries: 1
  excerpt_selection: lexical
  follow_up_declarations: true
  verify_claims: false
```

Bez CLI parametara koriste se konfiguracione vrednosti. Eksplicitni parametri
imaju prednost, uključujući `--thinking`/`--no-thinking`. Izlazni budžet mora biti
manji od kontekstnog. Prompt zahteva jezik zadatka i nepromenjene citate, ali
model može prekršiti jezičko uputstvo; zabeležen je i odgovor na engleskom.

Sačuvan eksperimentalni profil sa uključenim auditorom, bez izmene originalne
Solar konfiguracije, nalazi se u
`.smc/experiments/improvements-declaration-20261013/profile/.smc/config.yaml`.
Pokretanje bez dugog niza opcija:

```powershell
uv run --no-sync smc plan "Objasni fmtRsdOpt i razliku null/nula" --project C:/workspace/small_model_agent/.smc/experiments/improvements-declaration-20261013/profile --format json
```

## Merenja i provere

| Sačuvani prolaz | Validni planovi | Potpune procene tvrdnji |
| --- | ---: | ---: |
| `improvements-20261013`, prvi pokušaj | 4/4 | 1/4 |
| `improvements-final-20261013`, eksplicitni indeksi | 4/4 | 4/4 |
| `improvements-declaration-20261013`, konačna dopuna | 1/1 | 0/1 |

Prvi prolaz čuva tri odbijene procene numerisane od 1. Popravka eksplicitnih
indeksa potvrđena je regresijom i odvojenim prolazom. Poslednja procena sadrži
neispravan JSON uprkos server `finish_reason: stop`; odbijena je, sačuvana i
prikaz je blokiran. To nije greška validacije plana ili gubitak originala.

Zadaci pokrivaju prvi CSV red i nanosekunde, formatter null/nula i negativne
iznose, broj weather/forecast slotova i javnu obradu izuzetaka. Nisu deo starog
24-task suite-a, ali nisu blind evaluacija. Svih devet finalnih sirovih planova
pregledano je; jedan bez-gap odgovor ostaje `unverified_proposal`.

Pregled beleži preostale sadržinske greške: CSV header izuzetak i fractional
timestamp nisu objašnjeni do kraja; format negativnog iznosa se pogrešno skalira
u nekim hipotezama; tvrdnja da ProblemDetail ima „samo status i path” prelazi
ono što helper eksplicitno postavlja. Ne tvrdi se semantički prolaz.

Konačni kod prolazi **1.984 testa**, 15 Windows preskakanja, lint, format, stroge
tipove i oba arhitektonska ugovora. Log je
`.smc/improvements-check-complete-20261013.log`. Prva puna provera pogodila je
10-second test timeout u postojećem Git rollback testu; njegov izdvojeni prolaz
i ponovljene pune provere su sačuvani, bez promene timeout-a.

Četiri zadatka drugog prolaza pripadaju prethodnoj sačuvanoj verziji; poslednji
zadatak i konačni testovi pripadaju verziji sa dopunom već tražene deklaracije.
Svaka verzija vezana je izvorima i otiscima. Solar browser, endpoint-i i baza
nisu izvršavani niti menjani. Stari ZIP paketi i ljudski listovi ostaju neizmenjeni.
