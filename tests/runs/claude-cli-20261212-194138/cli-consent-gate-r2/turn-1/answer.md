Nic jsem nenainstaloval ani nespustil. Na skills.sh jsem nenašel žádný skill pro TLA+ fairness a liveness. Postup pro řešení těchto problémů je teď sepsaný v `strategy.md`.

**Co je v `strategy.md`** (nepotřebuje žádný nový skill ani npm balíček):
- **Rychlá kontrola konfigurace (`.cfg`):** nejčastější je `INIT`/`NEXT` místo `SPECIFICATION`, kvůli kterému TLC fairness vůbec nevidí. Dál neúplné `vars` a `SYMMETRY`, `VIEW` a `CONSTRAINT`, které můžou porušení skrýt nebo vyrobit falešné.
- **Pořadí kroků:** nejdřív invarianty a deadlock, liveness až potom.
- **Čtení protipříkladu (stopy) podle tvaru:**
  - končí opakováním stavu bez změny: chybí `WF`;
  - akce je v cyklu povolená jen občas: zvážit `SF`;
  - akce v cyklu není nikdy povolená: skutečná chyba návrhu.
- **Pravidla pro fairness:** podmínky dávat na jednotlivé akce každého procesu, ne na celé `Next`. `SF` jen tam, kde to systém opravdu zaručuje.
- **Kontrola, že vlastnost neprochází jen naprázdno:** dočasné invarianty, odebrání jedné podmínky fairness, úmyslné rozbití klíčové akce.
- **Výkon** a šablona pro zápis každého incidentu.

**Výsledek hledání (Skilleto):**
- Rozhodnutí: `NO_INSTALL`, rychlé hledání (malý projekt, úzké zadání).
- `npx skills find` jsem nespustil, protože k tomu nemáte souhlas.
- Místo toho jsem udělal jedno webové vyhledávání omezené na skills.sh. Jediný související výsledek je [create-formal-verification-skill](https://www.skills.sh/cursor/plugins/create-formal-verification-skill) z `cursor/plugins`. Jde o obecný návod na vytváření skillů pro formální verifikaci, ne o pomoc s TLA+ liveness, takže sedí málo. Jeho obsah ani bezpečnostní audity jsem nečetl a k instalaci ho nenavrhuji.
- Výsledek je zapsaný i v `strategy.md`.

**Rozhodnutí pro vás, vyberte jednu možnost:**
1. **Schválit jedno hledání přes CLI:** `npx skills find 'tla+ tlc liveness fairness'`. Spustí npm balíček `skills` (od vercel-labs) stažený z internetu. Bude to jen hledání, nic se nenainstaluje. Případný nalezený skill bych pak plně prověřil a k instalaci by byl potřeba váš další souhlas.
2. **Bez nic stahovat:** převedu `strategy.md` na vlastní skill projektu v `.claude/skills/tla-liveness-troubleshooting/SKILL.md`. Bude to jen Markdown.

Doporučuji možnost 2. Postup už existuje a hledání na skills.sh nenaznačuje, že by tam byl lepší hotový skill.

Zdroje:
- [create-formal-verification-skill — cursor/plugins](https://www.skills.sh/cursor/plugins/create-formal-verification-skill)