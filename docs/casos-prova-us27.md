# Casos de prova: notificacions de recollida (US27)

Casos de prova de la US27, elaborats a partir dels criteris d'acceptació i del
contracte de [`api-comandes.md`](./api-comandes.md). Els textos literals són
els acordats i documentats a P9 del contracte. Aquests casos serveixen de base
per als tests E2E (US27-T5) i la prova manual (US27-T6). Qualsevol canvi
d'aquest document passa per pull request.

## Història i criteris d'acceptació

> **COM A** usuari que recull la comanda a la biblioteca
> **VULL** que les notificacions parlin de la recollida a la biblioteca i no
> d'un enviament a casa
> **PER AIXÍ** saber quan puc anar a buscar els llibres.

- **CA1**: quan una comanda de recollida està llesta, la notificació diu que ja
  es pot recollir a la biblioteca i n'indica el nom.
- **CA2**: quan la biblioteca lliura la comanda, la notificació diu que s'ha
  recollit correctament.
- **CA3**: les comandes a domicili mantenen els textos actuals.
- **CA4**: s'utilitzen els textos acordats amb el Product Owner i documentats
  al contracte de l'API.

Les notificacions es consulten dins de l'aplicació mitjançant
`GET /api/prestecs/notificacions/`; no s'envien per correu. Els canvis d'estat
de recollida són `rebuda` → `preparada` → `lliurada`, sense passar per
`en_cami`.

## Entorn i precondicions generals

- Backend i PostgreSQL disponibles, amb les migracions aplicades.
- Usuari A de prova, amb rol `usuari`, i biblioteca A activa amb un perfil de
  biblioteca.
- Una comanda de recollida i una comanda a domicili de l'usuari A. Cada cas
  parteix d'una comanda aïllada en l'estat que s'hi indica.
- La biblioteca només pot canviar l'estat de les seves comandes; les peticions
  es fan amb el seu token d'accés.
- Les notificacions es consulten amb el token de l'usuari propietari.
- Feu servir dades sintètiques. No copieu ni publiqueu dades personals reals.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Usuari A | Usuari actiu de prova, propietari de la comanda |
| Biblioteca A | Biblioteca activa amb el nom `Biblioteca Montbau` |
| Comanda de recollida rebuda | Comanda de l'usuari A, estat `rebuda`, tipus `recollida` |
| Comanda de recollida preparada | Comanda de l'usuari A, estat `preparada`, tipus `recollida` |
| Comanda a domicili | Comanda de l'usuari A, tipus `domicili` |

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US27-01 | Comanda de recollida llesta, amb el nom de la biblioteca | CA1, CA4 | Alta | Correcte | API i E2E |
| CP-US27-02 | Lliurar una comanda de recollida i confirmar-ho | CA2, CA4 | Alta | Correcte | API i E2E |
| CP-US27-03 | Mantenir els textos de la comanda a domicili | CA3 | Alta | Correcte | API |
| CP-US27-04 | No lliurar una comanda de recollida abans que estigui llesta | Contracte T3 | Alta | Error | API |
| CP-US27-05 | No lliurar a la biblioteca una comanda a domicili | Contracte T3 | Alta | Error | API |
| CP-US27-06 | No duplicar la notificació en marcar la comanda llesta dues vegades | Contracte T3 | Mitjana | Error | API |
| CP-US27-07 | No duplicar la notificació en lliurar la comanda dues vegades | Contracte T3 | Mitjana | Error | API |

## Casos

### CP-US27-01 · Comanda de recollida llesta, amb el nom de la biblioteca

- **Criteris d'acceptació**: CA1 i CA4.
- **Precondicions**:
  - Les generals.
  - La comanda de recollida és de l'usuari A, pertany a la biblioteca A i està
    en estat `rebuda`.
- **Passos**:
  1. Com a biblioteca A, enviar
     `POST /api/prestecs/biblioteca/comandes/<id>/preparada/`.
  2. Com a usuari A, consultar `GET /api/prestecs/notificacions/`.
- **Resultat esperat**:
  - La petició de canvi d'estat respon `200 OK` i la comanda queda en estat
    `preparada`.
  - La notificació nova, associada a la comanda, diu exactament:
    `La teva comanda ja està llesta per recollir a Biblioteca Montbau.`
  - No s'utilitza el text de les comandes a domicili
    `La teva comanda ja està preparada i aviat sortirà cap a casa teva`.
- **Tipus**: correcte.
- **Automatització**: pytest-django; Playwright per comprovar que el text es
  mostra a la interfície de notificacions.

### CP-US27-02 · Lliurar una comanda de recollida i confirmar-ho

- **Criteris d'acceptació**: CA2 i CA4.
- **Precondicions**:
  - Les generals.
  - La comanda de recollida és de l'usuari A, pertany a la biblioteca A i està
    en estat `preparada`.
- **Passos**:
  1. Com a biblioteca A, enviar
     `POST /api/prestecs/biblioteca/comandes/<id>/recollida/`.
  2. Com a usuari A, consultar `GET /api/prestecs/notificacions/`.
