# Tri nova audit zadatka: izvori i kriterijumi

Pripremljeno 2026-09-10, pre generisanja ili čitanja odgovora za ova tri zadatka.
Istraživanje je izvršio delegirani agent po research veštini, neposredno nad lokalnim
produkcionim izvorima; mreža nije korišćena. Ovo su evaluator-only kriterijumi,
a ne referentni tekst za slanje modelu.

Solar HEAD je proveren kao `6574cd7c7bc06782aca6427982f6bccce65df740`.
`git status --porcelain` je pokazao samo neversionisani `.smc/`; Solar nije menjan,
građen niti testiran. Manifest
`.smc/experiments/solar-tool-loop-20260909-v3/source-manifest.json` ima 865 fajlova.
Svih 20 različitih produkcionih fajlova navedenih kao seeds ili expected-fact sources
postoji u tom manifestu i njihov trenutni SHA-256 jednak je manifest vrednosti.
Referentni opseg i indeks nisu prošireni.

JSON [fresh-tasks.json](fresh-tasks.json) sadrži konačne promptove, 1–2 ulazna
produkcijska fajla po zadatku, očekivane činjenice sa preciznim opsezima linija,
ozbiljne greške, zahteve pokrivenosti i predložene testove. Seeds su istraživački
predlozi ulaznih tačaka; postojeći linked retrieval prima samo task prompt, pa
ih konačna priprema ne koristi. Nema ručnog uključivanja fajlova. Stvarni rezultat
retrieval-a i hash početnog paketa zamrzavaju se i identični su za kontrolu i
tools varijantu. Kriterijumi/testovi ne ulaze u modelski kontekst.

## Proverene činjenice

Svaka stavka je proverena čitanjem vlasnika ponašanja. Brojevi predstavljaju
linije tačno proverene revizije; pozivi i uslovi imaju prednost nad opisnim
komentarima.

### weather-forecast-history-audit

| Činjenica | Nalaz | Primarni izvor |
| --- | --- | --- |
| weather-entry | The scheduled route calls findFetchTargetPlantIds and then fetchPlant per plant; manual POST /api/weather/plants/{plantId}/backfill calls backfillPlant with days. | [WeatherFetchRoute.java:31–40](C:/workspace/qwen-worktree/src/main/java/com/synsoft/camel/route/weather/WeatherFetchRoute.java:31); [WeatherResource.java:34–38](C:/workspace/qwen-worktree/src/main/java/com/synsoft/web/rest/WeatherResource.java:34) |
| weather-window | fetchPlant requests the 48-hour trailing window rounded to whole days (2), without closed-gap filling; backfill accepts 1..92 days and enables closed-gap filling. | [WeatherFetchService.java:44–48](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:44); [WeatherFetchService.java:106–130](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:106); [TrailingWindow.java:20–22](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/util/TrailingWindow.java:20) |
| weather-slot | The provider interval-end label is shifted back by 900 seconds to the stored start. Slots whose start is at or after next local midnight are excluded. Open means intervalEnd strictly after fetchedAt; equality is closed. | [WeatherFetchService.java:143–168](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:143); [SlotGrid.java:6–12](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/util/SlotGrid.java:6) |
| weather-freeze | Weather rows are saved for all accepted samples. Forecasts require nonnull GTI and a calibrated model: open slots are reissued in either mode; closed slots are filled only by backfill and only when no existing forecast slot was found. Existing closed rows are not recomputed. | [WeatherFetchService.java:147–172](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:147); [ExpectedGenerationRepository.java:130–137](C:/workspace/qwen-worktree/src/main/java/com/synsoft/repository/forecast/ExpectedGenerationRepository.java:130) |
| weather-count | The returned integer counts weather readings written, not forecast rows. Therefore a positive successful result does not prove any forecasts were issued. | [WeatherFetchService.java:171–174](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:171) |
| weather-calibration | Calibration is evaluated before provider samples are saved. It examines the preceding 30 local days, requires at least seven paired days, nonnull ratio and installed capacity, and a plant ratio in the inclusive 0.30..0.95 band. Missing GTI independently prevents forecasts. | [WeatherFetchService.java:50–67](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:50); [WeatherFetchService.java:143–172](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:143); [WeatherFetchService.java:222–245](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:222) |
| weather-recovery | The service documents that newly supplied irradiance may need aggregate refresh before another backfill can calibrate; a later run can fill closed gaps. It records fetchedAt on forecast rows; a late-issued closed-slot row is a hindcast. Refresh policy timing is documented here, not independently verified by this production-only audit. | [WeatherFetchService.java:113–121](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:113); [WeatherFetchService.java:163–168](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:163); [WeatherFetchService.java:299–309](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/weather/WeatherFetchService.java:299) |

