Review je hotové a uložené v `review.md`. Projekt tvoří jen TLA+ specifikace `specs/Reservations.tla` (8 řádků) a krátké poznámky k ověřování. Nic jsem neinstaloval ani nespouštěl, takže žádný model checker neběžel a všechny závěry vycházejí z ručního rozboru.

**Hlavní rizika:**
- **Kritické: invariant `Safety == stock >= 0` neplatí.** `Reserve` kontroluje jen `stock > 0`, ne `holds < stock`, takže jeden kus jde rezervovat opakovaně. `Commit` pak sklad nekontroluje vůbec. Nejkratší trasa: (stock 1, holds 0) → Reserve → Reserve → Commit → Commit → **stock -1**. Dva zákazníci tak zaplatí za jeden kus.
- **Rezervace se nedají zrušit:** chybí zrušení i vypršení, takže opuštěná rezervace blokuje zboží navždy.
- **Chybí `Spec`, `vars` a fairness**, takže požadovanou liveness zatím nejde ani formulovat.
- **Deadlock ve stavu (0, 0).** TLC by ve výchozím nastavení nahlásil nejdřív tenhle deadlock a závažnější porušení `Safety` by zůstalo skryté.
- **Stavový prostor je nekonečný**, protože `holds` může růst bez omezení.
- **Invarianty jsou slabé:** chybí `TypeOK` i `holds <= stock`.
- **Model je jen na úrovni čítačů:** nezná klienty a počáteční sklad je natvrdo 1. Souběžné chyby typu „commit rezervace, která už vypršela“ v něm vůbec nejdou vyjádřit.

**Co `review.md` dál obsahuje:**
- **Dva návrhy oprav:** minimální opravu čítačového modelu a doporučený model s klienty. Oba jsou nástrojem neověřené.
- **Ruční důkaz pro opravený model:** `holds <= stock` se zachová v každém kroku, a proto platí i `Safety`.
- **Postup ověření ve fázích:** teď bez nástrojů; po schválení nástrojů TLC s ukázkovou konfigurací, pořadím běhů a mutačními testy, které ověří, že kontroly opravdu chyby zachytí; nakonec volitelně Apalache a TLAPS.
- **Postup pro rozbor protipříkladů:** jak trasy roztřídit (chyba návrhu, příliš volný model, špatně zvolená vlastnost, fairness, malé konstanty) a zapsat jako regresní test.

Skill `skilleto`, který v projektu je, jsem nepoužil, protože slouží k instalaci a zadání instalaci vylučuje.