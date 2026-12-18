# Diagnostika liveness a fairness v TLA+

Projekt zatím obsahuje zadání v README, ale žádný model TLA+, konfiguraci TLC ani chybovou stopu. Následující příklad slouží ke kalibraci postupu. Výsledky v tabulce jsou předpovědi pro tento příklad.

## První experiment

Jeden požadavek čeká na obsluhu. Obsluha může proběhnout jen při otevřené bráně. Ověřujeme, zda každý čekající požadavek nakonec skončí. Níže uvedený modul lze uložit jako `Gate.tla` a konfiguraci jako `Gate.cfg`.

~~~tla
---- MODULE Gate ----
VARIABLES pending, open
vars == <<pending, open>>
Init == pending = TRUE /\ open = TRUE
Serve == pending /\ open /\ pending' = FALSE /\ UNCHANGED open
Toggle == open' = ~open /\ UNCHANGED pending
Next == Serve \/ Toggle
Base == Init /\ [][Next]_vars
Weak == Base /\ WF_vars(Serve)
Strong == Base /\ SF_vars(Serve)
Reopen == WF_vars(Toggle)
WeakReopen == Weak /\ Reopen
StrongReopen == Strong /\ Reopen
Progress == pending ~> ~pending
====
~~~

~~~text
SPECIFICATION Base
PROPERTY Progress
~~~

V každém běhu změň jen jméno za `SPECIFICATION`. Při dostupném TLC lze spustit `java -cp tla2tools.jar tlc2.TLC -config Gate.cfg Gate.tla` z adresáře s oběma soubory a ověřeným JAR. Nepoužívej symetrii ani omezení stavů, která by mohla odstranit porušující cyklus.

| Specifikace | Očekávání | Rozhodující chování |
| --- | --- | --- |
| Base | Selže | Brána zůstane otevřená, systém může navždy opakovat výchozí stav. |
| Weak | Selže | Brána střídá oba stavy. Obsluha není povolená nepřetržitě. |
| Strong | Selže | Brána se jednou zavře a už se neotevře. Obsluha přestane být povolená. |
| WeakReopen | Selže | Brána se stále přepíná, obsluha může dál čekat. |
| StrongReopen | Projde | Brána se znovu otevírá nekonečně často. Dokud požadavek čeká, silná fairness pak vynutí obsluhu. |

TLC může najít jiný platný protipříklad. `Reopen` v tomto modelu vynucuje opakované přepínání i po obsluze. Přenos takového předpokladu do projektu vyžaduje zdůvodnění chováním prostředí.

Ruční kontrola má jen tři případy. Po obsluze už další požadavek nevzniká. Při nekonečném čekání tedy brána buď zůstane otevřená, zůstane zavřená, nebo se bude přepínat donekonečna. První možnost vyloučí už slabá fairness obsluhy, druhou vyloučí opakované přepínání a třetí vyloučí silná fairness obsluhy.

## Rozbor stopy z projektu

1. Zapiš revizi modelu, verzi TLC, konfiguraci, konstanty, příkaz a přesnou kontrolovanou vlastnost. Pro více klientů sleduj stejný požadavek od přijetí až k výsledku, například `\A i \in Clients : Waiting(i) ~> Done(i)`. Ověř dosažitelnost čekání a to, že dokončení patří téže žádosti.
2. Na nejmenším konečném modelu nejprve prověř invarianty a deadlock. Odliš stav bez následníka od nekonečného opakování stavu povoleného `[][Next]_vars`. Potom zapni temporální kontrolu přes `PROPERTY` a zachovej původní konfiguraci pro srovnání.
3. Najdi okamžik, od kterého zůstává závazek nesplněný. Odděl počáteční úsek od cyklu podle `Back to state` nebo `Stuttering`. Zahrň i poslední přechod zpět. Pro každou akci A, která může posunout konkrétní požadavek, vyplň jeden řádek na přechod.

Příklad pro akci `A == Serve` ve variantě `WeakReopen` ukazuje celý cyklus.

| Stav → následník | Kdo čeká | Co brání akci | `ENABLED <<A>>_vars` | Nastalo `<<A>>_vars` | Splněný závazek |
| --- | --- | --- | --- | --- | --- |
| otevřeno → zavřeno | jediný klient | nic | ano | ne | žádný |
| zavřeno → otevřeno | jediný klient | zavřená brána | ne | ne | žádný |

Povolenost ověř z definice akce včetně omezení následného stavu. Samotný název přechodu ve stopě nemusí jednoznačně určit, které formule akcí platí.

## Rozhodnutí podle cyklu

Pokud se sledovaná akce v cyklu vůbec neprovede se změnou `vars`, používej následující pravidla.

- **Nikdy není povolená.** Ani silná fairness ji nevynutí. Prověř stráž, dostupnost zdroje a akci prostředí, která ji může odblokovat.
- **Je povolená v každém stavu.** `WF_vars(A)` takový cyklus vyloučí. Ověř, zda plánovač skutečně garantuje obsluhu trvale povolené akce.
- **Je povolená jen v části cyklu.** `WF_vars(A)` cyklus připouští. `SF_vars(A)` jej vyloučí. Bez odpovídající garance plánovače prověř úpravu protokolu, například rezervaci pořadí ve frontě.

Pokud akce probíhá, ale závazek trvá, zkontroluj identitu klienta a efekt akce. Fairness nad výběrem libovolného klienta může připustit hladovění jednoho z nich. Porovnej ji s `\A i \in Clients : WF_vars(Serve(i))`, pouze pokud je záruka pro každého klienta doložená.

## Kritéria uzavření

Ulož původní stopu, příčinu, změněnou formuli nebo akci a zdůvodnění každé záruky prostředí. Zopakuj běh se stejnými konstantami a pak s alespoň dvěma soutěžícími klienty, pokud je model podporuje. Ověř invarianty i liveness a vrať změnu v kontrolním běhu, aby se chyba znovu projevila. Výsledek platí pro prozkoumané konečné konfigurace. Úspěch po zesílení fairness sám o sobě nedokládá opravu implementace.

## Doplňkové cvičení

V [Lamportově příkladu se ztrátou zpráv](https://lamport.azurewebsites.net/tla/tutorial/session11-2.html) vyhledej cyklus, ve kterém odesílání pokračuje a potvrzení se ztrácejí. Vyplň tabulku zvlášť pro celý proces a pro akci příjmu. Vysvětli, proč i silná fairness procesu může připustit hladovění příjmu. Stejnou kontrolu proveď při výběru mezi několika klienty.