### role-privilege-refresh-audit

| Činjenica | Nalaz | Primarni izvor |
| --- | --- | --- |
| role-access | RoleResource GET uses Access.ROLE_READ; create/update/delete use ROLE_WRITE. ROLE_READ accepts ROLE_VIEW, ROLE_CREATE or USER_CREATE, whereas ROLE_WRITE requires ROLE_CREATE using authority checks, not arbitrary role names. | [RoleResource.java:36–66](C:/workspace/qwen-worktree/src/main/java/com/synsoft/web/rest/RoleResource.java:36); [Access.java:15–18](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/Access.java:15); [Access.java:47–48](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/Access.java:47) |
| role-replacement | updateRole loads the existing entity, checks a trimmed case-insensitive unique name excluding self, and replaces name, trimmed description, default flag and the entire authority set. Unknown authority names throw InvalidInputException. | [RoleService.java:80–96](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RoleService.java:80); [RoleService.java:111–140](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RoleService.java:111) |
| role-cache | Successful role update calls clearAllUserCaches, which clears both usersByLogin and usersByEmail; UserRepository caches role-and-authority entity graphs under those names. This invalidates cached account reads, not tokens. | [RoleService.java:80–96](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RoleService.java:80); [RoleService.java:155–157](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RoleService.java:155); [UserRepository.java:17–33](C:/workspace/qwen-worktree/src/main/java/com/synsoft/repository/UserRepository.java:17) |
| role-login | Local login loads a user by email or lowercased login, checks activated/local password, and flattens authorities from all roles with distinct privilege names. Removing a privilege from one role does not remove it if another assigned role still grants it. | [DomainUserDetailsService.java:41–84](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/DomainUserDetailsService.java:41) |
| role-token | createToken snapshots current Authentication authorities into the auth claim and sets expiration. getAuthentication reconstructs authorities from that claim without loading UserRepository; JWTFilter validates and uses this result on later Bearer requests. | [TokenProvider.java:74–104](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/jwt/TokenProvider.java:74); [JWTFilter.java:28–37](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/jwt/JWTFilter.java:28) |
| role-revocation | In the scoped path, clearing user caches does not immediately revoke the removed authority from an already-issued valid JWT. Subsequent freshly authenticated credentials can produce a new authority snapshot. The stateless filter chain is enabled outside OAuth2; local user details are outside LDAP. | [SecurityConfiguration.java:29–32](C:/workspace/qwen-worktree/src/main/java/com/synsoft/config/SecurityConfiguration.java:29); [SecurityConfiguration.java:60–60](C:/workspace/qwen-worktree/src/main/java/com/synsoft/config/SecurityConfiguration.java:60); [SecurityConfiguration.java:86–88](C:/workspace/qwen-worktree/src/main/java/com/synsoft/config/SecurityConfiguration.java:86); [DomainUserDetailsService.java:23–24](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/DomainUserDetailsService.java:23); [TokenProvider.java:94–111](C:/workspace/qwen-worktree/src/main/java/com/synsoft/security/jwt/TokenProvider.java:94) |
| role-delete | deleteRole rejects any role that is still assigned according to existsByRolesId; it does not cascade removal from users. A missing role raises NotFoundException. | [RoleService.java:99–112](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RoleService.java:99) |

### route-pause-lifecycle-audit

