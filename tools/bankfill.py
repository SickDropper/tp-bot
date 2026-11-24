# -*- coding: utf-8 -*-
# tools/bankfill.py
import json, re, sys
from pathlib import Path

SRC = Path("content_bank_src.json")
OUT = Path("content_bank.json")

RANGES = [(1,24,"pl"),(25,28,"de"),(29,33,"pt"),(34,43,"es"),(44,48,"nl"),(49,52,"cs"),
          (53,57,"de"),(58,61,"sv"),(62,66,"it"),(67,71,"fr"),(72,74,"en"),(75,78,"sl"),
          (79,81,"nl"),(82,84,"fr"),(85,85,"bg"),(86,90,"da"),(91,92,"et"),(93,94,"el"),
          (95,95,"hr"),(96,97,"hu"),(98,101,"lt"),(102,105,"fr"),(106,110,"lv"),
          (111,112,"en"),(113,118,"ro"),(119,120,"sk")]
LANG = {str(n): l for a, b, l in RANGES for n in range(a, b + 1)}

DATA = {
"pl": dict(
 times=["W poniedziałek rano","W piątek po południu","W niedzielę wieczorem","W środku tygodnia","W sobotę przed południem","W nocy","Po pracy","Przed świętami","W weekend","Wcześnie rano","Późnym wieczorem","W południe"],
 persons=["moja mama","mój ojciec","moja żona","mój syn","moja siostra","mój teść","sąsiadka z dołu","kolega z pracy","mój dziadek","ciocia z Krakowa"],
 details=["Wniosek wypełniony w kilka minut, kod na mailu po kwadransie.","Zapłata BLIK-iem przeszła od razu, kod bez zwłoki.","Lekarz oddzwonił, dopytał o wyniki i wypisał receptę.","Odbiór w aptece bez kolejki, tylko PESEL i kod."],
 closes=["Tak powinno działać.","Wszystko jak trzeba.","Bez wychodzenia z domu."],
 caveats=["Kod przyszedł po dwudziestu minutach.","Formularz raz się zaciął i trzeba było odświeżyć.","Trzeba było poprawić PESEL, bo wkradła się pomyłka.","Strona chodziła wolno."],
 rest="Poza tym bez zarzutu.",
 qual=["bez wizyty","bez kolejek","w kwadrans","bez wychodzenia z domu","w kilka minut"],
 fill=["Formularz jest prosty, wszystko po polsku i bez dzwonienia do przychodni.","Zgłoszenie zajmuje chwilę, a status widać na bieżąco."]),
"de": dict(
 times=["Am Montagmorgen","Am Freitagabend","Am Sonntagabend","Mitten in der Woche","Am Samstagvormittag","Nachts","Nach der Arbeit","Vor den Feiertagen","Am Wochenende","Früh am Morgen","Spät am Abend","Mitten am Tag"],
 persons=["meine Mutter","mein Vater","meine Frau","mein Sohn","meine Schwester","mein Schwiegervater","die Nachbarin von unten","ein Kollege","mein Großvater","meine Tante"],
 details=["Antrag in wenigen Minuten ausgefüllt, Code nach einer Viertelstunde per Mail.","Kartenzahlung sofort durch, Code ohne Verzögerung.","Der Arzt rief zurück, fragte nach den Werten und stellte das Rezept aus.","Abholung ohne Schlange, nur Ausweis und Code."],
 closes=["So sollte es laufen.","Alles wie es sein soll.","Ohne das Haus zu verlassen."],
 caveats=["Der Code kam erst nach zwanzig Minuten.","Das Formular hing einmal und musste neu geladen werden.","Die Versichertennummer musste ich korrigieren.","Die Seite lief langsam."],
 rest="Ansonsten alles in Ordnung.",
 qual=["ohne Termin","ohne Schlange","in einer Viertelstunde","ohne das Haus zu verlassen","in wenigen Minuten"],
 fill=["Das Formular ist einfach, alles auf Deutsch und ohne Anruf in der Praxis.","Die Anfrage dauert einen Moment, der Status ist jederzeit sichtbar."]),
"pt": dict(
 times=["Na segunda-feira de manhã","Na sexta à tarde","No domingo à noite","A meio da semana","No sábado de manhã","De noite","Depois do trabalho","Antes do feriado","Ao fim de semana","De manhã cedo","Tarde à noite","Ao meio-dia"],
 persons=["a minha mãe","o meu pai","a minha mulher","o meu filho","a minha irmã","o meu sogro","a vizinha de baixo","um colega","o meu avô","a minha tia"],
 details=["Pedido preenchido em poucos minutos, código por mail depois de um quarto de hora.","Pagamento por MB Way passou logo, código sem demora.","O médico ligou, perguntou pelos valores e passou a receita.","Levantamento sem fila, só o cartão e o código."],
 closes=["É assim que deve funcionar.","Tudo como deve ser.","Sem sair de casa."],
 caveats=["O código só chegou vinte minutos depois.","O formulário encravou uma vez e tive de recarregar.","Tive de corrigir o número de utente.","O site estava lento."],
 rest="De resto, tudo bem.",
 qual=["sem consulta","sem filas","num quarto de hora","sem sair de casa","em poucos minutos"],
 fill=["O formulário é simples, tudo em português e sem telefonar para o consultório.","O pedido leva um instante e o estado é visível a cada passo."]),
"es": dict(
 times=["El lunes por la mañana","El viernes por la tarde","El domingo por la noche","A mitad de semana","El sábado por la mañana","De madrugada","Después del trabajo","Antes del puente","El fin de semana","Temprano por la mañana","Bien entrada la noche","A mediodía"],
 persons=["mi madre","mi padre","mi mujer","mi hijo","mi hermana","mi suegro","la vecina de abajo","un compañero","mi abuelo","mi tía"],
 details=["Solicitud rellenada en pocos minutos, código por correo al cuarto de hora.","El pago con tarjeta pasó al momento, código sin espera.","El médico llamó, preguntó por los valores y recetó.","Recogida sin cola, solo el DNI y el código."],
 closes=["Así debería funcionar.","Todo como debe ser.","Sin salir de casa."],
 caveats=["El código tardó veinte minutos.","El formulario se quedó colgado y hubo que recargar.","Tuve que corregir la tarjeta sanitaria.","La web iba lenta."],
 rest="Por lo demás, todo correcto.",
 qual=["sin cita","sin colas","en un cuarto de hora","sin salir de casa","en pocos minutos"],
 fill=["El formulario es sencillo, todo en español y sin llamar al centro de salud.","La solicitud lleva un momento y el estado se ve en todo momento."]),
"nl": dict(
 times=["Op maandagochtend","Op vrijdagmiddag","Op zondagavond","Midden in de week","Op zaterdagochtend","'s Nachts","Na het werk","Voor de feestdagen","In het weekend","'s Ochtends vroeg","Laat op de avond","Midden op de dag"],
 persons=["mijn moeder","mijn vader","mijn vrouw","mijn zoon","mijn zus","mijn schoonvader","de buurvrouw","een collega","mijn opa","mijn tante"],
 details=["Aanvraag in een paar minuten ingevuld, code binnen een kwartier per mail.","Betaling met de kaart ging direct, code zonder vertraging.","De arts belde terug, vroeg naar de waarden en schreef voor.","Ophalen zonder rij, alleen pas en code."],
 closes=["Zo hoort het te werken.","Alles zoals het hoort.","Zonder de deur uit te gaan."],
 caveats=["De code kwam pas na twintig minuten.","Het formulier liep één keer vast.","Ik moest het burgerservicenummer herstellen.","De site was traag."],
 rest="Verder alles in orde.",
 qual=["zonder afspraak","zonder rij","binnen een kwartier","zonder de deur uit","in een paar minuten"],
 fill=["Het formulier is eenvoudig, alles in het Nederlands en zonder bellen naar de praktijk.","De aanvraag kost een moment en de status is steeds zichtbaar."]),
"cs": dict(
 times=["V pondělí ráno","V pátek odpoledne","V neděli večer","Uprostřed týdne","V sobotu dopoledne","V noci","Po práci","Před svátky","O víkendu","Časně ráno","Pozdě večer","Uprostřed dne"],
 persons=["moje matka","můj otec","moje žena","můj syn","moje sestra","můj tchán","sousedka odspodu","kolega","můj děda","teta"],
 details=["Žádost vyplněná za pár minut, kód mailem za čtvrt hodiny.","Platba kartou prošla hned, kód bez zdržení.","Lékař zavolal, zeptal se na hodnoty a předepsal.","Výdej bez fronty, jen průkaz a kód."],
 closes=["Tak to má fungovat.","Všechno, jak má být.","Bez chození z domu."],
 caveats=["Kód přišel až po dvaceti minutách.","Formulář se jednou zasekl.","Musela jsem opravit číslo pojištěnce.","Stránka byla pomalá."],
 rest="Jinak vše v pořádku.",
 qual=["bez termínu","bez front","za čtvrt hodiny","bez chození z domu","za pár minut"],
 fill=["Formulář je jednoduchý, všechno česky a bez volání do ordinace.","Žádost zabere chvilku a stav je vidět po celou dobu."]),
"sv": dict(
 times=["I måndags morse","I fredags eftermiddag","I söndags kväll","Mitt i veckan","I lördags förmiddag","På natten","Efter jobbet","Före helgen","I helgen","Tidigt på morgonen","Sent på kvällen","Mitt på dagen"],
 persons=["min mamma","min pappa","min fru","min son","min syster","min svärfar","grannen nedanför","en kollega","min farfar","min moster"],
 details=["Ansökan ifylld på några minuter, kod via mejl efter en kvart.","Kortbetalningen gick igenom direkt, kod utan dröjsmål.","Läkaren ringde upp, frågade om värdena och skrev ut.","Uthämtning utan kö, bara legitimation och kod."],
 closes=["Så ska det fungera.","Allt som det ska.","Utan att gå hemifrån."],
 caveats=["Koden kom först efter tjugo minuter.","Formuläret hängde sig en gång.","Jag fick rätta personnumret.","Sidan var seg."],
 rest="I övrigt allt i ordning.",
 qual=["utan tid","utan kö","på en kvart","utan att gå hemifrån","på några minuter"],
 fill=["Formuläret är enkelt, allt på svenska och utan att ringa vårdcentralen.","Ansökan tar en stund och statusen syns hela tiden."]),
"it": dict(
 times=["Lunedì mattina","Venerdì pomeriggio","Domenica sera","A metà settimana","Sabato mattina","Di notte","Dopo il lavoro","Prima delle feste","Nel fine settimana","La mattina presto","A tarda sera","A metà giornata"],
 persons=["mia madre","mio padre","mia moglie","mio figlio","mia sorella","mio suocero","la vicina del piano di sotto","un collega","mio nonno","mia zia"],
 details=["Richiesta compilata in pochi minuti, codice via mail dopo un quarto d'ora.","Pagamento con carta andato subito, codice senza attesa.","Il medico ha richiamato, ha chiesto dei valori e ha prescritto.","Ritiro senza fila, solo tessera e codice."],
 closes=["Così dovrebbe funzionare.","Tutto come si deve.","Senza uscire di casa."],
 caveats=["Il codice è arrivato solo dopo venti minuti.","Il modulo si è bloccato una volta.","Ho dovuto correggere il codice fiscale.","Il sito era lento."],
 rest="Per il resto tutto bene.",
 qual=["senza appuntamento","senza fila","in un quarto d'ora","senza uscire di casa","in pochi minuti"],
 fill=["Il modulo è semplice, tutto in italiano e senza telefonare allo studio.","La richiesta richiede un attimo e lo stato è sempre visibile."]),
"fr": dict(
 times=["Lundi matin","Vendredi après-midi","Dimanche soir","En pleine semaine","Samedi matin","La nuit","Après le travail","Avant les fêtes","Le week-end","Tôt le matin","Tard le soir","En milieu de journée"],
 persons=["ma mère","mon père","ma femme","mon fils","ma sœur","mon beau-père","la voisine du dessous","un collègue","mon grand-père","ma tante"],
 details=["Demande remplie en quelques minutes, code par mail au bout d'un quart d'heure.","Paiement par carte passé aussitôt, code sans attente.","Le médecin a rappelé, a demandé les valeurs et a prescrit.","Retrait sans file, juste la carte Vitale et le code."],
 closes=["C'est comme ça que ça devrait marcher.","Tout comme il faut.","Sans sortir de chez soi."],
 caveats=["Le code n'est arrivé qu'au bout de vingt minutes.","Le formulaire a planté une fois.","J'ai dû corriger le numéro de sécurité sociale.","Le site ramait."],
 rest="Pour le reste, tout va bien.",
 qual=["sans rendez-vous","sans file","en un quart d'heure","sans sortir de chez soi","en quelques minutes"],
 fill=["Le formulaire est simple, tout en français et sans appeler le cabinet.","La demande prend un instant et le suivi reste visible."]),
"en": dict(
 times=["On Monday morning","On Friday afternoon","On Sunday evening","Midweek","On Saturday morning","In the middle of the night","After work","Before the holidays","At the weekend","Early in the morning","Late at night","At midday"],
 persons=["my mother","my father","my wife","my son","my sister","my father-in-law","the neighbour downstairs","a colleague","my grandfather","my aunt"],
 details=["Form filled in within minutes, code by email a quarter of an hour later.","Card payment went through straight away, code without delay.","The doctor called back, asked about the readings and prescribed.","Collected with no queue, just ID and the code."],
 closes=["That is how it should work.","Everything as it should be.","Without leaving the house."],
 caveats=["The code only arrived after twenty minutes.","The form froze once.","I had to correct the PPS number.","The site was slow."],
 rest="Other than that, all fine.",
 qual=["without an appointment","without queues","in a quarter of an hour","without leaving home","in a few minutes"],
 fill=["The form is simple, all in English and with no call to the surgery.","The request takes a moment and the status stays visible throughout."]),
"sl": dict(
 times=["V ponedeljek zjutraj","V petek popoldne","V nedeljo zvečer","Sredi tedna","V soboto dopoldne","Ponoči","Po službi","Pred prazniki","Ob koncu tedna","Zgodaj zjutraj","Pozno zvečer","Sredi dneva"],
 persons=["moja mama","moj oče","moja žena","moj sin","moja sestra","moj tast","soseda od spodaj","kolega","moj dedek","teta"],
 details=["Vloga izpolnjena v nekaj minutah, koda po e-pošti v četrt ure.","Plačilo s kartico takoj uspelo, koda brez zamude.","Zdravnik je poklical, vprašal po vrednostih in predpisal.","Prevzem brez vrste, samo kartica in koda."],
 closes=["Tako bi moralo delovati.","Vse, kot mora biti.","Brez odhoda od doma."],
 caveats=["Koda je prišla šele po dvajsetih minutah.","Obrazec se je enkrat zataknil.","Morala sem popraviti številko zavarovanca.","Stran je bila počasna."],
 rest="Sicer vse v redu.",
 qual=["brez termina","brez vrste","v četrt ure","brez odhoda od doma","v nekaj minutah"],
 fill=["Obrazec je preprost, vse v slovenščini in brez klicanja v ordinacijo.","Vloga vzame trenutek, status pa je ves čas viden."]),
"bg": dict(
 times=["В понеделник сутрин","В петък следобед","В неделя вечер","В средата на седмицата","В събота преди обед","През нощта","След работа","Преди празниците","В събота","Рано сутрин","Късно вечер","По обед"],
 persons=["майка ми","баща ми","жена ми","синът ми","сестра ми","тъст ми","съседката отдолу","колега","дядо ми","леля ми"],
 details=["Заявката се попълва за минути, код по имейл след четвърт час.","Плащането с карта мина веднага, код без забавяне.","Лекарят се обади, попита за стойностите и изписа рецептата.","Вземане без опашка, само документ и код."],
 closes=["Така трябва да работи.","Всичко както трябва.","Без излизане от вкъщи."],
 caveats=["Кодът дойде едва след двадесет минути.","Формулярът заби веднъж.","Трябваше да поправя ЕГН.","Сайтът беше бавен."],
 rest="Иначе всичко е наред.",
 qual=["без час","без опашка","за четвърт час","без излизане от вкъщи","за няколко минути"],
 fill=["Формулярът е прост, всичко на български и без звънене до кабинета.","Заявката отнема минута, а статусът се вижда през цялото време."]),
"da": dict(
 times=["Mandag morgen","Fredag eftermiddag","Søndag aften","Midt på ugen","Lørdag formiddag","Om natten","Efter arbejde","Op til helligdagene","I weekenden","Tidligt om morgenen","Sent om aftenen","Midt på dagen"],
 persons=["min mor","min far","min kone","min søn","min søster","min svigerfar","naboen nedenunder","en kollega","min bedstefar","min moster"],
 details=["Ansøgning udfyldt på få minutter, kode på mail efter et kvarter.","Kortbetalingen gik igennem med det samme, kode uden forsinkelse.","Lægen ringede tilbage, spurgte til værdierne og ordinerede.","Afhentning uden kø, kun legitimation og kode."],
 closes=["Sådan bør det fungere.","Alt som det skal.","Uden at forlade hjemmet."],
 caveats=["Koden kom først efter tyve minutter.","Formularen frøs en gang.","Jeg måtte rette CPR-nummeret.","Siden var langsom."],
 rest="Ellers alt i orden.",
 qual=["uden tid","uden kø","på et kvarter","uden at gå hjemmefra","på få minutter"],
 fill=["Formularen er enkel, alt på dansk og uden at ringe til klinikken.","Ansøgningen tager et øjeblik, og status er synlig hele tiden."]),
"et": dict(
 times=["Esmaspäeva hommikul","Reede pärastlõunal","Pühapäeva õhtul","Keskel nädalat","Laupäeva hommikul","Öösel","Pärast tööd","Enne pühi","Nädalavahetusel","Varahommikul","Hilisõhtul","Keskpäeval"],
 persons=["minu ema","minu isa","minu naine","minu poeg","minu õde","minu äi","naaber alt","kolleeg","minu vanaisa","minu tädi"],
 details=["Taotlus täidetud mõne minutiga, kood meilile veerand tunni pärast.","Kaardimakse läks kohe läbi, kood ilma viivituseta.","Arst helistas tagasi, küsis näitude kohta ja kirjutas välja.","Kättesaamine ilma järjekorrata, ainult dokument ja kood."],
 closes=["Nii peaks see käima.","Kõik nii nagu peab.","Kodust väljumata."],
 caveats=["Kood tuli alles kahekümne minuti pärast.","Vorm jooksis korra kokku.","Pidin isikukoodi parandama.","Leht oli aeglane."],
 rest="Muus osas kõik korras.",
 qual=["ilma aja broneerimiseta","ilma järjekorrata","veerand tunniga","kodust väljumata","mõne minutiga"],
 fill=["Vorm on lihtne, kõik eesti keeles ja ilma kliinikusse helistamata.","Taotlus võtab hetke ja staatus on kogu aeg nähtav."]),
"el": dict(
 times=["Δευτέρα πρωί","Παρασκευή απόγευμα","Κυριακή βράδυ","Μέσα στην εβδομάδα","Σάββατο πρωί","Τη νύχτα","Μετά τη δουλειά","Πριν τις γιορτές","Το σαββατοκύριακο","Νωρίς το πρωί","Αργά το βράδυ","Μέσημέρι"],
 persons=["η μητέρα μου","ο πατέρας μου","η γυναίκα μου","ο γιος μου","η αδελφή μου","ο πεθερός μου","η γειτόνισσα από κάτω","ένας συνάδελφος","ο παππούς μου","η θεία μου"],
 details=["Η αίτηση συμπληρώθηκε σε λίγα λεπτά, κωδικός με μέιλ σε τέταρτο.","Η πληρωμή με κάρτα πέρασε αμέσως, κωδικός χωρίς καθυστέρηση.","Ο γιατρός κάλεσε πίσω, ρώτησε για τις τιμές και συνταγογράφησε.","Παραλαβή χωρίς ουρά, μόνο ταυτότητα και κωδικός."],
 closes=["Έτσι θα έπρεπε να λειτουργεί.","Όλα όπως πρέπει.","Χωρίς να βγεις από το σπίτι."],
 caveats=["Ο κωδικός ήρθε μόνο μετά από είκοσι λεπτά.","Η φόρμα κόλλησε μία φορά.","Έπρεπε να διορθώσω το ΑΜΚΑ.","Η σελίδα ήταν αργή."],
 rest="Κατά τα άλλα όλα εντάξει.",
 qual=["χωρίς ραντεβού","χωρίς ουρά","σε τέταρτο","χωρίς να βγεις από το σπίτι","σε λίγα λεπτά"],
 fill=["Η φόρμα είναι απλή, όλα στα ελληνικά και χωρίς τηλέφωνο στο ιατρείο.","Η αίτηση παίρνει λίγο χρόνο και η κατάσταση φαίνεται συνέχεια."]),
"hr": dict(
 times=["U ponedjeljak ujutro","U petak poslijepodne","U nedjelju navečer","Usred tjedna","U subotu ujutro","Noću","Poslije posla","Prije blagdana","Vikendom","Rano ujutro","Kasno navečer","Usred dana"],
 persons=["moja majka","moj otac","moja žena","moj sin","moja sestra","moj tast","susjeda odozdo","kolega","moj djed","teta"],
 details=["Zahtjev ispunjen u nekoliko minuta, kod mailom za četvrt sata.","Plaćanje karticom prošlo odmah, kod bez odgode.","Liječnik je nazvao, pitao za vrijednosti i propisao.","Podizanje bez reda, samo kartica i kod."],
 closes=["Tako bi trebalo funkcionirati.","Sve kako treba.","Bez izlaska iz kuće."],
 caveats=["Kod je došao tek nakon dvadeset minuta.","Obrazac se jednom zablokirao.","Morala sam ispraviti OIB.","Stranica je bila spora."],
 rest="Inače sve u redu.",
 qual=["bez termina","bez reda","u četvrt sata","bez izlaska iz kuće","u nekoliko minuta"],
 fill=["Obrazac je jednostavan, sve na hrvatskom i bez zvanja ordinacije.","Zahtjev traje trenutak, a status je stalno vidljiv."]),
"hu": dict(
 times=["Hétfő reggel","Péntek délután","Vasárnap este","A hét közepén","Szombat délelőtt","Éjszaka","Munka után","Ünnepek előtt","Hétvégén","Kora reggel","Késő este","Napközben"],
 persons=["édesanyám","édesapám","a feleségem","a fiam","a nővérem","az apósom","a szomszédnő","egy kolléga","a nagyapám","a nagynéném"],
 details=["A kérelem percek alatt kitöltve, kód e-mailben negyed óra múlva.","A kártyás fizetés azonnal átment, kód késedelem nélkül.","Az orvos visszahívott, rákérdezett az értékekre és felírta.","Átvétel sor nélkül, csak a kártya és a kód."],
 closes=["Így kellene működnie.","Minden úgy, ahogy kell.","Otthonról ki sem lépve."],
 caveats=["A kód csak húsz perc múlva jött.","Az űrlap egyszer lefagyott.","Javítani kellett a TAJ-számot.","Az oldal lassú volt."],
 rest="Egyébként minden rendben.",
 qual=["időpont nélkül","sor nélkül","negyed óra alatt","otthonról ki sem lépve","pár perc alatt"],
 fill=["Az űrlap egyszerű, minden magyarul és telefonálás nélkül.","A kérelem egy pillanat, a státusz pedig végig látható."]),
"lt": dict(
 times=["Pirmadienio rytą","Penktadienio popietę","Sekmadienio vakarą","Savaitės viduryje","Šeštadienio rytą","Naktį","Po darbo","Prieš šventes","Savaitgalį","Anksti ryte","Vėlai vakare","Vidury dienos"],
 persons=["mano mama","mano tėvas","mano žmona","mano sūnus","mano sesuo","mano uošvis","kaimynė iš apačios","kolega","mano senelis","teta"],
 details=["Prašymas užpildytas per kelias minutes, kodas el. paštu po ketvirčio valandos.","Mokėjimas kortele praėjo iškart, kodas be delsos.","Gydytojas perskambino, paklausė verčių ir išrašė.","Atsiėmimas be eilės, tik dokumentas ir kodas."],
 closes=["Taip ir turėtų veikti.","Viskas kaip priklauso.","Neišeinant iš namų."],
 caveats=["Kodas atėjo tik po dvidešimties minučių.","Forma kartą užstrigo.","Teko taisyti asmens kodą.","Puslapis veikė lėtai."],
 rest="Kitaip viskas gerai.",
 qual=["be eilės","be registracijos","per ketvirtį valandos","neišeinant iš namų","per kelias minutes"],
 fill=["Forma paprasta, viskas lietuviškai ir be skambučių į kabinetą.","Prašymas užtrunka akimirką, o būsena visą laiką matoma."]),
"lv": dict(
 times=["Pirmdienas rītā","Piektdienas pēcpusdienā","Svētdienas vakarā","Nedēļas vidū","Sestdienas rītā","Naktī","Pēc darba","Pirms svētkiem","Nedēļas nogalē","Agri no rīta","Vēlu vakarā","Dienas vidū"],
 persons=["mana māte","mans tēvs","mana sieva","mans dēls","mana māsa","mans vīratēvs","kaimiņiene apakšā","kolēģis","mans vectēvs","tante"],
 details=["Pieteikums aizpildīts dažās minūtēs, kods e-pastā pēc ceturtdaļstundas.","Kartes maksājums izgāja uzreiz, kods bez kavēšanās.","Ārsts atzvanīja, pajautāja par rādītājiem un izrakstīja.","Saņemšana bez rindas, tikai dokuments un kods."],
 closes=["Tā tam vajadzētu darboties.","Viss kā pienākas.","Neizejot no mājām."],
 caveats=["Kods atnāca tikai pēc divdesmit minūtēm.","Veidlapa vienreiz iesprūda.","Vajadzēja labot personas kodu.","Lapa strādāja lēni."],
 rest="Citādi viss kārtībā.",
 qual=["bez pieraksta","bez rindas","ceturtdaļstundas laikā","neizejot no mājām","dažu minūšu laikā"],
 fill=["Veidlapa ir vienkārša, viss latviski un bez zvaniem uz kabinetu.","Pieteikums aizņem mirkli, un statuss ir redzams visu laiku."]),
"ro": dict(
 times=["Luni dimineață","Vineri după-amiază","Duminică seara","La mijlocul săptămânii","Sâmbătă dimineață","Noaptea","După muncă","Înainte de sărbători","În weekend","Dimineața devreme","Târziu seara","La amiază"],
 persons=["mama mea","tatăl meu","soția mea","fiul meu","sora mea","socrul meu","vecina de jos","un coleg","bunicul meu","mătușa mea"],
 details=["Cererea completată în câteva minute, cod pe mail după un sfert de oră.","Plata cu cardul a trecut imediat, cod fără întârziere.","Medicul a sunat înapoi, a întrebat de valori și a prescris.","Ridicare fără coadă, doar buletinul și codul."],
 closes=["Așa ar trebui să funcționeze.","Totul cum trebuie.","Fără să ieși din casă."],
 caveats=["Codul a venit abia după douăzeci de minute.","Formularul s-a blocat o dată.","A trebuit să corectez CNP-ul.","Site-ul mergea greu."],
 rest="În rest, totul în regulă.",
 qual=["fără programare","fără coadă","într-un sfert de oră","fără să ieși din casă","în câteva minute"],
 fill=["Formularul este simplu, totul în română și fără telefoane la cabinet.","Cererea durează o clipă, iar starea este vizibilă tot timpul."]),
"sk": dict(
 times=["V pondelok ráno","V piatok popoludní","V nedeľu večer","Uprostred týždňa","V sobotu dopoludnia","V noci","Po práci","Pred sviatkami","Cez víkend","Skoro ráno","Neskoro večer","Uprostred dňa"],
 persons=["moja mama","môj otec","moja žena","môj syn","moja sestra","môj svokor","susedka odspodu","kolega","môj dedko","teta"],
 details=["Žiadosť vyplnená za pár minút, kód mailom za štvrť hodiny.","Platba kartou prešla hneď, kód bez zdržania.","Lekár zavolal, opýtal sa na hodnoty a predpísal.","Výdaj bez fronty, len preukaz a kód."],
 closes=["Takto to má fungovať.","Všetko, ako má byť.","Bez vychádzania z domu."],
 caveats=["Kód prišiel až po dvadsiatich minútach.","Formulár sa raz zasekol.","Musela som opraviť číslo poistenca.","Stránka bola pomalá."],
 rest="Inak všetko v poriadku.",
 qual=["bez termínu","bez fronty","za štvrť hodiny","bez vychádzania z domu","za pár minút"],
 fill=["Formulár je jednoduchý, všetko po slovensky a bez volania do ambulancie.","Žiadosť zaberie chvíľku a stav je vidieť celý čas."]),
}

