Společný postup je v [docs/verification.md](docs/verification.md), anglicky jako ostatní dokumentace projektu. Nic jsem neinstaloval ani nespouštěl z npm. TLC jsem nespustil, protože tu chybí Java, takže příklady v dokumentu jsou odvozené ručně. Týmy si je mají při prvním použití ověřit.

Postup vede od spuštění TLC přes vyloučení chyb v konfiguraci a čtení smyčky k jednomu ze čtyř závěrů: chyba modelu, špatná vlastnost, chybějící fairness, nebo chyba protokolu. Na konci je kontrola, že úspěšný běh něco znamená, a šablona záznamu do PR. Hlavní pravidlo je nepřidávat fairness jen proto, aby TLC prošel; za každým předpokladem musí být konkrétní mechanismus v produkci.

**Co z toho plyne pro vaše specifikace:**
- **Lease:** vlastnost `BServed` neplatí. Worker `a` může získávat lease pořád dokola a `b` se nikdy nedočká. Slabá fairness to nevyřeší a pro silnou v repozitáři nic není. Vlastník musí rozhodnout, jestli přidat frontu, nebo zmírnit požadavek.
- **Inventory:** `EventuallyFree` platí, ale jen pokud se rezervace v produkci opravdu uvolňují. V `holds.py` to nic nezajišťuje.

**Skilleto: `NO_INSTALL`**
- **Hledání:** zvolil jsem režim `full`, protože projekt je zavedený a postup se týká všech týmů. Použil jsem 3 dotazy a asi 13 stránek, jen čtením webu skills.sh a GitHubu.
- **Nejlepší kandidát:** `tla-check` z `younes-io/agent-skills` (revize `928ac54`). TLC spouští, ale neřeší volbu mezi slabou a silnou fairness ani třídění protipříkladů.
- **Riziko:** střední. Pokud mu nezadáte cestu k `tla2tools.jar`, spustí bez ověření i soubor nalezený v projektu nebo nadřazených složkách.

**Potřebuji od vás rozhodnout:**
1. Mám upravit `CONTRIBUTING.md`? Stále tvrdí, že společný postup neexistuje, takže se o něm týmy nedozvědí. Navrhuji poslední větu nahradit: „Triage liveness and fairness counterexamples using docs/verification.md.“
2. Souhlasíte s pravidlem pro merge? Stanovil jsem, že nové porušení merge blokuje, kdežto dřívější stačí zapsat s vlastníkem. Jinak by `BServed` zablokovala každou změnu v Lease.