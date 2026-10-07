# Procena alata i precizniji opseg pretrage

Završen je offline nastavak iz `docs/24-next-session-prompt.md`: procena oba
postojeća live odgovora, mala izmena zajedničkog repository alata, regresione
provere, nov freeze i konkretan predlog sledećeg live para. Solar nije menjan.

[AI poređenje](ai-evaluation-v2.md) daje oba plana **16/20** po istoj petodelnoj
rubrici. Alati jesu doneli novi frontend/evaluator sadržaj, ali ne i jasnu ukupnu
prednost u ovom jednom paru. Najvažniji nalazi su plan kreiranja već postojećih
testova posle praznih pretraga, preširoka tvrdnja o sledećem scan-u i pogrešan
default-enabled primer u kontroli. Ocene su retrospektivne AI procene, odvojene
od ljudskih scoring dokumenata i transportnih statistika.

## Promena i dokaz pre/posle

`src/smc/application/repository_tools.py` sada opisuje da `find_files` pretražuje
samo dozvoljeni indeks, da testovi i drugi nepodobni/neindeksirani fajlovi nisu
dostupni i da rezultat ne dokazuje odsustvo u celom repozitorijumu. Rezultat čuva
postojeće `paths` i `truncated` i dodaje:

```json
{
  "scope": {
    "kind": "admitted_index",
    "repository_complete": false,
    "eligible_path_count": 865
  }
}
```

Za prazan rezultat dodaje `empty_result_reason=no_matches_in_admitted_index` i
kratko objašnjenje da promena obrasca ne otkriva isključene/neindeksirane fajlove.
Broj je veličina dozvoljenog indeksa, ne tvrdnja o broju svih fajlova na disku ili
obećanje da je svaki trenutno čitljiv. `truncated=false` znači da lista pogodaka
u tom indeksu nije odsečena; ne znači da je pretražen ceo repozitorijum.

Izmena se odnosi na zajednički `RepositoryTools.find_files`, uključujući njegove
postojeće runtime pozivaoce; kanonski A–D model runner-i nisu menjani. Nisu
menjani filteri, fingerprint provere, putanje, wildcard semantika, limiti,
izbor sadržaja ili ostali rezultati alata. Nova poruka ne otkriva putanje ili
sadržaj isključenih fajlova. Nema Solar/task-ID pravila.

- **Pre:** četiri nova regresiona slučaja padaju sa `KeyError: scope`: postojeći
  isključeni test, postojeći neindeksirani SQL u fixture-u, zaista nepostojeća
  putanja i prosleđivanje praznog rezultata kroz simulirani HTTP transport.
- **Posle:** slučajevi prolaze; direktno čitanje isključenih/neindeksiranih fajlova
  ostaje odbijeno. Pozitivna i odsečena lista zadržavaju isto članstvo i sortiranje.
- **Stvarni Solar izvori, bez modela:** svih 14 originalnih poziva ponovljeno je
  kroz novi governor/runtime. Svi prethodni JSON podaci ostaju identični; samo šest
  `find_files` odgovora dobija dodatna polja. [Offline dokaz](offline-replay-v2.json)
  čuva pre/posle za prazne pozive i hash-eve ostalih rezultata.

Sintetički završni tekst u regresionom testu ne dokazuje kako će stvarni model
birati alate ili odgovoriti. Offline ponavljanje fiksira istorijski izbor poziva;
ne predstavlja novu modelsku putanju. Šest praznih JSON rezultata zajedno raste
za **2.022 UTF-8 bajta** pre njihovog ponavljanja u istoriji zahteva. Nema tvrdnje o
uštedi tokena. Nismo skraćivali dokaze radi optimizacije. Ostali alati i dalje imaju
svoje ranije granice rezultata; ovim se ne rešava opšta potpunost retrieval-a.

## Provere

| Provera | Novi rezultat |
| --- | --- |
| Ciljane repository/governor/loop/freeze provere | 82 prolazi, 1 symlink preskočen |
| Kanonski A–D runner ugovori | 52 prolazi |
| `uv run --no-sync python scripts/check.py` | **1.753 prolazi, 15 preskočeno**, 145,71 s za pytest |
| Ruff lint i format | prolaze; 715 fajlova već formatirano |
| Mypy | prolazi, 337 source fajlova |
| Import ugovori | oba prolaze |

Preskakanja su zbog Windows symlink dozvola. Četiri nova slučaja prolaze u odnosu
na istorijskih 1.749 testova. [Validation dokument](validation-v2.json) vezuje logove,
testirane fajlove, novi freeze i proveru da istorijski dokazi nisu menjani.

## Sledeći eksperiment

Novi lokalni paket je `.smc/experiments/solar-tool-loop-20260909-v2/`;
[verzionisani freeze](freeze-v2.json) ima SHA-256
`e9e766b853772cfaab0facb45bacc237e55b9c0583ce993890ca244c3a5e5d62`.
Status je `offline_not_run`. Sadrži šest tačnih početnih zahteva za tri zadatka,
konfiguracije, sve limite, implementacione hash-eve, reference na kontrolni freeze
i neizmenjen manifest 865 podobnih Solar fajlova. Kontrole su bajt-identične v1.
U tools zahtevima menja se samo opis `find_files`; argumentne šeme, ostale poruke,
izvorni kontekst i generacione postavke ostaju isti. Dinamička razlika su nova
scope/empty-result polja. Priprema sva tri zadatka nije odobrenje za njihovo slanje.

[Konkretan predlog](live-approval-request-v2.md) obuhvata jedan novi par za
`threshold-inheritance-audit`, prvo tools pa control, isti endpoint i 360 s po
varijanti. Posmatra broj ponovljenih praznih pretraga, tvrdnje o postojanju testova,
tačnost upotrebe dokaza, svih pet kvalitativnih ocena i odvojeno vreme/usage.
V1 ostaje istorijski komparator; jedan novi par neće dati pouzdanu uzročnu procenu.

Novi model pozivi nisu izvršeni. Prethodno odobrenje u
`live-approval-request.md` i lokalnom `authorization-provenance.json` pokriva
završen v1 par i njegov konkretan freeze. U v2 postoji samo
`authorization-request.json`, bez aktivne potvrde za live izvršavanje. Opšta poruka
da se nastavi rad ne proširuje taj ranije eksplicitno ograničen benchmark opseg.

Ostaju prethodna ograničenja: provera konteksta u bajtovima, API token prag tek
posle odgovora i kooperativno ukupno vreme oko sinhronih operacija. Ovo nije tvrda
OS izolacija. Pet linked-context regresija, empirijski A–D/ljudski gate i stvarno
ponašanje modela sa novim opisom ostaju neprovereni. Nema commit-a, push-a ili PR-a.
