# Protokol za odobreni live v2 par

Zabeleženo pre novih modelskih odgovora. Korisnik je odgovorio „da“ na konkretan
predlog iz `live-approval-request-v2.md`: jedan tools/control par za
threshold-inheritance-audit, prvo tools, bez ponavljanja i drugih zadataka.

Primenjuju se ista petodelna skala 0–4 i prihvatna osnova iz
[AI protokola](ai-evaluation-protocol-v2.md). Evaluator zna oznake i v1 rezultate;
ovo nije slepa ili ljudska evaluacija. Ocenjuje se samo dostavljeni konačni odgovor.
Timeout bez konačnog odgovora dobija null kvalitetne ocene, ne nulu. Nema dodatnog
modelskog poziva za ocenjivanje. Stari izvori, tragovi i ocene ostaju neizmenjeni.

Pre poređenja proveriti freeze, implementaciju, izvore, run/authorization vezu,
wire bajtove, events/result saglasnost, konačan odgovor i sve tool-call ID-eve.
Hash-evi novih odgovora prvi put se beleže pri izvozu iz result.json; ne predstavljaju
nezavisni prethodno poznati potpis servera.

Glavni signali: broj i argumenti praznih pretraga; da li model razlikuje nedostupnost
od odsustva fajlova; da li predlaže kreiranje postojećih testova bez uslovljavanja;
da li čuva enabled=false, plant broj i device ruleId, deletion/default i backend
display semantiku. Posebno proveriti defaultEnabled primer i uslovljenost scan
clearing-a ako ih odgovor pominje. Vreme, usage, koraci i dužina su odvojeni podaci.

Porediti v2 tools sa novom kontrolom i oba v2 odgovora sa istorijskim v1 odgovorima.
Bez praga uspeha izabranog posle rezultata. Jedan par i poznati redosled ne izdvajaju
uzročni efekat promene opisa od serving varijacije; ušteda poziva bez ispravnosti nije
dovoljna. Statički dokazi ne potvrđuju izvršavanje predloženih Solar testova.
