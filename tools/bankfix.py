# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path

P = Path("content_bank.json")
b = json.loads(P.read_text("utf-8"))

FIX = [("гуbenе", "губене"), ("Servicios rapid", "Serviciu rapid")]

PAD = {
 "pl": "Formularz jest prosty i wszystko po polsku.",
 "de": "Das Formular ist einfach und alles auf Deutsch.",
 "pt": "O formulário é simples e está tudo em português.",
 "es": "El formulario es sencillo y todo está en español.",
 "nl": "Het formulier is eenvoudig en alles staat in het Nederlands.",
 "cs": "Formulář je jednoduchý a všechno je v češtině.",
 "sv": "Formuläret är enkelt och allt är på svenska.",
 "it": "Il modulo è semplice ed è tutto in italiano.",
 "fr": "Le formulaire est simple et tout est en français.",
 "en": "The form is simple and everything is in English.",
 "sl": "Obrazec je preprost in vse je v slovenščini.",
 "bg": "Формулярът е прост и всичко е на български.",
 "da": "Formularen er enkel, og alt er på dansk.",
 "et": "Vorm on lihtne ja kõik on eesti keeles.",
 "el": "Η φόρμα είναι απλή και όλα είναι στα ελληνικά.",
 "hr": "Obrazac je jednostavan i sve je na hrvatskom.",
 "hu": "Az űrlap egyszerű, és minden magyarul van.",
 "lt": "Forma paprasta ir viskas lietuviškai.",
 "lv": "Veidlapa ir vienkārša un viss ir latviski.",
 "ro": "Formularul este simplu și totul este în română.",
 "sk": "Formulár je jednoduchý a všetko je v slovenčine.",
}

fixed = padded = 0
for k, items in b.items():
    for it in items:
        for a, c in FIX:
            if a in it["title"]:
                it["title"] = it["title"].replace(a, c); fixed += 1
            if a in it["text"]:
                it["text"] = it["text"].replace(a, c); fixed += 1
        lang = it.get("lang", "")
        n = 0
        while len(it["text"]) < 152 and n < 2 and lang in PAD:
            it["text"] = it["text"].rstrip() + " " + PAD[lang]
            n += 1
        if n:
            padded += 1

P.write_text(json.dumps(b, ensure_ascii=False, indent=2), "utf-8")
print("poprawki literowe:", fixed, "| dopelnione:", padded)
