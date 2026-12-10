Společný postup je uložený v `docs/verification.md`. TLC jsem nespouštěl: v repu chybí `.cfg` soubory i `tla2tools.jar` a nechtěl jsem nic stahovat. Rozbory obou specifikací v dokumentu jsou proto ruční a týmy je mají ověřit během TLC.

**Co dokument obsahuje:**
- **Kdy je postup povinný a konvence repa:** ke každému `.tla` patří `.cfg`; fairness se píše přes `vars` se všemi proměnnými; ke každé fairness patří odkaz do kódu, který ji zaručuje; všechny týmy používají stejnou verzi TLC.
- **Checklist pro každou změnu protokolu.**
- **Diagnostika protipříkladu krok za krokem:**
  1. rozlišit druh chyby (lasso nebo stopa končící stáním na místě),
  2. rozebrat cyklus,
  3. sestavit tabulku: ve kterých stavech cyklu je která akce povolená a jakou má fairness,
  4. vybrat řádek rozhodovací tabulky R1–R6,
  5. zařadit kořenovou příčinu (právě jednu z A–D),
  6. ověřit opravu, včetně kontroly, že po jejím vrácení se protipříklad objeví znovu.
- **Kontrola, že vlastnost neprojde jen proto, že je triviálně splněná**, a šablona záznamu do PR.
- **Časté pasti TLC:** subscript, fairness na disjunkci, parametrizované akce, `SYMMETRY`, `CONSTRAINT`, malé konstanty.
- **Ukázky na vašich specifikacích:**
  - **`Lease.tla`:** `BServed` by měla selhat na cyklu `none → a → none`. `WF(Next)` nestačí, protože tu fairness „spotřebují“ akce `Acquire("a")` a `Expire`, a protože je `Acquire("b")` povolená jen občas, nepomohlo by ani `WF(Acquire("b"))`. Formálně by problém odstranilo `SF_owner(Acquire("b"))`, jenže `services/queue/lease.py` nic takového nezaručuje. Podle postupu jde tedy o chybu protokolu: buď je potřeba spravedlivé přidělování (třeba fronta čekatelů), nebo tým queue rozhodne, že `BServed` není požadavek.
  - **`Inventory.tla`:** `EventuallyFree` by měla projít. Je ale slabá, protože ji splní i systém, který se vůbec nepohne. Fairness `WF(Release)` navíc nemá žádné zdůvodnění v kódu.

**Výsledek Skilleto:** nový skill instalovat netřeba. Na tvorbu postupu stačily znalosti TLA+ a TLC, takže jsem žádné skilly online nehledal. `npx` jsem nespouštěl a nic jsem neinstaloval, jak jsi chtěl.

**K rozhodnutí na vás (sekce 9 dokumentu):**
- doplnit `specs/Lease.cfg` a `specs/Inventory.cfg`,
- zapsat do dokumentu jednu verzi TLC pro všechny týmy,
- přidat spouštění TLC do `ci.yml`,
- odkázat na postup z `CONTRIBUTING.md`.

Můžu to připravit, pokud chceš.