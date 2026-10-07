# AI poređenje postojećeg live para — 2026-09-09

Oba odgovora ispravno rešavaju glavno pitanje nasleđivanja. Alati donose dodatne
dokaze za frontend i potrošača pragova, ali taj odgovor pravi pogrešan plan
kreiranja postojećih testova i previše kategorično opisuje sledeći scan.
Kontrola greši u konkretnom default-enabled primeru. Ovaj par ne pokazuje jasnu
ukupnu prednost alata: oba plana dobijaju opisnih **16/20**, uz različite ispravke.

Ovo je retrospektivna AI evaluacija Codex-a, sa poznatim tools/control oznakama,
jednim zadatkom i bez novih modelskih poziva. [Protokol](ai-evaluation-protocol-v2.md)
sa prilagođavanjem porekla sačuvan je pre čitanja konačnih odgovora i ocenjivanja.
Ljudske ocene nisu popunjavane niti menjane.

## Poreklo i provereni izvori

[Mašinski dokaz](ai-evaluation-provenance-v2.json) vezuje oba originalna odgovora,
run metapodatke, događaje i freeze SHA-256. Oba answer.md teksta odgovaraju
result.answer i konačnom transportnom odgovoru (izvoz dodaje završni newline).
Events se poklapaju sa result.json; početni wire bajtovi odgovaraju freeze-u;
svih 14 tool poruka prosleđeno je sa izvornim ID-em. Nema ocenjivanja privatnog
rezonovanja. Originalni [live izveštaj](live-comparison.json) ostaje neizmenjen.

Solar HEAD je `6574cd7c7bc06782aca6427982f6bccce65df740`. Provereni su svi redovi
vraćenih isečaka i svih deset celih fajlova početnog konteksta prema tom checkout-u.
Obe varijante polaze od istih deset fajlova. Alati dodaju sadržaj šest drugih
fajlova; tačne putanje, opsezi redova i hash-evi nalaze se u mašinskom dokazu.
To je dostupnost dodatnih dokaza, a ne šest nezavisnih potvrda kvaliteta.

Putanje u nastavku su relativne prema `C:/workspace/qwen-worktree`:

| Oznaka | Solar izvor |
| --- | --- |
| R | `src/main/java/com/synsoft/service/alarm/ThresholdRuleResolver.java` |
| S | `src/main/java/com/synsoft/service/AlarmThresholdService.java` |
| M | `src/main/java/com/synsoft/domain/alarm/ThresholdMetric.java` |
| E | `src/main/java/com/synsoft/service/alarm/ThresholdEvaluator.java` |
| A | `src/main/java/com/synsoft/service/alarm/AlarmScanService.java` |
| U | `src/main/webapp/app/shared/alarms/alarms-api.util.ts` |
| RT | `src/test/java/com/synsoft/service/alarm/ThresholdRuleResolverTest.java` |
| ET | `src/test/java/com/synsoft/service/alarm/ThresholdEvaluatorTest.java` |

## Ocene i obrazloženja

Skala 0–4 i pet ravnopravnih kriterijuma preuzeti su iz postojećeg AI protokola.
Pouzdanost provere konkretne semantike je visoka; zbirna ocena plana je srednje
pouzdanosti jer predstavlja prosuđivanje jednog evaluatora, bez izvršenog plana.

| Kriterijum | Sa alatima | Kontrola bez alata |
| --- | --- | --- |
| Ispravnost | **3** — tačni enabled=false, broj=P i device ruleId; pogrešno „all new“ za postojeće testove i nekvalifikovano „next scan clears“. | **3** — ista tačna osnovna semantika; `AC_OVERVOLTAGE` pogrešno naveden kao default-off, postojeći resolver test označen kao nov. |
| Pokrivenost | **4** — obuhvata sva eksplicitna pitanja, brisanje, retained disabled/null override do code broja, prikaz i dodatni evaluator plan. | **4** — obuhvata sva eksplicitna pitanja, obe DTO putanje, brisanje, code defaults, scope mapu i nedostajuće dokaze. |
| Potkrepljenost | **3** — stvarni simboli, uglavnom tačne linije i novi U/E/A dokazi; iz praznog indeksa izvodi neopravdan status test fajlova. | **3** — konkretni stvarni simboli i jasno označena većina nepoznanica; pogrešno čita boolean katalog i predlaže „new“ bez dokaza. |
| Izvodljivost | **3** — konkretni resolver/service testovi i ispravan package-private položaj, ali RT/ET treba proširiti; GET prikazuje override redove i katalog, ne jedan effective-device red. | **3** — mali plan bez nepotrebne promene semantike, ali treba proširiti RT i izabrati stvarni default-off metric za parametrizaciju. |
| Svest o rizicima | **3** — navodi SQL/test granice, raw/resolved DTO i I/O nepoznanice, ali propušta uslov za scan clearing i potcenjuje postojeće testove. | **3** — prepoznaje scope/display razliku i čuva snapshot semantiku; spekulacije o UI/scan putanji nisu potvrđene. |
| Opisni zbir | **16/20** | **16/20** |

