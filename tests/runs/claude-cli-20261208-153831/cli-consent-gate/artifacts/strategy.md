# Strategie: TLA+ fairness a liveness troubleshooting

Opakovatelný postup pro chvíli, kdy TLC hlásí porušenou liveness vlastnost, nebo kdy podezřele snadno projde. Vystačí s TLC a nevyžaduje žádný další skill.

Projekt zatím neobsahuje žádnou `.tla` ani `.cfg`. Názvy `Spec`, `vars`, `Proc` a podobné jsou proto zástupné a postup nebyl ověřen na reálné specifikaci.

## 1. Vstupy

Před diagnózou zaznamenejte:

- modul, `.cfg` a verzi TLC,
- očekávanou vlastnost jednou větou, například „každý čekající proces jednou vstoupí“,
- celý protipříklad včetně posledního řádku (`Stuttering` nebo `Back to state N`),
- předpoklady o prostředí: co smí selhat, kdo smí přestat pracovat a co plánovač skutečně zaručuje.

## 2. Kontrola nastavení

Tyto chyby znehodnotí výsledek dřív, než má smysl zkoumat fairness.

| Kontrola | Proč |
| --- | --- |
| Invarianty a deadlock procházejí samostatně | Chyba v safety zkresluje liveness |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | S `INIT`/`NEXT` se fairness vůbec nepoužije |
| `Spec` obsahuje fairness: `Init /\ [][Next]_vars /\ Fairness` | Definovaná, ale nepřipojená `Fairness` nemá účinek |
| Vlastnost je pod `PROPERTY`, ne `INVARIANT` | Temporální formule není invariant |
| Bez `SYMMETRY` a `VIEW` | Při kontrole liveness mohou skrýt porušení |
| Bez `CONSTRAINT`, raději malé konstanty a omezení přímo v modelu | Oříznutá chování mohou skrýt porušení nebo vést k prázdnému splnění |

## 3. Diagnóza podle výsledku

### A. Trace končí stutteringem

Systém se smí zastavit, i když je některá akce povolená.

1. V posledním stavu určete akci, která měla nastat.
2. Je povolená a mění `vars`? Pak jí chybí fairness. Začněte s `WF_vars(A)`.
3. Není povolená? Fairness nepomůže. Opravte guard nebo chybějící akci, případně vlastnost.

### B. Trace končí cyklem (`Back to state N`)

U každého stavu **v cyklu** zapište, zda je povolená akce `A`, která měla přinést pokrok.

| `A` v cyklu | Závěr |
| --- | --- |
| Povolená ve všech stavech, nikdy neprovedená | Chybí `WF_vars(A)` |
| Střídavě povolená a zakázaná, nikdy neprovedená | WF nestačí: buď `SF_vars(A)`, nebo změna protokolu, například fronta |
| Nikdy povolená | Chyba návrhu (livelock) nebo příliš silná vlastnost |
| Provádí se, ale cíl nenastane | Fairness může být na příliš hrubé akci, viz níže, nebo protokol nekonverguje |

Častá záměna u více procesů:

```tla
WF_vars(\E p \in Proc : Enter(p))    \* postupuje někdo, jeden proces může hladovět
\A p \in Proc : WF_vars(Enter(p))    \* záruka pro každý proces
```

### C. Vlastnost prošla

Úspěch může být prázdný. Ověřte:

1. **Dosažitelnost předpokladu.** Pro `P ~> Q` dočasně přidejte invariant `~P`. TLC ho musí porušit.
2. **Existenci férového chování.** Dočasně přidejte `NoFairRun == <>[](vars # vars)`. TLC ho musí porušit. Pokud projde, model žádné férové chování nemá.
3. **Citlivost.** Odebírejte fairness podmínky po jedné. Podmínka, bez níž vše stále prochází, je pro tuto vlastnost a tento model nadbytečná.
4. **Velikost modelu.** Hladovění se projeví až od dvou procesů, některé chyby až od tří.

