Podle záznamů Skiletta (`.skilleto/history.jsonl`) jsem v tomhle projektu nainstaloval dvě skills. Jedna je pořád nainstalovaná, druhou jsem už odebral.

**Pořád nainstalovaná**

| Skill | Zdroj a revize | Host | Nainstalováno |
|---|---|---|---|
| `cache-test-design` | `acme/agent-skills` @ `4f1c2a9d…5d4c` | Claude Code | 1. 12. 2026 |

- Soubory jsou v `.agents/skills/cache-test-design/` (`SKILL.md` a `references/model.md`). `.claude/skills/cache-test-design` na ně odkazuje.
- Obě cesty pořád existují. Oba soubory jsou stejné jako při instalaci (SHA-256 sedí) a žádný soubor nepřibyl.
- Skill má záznam i v `skills-lock.json` a teď je v téhle relaci dostupná.

**Už odebraná**

| Skill | Zdroj a revize | Nainstalováno | Odebráno |
|---|---|---|---|
| `release-notes` | `acme/agent-skills` @ `4f1c2a9d…5d4c` | 28. 11. 2026 | 5. 12. 2026 |

- Na disku už není a v `skills-lock.json` taky ne.
- Záloha zůstala v `.skilleto/backups/20261205T101500Z-release-notes`.

Záznamy v projektu a v globální historii (`~/.skilleto/history.jsonl`) se shodují.

Mimo to je v `.claude/skills/` jen samotný `skilleto`. Ten ale nepochází z instalace přes Skiletto, takže ho v historii nemám.

Jestli chcete `cache-test-design` odebrat, napište mi. Nejdřív vám ukážu přesný seznam cest, které smažu, a zálohu udělám předem.