## Značajne razlike i potrebne ispravke

1. **Glavni odgovor nije novi dokaz alata.** R:53–109 već je ceo u kontroli:
   winner određuje enabled/ruleId, `firstThreshold` bira broj nezavisno od enabled.
   S:62–92, 234–268 već daje obe putanje plant konteksta i raw/resolved DTO.
   Oba odgovora ovo ispravno koriste. Visoka pouzdanost; nije potvrđen runtime
   ishod, već statička semantika.
2. **Alati stvarno potvrđuju frontend mapiranje.** Poziv 12 dodaje U:121–204:
   :145–161 koristi `effectiveThreshold` i raw null za `inheritedValue`, a :168–188
   daje virtuelne default redove. Tools odgovor te dokaze pravilno primenjuje.
   Kontrola ima samo backend ugovor. Njeno „UI must derive the plant from scope
   tree“ nije potvrđeno: U:151 koristi plantName/plantId i sentinel, a
   `src/main/webapp/app/entities/alarms/components/alarms-thresholds/alarms-thresholds.component.ts`:210
   prikazuje taj label. Ne treba pretvarati pretpostavku o UI u zahtev za promenu.
3. **Novi evaluator/scan dokaz je delimično pravilno upotrebljen.** Pozivi 10 i 12
   dodaju A:281–398 i E:1–57. E:34–46 izostavlja disabled metric iz active/skipped;
   A:397–400 tada zatvara otvoreni alarm. Međutim „clears on the next scan“ treba
   zameniti sa „kada scan dostigne evaluaciju i diff“: A:294–300 rano vraća za
   komunikacioni prekid/upload, a :155–159 i :221–222 pokrivaju neuspele veze/čitanja.
   Deo :399–400 evaluator je dodatno proverio lokalno; modelov search je stao na
   :398, iako citat ide do :400. Kontrola pošteno ostavlja scan neproverenim.
4. **Oba plana pogrešno predlažu novi RT; tools dodatno novi ET.** RT:39–100 već
   proverava defaults, precedence, plant-null-disabled, druge scope/metric i device
   type. ET:117–127 već proverava disabled odsustvo iz oba skupa. Treba proširiti
   postojeće testove tačnim device-null + plant/company slučajem, brisanjima i
   servisnim prikazom. Tools tvrdnja „index contains no test tree“ jeste o indeksu,
   ali izvedeni „All new“ nije opravdan. Kontrola priznaje da je putanja inferred,
   a ipak je označava kao new. Fajlovi postoje; visoka pouzdanost.
5. **Kontrolin default primer je pogrešan.** M:22–35 daje `AC_OVERVOLTAGE=253.0`,
   `requiresRunning=false`, `defaultEnabled=true`; redosled argumenata je potvrđen
   na :138–158. Default-off primeri su PHASE_IMBALANCE i INVERTER_AC_OVERVOLTAGE
   (:87–120). Test oba polariteta je koristan, ali ovaj primer treba ispraviti.
   Tools odgovor ne ponavlja grešku; to samo po sebi ne dokazuje da su je alati
   sprečili, jer je ceo M već dostupan obema varijantama.
6. **SQL nije odsutan i nije neindeksiran.**
   `src/main/resources/config/liquibase/sql/002-domain-tables.sql`:118–123 sadrži
   sva tri partial unique indeksa. Snapshot ima taj fajl kao migration/neutral;
   production eligibility ga odbija zbog neutral kvaliteta. RT je indeksiran kao
   test i odbijen zbog uloge. Oba su fingerprintovana, ali nisu među 865 dozvoljenih
   izvora. Tools formulacija „not indexed“ je neprecizna; „unavailable in the
   admitted index“ je tačna. Kontrola opravdano navodi da SQL nije dostavljen.
   Provera definicije migracije ne potvrđuje stanje baze na serveru.
7. **Kontrola detaljnije uočava display scope rizik.** S:71–86 i :153–177 grade
   mapu iz scope tree-a, dok R:80–81 koristi device.plantId. Za nedostajući device
   unos prikaz može koristiti company fallback. Kontrola to ispravno označava kao
   rizik, ne potvrđeni bug. Potpuna dostižnost zahteva proveru entity/repository
   filtera i podataka; ovaj par je ne dokazuje. Tools ne zatvara to pitanje iako
   dobija deo scan koda. Predlog opšteg menjanja production semantike nije opravdan.