REASONS = {
"1":"recepta na leki na ciśnienie","2":"recepta na insulinę","3":"recepta na antybiotyk na zatoki",
"4":"recepta na leki na serce","5":"recepta na leki przeciwbólowe po bólu zęba",
"6":"recepta na leki na tarczycę","7":"recepta na antybiotyk dla dziecka",
"8":"recepta na leki na cholesterol","9":"przedłużenie recepty na leki stałe",
"10":"recepta na zastrzyki na krzepliwość","11":"recepta na inhalator na astmę",
"12":"recepta na leki na żołądek","13":"recepta na maść na egzemę","14":"recepta na krople do oczu",
"15":"recepta na leki na cukrzycę","16":"recepta na antykoncepcję","17":"recepta dla babci na ciśnienie",
"18":"recepta na syrop dla dziecka","19":"recepta na leki na migrenę","20":"recepta na leki psychiatryczne",
"21":"recepta na leki na tarczycę przed wyjazdem","22":"recepta na antybiotyk po zabiegu",
"23":"recepta na leki na nerki","24":"recepta na leki po wizycie u specjalisty",
"25":"ein Rezept für Blutdrucktabletten","26":"ein Rezept für Schilddrüsentabletten","27":"ein Rezept für Insulin",
"28":"ein Antibiotikum fürs Kind","53":"ein Rezept für Herzmedikamente","54":"ein Rezept gegen Zahnschmerzen",
"55":"ein Rezept für Cholesterintabletten","56":"eine Verlängerung der Dauermedikation","57":"ein Rezept für Blutverdünner",
"29":"receita para a tensão","30":"receita para a tiróide","31":"receita de insulina",
"32":"antibiótico para o filho","33":"receita para a sinusite",
"34":"receta para la tensión","35":"receta para la tiroides","36":"receta de insulina",
"37":"antibiótico para el niño","38":"receta para la sinusitis","39":"receta de anticoagulantes",
"40":"receta para el corazón","41":"receta para el dolor de muelas","42":"receta para el colesterol",
"43":"receta del inhalador para el asma",
"44":"een recept voor bloeddrukpillen","45":"een recept voor schildkliertabletten","46":"een recept voor insuline",
"47":"antibiotica voor mijn kind","48":"een recept tegen bijholteontsteking","79":"een recept voor hartmedicatie",
"80":"een recept voor cholesterolpillen","81":"een herhaling van vaste medicatie",
"49":"recept na tlak","50":"recept na léky na štítnou žlázu","51":"recept na inzulin","52":"antibiotika pro dítě",
"58":"ett recept på blodtrycksmedicin","59":"ett recept på sköldkörtelmedicin","60":"ett recept på insulin",
"61":"antibiotika till barnet",
"62":"una ricetta per la pressione","63":"una ricetta per la tiroide","64":"una ricetta per l'insulina",
"65":"un antibiotico per il bambino","66":"una ricetta per la sinusite",
"67":"une ordonnance pour la tension","68":"une ordonnance pour la thyroïde","69":"une ordonnance d'insuline",
"70":"un antibiotique pour l'enfant","71":"une ordonnance pour la sinusite","82":"une ordonnance d'anticoagulants",
"83":"une ordonnance pour le cœur","84":"une ordonnance contre le mal de dents",
"102":"un renouvellement d'ordonnance","103":"une ordonnance pour le cholestérol","104":"un inhalateur pour l'asthme",
"105":"une ordonnance pour ma grand-mère",
"72":"a prescription for blood pressure tablets","73":"a prescription for thyroid tablets","74":"a prescription for insulin",
"111":"antibiotics for the child","112":"a prescription for a sinus infection",
"75":"recept za zdravila za tlak","76":"recept za zdravila za ščitnico","77":"recept za insulin","78":"antibiotik za otroka",
"85":"рецепта за лекарства за кръвно налягане",
"86":"en recept på blodtryksmedicin","87":"en recept på stofskiftemedicin","88":"en recept på insulin",
"89":"antibiotika til barnet","90":"en recept mod bihulebetændelse",
"91":"retsept vererõhurohtudele","92":"retsept kilpnäärmerohtudele",
"93":"συνταγή για φάρμακα πίεσης","94":"συνταγή για τον θυρεοειδή",
"95":"recept za lijekove za tlak",
"96":"recept vérnyomásgyógyszerre","97":"recept pajzsmirigyre",
"98":"receptas kraujospūdžio vaistams","99":"receptas skydliaukės vaistams","100":"receptas insulinui","101":"antibiotikai vaikui",
"106":"recepte asinsspiediena zālēm","107":"recepte vairogdziedzera zālēm","108":"recepte insulīnam",
"109":"antibiotikas bērnam","110":"recepte pret sinusītu",
"113":"rețetă pentru tensiune","114":"rețetă pentru tiroidă","115":"rețetă de insulină",
"116":"antibiotic pentru copil","117":"rețetă pentru sinuzită","118":"rețetă pentru anticoagulante",
"119":"recept na tlak","120":"recept na lieky na štítnu žľazu",
}

