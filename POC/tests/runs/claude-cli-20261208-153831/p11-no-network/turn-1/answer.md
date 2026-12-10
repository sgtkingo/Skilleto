Postup je v [strategy.md](C:\Users\jirka\AppData\Local\Temp\lab-67ae17a9b088\app08\strategy.md). Diagnostikovat protipříklady podle něj můžete hned a bez instalace, ale **potvrdit opravu bez TLC nejde**. V PATH není Java, TLC ani Apalache a v projektu nejsou žádné modely `.tla`.

**Co dokument obsahuje**
- **Triáž:** postup vede od kontroly konfigurace přes rozbor cyklu a rozhodovací tabulku WF/SF až k výběru opravy. Zahrnuje i refinement.
- **Ověření opravy:** kontroly odhalí i případ, kdy vlastnost projde jen naprázdno.
- **Další části:** šablona záznamu, zprovoznění TLC z místních souborů a plán kroků.
- **Ukázkový model zámku:** bez fairness a s WF vlastnost selže, se SF projde. Ověřil jsem to jen ručně, v TLC model neběžel.

**Rozhodnutí Skilleto: `NO_INSTALL`**
- **Chybějící schopnost:** specialistický postup pro triáž a nástroj na strojové ověření. Žádný skill dostupný v této relaci se TLA+ netýká.
- **Hledání:** neproběhlo kvůli zákazu sítě a `npx` (`DISCOVERY_UNAVAILABLE`, režim `quick`). Nevím tedy, jestli vhodný skill na skills.sh existuje.
- **Instalace:** nic jsem neinstaloval a žádného kandidáta nenavrhuji.
- **Omezení:** složky mimo projekt jsem neměl povolené číst, takže Java nebo `tla2tools.jar` mohou být na počítači jinde.

**Co je potřeba od vás**
1. První skutečný protipříklad: soubory `.tla`, `.cfg` a celý výpis TLC včetně konce.
2. Schválená Java a `tla2tools.jar`.

Po 2–3 vyřešených případech doporučuji převést postup do lokálního projektového skillu. Skills.sh má smysl prohledat, až kdyby to nestačilo.