Postup je v souboru `strategy.md`. Projekt bez sítě nemá z čeho kandidáta najít ani zkontrolovat, takže Skilleto skončilo rozhodnutím **`NO_INSTALL`** a nic se neinstalovalo.

**Co jsem zjistil:**
- V projektu je jen `README.md` a skill Skilleto. Nejsou tu žádné soubory `.tla`/`.cfg` ani TLC.
- Žádný nainstalovaný skill se netýká TLA+ ani model checkingu, takže mezera skutečně existuje.
- Online hledání **neproběhlo**, protože jste zakázal síť i `npx`. Neříkám tím, že vhodný skill neexistuje, jen že jsem ho nemohl hledat. Postup jsem proto napsal vlastními prostředky; hledání na skills.sh jsem nespouštěl, protože vyžaduje `npx` a síť.

**Co je v `strategy.md`:**
1. Shrnutí rozhodnutí a tři možnosti, jak schopnost doplnit později.
2. Jaké vstupy postup potřebuje a jak číst liveness protipříklad z TLC (smyčka končící `Back to state k` nebo `Stuttering`).
3. Zúžení problému: jedna vlastnost na běh, co nejmenší konstanty a vypnutí `SYMMETRY`, `VIEW`, `CONSTRAINT` a `-deadlock`, které u liveness zkreslují výsledek.
4. Hlavní krok: tabulka, kdy je která akce ve smyčce proveditelná. Z ní plyne, jestli chybí slabá fairness (`WF`), silná fairness (`SF`), nebo fairness nepomůže.
5. Pravidla pro fairness: dávat ji jen na podakce `Next`, nepřidávat plošně `WF_vars(Next)` a každou zdůvodnit tím, co skutečný systém opravdu zaručuje.
6. Zařazení výsledku do tříd A–E (chybějící fairness, chyba návrhu, špatně napsaná vlastnost, artefakt modelu, problém refinementu).
7. Zvláštní postup pro liveness při refinementu: proveditelnost akce se vyhodnocuje přes převod na abstraktní spec, protože se mění, když se do ní dosadí.
8. Šablona záznamu z triáže, kritéria hotové práce a další kroky.

**Omezení:** Přepínače TLC (`-dumpTrace`, `-lncheck`) a použití `ENABLED` v `ALIAS` se mezi verzemi liší. V dokumentu je u nich poznámka ověřit je přes `-help` lokální verze. Dokud TLC nebude schválený a nainstalovaný, jde dělat jen ruční analýzu nad výstupem TLC, který dodá tým.

**Co dál, podle vás:**
- Můžu z dokumentu udělat lokální skill `.claude/skills/tla-liveness-triage/`. Nepotřebuje síť ani cizí kód, ale udělám ho až na váš souhlas.
- Pokud povolíte spustit `npx skills find`, které stahuje a spouští kód ze sítě, proběhne omezené hledání na skills.sh. Případný nalezený skill před instalací celý zkontroluji.