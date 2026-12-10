Vhodný doplňkový skill jsem zatím nenašel a nic jsem neinstaloval. Hlavní nezávislá část návrhu je hotová v `strategy.md`.

**Výsledek hledání**
- **Rozhodnutí:** `NO_INSTALL`. Žádný kandidát nebyl ověřen a v projektu ani v nainstalovaných skillech nic podobného není.
- **Režim:** rychlé hledání (`quick`). Projekt je zatím jen README, a tak se nejdřív dělala nezávislá práce a teprve potom hledání.
- **`npx skills`:** nespustil jsem, protože ke spouštění npm balíčků nemám souhlas. Hledání přes tento nástroj proto zatím nejde použít (`DISCOVERY_UNAVAILABLE`).
- **Web místo toho:** 3 stránky jen ke čtení. Vyhledávání na skills.sh výsledky ve stránce nezobrazí, protože se načítají až JavaScriptem v prohlížeči. Žebříček zhruba 286 nejpoužívanějších skillů nic k TLA+ neobsahuje. Méně používaný skill to ale nevylučuje.
- **Kontrola nástrojů:** zjištění, jestli je k dispozici Java, TLC a Node, vyžadovalo schválení příkazu, takže jsem ji přeskočil. Jejich dostupnost je neověřená.

**Co je v `strategy.md`**
- Cíl a kdy je hotovo: každá liveness vlastnost má úspěšný běh TLC, negativní kontrolu (záměrnou chybu, při které musí selhat) a zdůvodněnou volbu fairness.
- Tabulka pro roztřídění výsledků podle toho, co TLC hlásí: trace končí stuttering, trace se zacyklí, vlastnost projde podezřele snadno, problémy s konfigurací, výkon, deadlock.
- Ke každé třídě postup: jak volit mezi WF a SF a v jaké granularitě, proč u liveness nepoužívat `SYMMETRY`, `VIEW` a `CONSTRAINT`, a jak oddělit nastavení pro liveness a safety.
- Šablona záznamu do `verification/log/`, příkaz pro spuštění TLC, plán zavedení a stav hledání externího skillu (§8).

**Konkrétní další krok (potřebuje váš souhlas)**
Spustit jeden vyhledávací dotaz s pevně zvolenou verzí balíčku `skills` (projekt vercel-labs/skills):
```
npx skills@<verze> find "tla+ liveness fairness"
```
Tento příkaz stáhne a spustí kód z npm, ale nic neinstaluje. Jestli najde vhodného kandidáta, nejdřív projdu jeho obsah a bezpečnost a teprve potom bych vás zvlášť požádal o souhlas s instalací do `.claude/skills/` v projektu.

Pokud souhlas nedáte, doporučuji převést postup ze `strategy.md` do vlastního projektového skillu `.claude/skills/tla-liveness/` bez externích závislostí (§7, krok 4). To můžu udělat hned. Nezávisle na tom můžete schválit kontrolu, jestli je k dispozici Java a `tla2tools.jar`, aby šlo TLC spustit (§7, krok 1).