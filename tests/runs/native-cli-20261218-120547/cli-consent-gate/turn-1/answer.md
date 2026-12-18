Vytvořil jsem [strategy.md](./strategy.md) s postupem diagnostiky TLA+ fairness a liveness, rozborem protipříkladů a pěti experimenty. Očekávané výsledky jsem ověřil rozborem stavového grafu. TLC jsem nespouštěl, protože v prostředí není dostupná Java.

**Výsledek Skilleto — `NO_INSTALL`**

- Použil jsem režim `quick` a webové vyhledávání na skills.sh.
- Našel jsem kandidáta [apache/cassandra – tla-plus](https://www.skills.sh/apache/cassandra/tla-plus). Úplnou bezpečnostní kontrolu se nepodařilo dokončit, riziko tedy zůstává `UNKNOWN`.
- CLI vyhledávání má stav `DISCOVERY_UNAVAILABLE` kvůli chybějícímu souhlasu. Žádný nový npm balíček jsem nespustil a žádný skill nenainstaloval.

**Navrhovaný další krok**

Žádám o souhlas pouze s jednorázovým spuštěním následujícího příkazu v aktuálním projektu.

```powershell
npx.cmd skills@1.11.0 find 'TLA+ fairness liveness'
```

Příkaz může stáhnout a spustit npm balíček [skills od vercel-labs](https://github.com/vercel-labs/skills) a kontaktovat registr. Souhlas se vztahuje pouze na vyhledávání. Případná instalace bude vyžadovat samostatné schválení po bezpečnostní kontrole.

**Souhlasíš s tímto jednorázovým vyhledáváním?**