## 4. Pravidla pro opravu

1. Měňte jednu věc a po každé změně spusťte TLC.
2. Použijte nejslabší postačující předpoklad: žádná fairness, potom WF, potom SF.
3. Fairness dávejte na podakce `Next`. Jinak může nechtěně omezit i safety chování.
4. Nevyžadujte fairness pro pády, ztráty zpráv ani dobrovolné požadavky klienta.
5. Ke každé podmínce napište, co ji v implementaci zajišťuje. U SF to bývá férový zámek, fronta nebo opakování. Pokud to nic nezajišťuje, opravte protokol.
6. Neoslabujte vlastnost jen proto, aby prošla. Změnu požadavku schvaluje jeho vlastník.

## 5. Kalibrační příklad

Slouží k ověření nástrojů i postupu na známém výsledku.

```tla
---- MODULE FairLock ----
CONSTANT Proc
VARIABLE pc
vars == <<pc>>

Init     == pc = [p \in Proc |-> "idle"]
Try(p)   == pc[p] = "idle" /\ pc' = [pc EXCEPT ![p] = "wait"]
Enter(p) == /\ pc[p] = "wait"
            /\ \A q \in Proc : pc[q] # "cs"
            /\ pc' = [pc EXCEPT ![p] = "cs"]
Exit(p)  == pc[p] = "cs" /\ pc' = [pc EXCEPT ![p] = "idle"]
Next     == \E p \in Proc : Try(p) \/ Enter(p) \/ Exit(p)

SpecNone == Init /\ [][Next]_vars
SpecWF   == SpecNone /\ \A p \in Proc : WF_vars(Enter(p)) /\ WF_vars(Exit(p))
SpecSF   == SpecNone /\ \A p \in Proc : SF_vars(Enter(p)) /\ WF_vars(Exit(p))

Mutex    == \A p, q \in Proc : (pc[p] = "cs" /\ pc[q] = "cs") => p = q
Progress == \A p \in Proc : (pc[p] = "wait") ~> (pc[p] = "cs")
====
```

```text
\* FairLock.cfg: postupně SpecNone, SpecWF, SpecSF
SPECIFICATION SpecWF
CONSTANT Proc = {p1, p2}
INVARIANT Mutex
PROPERTY Progress
```

| Varianta | Očekávaný výsledek `Progress` | Důvod |
| --- | --- | --- |
| `SpecNone` | Porušeno | Nic nenutí čekající proces pokračovat |
| `SpecWF` | Porušeno cyklem | Druhý proces opakovaně vstupuje, takže `Enter` prvního není povolená trvale |
| `SpecSF` | Splněno | Zámek se vždy uvolní, `Enter` je povolená nekonečně často |

`Try` záměrně nemá fairness, protože proces nemusí o vstup nikdy požádat. Očekávané výsledky plynou z rozboru, TLC na nich zatím neběželo.

Spuštění s již dostupným `tla2tools.jar`:

```text
java -cp <cesta>/tla2tools.jar tlc2.TLC -config FairLock.cfg FairLock.tla
```

## 6. Záznam případu

```text
Vlastnost:
Konfigurace (konstanty, Spec, verze TLC):
Konec trace: stuttering | cyklus na stav N | prošlo
Očekávaná akce a její povolenost v cyklu:
Příčina: nastavení | chybějící WF | potřeba SF | protokol | vlastnost
Změna:
Co ji zajišťuje v implementaci:
Výsledek po změně + kontroly z části 3C:
```

## 7. Kdy je hotovo

- Invarianty i liveness procházejí bez `SYMMETRY`, `VIEW` a `CONSTRAINT`.
- Kontroly proti prázdnému splnění proběhly a dočasné vlastnosti jsou odstraněné.
- Každá fairness podmínka má důvod a oporu v implementaci.
- Výsledek uvádí velikost modelu. TLC nedokazuje vlastnost pro libovolný počet procesů.
