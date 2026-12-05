# -*- coding: utf-8 -*-
import json
from pathlib import Path

P = {
    "p4-68-02": {"title": "Sans appel, avec des données en plus"},
    "p4-103-02": {"title": "Toux grasse chez l'enfant de quatre ans"},
    "p4-82-06": {"text": "Il manquait un des trois médicaments de la fiche, alors que l'ordonnance était arrivée. J'ai dû redemander et attendre un autre jour. Le reste est arrivé correctement et la pharmacie n'a pas posé de problème. Le circuit fonctionne, mais il faut vérifier ce qu'on demande. Le code est arrivé vite."},
    "p4-83-02": {"text": "Correcte était l'ordonnance, mais j'ai dû rappeler qu'il me faut aussi le corticoïde. Le formulaire ne le demande pas. Après l'ajout tout a glissé. J'ai attendu le code trente cinq minutes. Le prix n'a pas changé."},
    "p4-104-03": {"text": "Tout était juste sur l'ordonnance, sauf que le mode d'administration de l'aérosol n'était pas expliqué. J'ai dû demander en pharmacie. Pour le reste, sans faute et rapide. Code en vingt cinq minutes. Prix habituel."},
    "p4-74-03": {"text": "The cream was right, but I had to ask how to apply it. The form does not explain that. Once I asked, everything went well. The code came in twenty five minutes. The price was the usual."},
}

for plik in sorted(Path("bank").glob("*.json")):
    d = json.loads(plik.read_text("utf-8"))
    zm = 0
    for wpisy in d.values():
        for e in wpisy:
            z = P.get(e["h"])
            if z:
                e.update(z)
                zm += 1
    if zm:
        plik.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
        print(plik, "zmian:", zm)
print("gotowe")
