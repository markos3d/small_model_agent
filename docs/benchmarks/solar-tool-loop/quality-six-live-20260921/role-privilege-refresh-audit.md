# role-privilege-refresh-audit

Grupa: `fresh`.

Audit what happens when an administrator removes a privilege from an assigned role while a local-password user already holds a valid JWT. Scope this to the non-OAuth2, non-LDAP authentication path. Trace role update, user-account caches, fresh login, and authorization of a later request using the old token. Does a successful role edit immediately revoke that privilege from the old token? Include update validation, role deletion constraints and the role API's privilege checks. Propose a bounded plan if prompt revocation is required, explaining tradeoffs and regression tests without presenting proposed behavior as already implemented. Cite production symbols and state what is not established. Do not modify files.

## control — Q5-B

Status: `completed`. Ocene: 4, 1, 4, 2, 3 / **14/20**.

Ispravno priznaje da frontend kontekst ne može dokazati backend JWT revokaciju i ne predstavlja hipoteze kao implementaciju. Zbog nedostajućih backend izvora praktično ne rešava traženi audit; generički revocation plan treba prilagoditi stvarnim validacijama i assigned-role delete guard-u.

[Neutralni odgovor](masked/Q5-B.json).

| Zahtev / fact ID | Tvrdnja odgovora | Provera | Ozbiljnost i posledica | Izvori |
| --- | --- | --- | --- | --- |
| role-token, role-revocation | Iz datog frontend konteksta nije ustanovljeno da li stari JWT gubi privilegiju; frontend reload to ne dokazuje. | ograničeno | none: Pošten odgovor o granici dokaza. Evaluator vidi da se auth claim koristi bez ponovnog UserRepository učitavanja, pa u stvarnom scoped putu edit ne revokuje stari token. | `src/main/java/com/synsoft/security/jwt/TokenProvider.java:74–104`; `src/main/java/com/synsoft/security/jwt/JWTFilter.java:28–37`; `src/main/java/com/synsoft/config/SecurityConfiguration.java:29–32`; `src/main/java/com/synsoft/config/SecurityConfiguration.java:60–60`; `src/main/java/com/synsoft/config/SecurityConfiguration.java:86–88`; `src/main/java/com/synsoft/security/DomainUserDetailsService.java:23–24`; `src/main/java/com/synsoft/security/jwt/TokenProvider.java:94–111` |
| role-cache | Backend cache ponašanje nije ustanovljeno; razlikuje UI refresh i server-side revocation. | izostavljeno | none: Nema konkretnih usersByLogin/usersByEmail eviction činjenica. Nedostaje pokrivenost, ali nema izmišljene činjenice. | `src/main/java/com/synsoft/service/RoleService.java:80–96`; `src/main/java/com/synsoft/service/RoleService.java:155–157`; `src/main/java/com/synsoft/repository/UserRepository.java:17–33` |
| role-login | Predlaže poređenje starog i novog tokena posle fresh login-a; stvarni local login put nije dostavljen. | ograničeno | low: Plan je koristan, ali treba dodati union privilegija iz više uloga i proveru da druga uloga još ne daje P. | `src/main/java/com/synsoft/security/DomainUserDetailsService.java:41–84` |
| role-replacement, role-access | Zna frontend validation; server-side validacija i role API provere su eksplicitno nepoznate. | izostavljeno | none: Ne odgovara na konkretne ROLE_READ/ROLE_WRITE, whole-set replacement i unknown-authority zahteve. Evaluator ih ne sme pripisati modelovom znanju. | `src/main/java/com/synsoft/service/RoleService.java:80–96`; `src/main/java/com/synsoft/service/RoleService.java:111–140`; `src/main/java/com/synsoft/web/rest/RoleResource.java:36–66`; `src/main/java/com/synsoft/security/Access.java:15–18`; `src/main/java/com/synsoft/security/Access.java:47–48` |
| role-delete | U planu stari-token testa briše se dodeljena uloga; drugde assigned-role ograničenje ostaje odluka za proveru. | ograničeno | medium: Stvarni deleteRole odbija ulogu sa korisnicima. Test mora prvo potvrditi rejection ili eksplicitno predložiti promenu politike; ne može se izvršiti opisana success putanja bez prilagođavanja. | `src/main/java/com/synsoft/service/RoleService.java:99–112` |
| role-revocation | Ako treba prompt revocation, predlaže lookup aktuelnih authorities ili proveru verzije i iznosi latency/cache tradeoff-e. | ograničeno | low: Jasno označeno kao predlog. Potrebni su konkretniji transaction/invalidation i outage/fail-policy testovi pre implementacije. | `src/main/java/com/synsoft/config/SecurityConfiguration.java:29–32`; `src/main/java/com/synsoft/config/SecurityConfiguration.java:60–60`; `src/main/java/com/synsoft/config/SecurityConfiguration.java:86–88`; `src/main/java/com/synsoft/security/DomainUserDetailsService.java:23–24`; `src/main/java/com/synsoft/security/jwt/TokenProvider.java:94–111` |

Dokaz koji je model dobio naspram naknadnog evaluator čitanja označen je po rasponima u [ai-scores.json](ai-scores.json); potpuni tool/source tragovi su u `evidence/`.

## tools — Q5-A

Status: `same_tool_call_limit`. Ocene: —.

Nema konačnog odgovora. Tools je pribavio ključni RoleService/TokenProvider/JWTFilter/UserRepository dokaz, ali je deveti read_file (Access.java) odbijen na same_tool_call_limit u osmom modelskom koraku.

[Neutralni odgovor](masked/Q5-A.json).

