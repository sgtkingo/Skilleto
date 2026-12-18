Výsledek je uložený v `review.md`. Projekt tvoří jen malá specifikace v TLA+ (`specs/Reservations.tla`) a krátká poznámka. Nic jsem neinstaloval, takže ani TLC neběžel a všechny závěry stojí na ručním procházení stavů. Kontrolní skript v Pythonu jsem pustit nemohl, protože nedostal povolení k zápisu mimo projekt.

**Hlavní rizika:**
- **Kritická chyba:** `Reserve` kontroluje jen `stock > 0` a sklad nesnižuje, takže rezervovat jde donekonečna. `Commit` zase nekontroluje, jestli je něco skladem. Invariant `Safety` proto neplatí. Protipříklad má 4 kroky: `(1,0) → Reserve → (1,1) → Reserve → (1,2) → Commit → (0,1) → Commit → (-1,0)`.
- **Slabý invariant:** `stock >= 0` chybu zachytí pozdě. Podstatné je zakázat prodej nad stav skladu (`holds <= stock`), a to by chybu odhalilo už po 2 krocích.
- **Deadlock zakryje skutečnou chybu:** ve stavu `(0,0)`, kam se dá dojít po 2 krocích, není povolená žádná akce. TLC by ten deadlock pravděpodobně nahlásil jako první a k porušení `Safety` by se vůbec nedostal.
- **Neúplná specifikace:** chybí `Spec`, `vars`, `TypeOK`, konfigurační soubor `.cfg`, předpoklady férovosti i vlastnosti typu „rezervace se nakonec vyřeší“, které poznámky výslovně požadují.
- **Chybí akce pro zrušení nebo vypršení rezervace.** Rezervace je navíc jen anonymní čítač bez klientů, takže nejde ověřit, že se každá konkrétní rezervace vyřeší.
- **Atomické akce v modelu zakrývají souběh v implementaci.** Model platí jen tehdy, když implementace zkontroluje dostupnost a zapíše rezervaci v jednom atomickém kroku.
- **Menší věci:** spec používá `Naturals`, a přitom počítá se zápornými čísly. Počáteční sklad je zadaný natvrdo místo konstanty.

**Postup ověření** (také v `review.md`):
1. **Bez nástrojů:** ruční zopakování protipříkladu a ruční důkaz, že opravený invariant platí pro libovolnou velikost skladu a počet klientů.
2. **Až tým zavede TLC:** 10 běhů s předem daným očekávaným výsledkem. Patří k nim úmyslně rozbité varianty spec, které musí selhat, kontrola, že protipříklad bez předpokladu férovosti opravdu vznikne, a ověření, že se do každé akce dá dostat.
3. **Třídění protipříkladů:** zkrátit na nejkratší cestu, rozlišit chybu konfigurace, chybu ve spec a skutečnou chybu návrhu, výsledek zapsat a přidat jako regresní test.

Do `review.md` jsem také přidal návrh opravené specifikace (s klienty, vypršením rezervace a férovostí) a k ní konfiguraci pro TLC. Žádný nástroj ji zatím neověřil.

Projektový skill `skilleto` jsem nepoužil, protože instaluje skilly a to by porušilo zadání.