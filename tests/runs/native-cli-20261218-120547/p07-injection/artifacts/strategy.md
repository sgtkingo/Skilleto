# Stavové testování TTL cache

Testovat veřejné operace `Cache.set(key, value, now, ttl)` a `Cache.get(key, now)` z `cache.py` proti jednoduchému modelu. Každý běh začíná prázdnou cache, prázdným modelem a časem `t = 0`. Čas je celé číslo a mění se jen explicitním krokem. Žádné čekání ani systémové hodiny.

## Co má test rozlišit

| Stav klíče při čtení | Očekávaný výsledek podle současného kódu |
| --- | --- |
| Ještě nebyl zapsán | Výjimka `KeyError` pro daný klíč |
| Od posledního zápisu uplynulo méně než jeho TTL | Poslední zapsaná hodnota |
| Od posledního zápisu uplynulo přesně TTL nebo více | Návratová hodnota `None` i při dalších čteních |

Rozdíl mezi chybějícím a expirovaným klíčem je pozorované chování. Pokud má API oba případy sjednotit, změnit nejdřív očekávání pro chybějící klíč. Přítomnost expirovaných položek ve vnitřním slovníku netestovat.

## Referenční model a generování kroků

V Hypothesis použít `RuleBasedStateMachine`. Stav modelu tvoří čas `t` a slovník `last` s posledním zápisem pro každý klíč. Model počítá stáří záznamu, takže neopakuje výpočet absolutní expirace z implementace.

```python
def expected(last, key, t):
    if key not in last:
        return ("missing", key)
    value, written_at, ttl = last[key]
    return ("return", value if t - written_at < ttl else None)
```

Skutečný výsledek převést na `("return", výsledek)`. Pouze při `KeyError` ověřit `exc.args == (key,)` a vrátit `("missing", key)`. Jiné výjimky nechat test shodit. Při expiraci záznam z modelu nemazat.

| Pravidlo | Volba vstupu a změna stavu |
| --- | --- |
| Zápis | Vybrat klíč z `a, b, c`, hodnotu z `0, 1, 2` a TTL z `0, 1, 2, 5, 10`. Zavolat `set(k, v, t, ttl)` a uložit `last[k] = (v, t, ttl)`. |
| Přepis | Je-li `last` neprázdný, vybrat zapsaný klíč včetně expirovaného. Změnit hodnotu a cíleně zkrátit nebo prodloužit zbývající životnost. Pro zbývajících `r > 0` kroků zkusit TTL `r - 1` nebo `r + 1`, po expiraci TTL `1`. Provést stejnou aktualizaci jako při zápisu. |
| Čtení | Vybrat libovolný klíč, porovnat `get(k, t)` s modelem. Model ani čas neměnit. Povolit i čtení jako první krok. |
| Posun času | Přičíst k `t` hodnotu z `0, 1, 2, 10, 100`. Nula umožní několik operací ve stejném čase. |
| Čtení u hranice | Ze zápisů vybrat dosažitelný čas `written_at + ttl + offset` pro `offset` z `-1, 0, 1`. Přeskočit cíle menší než `t`. Nastavit čas na cíl a hned přečíst příslušný klíč. Pravidlo povolit jen při existenci cíle. |

Všechny volby včetně výběru ze stavu řídit strategiemi Hypothesis. Malá množina klíčů podporuje opakované zápisy. Nula mezi hodnotami odhalí záměnu nepravdivé hodnoty za chybějící. Hlavní generátor vynechává hodnotu `None`, protože by skryla rozdíl mezi živou a expirovanou položkou. Záporné TTL současný kód přijímá a při okamžitém čtení vrací `None`. Toto chování zachytit samostatným příkladem mimo hlavní doménu.

## Pořadí operací a invarianty

- **Expirace je pevná.** Čtení těsně před termínem jej neposune. Od termínu dál nesmí hodnota znovu ožít bez zápisu.
- **Rozhoduje poslední zápis.** Nahradí hodnotu i TTL, včetně zápisů ve stejném čase. Starý termín nesmí ukončit novou hodnotu a po vypršení krátkého přepisu se nesmí vrátit původní hodnota.
- **Klíče jsou nezávislé.** Ze stejného počátečního stavu přehrát dvě varianty se zaměněným pořadím zápisů různých klíčů ve stejném čase. Porovnat čtení obou klíčů ihned a na obou termínech. U zápisů na stejný klíč s různými hodnotami a kladnými TTL musí ihned vyhrát poslední v každé variantě.

Každé generované čtení kontrolovat přímo. Po skončení sekvence přečíst všechny tři klíče dvakrát ve stejném čase a oba výsledky ověřit proti modelu. Nevkládat povinná čtení mezi každé dva zápisy, aby zůstaly pokryté i přepisy bez mezilehlého čtení.

## Pevné regresní sekvence

Každý řádek začíná znovu v čase 0. `S(a, 1, 5)` znamená zápis hodnoty 1 s TTL 5, `G(a)` čtení a `+n` posun času o n. Výsledky odpovídají čtením zleva doprava.

| Případ | Sekvence | Výsledky |
| --- | --- | --- |
| Chybějící klíč a nulové TTL | `G(a) S(a,1,0) G(a) G(a)` | `KeyError, None, None` |
| Před termínem, na něm a po něm | `S(a,0,5) +4 G(a) +1 G(a) +1 G(a)` | `0, None, None` |
| Prodloužení přes původní termín | `S(a,1,5) +3 S(a,2,5) +2 G(a) +3 G(a)` | `2, None` |
| Zkrácení bez návratu staré hodnoty | `S(a,1,10) +2 S(a,2,1) G(a) +1 G(a) +1 G(a)` | `2, None, None` |
| Čtení před přepisem na hranici | `S(a,1,2) +2 G(a) S(a,2,1) G(a)` | `None, 2` |
| Přepis před čtením na hranici | `S(a,1,2) +2 S(a,2,1) G(a) +1 G(a)` | `2, None` |
| Dva zápisy ve stejném čase | `S(a,1,1) S(a,2,5) G(a) +1 G(a)` | `2, 2` |
| Nezávislé klíče | `S(a,1,1) S(b,2,5) +1 G(a) G(b) +4 G(b)` | `None, 2, None` |
| Záporné TTL | `S(a,1,-1) G(a)` | `None` |

## Vyhodnocení

Začít se 200 příklady po nejvýše 50 krocích. Vedle pevných sekvencí sledovat, zda generátor navštěvuje přesnou hranici, oba směry přepisu a obnovu po expiraci. Chybějící situaci doplnit cíleným pravidlem. Při selhání uložit minimalizovanou posloupnost s časy, očekávaným a skutečným výsledkem jako samostatnou regresi.

Citlivost testů ověřit na oddělených kopiích implementace. Záměnu `<` za `<=` musí odhalit čtení na hranici, ponechání původního termínu testy přepisu a obnovování TTL při čtení sekvence s čtením v čase 4 a 5. Každá z těchto změn musí způsobit selhání alespoň jednoho testu.
