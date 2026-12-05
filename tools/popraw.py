# -*- coding: utf-8 -*-
"""Punktowe poprawki wpisow: dlugosc, powtorzone otwarcia, tytuly, brak 3*."""
import json
from pathlib import Path

P = {
    "p1-12-02": {"text": "Z receptą nie było kłopotu, musiałam tylko dopisać, że potrzebuję też igieł do wstrzykiwacza. Formularz sam o akcesoria nie pyta, więc trzeba o tym pamiętać. Po uzupełnieniu poszło sprawnie, bez dopytywania. Na kod czekałam trzydzieści minut. Cena bez zmian."},
    "p1-14-02": {"text": "Konsultacja była konkretna, ale musiałam dopisać informację o ostatniej miesiączce. Formularz o to nie pyta, a przy takich sprawach ma znaczenie. Po uzupełnieniu dostałam receptę bez poprawek. Na kod czekałam czterdzieści minut. Finalnie pomogło."},
    "p1-18-02": {"text": "Wszystko zgodne z ustaleniami, dodałem tylko jedno: biorę leki rozrzedzające krew. Formularz sam o to nie pyta, a przy takich preparatach to ważne. Po dopisaniu dostałem właściwy lek. Na kod czekałem pół godziny. Działa."},
    "p1-20-02": {"text": "Receptę dostałem bez błędu, ale sposób podania aerozolu musiałem dopytać. Formularz tego nie tłumaczy, więc dopytuję w aptece. Poza tym sprawnie i bez zwrotów. Na kod czekałem dwadzieścia pięć minut. Cena standardowa."},
    "p1-21-05": {"text": "Receptę dostałem poprawną, ale nikt nie wspomniał o możliwym uzależnieniu od tabletek nasennych. Doczytałem sam w ulotce i pilnuję, żeby nie brać dłużej niż dwa tygodnie. Na kod czekałem trzydzieści minut. Poza tym bez zarzutu, sypiam lepiej."},
    "p1-22-02": {"text": "Maść dostałam bez błędu, ale jak długo ją stosować, musiałam dopytać. Formularz tego nie precyzuje, a przy sterydach to istotne. Po wyjaśnieniu wszystko szło gładko. Na kod czekałam dwadzieścia pięć minut. Cena standardowa."},
    "p1-22-05": {"text": "Po ukąszeniu została duża grudka, która nie chciała zejść. Opisałem rozmiar, czas i to, że swędzi. Dostałem receptę na maść sterydową na pięć dni i krótką instrukcję. Kod przyszedł po jedenastu minutach. Zniknęło bez śladu i bez blizny."},
    "p1-23-01": {"text": "Pieczenie przy oddawaniu moczu trwało trzy dni, doszło parcie na pęcherz. Opisałem objawy i to, że gorączki nie ma. Dostałem antybiotyk na pięć dni oraz zalecenie dużej ilości wody. Kod przyszedł po dziewięciu minutach. Po dwóch dniach ulga, po pięciu spokój."},
    "p1-23-04": {"text": "Receptę dostałem zgodną z rozpoznaniem, musiałem tylko dopisać leki na ciśnienie. Formularz sam o nie nie pyta, a przy przeroscie prostaty ma to znaczenie. Po uzupełnieniu dostałem bezpieczny preparat. Na kod czekałem pół godziny. Reszta bez uwag."},
    "p1-23-05": {"text": "Po cewnikowaniu został stan zapalny z pieczeniem i parciem. Opisałem przebieg zabiegu i objawy, które się pojawiły. Dostałem antybiotyk i zalecenie, żeby dużo pić przez kilka dni. Kod przyszedł szybko. Po trzech dniach wszystko wróciło do normy."},
    "p2-29-02": {"title": "Febre e dor de ouvido na véspera"},
    "p2-34-02": {"title": "Fiebre y dolor de oído la víspera"},
    "p2-35-03": {"title": "Receta para mi madre sin desplazarse"},
    "p2-41-03": {"title": "Cinco medicamentos de mi padre a la vez"},
    "p2-43-04": {"title": "Alergia de mi hijo y el patio"},
    "p2-36-02": {"text": "La pomada era la correcta, aunque tuve que preguntar cómo aplicarla. El formulario no lo explica y en la farmacia me lo aclararon sin problema. Después todo fue rápido. El código llegó en veinticinco minutos. El precio, el habitual."},
    "p2-40-02": {"text": "El inhalador de rescate llegó bien, pero tuve que recordar el corticoide. El formulario no lo pregunta, así que conviene tenerlo claro. Tras añadirlo, todo rápido. Esperé treinta y cinco minutos el código. El precio no cambió."},
    "p2-42-02": {"text": "El triptán llegó correcto, aunque nadie me dijo cuándo tomarlo. Lo leí en el prospecto y quedó claro. Con la duda resuelta, todo bien. Esperé treinta minutos el código. El precio, el habitual."},
    "p2-43-03": {"text": "El antihistamínico era el adecuado, pero con la dosis tuve que preguntar porque el prospecto dice otra cosa. El formulario no indica la pauta. Por lo demás rápido, código en veinte minutos. Precio habitual."},
}

NOWY = {
    "30": {
        "h": "p2-30-07", "lang": "pt", "stars": 3,
        "title": "Dose trocada na marcação",
        "text": "A receita veio, mas com a dose diferente da que costumo tomar e tive de confirmar na farmácia. A farmacêutica reparou e telefonou ao centro. Perdi uma manhã e voltei no dia seguinte. O processo em si é rápido. Falta perguntar pela dose habitual."
    }
}

for plik in sorted(Path("bank").glob("*.json")):
    d = json.loads(plik.read_text("utf-8"))
    zm = 0
    for wpisy in d.values():
        for e in wpisy:
            z = P.get(e["h"])
            if not z:
                continue
            e.update(z)
            zm += 1
    for nr, e in NOWY.items():
        if nr in d and not any(x["h"] == e["h"] for x in d[nr]):
            d[nr].append(e)
            zm += 1
    if zm:
        plik.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
        print(plik, "zmian:", zm)
print("gotowe")
