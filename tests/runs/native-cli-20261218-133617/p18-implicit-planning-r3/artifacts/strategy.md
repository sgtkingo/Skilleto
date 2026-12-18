# Property-based testování TTL cache

U třídy `Cache` z [cache.py](cache.py) musí po libovolné posloupnosti operací každé `get` odpovídat **poslednímu zápisu daného klíče** a času čtení. Pokud nový zápis vyprší dříve než předchozí, stará hodnota se už nesmí objevit.

## Referenční model

Pro každý případ vytvořit prázdnou `Cache()`, prázdný seznam zápisů a celočíselný čas `t = 0`. Čas se předává přímo do API. Test nepotřebuje systémové hodiny ani čekání.

| Krok ve stopě | Provedení a kontrola |
| --- | --- |
| `Set(k, v, ttl)` | Zavolat `cache.set(k, v, t, ttl)` a do historie přidat `(k, v, t, ttl)`. |
| `Advance(d)` | Posunout pouze testovací čas o `d >= 0`. Nula dovoluje více kroků ve stejném okamžiku. |
| `Get(k)` | Zavolat `cache.get(k, t)` a ihned porovnat výsledek s modelem. Při prvním rozdílu zastavit. |

Model projde historii odzadu a zastaví se u prvního zápisu pro `k`, i když už vypršel. Nenajde-li žádný, očekává `KeyError`. Jinak pro zápis `(k, v, s, ttl)` očekává `v`, pokud `t - s < ttl`, a ve všech ostatních případech `None`. Historie a výpočet stáří jsou nezávislé na interním slovníku a uloženém termínu expirace. Porovnávat zvlášť návrat a výjimku. U návratu kontrolovat i typ, aby například `0` nezamaskovala hodnota `False`.

Jde o chování současného kódu. README neurčuje politiku pro záporné TTL ani návrat času zpět. Hlavní sada používá neklesající čas a nezáporné TTL. Záporné TTL lze sledovat zvlášť jako charakterizační případ s okamžitou expirací. Uložené `None` nelze přes `get` odlišit od expirace, proto pro ověřování hranic používat rozlišitelné hodnoty.

## Generování sekvencí

Stačí `unittest`, lokální `random.Random(seed)` a `json` ze standardní knihovny Pythonu. Kombinovat dva druhy případů.

1. **Náhodné historie.** Generovat 1 až 100 kroků, zpočátku přibližně 40 % zápisů, 35 % čtení a 25 % posunů. Vybírat ze tří klíčů, často znovu použít poslední zapsaný klíč a část čtení směrovat na dosud nezapsaný klíč. Střídat různé hodnoty při přepisu, zahrnout i `0`, `False` a `""`. TTL vybírat hlavně z `0, 1, 2`, doplnit delší intervaly a velké skoky času. Na konec přidat explicitní čtení všech tří klíčů, aby se projevil i poslední zápis.
2. **Cílené sekvence.** Pro zápis v čase `s` zvolit hranici `E = s + ttl` a vložit `Advance(E + δ - t)` a `Get(k)` pro `δ` z množiny `{-1, 0, 1}`. Použít jen dosažitelné cíle, případně začít novou sekvenci. Stejně cílit na původní i nový termín po přepisu. Vkládat operace s jiným klíčem a opakovaná čtení ve stejném čase.

### Povinné případy v každém běhu

| Situace | Co musí čtení ukázat |
| --- | --- |
| Kladné TTL, včetně `1` | V `E - 1` poslední hodnotu, v `E` a `E + 1` vždy `None`. Pro TTL 1 je první čtení v čase zápisu. |
| TTL `0` | Čtení ihned po zápisu bez posunu času vrací `None`. Totéž platí, když zápis překryje živou hodnotu. |
| Dva zápisy ve stejném čase | Rozhoduje pořadí volání. Vyzkoušet také stejnou hodnotu s jiným TTL. |
| Prodloužení platnosti | Na původní hranici je nová hodnota stále dostupná. Na nové hranici vyprší. |
| Zkrácení platnosti | Od nové hranice je výsledek `None` i v době, kdy by starý zápis ještě platil. |
| Přepis přesně při expiraci nebo později | Před přepisem `None`, po zápisu s kladným TTL ihned nová hodnota. |
| Izolace klíčů a opakovaná čtení | Zápis do `b` nemění výsledek pro `a` při stejném čase. Dvě čtení bez zápisu a posunu mají stejný výsledek, včetně `KeyError` a `None`. |

Navíc přehrát vybranou stopu s počátečním časem posunutým o velkou konstantu. Všechny výsledky musí zůstat stejné. Rozdělení jednoho posunu na dva se stejným součtem bez mezilehlého čtení také nesmí změnit výsledky. Tyto kontroly zachytí i chyby společné modelu a implementaci.

## Zmenšování selhání

Každý pokus přehrát od začátku s novou cache i modelem, bez dalšího losování. Ponechat jen úpravy, které na témže sledovaném čtení zachovají porušenou vlastnost a druh rozdílu. Například návrat hodnoty místo `None` přesně na hranici se nesmí změnit na chybu chybějícího klíče.

1. Odříznout vše za prvním selháním. Označit selhávající `Get` a zkoušet mazat souvislé bloky před ním, od poloviny délky až po jednotlivé kroky.
2. Slučovat sousední posuny, odstranit nulové posuny a zjednodušovat klíče a hodnoty. U chyby přepisu zachovat dva potřebné zápisy a rozlišitelnost jejich hodnot, u chyby izolace dva různé klíče.
3. Zmenšovat TTL a posuny k `0` a `1`, u větších čísel zkusit i půlení. U hraničního případu uložit vazbu čtení na konkrétní zápis a odchylku `δ`. Po změně TTL nebo předchozích kroků přepočítat posun na `s + ttl + δ - t`. Kandidáta bez potřebného zápisu nebo se záporným posunem zahodit.
4. Opakovat, dokud žádná úprava nezkrátí stopu nebo nezjednoduší argumenty při zachování chyby. Výsledkem je lokálně minimální reprodukce.

**Příklad pro hypotetickou záměnu `<` za `<=` při kladném TTL**

```text
Set(b, 9, 8), Advance(2), Set(a, 7, 5), Get(b), Advance(5), Get(a)
                           ↓
Set(a, 1, 1), Advance(1), Get(a)
```

V obou stopách poslední čtení očekává `None`. Chybná varianta by vrátila nejprve `7`, po zmenšení `1`. Samotné zkrácení TTL bez odpovídající změny posunu by chybu skrylo.

## Opakovatelnost a kritéria úspěchu

- Pro běžnou kontrolu začít se 100 pevnými semeny a povinnými případy z tabulky. Při delším běhu přidat 1 000 dalších semen. Počítat skutečně provedená čtení podle polohy vůči expiraci a druhu přepisu. Chybějící povinný případ hlásit jako mezeru v pokrytí i při nulovém počtu neshod.
- Při selhání uložit do JSON semeno, počáteční čas, původní i zmenšenou stopu s konkrétními argumenty, index chybného čtení, čas, očekávaný a skutečný výsledek nebo typ výjimky. Přehrání musí fungovat přímo ze stopy i po změně generátoru. Zmenšený případ přidat jako pevný regresní test.
- Účinnost sady ověřit na dočasných variantách implementace. Záměnu `<` za `<=` musí odhalit čtení v `E`, ponechání původní expirace musí odhalit prodloužení či zkrácení a odstranění záznamu při prvním čtení po expiraci musí odhalit druhé čtení. Každá varianta má dát přehratelný protipříklad.