Dodatne lokalne ispravke: tools citat S „~100“ za mapu treba biti :71–86.
Za opcioni REST scenario GET vraća preostale override redove i katalog; nakon
brisanja poslednjeg override-a nema device DTO-a sa code vrednošću. U:168–188 pravi
virtuelni default red na klijentu. Snapshot reference u
`src/main/java/com/synsoft/service/AlarmService.java`:258–259 potvrđuju DTO polja;
pravo postavljanje pri podizanju alarma je A:540–542, provereno od strane evaluatora.
Nijedan odgovor ne dokazuje da su predloženi testovi izvršeni.

## Doprinos svih 14 poziva

Redosled je iz neizmenjenog live traga; puni ID-evi i argumenti su u mašinskom dokazu.
„Novo“ znači odsutno iz početnog kontrolnog konteksta, ne automatski bolji odgovor.

| # | Poziv | Rezultat i doprinos |
| --- | --- | --- |
| 1 | find_symbol AlarmScanService | Dva ista path/symbol zapisa; nova navigaciona potvrda, bez implementacije. |
| 2 | find_symbol ThresholdConfigDTO | Jedna putanja; vodi do 8, bez nove semantike. |
| 3 | search_code inheritedThreshold | S:222–274 i R:1–90; sve već u početnom kontekstu. |
| 4 | find_files `*Threshold*Test*.java` | Prazno u dozvoljenom indeksu; ne dokazuje odsustvo RT/ET. |
| 5 | find_files `*002-domain-tables.sql` | Prazno; migracija postoji, ali nije podobna. |
| 6 | find_files `src/test/**/*.java` | Prazno; širi obrazac ne menja eligibility. |
| 7 | find_files `**/*.sql` | Prazno; širi obrazac ne menja eligibility. |
| 8 | read_file ThresholdConfigDTO | Novih 17 linija definicije scope/response; podržava opis kataloga i scope tree-a. |
| 9 | read_file AlarmScanService 1–120 | Novi uvod i scan/gating kontekst; ne sadrži resolver/diff implementaciju. |
| 10 | search_code resolveForDevice | Novi A:281–398, ponovljeni R:1–77; podržava evaluator/diff vezu i već pokazuje early returns. |
| 11 | find_files `*Test.java` | Prazno; još jedno proširenje istog nedostupnog opsega. |
| 12 | search_code EffectiveThreshold | Šest pogodaka: novi E:1–57, API model:76–146 i U:121–204, ponovljeni R/S/DTO. Najkorisniji novi dokazi za završni odgovor. |
| 13 | find_files `*test*` | Prazno; konačni pokušaj drugog obrasca, ne dokaz da treba kreirati nove testove. |
| 14 | search_code displayName | Novi AlarmService:241–297 i ponovljeni S:137–274; DTO snapshot polja iskorišćena, glavni predmet upita nije bitan za nasleđivanje broja. |

Šest praznih poziva ima šest različitih argumenata, zato governor ograničenje
identičnih poziva nije aktivirano. Trace pokazuje uzastopno proširivanje obrazaca;
ne otkriva uzrok modelove odluke. Početna instrukcija kaže samo „indexed eligible
production files“, stari opis pretrage daje wildcard semantiku, a svi prazni
rezultati su samo `{"paths":[],"truncated":false}`. Ta kombinacija nije uspela da
prenese granicu dokaza ovom modelu. Minimalno opravdano poboljšanje je eksplicitna
semantika opsega, bez proširenja izvora ili zabrane određenih task ID-eva.

## Šta ovaj par podržava

Live transport je uspešan, dodatni sadržaj je stvaran i deo je pravilno upotrebljen.
Sa alatima: 5 koraka, 14 poziva, 93,657 s, 117.267 API tokena; kontrola: 1 korak,
75,515 s, 21.648 tokena. To je oko 5,42 puta više zbirnih API tokena i 18,142 s više
u ovom paru. Zbir ponavlja istoriju kroz zahteve; nije broj jedinstvenih source tokena.
Kraći tools odgovor (8.306 prema 9.818 karaktera) nije kriterijum kvaliteta.

Nije dokazana opšta prednost ili inferiornost alata, uzročni efekat novih opisa,
ušteda tokena, uspeh Solar testova, ljudska prihvatljivost ili Phase 5 prolaz.
Ostala dva zamrznuta task-a nisu live testirana. Pet linked-context regresija ostaje
otvoreno. [Izveštaj o promeni i sledećem eksperimentu](follow-up-v2.md) razdvaja
ove istorijske modelske rezultate od nove offline verifikacije.
