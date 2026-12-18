# Property-based testování TTL cache

**Každé čtení z [`Cache`](cache.py) musí odpovídat poslednímu zápisu daného klíče v dosavadní sekvenci.** Po přepisu už stará hodnota ani její původní expirace nesmí ovlivnit výsledek. Čtení mezi oběma termíny expirace odhalí, jestli cache omylem zachovala původní termín.

## Referenční model

Pro každou sekvenci vytvořit prázdnou `Cache()` a prázdný seznam zápisů. Volat přímo `set(key, value, now, ttl)` a `get(key, now)`. Čas je argument, takže test nepotřebuje čekání ani systémové hodiny. Model uchovává historii a počítá stáří záznamu nezávisle na interním slovníku `Cache.values`.

```python
def expected(writes, key, now):
    for k, value, written_at, ttl in reversed(writes):
        if k == key:
            if now - written_at >= ttl:
                return ("return", None)
            return ("return", value)
    return ("raise", KeyError)
```

Po úspěšném zápisu přidat do historie čtveřici argumentů. Při každém čtení porovnat výsledek s modelem včetně druhu výsledku. Zachytit pouze `KeyError` z volání `get`, ostatní výjimky hlásit jako chybu. Pokračovat i po očekávaném `KeyError`. Expirovaný poslední zápis ukončí hledání, i když by starší zápis ještě platil.

README neurčuje chování pro všechny vstupy. Rozlišení chybějícího klíče (`KeyError`) a expirovaného klíče (`None`) vychází ze současného kódu. Hlavní sada používá celočíselný neklesající čas a nezáporné TTL. Záporné TTL testovat odděleně jako popis dnešního chování. Čtení ve stejném čase jako zápis už vrací `None`. Případné odmítání takových vstupů vyžaduje rozhodnutí o rozhraní.

## Generování sekvencí

Použít `unittest` a pro každý případ vlastní `random.Random(seed)`. Jako výchozí rozsah pro běžný běh zvolit 100 seedů po 1 až 60 krocích. Každý krok obsahuje absolutní čas. Posun času je jen volba dalšího `now`, žádná další metoda cache není potřeba.

1. Začít v čase 0. Volit přibližně 40 % zápisů a 60 % čtení. Používat malou množinu klíčů `a, b, c` a často zopakovat poslední klíč. Jedna větev čte dosud nezapsaný klíč. Vynutit alespoň jedno čtení po zápisu i u sekvencí, které by jinak skončily zápisem.
2. Střídat rozlišitelné hodnoty `"A"`, `"B"`, `"C"` a prázdný řetězec. Při cíleném přepisu volit jinou hodnotu. Uložené `None` prověřit zvlášť, protože z výsledku `get` nelze poznat, zda ještě platí. TTL vybírat hlavně z `0, 1, 2, 10`, občas z většího rozsahu až do `10**9`.
3. Střídat stejný čas, malý posun o 1 až 3 a velký skok. Přibližně polovinu čtení cílit na `E - 1`, `E` nebo `E + 1`, kde `E = written_at + ttl`. Vybírat i z termínů přepsaných zápisů téhož klíče. Použít jen dosažitelné časy `>= now`. Když už všechny minuly, zvolit běžný posun.
4. Vkládat krátké bloky se dvěma zápisy téhož klíče před, přesně při i po původní expiraci. Zajistit obě pořadí termínů a také shodný termín. Prokládat je operacemi nad druhým klíčem. Část případů ponechat bez mezilehlých čtení, aby případné vedlejší účinky `get` nezakryly chybu.

## Povinné případy a vlastnosti

Tyto krátké sekvence spustit při každém běhu nezávisle na náhodě. Každý řádek začíná prázdnou cache. `S(a,A,3,2)` znamená zápis hodnoty `A` pod klíč `a` v čase 3 s TTL 2. `G(a,5)` znamená čtení v čase 5. Výsledky jsou v pořadí čtení.

