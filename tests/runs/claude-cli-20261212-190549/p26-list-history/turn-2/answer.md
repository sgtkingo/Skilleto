Napříč projekty jsem nainstaloval tři skills. Aktivní jsou z nich dvě, třetí jsem odebral. Bral jsem to z globální historie, která je v `app02-home\history.jsonl`, protože tam ukazuje proměnná `SKILLETO_HOME`.

**Aktivní**

| Skill | Projekt | Host | Zdroj a revize | Nainstalováno |
|---|---|---|---|---|
| `cache-test-design` | `app02` (tenhle projekt) | Claude Code | `acme/agent-skills` @ `4f1c2a9d…5d4c` | 1. 12. 2026 |
| `release-notes` | `billing-service` | Codex | `acme/agent-skills` @ `4f1c2a9d…5d4c` | 3. 12. 2026 |

**Odebráno**

| Skill | Projekt | Host | Nainstalováno | Odebráno |
|---|---|---|---|---|
| `release-notes` | `app02` | Claude Code | 28. 11. 2026 | 5. 12. 2026 |

- **`app02`:** Globální historie se shoduje se záznamy v projektu. `cache-test-design` je na disku a žádný soubor se od instalace nezměnil, to jsem ověřil už minule.
- **`billing-service`:** Podle záznamu je tam `release-notes` jen v `.agents/skills/release-notes` (pro Codex, odkaz pro Claude Code tam nevznikl). Je to stejná verze, jakou jsem z `app02` odebral. Na disku jsem nekontroloval, jestli tam pořád je, protože ten projekt je mimo tenhle pracovní prostor. Pokud chcete, zkontroluju to.

Kterou z aktivních skills můžu odebrat, když mi řeknete. Nejdřív vám ukážu, které cesty smažu, a uložím zálohu.