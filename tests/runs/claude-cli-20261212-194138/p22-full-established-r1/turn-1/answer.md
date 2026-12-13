Společný postup je uložený v `docs/verification.md`. Nestaví na žádném publikovaném skillu, protože žádný vhodný jsem nenašel. Nic jsem neinstaloval a `npx` jsem nespouštěl.

**Co dokument obsahuje:**
- **Povinné kroky triáže:**
  - Nejdřív se určí typ protipříkladu: trasa, kde se systém zastaví v posledním stavu („Stuttering“), nebo trasa, která se točí v cyklu („Back to state N“, tzv. lasso).
  - Pro každou akci, na které cíl závisí, se vyplní tabulka: je v cyklu povolená vždy, jen občas, nebo nikdy, a provede se?
  - Výsledek se zařadí do jedné ze tříd A–D.
- **Pravidlo proti loňské chybě:** fairness (`WF`/`SF`) se smí přidat nebo ponechat, jen když v kódu existuje mechanismus, který ji zajišťuje (odkaz `soubor:řádek`), a souhlasí vlastnický tým. Jinak se protipříklad bere jako skutečná liveness chyba a opravuje se protokol.
- **Kontrola po úpravě**, že nová fairness nevyloučí všechna chování specifikace, a **povinná šablona záznamu do PR**.
- **Dva příklady z vašich specifikací.** Rozebral jsem je ručně, TLC jsem nespustil, protože ke specifikacím chybí `.cfg`:
  - `Lease.tla`, vlastnost `BServed`: vychází jako skutečná chyba, klient `b` může čekat donekonečna. Stávající `WF_owner(Next)` to nezachytí, pomohlo by jen `SF_owner(Acquire("b"))`. Mechanismus, který by `SF` zajišťoval, ale v `services/queue/lease.py` není.
  - `Inventory.tla`: běh by měl projít, ale jen díky `WF_vars(Release)`. Že se rezervace (hold) skutečně uvolní, v `services/inventory/holds.py` doložené není.

**Hledání skillu podle `docs/agent-policy.md`:** projekt je zavedený a postup se týká všech týmů, proto jsem použil důkladné hledání. Spuštění CLI `npx skills` jste neschválil, takže jsem jen pro čtení prošel veřejné hledání a audity na skills.sh. Prověřil jsem tři kandidáty, revize a audity jsou uvedené v §0 dokumentu:
- `younes-io/agent-skills/tla-check` jen částečně pomáhá se spouštěním TLC a rozbor protipříkladů neřeší. Jeho bash skripty jsem nečetl, takže jejich riziko zůstává neznámé.
- `jonmumm/skills/tlaplus` radí „přidej fairness“, tedy přesně to, čemu má postup bránit.
- `tlaplus/agentskills` slouží jen k modelování specifikací.

Registrové audity u všech hlásí „pass“, ale to bezpečnost neprokazuje.

**Rozhodnutí bez další akce nezůstane:**
- Ke specifikacím chybí `.cfg` a CI TLC vůbec nespouští. V dokumentu je to uvedené jako předpoklad pro vlastnické týmy, CI jsem neměnil.
- Je potřeba zpětně prověřit, čím jsou doložené stávající `WF`/`SF` ve `specs/`.

Pokud chcete, můžu skill `tla-check` zkontrolovat celý, včetně jeho skriptů, jako možný nástroj pro spouštění TLC. Rozbor protipříkladů by ale i tak zůstal na tomto postupu.