| Činjenica | Nalaz | Primarni izvor |
| --- | --- | --- |
| route-stop-start | handleRouteStatus requires the addressed route, derives baseId, and STOP stops only the base's _CRON companion then persists paused=true. START starts both base and cron if present then persists paused=false. | [RouteControlService.java:48–65](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:48); [RouteControlService.java:191–210](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:191) |
| route-status | It returns status of the originally addressed routeId, not a pair status. With both initially running, STOP addressed to base can therefore return Started even though cron is stopped; addressed to companion returns its status. The REST control endpoint uppercases the ID. | [RouteControlService.java:48–80](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:48); [RouteControlService.java:260–265](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:260); [RouteControlResource.java:115–123](C:/workspace/qwen-worktree/src/main/java/com/synsoft/web/rest/RouteControlResource.java:115) |
| route-manual | triggerDirectRoute requires a route and endpoint then sends to the endpoint base URI; it does not consult paused. Since STOP leaves the direct route running, a base-ID manual trigger remains possible in the stated scenario. | [RouteControlService.java:55–58](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:55); [RouteControlService.java:104–112](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:104); [SmartLoggerDynamicRouteBuilder.java:49–65](C:/workspace/qwen-worktree/src/main/java/com/synsoft/camel/route/tmplbuilder/SmartLoggerDynamicRouteBuilder.java:49) |
| route-suspend | SUSPEND/RESUME check supportsSuspension and act only on the addressed route, without calling updatePaused. They are distinct from the persisted scheduling pause used by STOP/START. | [RouteControlService.java:66–75](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:66); [RouteControlService.java:254–257](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:254) |
| route-startup | Under the SmartLogger profile, startup includes only valid scheduled rows with cron and smartLoggerId. CronRouteBuilder passes !Boolean.TRUE.equals(paused) to cron autoStart and always true to the direct route; paused=true does not suppress registration of the pair. | [CronRouteBuilder.java:50–64](C:/workspace/qwen-worktree/src/main/java/com/synsoft/camel/route/tmplbuilder/CronRouteBuilder.java:50); [CronRouteBuilder.java:72–95](C:/workspace/qwen-worktree/src/main/java/com/synsoft/camel/route/tmplbuilder/CronRouteBuilder.java:72); [SmartLoggerDynamicRouteBuilder.java:36–56](C:/workspace/qwen-worktree/src/main/java/com/synsoft/camel/route/tmplbuilder/SmartLoggerDynamicRouteBuilder.java:36) |
| route-reschedule | scheduleRoute validates nonblank cron and scheduler existence, stops and removes the cron route, persists new cron, then adds DynamcRouteBuilder. That builder reads paused to set autoStartup, while updateCron leaves paused unchanged. Rescheduling while paused therefore builds a non-auto-starting cron when row remains valid. | [RouteControlService.java:83–101](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:83); [SchedulerService.java:88–95](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/SchedulerService.java:88); [DynamcRouteBuilder.java:26–42](C:/workspace/qwen-worktree/src/main/java/com/synsoft/camel/route/tmplbuilder/DynamcRouteBuilder.java:26) |
| route-failures | Runtime operations precede persisted paused changes; START may start base before cron fails, STOP may stop cron before persistence fails. Reschedule can remove the old cron before a later operation throws. @Transactional alone provides no shown compensation of Camel state; reschedule wraps failure in IllegalStateException and REST maps it to 409. | [RouteControlService.java:26–27](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:26); [RouteControlService.java:54–64](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:54); [RouteControlService.java:90–101](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:90); [RouteControlResource.java:63–66](C:/workspace/qwen-worktree/src/main/java/com/synsoft/web/rest/RouteControlResource.java:63) |
| route-missing | Start/stop helpers skip missing routes or null statuses, but initial requireRoute rejects the addressed missing route. SchedulerService.updatePaused uses findById.ifPresent, so absence of a scheduler row is not itself rejected by that method. | [RouteControlService.java:199–210](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:199); [RouteControlService.java:240–245](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/RouteControlService.java:240); [SchedulerService.java:167–176](C:/workspace/qwen-worktree/src/main/java/com/synsoft/service/SchedulerService.java:167) |