- **Resultat esperat**:
  - La petició respon `200 OK` i la comanda passa directament a `lliurada`.
  - La notificació nova, associada a la comanda, diu exactament:
    `Has recollit la teva comanda a Biblioteca Montbau. Gaudeix del teu llibre!`
  - La notificació queda visible per a l'usuari A i no s'envia cap notificació
    que digui que la comanda surt cap a casa.
- **Tipus**: correcte.
- **Automatització**: pytest-django; Playwright per comprovar que el text es
  mostra a la interfície de notificacions.

### CP-US27-03 · Mantenir els textos de la comanda a domicili

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Les generals.
  - La comanda és de l'usuari A i té el tipus de lliurament `domicili`.
- **Passos**:
  1. Marcar la comanda com a preparada.
  2. Completar la recollida i el lliurament a través del flux de ruta del
     repartidor (US13).
  3. Consultar les notificacions de l'usuari A per a aquesta comanda.
- **Resultat esperat**:
  - Les notificacions conserven, en ordre, els textos actuals:
    1. `La teva comanda ja està preparada i aviat sortirà cap a casa teva`
    2. `El repartidor ja porta la teva comanda. Està en camí!`
    3. `La teva comanda s'ha lliurat correctament. Gaudeix del teu llibre!`
  - Cap d'aquests textos no es substitueix pels textos de recollida a la
    biblioteca ni inclou el nom de la biblioteca.
- **Tipus**: correcte.
- **Automatització**: pytest-django, completant les transicions vàlides del
  flux a domicili.

### CP-US27-04 · No lliurar una comanda de recollida abans que estigui llesta

- **Origen**: contracte de `POST /api/prestecs/biblioteca/comandes/<id>/recollida/`.
- **Precondicions**:
  - Les generals.
  - La comanda de recollida és de l'usuari A, pertany a la biblioteca A i està
    en estat `rebuda`.
- **Passos**:
  1. Com a biblioteca A, intentar lliurar la comanda a l'usuari.
  2. Consultar l'estat de la comanda i les notificacions de l'usuari A.
- **Resultat esperat**:
  - La petició respon `409 Conflict` amb el cos exacte:
    `{"detail": "Aquesta comanda encara no està llesta per a recollida."}`
  - La comanda continua en estat `rebuda`.
  - No es crea cap notificació de lliurament ni cap préstec.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US27-05 · No lliurar a la biblioteca una comanda a domicili

- **Origen**: contracte de `POST /api/prestecs/biblioteca/comandes/<id>/recollida/`.
- **Precondicions**:
  - Les generals.
  - La comanda és de l'usuari A, pertany a la biblioteca A, té el tipus
    `domicili` i està en estat `preparada`.
- **Passos**:
  1. Com a biblioteca A, intentar lliurar la comanda amb l'endpoint de
     recollida.
  2. Consultar l'estat de la comanda i les notificacions de l'usuari A.
- **Resultat esperat**:
  - La petició respon `409 Conflict` amb el cos exacte:
    `{"detail": "Aquesta comanda és a domicili: la lliura el repartidor."}`
  - La comanda continua en estat `preparada`.
  - No es crea cap notificació de recollida ni cap préstec.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US27-06 · No duplicar la notificació en marcar la comanda llesta dues vegades

- **Origen**: contracte de `POST /api/prestecs/biblioteca/comandes/<id>/preparada/`.
- **Precondicions**:
  - Les generals.
  - La comanda de recollida ja és en estat `preparada` i ja té la seva
    notificació de recollida llesta.
- **Passos**:
  1. Com a biblioteca A, tornar a enviar la petició per marcar-la com a llesta.
  2. Consultar les notificacions associades a la comanda.
- **Resultat esperat**:
  - La petició respon `409 Conflict` amb el cos exacte:
    `{"detail": "Aquesta comanda ja està llesta per a recollida."}`
  - No es crea una segona notificació de comanda llesta.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US27-07 · No duplicar la notificació en lliurar la comanda dues vegades

- **Origen**: contracte de `POST /api/prestecs/biblioteca/comandes/<id>/recollida/`.
- **Precondicions**:
  - Les generals.
  - La comanda de recollida ja és en estat `lliurada` i ja té la seva
    notificació de lliurament.
- **Passos**:
  1. Com a biblioteca A, tornar a enviar la petició per lliurar-la.
  2. Consultar les notificacions associades a la comanda.
- **Resultat esperat**:
  - La petició respon `409 Conflict` amb el cos exacte:
    `{"detail": "Aquesta comanda ja està lliurada."}`
  - No es crea una segona notificació de lliurament ni es duplica cap préstec.
- **Tipus**: error.
- **Automatització**: pytest-django.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US27-01 |
| CA2 | CP-US27-02 |
| CA3 | CP-US27-03 |
| CA4 | CP-US27-01, CP-US27-02 |

## Fora d'abast

- El contingut i el lliurament de correus electrònics: les notificacions són
  dins de l'aplicació.
- Els permisos generals dels endpoints de comandes i notificacions, que ja
  tenen casos als tests i contractes corresponents.
- La prova manual en l'entorn desplegat i l'acord final amb el Product Owner:
  correspon a US27-T6.