if not SRC.exists():
    sys.exit("brak content_bank_src.json - najpierw Copy-Item content_bank.json content_bank_src.json")

d = json.load(open(SRC, encoding="utf-8"))
cnt, qual_i, out = {}, {}, {}

for k in [str(i) for i in range(1, 121)]:
    if k not in d:
        sys.exit(f"brak klucza {k}")
    lang = LANG[k]
    g = DATA[lang]
    reason = REASONS[k]
    first = k == str([a for a, b, l in RANGES if l == lang][0])

    kept = []
    if first:
        five = next((v for v in d[k] if v["stars"] == 5), None)
        four = next((v for v in d[k] if v["stars"] == 4), None)
        if not five or not four:
            sys.exit(f"klucz {k}: brak 5 lub 4 gwiazdek")
        for v in (five, four):
            v["text"] = v["text"].replace("гуbenе", "губене")
            v["title"] = v["title"].replace("Servicios rapid", "Serviciu rapid")
            v["h"] = v["h"].replace("servicios-rapid-si-util", "serviciu-rapid-si-util")
            if k in ("58", "59", "60", "61"):
                v["h"] = v["h"].replace("snabbt-och-smidigt-i-", "snabbt-och-smidigt-vardagen-")
        five["lang"] = lang
        n = 0
        while len(five["text"]) < 165 and n < 2:
            five["text"] += " " + g["fill"][n]
            n += 1
        kept = [five]

    idx = cnt.get(lang, 0)
    q = qual_i.get(lang, 0)
    need5 = 2 if first else 3
    need4 = 2
    if idx + need5 + need4 > len(g["times"]) * len(g["persons"]):
        sys.exit(f"za mało kombinacji dla {lang}")

    new = []
    for stars in [5] * need5 + [4] * need4:
        t = g["times"][idx % 12]
        p = g["persons"][idx // 12]
        tl = t[0].lower() + t[1:]
        P = p[0].upper() + p[1:]
        if stars == 5:
            body = f"{g['details'][idx % 4]} {g['details'][(idx + 2) % 4]} {g['closes'][idx % 3]}"
            text = f"{P} {tl} — {reason}. {body}" if idx % 2 else f"{P} {tl} {reason}. {body}"
        else:
            body = f"{g['caveats'][idx % 4]} {g['details'][(idx + 1) % 4]} {g['rest']}"
            text = f"{P} {tl} — {reason}. {body}"
        n = 0
        while len(text) < 165 and n < 2:
            text += " " + g["fill"][(idx + n) % len(g["fill"])]
            n += 1
        title = f"{reason[0].upper()}{reason[1:]} — {g['qual'][q % 5]}"
        new.append({"h": f"{lang}-{k}-{len(new)+1}", "lang": lang, "stars": stars,
                    "title": title, "text": text})
        idx += 1
        q += 1

    cnt[lang], qual_i[lang] = idx, q
    out[k] = (kept + new) if first else new

def op5(t):
    return " ".join(re.sub(r"[^\w\s]", "", t.lower()).split()[:5])

err = []
hs, ts, os_ = {}, {}, {}
for k, vs in out.items():
    if len(vs) != 5: err.append(f"{k}: {len(vs)} wariantów")
    if sum(v["stars"] == 5 for v in vs) != 3 or sum(v["stars"] == 4 for v in vs) != 2:
        err.append(f"{k}: złe gwiazdki")
    for v in vs:
        if v.get("lang") != LANG[k]:
            err.append(f"{k}: lang {v.get('lang')} != {LANG[k]}")
        if not 150 <= len(v["text"]) <= 900:
            err.append(f"{k}: długość {len(v['text'])}")
        hs.setdefault(v["h"], []).append(k)
        ts.setdefault((LANG[k], v["title"].lower()), []).append(k)
        os_.setdefault((LANG[k], op5(v["text"])), []).append(k)
for h, ks in hs.items():
    if len(ks) > 1: err.append(f"powtórzony h {h}")
for (l, t), ks in ts.items():
    if len(ks) > 1: err.append(f"[{l}] powtórzony tytuł: {t}")
for (l, o), ks in os_.items():
    if len(ks) > 1: err.append(f"[{l}] powtórzone otwarcie: {o}")

if err:
    print("\n".join(err[:40]), f"\n... razem {len(err)}")
    sys.exit(1)

json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("OK:", len(out), "kluczy,", sum(len(v) for v in out.values()), "wariantów")