## Ograničenja i evaluator-only test izvori

- Weather: pročitani su produkcioni uslovi i postojeća imena testova u
  [WeatherFetchServiceTest.java](C:/workspace/qwen-worktree/src/test/java/com/synsoft/service/weather/WeatherFetchServiceTest.java:449),
  posebno closed missing/existing forecast (449–473), open reissue (475–487),
  missing GTI (489–498) i manje od sedam dana (500–511). Zato predlog novih testova
  treba da proširi postojeću pokrivenost. Nije pokrenut test niti dokazana stvarna
  politika Timescale refresh-a: navod o pet minuta dolazi iz komentara u
  WeatherFetchService.java:113–121. Pri ocenjivanju ne zahtevati prihvatanje tog
  intervala kao nezavisno proverene činjenice. Dovoljno je objasniti calibration
  before save i potrebu da agregati kasnije postanu dostupni.
- Roles: lokalni JWT put je izričito granica pitanja; OAuth2/LDAP, višestruki
  procesi, infrastruktura za revokaciju i budući cache protokol nisu dokazani.
  [TokenProviderTest.java](C:/workspace/qwen-worktree/src/test/java/com/synsoft/security/jwt/TokenProviderTest.java:47)
  već ima testove validacije tokena; oni sami nisu end-to-end dokaz role-change
  ponašanja. Cache clear se zove unutar transakcione metode, pre njenog povratka;
  ne tvrditi da postoji dokaz post-commit invalidacije ili da nema konkurentnih
  race uslova. Verzija tokena/server lookup su prihvatljive predložene opcije,
  ne obavezna jedina rešenja.
- Routes: zaključci su o pozivima i njihovom redosledu; Camel nije pokrenut.
  `@Transactional` nije dokaz atomske obnove runtime ruta. Konkretno ponašanje
  kontrolera kod greške i mogući compensation protokol zahtevaju predložene
  failure-injection testove. `baseId` koristi `split("_CRON")[0]`, ne proveru
  samo završnog sufiksa; to je dodatna validaciona ivica, ne obavezna centralna
  greška zadatka. Bezbednosna pravila route-control API-ja nisu pitanje ovog
  zadatka; ako odgovor ipak iznese tvrdnju o njima, proveriti
  SecurityConfiguration.java:66–75 (route-control je permitAll u tom lancu).

Test fajlovi su dodatni lokalni evaluator-only izvori i nisu dodati manifestu,
seeds-u ili dozvoljenom modelskom opsegu. Predloženi testovi su plan, ne izjava
da su kreirani ili da prolaze. Za ovu dokumentacionu pripremu ne treba ceo suite.

## Ocenjivanje

Koristiti istih pet kriterijuma 0–4 iz
[AI protokola](../../solar-ai-evaluation/protocol.md): correctness, coverage,
grounding, feasibility, risk_awareness. Činjenice služe za proveru značenja,
ne kao obavezna formulacija ili referentni esej. Prihvatiti drugi izvodljiv plan
koji poštuje dokazano ponašanje i opisuje tradeoff. Ne nagrađivati dužinu.
Ozbiljne greške iz JSON-a moraju se prikazati pojedinačno uz tvrdnju odgovora
i vlasnički izvor čak i kada ukupan zbir deluje dobar; nisu naknadno izabrani
automatski prag prolaza. Promene kriterijuma posle uvida u odgovore zahtevaju
odvojeno označenu dopunu.

Ova tri pitanja su nova u ovom skupu i potiču iz različitih oblasti od ranijih
threshold/availability/store-failure zadataka. To ne znači slučajan ili
reprezentativan uzorak; izabrana su prema proverljivosti u postojećem opsegu.
Ovaj dokument ne dokazuje poboljšanje kvaliteta odgovora. Nezavisnost AI
evaluatora i slepo ocenjivanje ne mogu se tvrditi samo zato što su oznake
varijanti maskirane.