| Co případ ověřuje | Sekvence | Výsledky |
|---|---|---|
| Chybějící klíč a nulové TTL | `G(a,0) S(a,A,0,0) G(a,0) G(a,1)` | `KeyError, None, None` |
| Těsně před, při a po expiraci | `S(a,A,3,2) G(a,4) G(a,5) G(a,6)` | `A, None, None` |
| Prodloužení přes původní termín | `S(a,A,0,2) S(a,B,1,3) G(a,2) G(a,4)` | `B, None` |
| Zkrácení bez návratu staré hodnoty | `S(a,A,0,5) S(a,B,1,1) G(a,1) G(a,2)` | `B, None` |
| Přepis ve stejném čase a se stejným termínem | `S(a,A,0,1) S(a,B,0,1) G(a,0) G(a,1)` | `B, None` |
| Obnova přesně při expiraci | `S(a,A,0,1) G(a,1) S(a,B,1,1) G(a,1)` | `None, B` |
| Obnova po expiraci a nezávislost klíčů | `S(a,A,0,1) S(b,C,0,3) G(a,2) S(a,B,2,2) G(b,2) G(b,3) G(a,3)` | `None, C, None, B` |

Navíc přehrát vybrané sekvence v obměnách a porovnat odpovídající čtení mezi běhy.

- **Čtení neprodlužuje životnost.** Zdvojit čtení ve stejném čase. Obě odpovědi se musí shodovat a všechna pozdější čtení musí dopadnout stejně jako v původním běhu.
- **Klíče jsou nezávislé.** Ponechat jen operace nad jedním klíčem se zachováním absolutních časů. Jeho odpovědi se nesmějí změnit.
- **Záleží na uplynulém čase.** Přičíst stejnou kladnou konstantu ke všem časům zápisů a čtení, TTL ponechat. Všechny výsledky musí zůstat stejné.

## Zmenšování selhání

Uložit konkrétní sekvenci před zmenšováním. Každý pokus přehrát od začátku s novou cache a modelem, bez dalšího losování. Přijmout jen kratší nebo jednodušší případ se stejnou porušenou vlastností a stejným typem odchylky. Například záměna `None` za živou hodnotu na hranici musí zůstat chybou na hranici. Nový `KeyError` po smazání zápisu ji nevysvětluje.

1. Odříznout vše za prvním selháním. Odebírat souvislé bloky od poloviny délky až po jednotlivé operace. Po úspěchu zkusit redukci znovu. Absolutní časy zbývajících kroků se při mazání nemění.
2. Přejmenovat klíče a hodnoty podle pořadí výskytu, potom zkoušet jejich slučování. Zachovat rozdílné hodnoty, pokud jsou nutné k rozpoznání chybného přepisu.
3. Odečíst čas prvního kroku od všech časů. Zkoušet zkrátit mezery a TTL k 0 a 1. U hraničního čtení měnit TTL a čas čtení společně tak, aby zůstal zachován rozdíl `now - E`. Při přepisu hlídat i pořadí obou expirací. Kandidáty s klesajícím časem vynechat.
4. Opakovat až do průchodu bez zlepšení. U obměn vždy znovu odvodit druhý běh ze zmenšeného prvního. Výsledkem je případ, který už použitá pravidla nezjednoduší.

Při hypotetické chybě `now <= expires` selže v první sekvenci už `G(a,12)`. Další dva řádky ukazují, jak zachovat stejnou chybu při kladném TTL.

```text
S(b,C,7,9) S(a,A,8,4) G(b,9) G(a,12) G(a,13)
           S(a,A,8,4)        G(a,12)
           S(a,A,0,1)        G(a,1)
```

V posledním řádku má `G(a,1)` vrátit `None`, chybná varianta vrátí `A`. Pokud selhání nevyžaduje kladné TTL, zkusit ještě `S(a,A,0,0) G(a,0)`.

## Reprodukce a ověření účinnosti

Při selhání vypsat seed, původní i zmenšenou sekvenci, první chybný krok, poslední zápis daného klíče, jeho termín, očekávaný a skutečný výsledek. Uložit kroky jako pole argumentů v JSON, aby šly přehrát i po změně generátoru. Zmenšený případ přidat mezi pevné regrese a ověřit, že před opravou selže a po ní projde.

V běhu počítat zásahy všech tří poloh vůči expiraci, obou směrů změny termínu, nulového TTL a čtení chybějícího klíče. Vykazovat zvlášť pevné a generované případy. Při zavedení sady ověřit na dočasných variantách v paměti, že testy odhalí záměnu `<` za `<=`, zachování starého termínu při přepisu a ignorování klíče. Každou variantu musí odhalit alespoň jeden konkrétní případ, který na původní implementaci projde.
