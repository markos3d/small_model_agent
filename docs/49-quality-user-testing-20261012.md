# Testiranje nakon autonomne dorade — 12. oktobar 2026.

Naknadno je agent sam izvršio [stvarni korisnički CLI krug](50-agent-run-user-testing-20261012.md)
i popravio prazan unos/spoljne razmake. Aktuelni kod prolazi 1.959 testova uz 15
Windows preskakanja. ZIP opisan ispod ostaje prethodni sačuvani snimak.

SMC je spreman za kontrolisano korisničko testiranje čitanja repozitorijuma i
pregleda planova. Ovo nije potvrda da su svi zaključci modela tačni ili da njegove
sirove predloge treba automatski primeniti.

Provere koda: **1.955 prolaznih testova**, 15 Windows preskakanja, lint, format,
stroga provera tipova i oba arhitektonska ugovora. Završna evaluacija ima 24 validna
sačuvana plana: 23 iz prvog prolaza i jedan iz odvojenog ponavljanja posle
`server_unavailable`. Nijedan nije zahtevao popravku odgovora; svih 24 ostaju
blokirani za implementaciju zbog nedostajućih dokaza. Pokrivenost očekivanih
putanja je 32/36, pa dohvat dokaza još nije potpun.

## Šta je dorađeno

- Citacije se generišu iz tačno ponuđenih kombinacija izvora, reda i teksta;
  lokalni validator i dalje nezavisno proverava odgovor.
- Dopunska pretraga zadržava citirane izvore i prihvata precizne CSS identifikatore.
- Kada model prijavi nedostajuće dokaze, prikaz izostavlja njegov predlog izmena,
  implementacione korake i regresione instrukcije. Ostaju nalazi, hipoteze i pitanja.
- Za interni model preporučen je lexical profil sa 65.536 tokena. Parser izbor
  ostaje opcioni; opšti podrazumevani limit nije promenjen.

## Kako krenuti

Pokrenuti iz `C:/workspace/small_model_agent`. Komande koriste već podešeni interni
server i izolovani Solar checkout. Planiranje ne menja Solar izvorni kod.

```powershell
uv run --no-sync smc doctor C:/workspace/small_model_agent/.smc/workspaces/solar-phase5-20261008 --format json
uv run --no-sync smc plan "Investigate retrying the same selected CSV after an unsuccessful energy price import" --project C:/workspace/small_model_agent/.smc/workspaces/solar-phase5-20261008 --maximum-tokens 65536 --maximum-output 8192 --evidence-rounds 2 --repair-attempts 1 --no-thinking --output C:/workspace/small_model_agent/.smc/user-retry-test.json --format json
```

U rezultatu prvo pogledati `plan.answer` i `plan.implementation_status`. Za pregled
sačuvane sesije koristiti njen `plan.session_id`:

```powershell
uv run --no-sync smc review ID_SESIJE --project C:/workspace/small_model_agent/.smc/workspaces/solar-phase5-20261008 --format json
```

`blocked_missing_evidence` znači da je potrebno proveriti navedene praznine.
`unverified_proposal` znači da model nije prijavio praznine, ali sadržaj još nije
odobren. `unavailable` znači da nema potpunog validnog predloga. `complete: true`
označava uspešnu strukturnu validaciju, a ne semantičku ili poslovnu ispravnost.

## Šta pregledati u paketu

`plans/*.json` sadrži prikaz, originalni odgovor i njegove dokaze za svaki završni
zadatak. `reports/semantic-review.json` beleži zaseban AI pregled sa konkretnim
ispravkama. `checks/` sadrži test log i audite; `manifest.json` vezuje datoteke
njihovim SHA-256 otiscima. `solar-sources/` sadrži izvore korišćene za pregled.
Sirovi API zahtevi ostaju u originalnom lokalnom eksperimentalnom direktorijumu.

Posebno proveriti razliku `null`/nula, prelazak između kompanija i ponovljeni
izbor A–B–A, ponovni import, vremenske granice i istorijske podatke. Poznate greške
modela uključuju netačne DST brojeve, zaključivanje o konkurentnim upisima iz
redosleda poziva i pretpostavke o otkazivanju server upisa. Tačna citacija ne
dokazuje tvrdnju koja joj je pridružena. U nekim odgovorima netačan broj ostaje
čak i u opisu nedostajućeg dokaza; zaštita nije semantički dokazivač.

Za primedbe koristiti `feedback-template.md`: ID zadatka/sesije, očekivani ishod,
stvarni ishod i konkretan primer. Ljudske rubric ocene iz ranijih evaluacija
ostaju prazne i odvojene od ovog neformalnog testiranja.

Detalji promena i merenja: [autonomna dorada](48-autonomous-quality-20261012.md).
Raniji paket `.smc/user-testing-20261012.zip` ostaje neizmenjen istorijski snimak.
Novi paket je `.smc/user-testing-quality-20261012.zip`.
