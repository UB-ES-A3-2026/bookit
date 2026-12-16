# Contracte de l'API: comandes (US6)

Acord entre backend i frontend sobre les comandes de llibres. El backend l'implementa a US6-T2 (crear la comanda),
US6-T3 (reservar els exemplars) i US6-T4 (tests); el frontend s'hi connecta a US6-T6 i US6-T7 i QA en treu els casos
de prova a US6-T9. Qualsevol canvi d'aquest document passa per pull request i s'avisa les dues parts.

**Estat**: esborrany. Les decisions pendents del Product Owner són al final del document.

Aquest document és la base de les comandes. Les US7 (tipus de lliurament), US8 (estat i notificacions), US10
(comandes de la biblioteca), US15 (comanda llesta), US20 (cancel·lar) i US29 (pagament de l'enviament) hi afegeixen
els seus endpoints quan es facin.

## Resum

| Mètode i ruta | Per a què serveix | Es defineix a |
|---|---|---|
| `POST /api/prestecs/comandes/` | Confirma una comanda de recollida amb un o més llibres. | US6 (aquest document) |
| `POST /api/prestecs/pagaments/` | Inicia el pagament de l'enviament d'una comanda a domicili. | US29-T2 |
| `GET /api/prestecs/pagaments/<id>/` | Diu com ha acabat un pagament de l'usuari. | US29-T3 |
| `POST /api/prestecs/pagaments/webhook/` | Avisos de Stripe; el frontend no el crida. | US29-T3 |
| `GET /api/prestecs/comandes/cost-enviament/` | Cost de cada tipus de lliurament. | US7-T1 |
| `GET /api/prestecs/comandes/` | Llista les comandes de l'usuari amb el seu estat. | US8-T3 |
| `POST /api/prestecs/comandes/<id>/cancellar/` | Cancel·la una comanda que encara no ha sortit. | US20-T1 |
| `GET /api/prestecs/biblioteca/comandes/` | Llista les comandes pendents de la biblioteca. | US10 (aquest document) |
| `POST /api/prestecs/biblioteca/comandes/<id>/preparada/` | Marca una comanda com a llesta per a recollida. | US15-T1 |
| `POST /api/prestecs/biblioteca/comandes/<id>/recollida/` | Lliura a l'usuari una comanda de recollida. | US7-T8 |
| `GET /api/prestecs/notificacions/` | Llista les notificacions de l'usuari. | US8-T3 |
| `POST /api/prestecs/notificacions/<id>/llegida/` | Marca una notificació com a llegida. | US8-T3 |
| `POST /api/prestecs/notificacions/llegides/` | Marca totes les notificacions com a llegides. | US8-T3 |

Peticions i respostes en JSON (`Content-Type: application/json`). Les rutes que es defineixen en altres tasques poden
canviar fins que la tasca les especifiqui en aquest document.

## Autenticació i permisos

Tots els endpoints requereixen la capçalera `Authorization: Bearer <access>` (vegeu `docs/api-auth.md`).

| Cas | Estat | Resposta |
|---|---|---|
| Sense la capçalera `Authorization`, o amb un token invàlid o caducat | 401 | La de `docs/api-auth.md`. |
| Fer servir les rutes de comandes (crear, llistar o cancel·lar) o de notificacions de l'usuari sense el rol `usuari` (biblioteca o repartidor) | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| Fer servir una ruta `/biblioteca/` sense ser una biblioteca activa | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| Fer servir les rutes de pagaments sense el rol `usuari` | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |

L'única excepció és el webhook de Stripe (`/pagaments/webhook/`): no porta token, perquè el crida Stripe, i només
accepta els avisos amb una signatura vàlida (vegeu [Avisos de Stripe](#avisos-de-stripe)).

## Estats de la comanda

| Valor | Text per a l'usuari | Quan hi passa |
|---|---|---|
| `rebuda` | Rebuda | En confirmar la comanda. És l'estat inicial. |
| `preparada` | Preparada | Quan la biblioteca la marca com a "Llesta per a recollida" (US15). |
| `en_cami` | En camí | Quan el repartidor completa la recollida a la biblioteca (US13-T10). |
| `lliurada` | Lliurada | Quan el repartidor marca el lliurament com a completat (US13) o, si és una recollida, quan la biblioteca la lliura a l'usuari (US7-T8). Es creen els préstecs dels llibres (US19). |
| `cancellada` | Cancel·lada | Quan l'usuari la cancel·la abans que surti (US20). |

### Canvis d'estat permesos

| Des de | Pot passar a |
|---|---|
| `rebuda` | `preparada`, `cancellada` |
| `preparada` | `en_cami`, `cancellada`. Si és una recollida a la biblioteca: `lliurada`, `cancellada` (US7-T8) |
| `en_cami` | `lliurada`, o tornar a `preparada` si la parada falla i cal tornar-la a planificar (US13) |
| `lliurada` | Cap: és un estat final. |
| `cancellada` | Cap: és un estat final. |

Qualsevol altre canvi es rebutja i la comanda es queda com estava. Cada canvi es guarda a l'historial de la
comanda amb el moment en què es fa, començant per `rebuda` en confirmar-la.

### Notificacions

Cada canvi d'estat, inclosa la confirmació de la comanda, crea una notificació per a l'usuari dins de l'aplicació. Els textos varien segons l'estat i, en alguns casos, el tipus de lliurament:

| Estat nou | Tipus de comanda | Text de la notificació |
|---|---|---|
| `rebuda` | Tots | `La teva comanda s'ha rebut correctament. La biblioteca ja l'està preparant` |
| `preparada` | A domicili | `La teva comanda ja està preparada i aviat sortirà cap a casa teva` |
| `preparada` | Recollida a la biblioteca | `La teva comanda ja està llesta per recollir a {biblioteca}.` |
| `en_cami` | — | `En/Na {nom del repartidor} ja porta la teva comanda. Està en camí!` |
| `lliurada` | A domicili | `La teva comanda s'ha lliurat correctament. Gaudeix del teu llibre!` |
| `lliurada` | Recollida a la biblioteca | `Has recollit la teva comanda a {biblioteca}. Gaudeix del teu llibre!` |
| `cancellada` | Tots | `La teva comanda s'ha cancel·lat.` |

A `{biblioteca}` s'hi posa el nom del perfil de la biblioteca; si no està disponible,
s'utilitza el nom del compte i, si tampoc no n'hi ha, `la biblioteca`.

Els textos de les comandes a domicili es mantenen sense canvis. Si una parada falla i la comanda torna a `preparada` (P6), s'envia el text corresponent a la comanda. Mentre no hi hagi repartidor assignat (US12), el text d'`en_cami` és `El repartidor ja porta la teva comanda. Està en camí!`.

Per llistar les notificacions i marcar-les com a llegides, vegeu [Notificacions de l'usuari](#notificacions-de-lusuari).

## Comanda

Totes les respostes amb una comanda fan servir aquest format.

| Camp | Tipus | Descripció |
|---|---|---|
| `id` | enter | Identificador de la comanda. |
| `estat` | text | Un dels valors de [Estats de la comanda](#estats-de-la-comanda). |
| `biblioteca` | objecte | La biblioteca que prepara la comanda: `id` i `nom`. |
| `llibres` | llista | Els llibres de la comanda: `id`, `titol`, `autor` i `portada` (`""` si no en té). |
| `tipus_lliurament` | text | `domicili` o `recollida` (US7). |
| `adreca_lliurament` | text | On es porta la comanda. `""` si és una recollida. |
| `cost_enviament` | text | Cost del lliurament en euros, amb dos decimals (`"2.50"`). `"0.00"` si és una recollida. |
| `data_lliurament` | text o `null` | Data prevista de lliurament (`AAAA-MM-DD`). És `null` fins que es planifica. |
| `creada` | text | Data i hora en què es va confirmar (ISO 8601). |

```json
{
  "id": 12,
  "estat": "rebuda",
  "biblioteca": { "id": 3, "nom": "Biblioteca Montbau" },
  "llibres": [
    {
      "id": 7,
      "titol": "La plaça del Diamant",
      "autor": "Mercè Rodoreda",
      "portada": "https://example.com/portades/placa.jpg"
    },
    { "id": 9, "titol": "Solitud", "autor": "Víctor Català", "portada": "" }
  ],
  "tipus_lliurament": "domicili",
  "adreca_lliurament": "C/ de la Muntanya 12, 08035 Barcelona",
  "cost_enviament": "2.50",
  "data_lliurament": null,
  "creada": "2026-11-16T16:20:00Z"
}
```

El cost es desa en confirmar la comanda: si després canvia la tarifa, les comandes que ja estan fetes mantenen el
cost que l'usuari va veure.

## Confirmar una comanda

`POST /api/prestecs/comandes/`

La llista de llibres que l'usuari va afegint la guarda el frontend. Quan l'usuari confirma la comanda, el frontend
l'envia sencera amb aquesta petició, i és llavors quan es comprova l'estoc i es reserven els exemplars.

Des de la US29, aquest endpoint només crea comandes de recollida. Una comanda a domicili es confirma pagant
l'enviament (vegeu [Pagar l'enviament](#pagar-lenviament-duna-comanda-a-domicili-us29)): la crea el backend quan
Stripe confirma el pagament. Com que `domicili` és el tipus per defecte, el frontend ha d'enviar sempre
`"tipus_lliurament": "recollida"` en aquesta petició.

Les biblioteques que tenen cada llibre en estoc les dona l'endpoint de la US5.

### Petició

| Camp | Tipus | Obligatori | Validació |
|---|---|---|---|
| `biblioteca` | enter | Sí | `id` d'una biblioteca activa. |
| `llibres` | llista d'enters | Sí | `id` dels llibres, entre 1 i el límit de llibres per comanda, sense repetir. |
| `tipus_lliurament` | text | No | `domicili` (per defecte) o `recollida`. |
| `adreca_lliurament` | text | No | Només per a `domicili`. Si no s'envia, és `null` o és buida, s'usa l'adreça predeterminada de l'usuari (`carrer, pis, codi_postal municipi`) i, si no en té, la del perfil (US33). Amb `recollida` s'ignora. |

```json
{
  "biblioteca": 3,
  "llibres": [7, 9],
  "tipus_lliurament": "domicili",
  "adreca_lliurament": "C/ de la Muntanya 12, 08035 Barcelona"
}
```

La recollida es fa a la mateixa biblioteca de la comanda, la que té els llibres.

### Resposta correcta

**201 Created**. La comanda creada, amb el format de [Comanda](#comanda) i l'estat `rebuda`.

En crear-la, la biblioteca té un exemplar menys de cada llibre de la comanda (US6-T3). Si dues comandes demanen
alhora l'últim exemplar d'un llibre, només se'n crea una; l'altra rep l'error de llibre sense estoc.

### Errors

**400 Bad Request**. Els errors s'agrupen per camp, amb una llista de missatges per a cada camp, com als altres
contractes.

| Cas | Camp | Missatge |
|---|---|---|
| `biblioteca` o `llibres` absent o `null` | el camp | `Aquest camp és obligatori.` |
| `llibres` és una llista buida | `llibres` | `Afegeix almenys un llibre a la comanda.` |
| Un llibre surt més d'una vegada | `llibres` | `Un llibre no pot sortir dues vegades a la mateixa comanda.` |
| `biblioteca` no és una biblioteca activa | `biblioteca` | `La biblioteca no existeix.` |
| Un `id` de llibre no existeix o no és un número | `llibres` | `Algun dels llibres no existeix.` |
| Més llibres que el límit per comanda | `llibres` | `Has superat el límit de llibres per aquesta comanda, elimina un per continuar` |
| Algun llibre no té exemplars disponibles a la biblioteca | `llibres` | `Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera` |
| `tipus_lliurament` no és `domicili` ni `recollida` | `tipus_lliurament` | `Tria lliurament a domicili o recollida a la biblioteca.` |
| `domicili` sense adreça, ni a la petició, ni predeterminada, ni al perfil | `adreca_lliurament` | `Indica l'adreça de lliurament.` |
| `domicili`, o sense `tipus_lliurament`, amb la resta de dades correctes | `tipus_lliurament` | `Per demanar una comanda a domicili, primer has de pagar l'enviament.` |

Els missatges del límit i de l'estoc són literals dels criteris d'acceptació de la US6 i els tests els comproven
exactament (US6-T4). Es mantenen tal com els va escriure el Product Owner.

Quan hi ha llibres sense estoc, la resposta també inclou `sense_estoc` amb els `id` d'aquests llibres, perquè el
frontend pugui marcar-los i oferir d'apuntar-s'hi a la llista d'espera (US5). La comanda no es crea, ni amb els
llibres que sí que tenen estoc.

```json
{
  "llibres": ["Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera"],
  "sense_estoc": [9]
}
```

Les validacions es fan en aquest ordre i s'aturen al primer error de cada camp: camps obligatoris, llista buida,
llibres repetits, llibres inexistents, límit i estoc. Així, una comanda que supera el límit no rep també l'error
d'estoc. L'error de l'adreça només surt quan la resta de camps són correctes, i l'estoc es comprova al final de tot.

## Cost d'enviament

`GET /api/prestecs/comandes/cost-enviament/`

Retorna el cost de cada tipus de lliurament, perquè el frontend el mostri abans de confirmar la comanda (US7).
Requereix un usuari amb el rol `usuari`, igual que confirmar la comanda.

**200 OK**

```json
{
  "domicili": "2.50",
  "recollida": "0.00"
}
```

## Pagar l'enviament d'una comanda a domicili (US29)

Una comanda a domicili només es crea si l'usuari ha pagat el cost d'enviament. El pagament es fa a Stripe Checkout,
en mode de prova (vegeu [US29-T1](#us29-t1--proveïdor-de-pagament)): el frontend no recull cap dada de targeta.

1. El frontend envia la comanda a `POST /api/prestecs/pagaments/`. El backend comprova les dades i l'estoc, crea el
   pagament i retorna `url_pagament`, l'adreça de Stripe on l'usuari ha de pagar.
2. El frontend porta l'usuari a `url_pagament`.
3. Quan l'usuari paga, Stripe avisa el backend pel webhook i el backend crea la comanda i reserva els exemplars.
   Stripe torna l'usuari al frontend, a `/pagament/correcte?pagament=<id>`. Si l'usuari desisteix, el torna a
   `/pagament/cancellat?pagament=<id>`.
4. El frontend consulta `GET /api/prestecs/pagaments/<id>/` per saber com ha acabat i ho mostra.

### Estats del pagament

| Estat | Quan | Comanda |
|---|---|---|
| `pendent` | S'ha creat i l'usuari encara no ha pagat, o Stripe encara no n'ha avisat. | Encara no n'hi ha. |
| `pagat` | Stripe ha cobrat l'import i s'ha creat la comanda. | La comanda creada. |
| `fallit` | El pagament no s'ha pogut fer, o s'ha cobrat però en aquell moment ja no quedava estoc (vegeu més avall). | No n'hi ha. |
| `cancellat` | L'usuari no ha pagat i la sessió de Stripe ha caducat (24 hores). | No n'hi ha. |
| `retornat` | S'havia pagat i s'ha retornat l'import perquè l'usuari ha cancel·lat la comanda (US29-T4). | La comanda, cancel·lada. |

Que l'usuari tanqui la pàgina de Stripe o torni enrere no canvia l'estat: el pagament es queda `pendent` fins que la
sessió caduca. El frontend pot oferir de tornar-ho a provar, que crea un pagament nou.

### Iniciar el pagament

`POST /api/prestecs/pagaments/`

La petició és la mateixa que per [confirmar una comanda](#petició), amb `tipus_lliurament` `domicili` o sense
enviar-lo. L'import no s'envia: el backend cobra el cost d'enviament configurat (`COST_ENVIAMENT_DOMICILI`, vegeu
P8), i qualsevol import que vingui a la petició s'ignora.

```json
{
  "biblioteca": 3,
  "llibres": [7, 9],
  "adreca_lliurament": "C/ de la Muntanya 12, 08035 Barcelona"
}
```

**201 Created**

```json
{
  "id": 15,
  "estat": "pendent",
  "cost_enviament": "2.50",
  "url_pagament": "https://checkout.stripe.com/c/pay/cs_test_..."
}
```

En aquest moment es comprova que hi ha estoc, però encara no es reserva cap exemplar: es reserven quan es crea la
comanda, després de pagar. Cada petició crea un pagament nou.

**Errors**

| Cas | Estat | Resposta |
|---|---|---|
| Les mateixes dades invàlides que en [confirmar una comanda](#errors) | 400 | Els mateixos missatges, agrupats per camp. |
| Algun llibre no té exemplars disponibles | 400 | El mateix cos amb `llibres` i `sense_estoc` que en confirmar una comanda. No es crea el pagament. |
| `tipus_lliurament` és `recollida` | 400 | `{"tipus_lliurament": ["Les comandes de recollida a la biblioteca no tenen cap pagament."]}` |
| El backend no té una clau de prova de Stripe, o Stripe no respon | 503 | `{"detail": "Ara mateix no es pot pagar. Torna-ho a provar d'aquí a una estona."}` |

Si és Stripe qui falla, el pagament queda `fallit` i no es crea la comanda.

### Consultar un pagament

`GET /api/prestecs/pagaments/<id>/`

Només per al lector que ha fet el pagament. El d'un altre usuari, o un que no existeix, rep **404**.

**200 OK**

```json
{
  "id": 15,
  "estat": "pagat",
  "cost_enviament": "2.50",
  "motiu": "",
  "comanda": 42
}
```

| Camp | Tipus | Descripció |
|---|---|---|
| `estat` | text | Un dels [estats del pagament](#estats-del-pagament). |
| `motiu` | text | Per què el pagament no ha acabat en una comanda, o per què s'ha retornat. Buit si s'ha pagat. El frontend el mostra tal com ve. |
| `comanda` | enter o `null` | `id` de la comanda creada, amb el format de [Comanda](#comanda) a `GET /api/prestecs/comandes/`. |

Motius possibles:

| Estat | `motiu` |
|---|---|
| `fallit` | `El pagament no s'ha pogut fer.` |
| `fallit` | `Mentre pagaves s'han esgotat alguns dels llibres. No s'ha creat la comanda i se't retornarà l'import.` |
| `cancellat` | `El pagament no s'ha completat a temps i s'ha cancel·lat.` |
| `retornat` | `Has cancel·lat la comanda i se t'ha retornat l'import de l'enviament.` |

Quan Stripe torna l'usuari a `/pagament/correcte`, l'avís del webhook pot arribar uns segons més tard. Si el pagament
encara és `pendent`, el frontend ha de tornar a consultar-lo al cap d'una estona.

### Avisos de Stripe

`POST /api/prestecs/pagaments/webhook/`

El crida Stripe, no el frontend. No porta token: el backend comprova la capçalera `Stripe-Signature` amb el secret
`STRIPE_WEBHOOK_SECRET`. Un avís sense signatura, amb una signatura que no és vàlida o massa antiga, o sense el secret
configurat al backend, rep **400** i no fa res.

| Avís de Stripe | Què fa el backend |
|---|---|
| `checkout.session.completed` amb el pagament cobrat | Crea la comanda a domicili amb les dades del pagament, reserva els exemplars i el pagament passa a `pagat`. |
| `checkout.session.completed` sense cobrar encara (pagaments asíncrons) | Res: espera l'avís següent. |
| `checkout.session.async_payment_succeeded` | El mateix que un pagament cobrat. |
| `checkout.session.async_payment_failed` | El pagament passa a `fallit`. |
| `checkout.session.expired` | El pagament passa a `cancellat`. |

Els altres avisos reben **200** i no fan res. Només canvia un pagament `pendent`: si Stripe repeteix un avís, no es
crea cap altra comanda.

La comanda que es crea és com la de [confirmar una comanda](#resposta-correcta): estat `rebuda`, la notificació de
comanda rebuda, els llibres en l'ordre en què l'usuari els va triar i el cost que s'ha cobrat, encara que la tarifa
hagi canviat mentrestant.

Si mentre l'usuari pagava s'ha esgotat algun dels llibres, no es crea la comanda: el pagament passa a `fallit` amb el
motiu corresponent i el backend demana a Stripe que retorni l'import. Si Stripe no pot fer la devolució en aquell
moment, queda al registre d'errors del backend perquè algú la faci des del tauler de Stripe.

## Les meves comandes

`GET /api/prestecs/comandes/`

**200 OK**. Una llista amb totes les comandes de l'usuari, de la més nova a la més antiga, amb el format de
[Comanda](#comanda). Hi surten totes, també les lliurades i les cancel·lades, perquè l'usuari en vegi l'estat. Si no
en té cap, la llista és buida.

```json
[
  {
    "id": 12,
    "estat": "en_cami",
    "biblioteca": { "id": 3, "nom": "Biblioteca Montbau" },
    "llibres": [{ "id": 9, "titol": "Solitud", "autor": "Víctor Català", "portada": "" }],
    "data_lliurament": "2026-11-20",
    "creada": "2026-11-16T16:20:00Z"
  }
]
```

## Notificacions de l'usuari

### Llistar les notificacions

`GET /api/prestecs/notificacions/`

**200 OK**. Les notificacions de l'usuari, de la més nova a la més antiga. Si no en té cap, la llista és buida. Per
mostrar quantes n'hi ha de noves a la capçalera, el frontend compta les que tenen `llegida` a `false`.

| Camp | Tipus | Descripció |
|---|---|---|
| `id` | enter | Identificador de la notificació. |
| `comanda` | enter o `null` | `id` de la comanda a la qual fa referència. `null` si és d'una devolució o d'un llibre. |
| `devolucio` | enter o `null` | `id` de la devolució a la qual fa referència (US9, vegeu `docs/api-prestecs.md`). `null` si és d'una comanda o d'un llibre. |
| `llibre` | enter o `null` | `id` del llibre que torna a estar disponible, a les notificacions de la llista d'espera (US30, vegeu `docs/api-us5.md`). `null` si és d'una comanda o d'una devolució. |
| `text` | text | El text de la notificació (vegeu [Notificacions](#notificacions)). |
| `llegida` | booleà | Si l'usuari ja l'ha llegida. |
| `creada` | text | Data i hora en què es va crear (ISO 8601). |

```json
[
  {
    "id": 31,
    "comanda": 12,
    "devolucio": null,
    "llibre": null,
    "text": "La teva comanda ja està preparada i aviat sortirà cap a casa teva",
    "llegida": false,
    "creada": "2026-11-17T09:05:00Z"
  },
  {
    "id": 30,
    "comanda": 12,
    "devolucio": null,
    "llibre": null,
    "text": "La teva comanda s'ha rebut correctament. La biblioteca ja l'està preparant",
    "llegida": true,
    "creada": "2026-11-16T16:20:00Z"
  },
  {
    "id": 29,
    "comanda": 11,
    "text": "Has recollit la teva comanda a Biblioteca Central. Gaudeix del teu llibre!",
    "llegida": false,
    "creada": "2026-11-16T10:00:00Z"
  },
  {
    "id": 28,
    "comanda": 11,
    "text": "La teva comanda ja està llesta per recollir a Biblioteca Central.",
    "llegida": true,
    "creada": "2026-11-16T09:05:00Z"
  }
]
```

Cada notificació és d'una sola cosa: una comanda, una devolució o un llibre. Exemple d'una notificació de la llista
d'espera:

```json
{
  "id": 32,
  "comanda": null,
  "devolucio": null,
  "llibre": 12,
  "text": "El llibre \"Solitud\" ja està disponible a Biblioteca Montbau. Ja el pots demanar.",
  "llegida": false,
  "creada": "2026-12-15T11:00:00Z"
}
```

### Marcar una notificació com a llegida

`POST /api/prestecs/notificacions/<id>/llegida/`

La petició no porta cos. **200 OK** amb la notificació, ja amb `llegida` a `true`. Si ja estava llegida, la resposta
és la mateixa. Una notificació que no existeix o que és d'un altre usuari rep un **404**.

### Marcar totes les notificacions com a llegides

`POST /api/prestecs/notificacions/llegides/`

La petició no porta cos. **200 OK** amb el nombre de notificacions que s'han marcat ara:

```json
{ "marcades": 3 }
```

## Comandes pendents de la biblioteca

`GET /api/prestecs/biblioteca/comandes/`

Només per a biblioteques. No té cos.

### Resposta correcta

**200 OK**. Una llista amb les comandes de la biblioteca autenticada que estan en estat `rebuda`, `preparada` o
`cancellada`. Les cancel·lades hi surten perquè la biblioteca sàpiga que ja no les ha de preparar (US20). Les que ja
han sortit (`en_cami`) o s'han lliurat no hi surten. Sense paginació. Si no n'hi ha cap, retorna `[]`.

Ordre: per `data_lliurament`, de la més propera a la més llunyana. Les que encara no tenen data surten al final. Amb
la mateixa data, primer la més antiga.

Cada comanda té el format de [Comanda](#comanda), però només amb el camp `tipus_lliurament` dels de la US7, perquè la
biblioteca sàpiga quines comandes es recullen a la biblioteca. També hi ha el camp `usuari` (`id` i `nom`), perquè
sàpiga de qui és.

```json
[
  {
    "id": 12,
    "estat": "rebuda",
    "usuari": { "id": 25, "nom": "Anna Puig" },
    "biblioteca": { "id": 3, "nom": "Biblioteca Montbau" },
    "llibres": [
      { "id": 9, "titol": "Solitud", "autor": "Víctor Català", "portada": "" }
    ],
    "tipus_lliurament": "domicili",
    "data_lliurament": "2026-11-20",
    "creada": "2026-11-16T16:20:00Z"
  }
]
```

Una biblioteca només veu les seves comandes.

## Marcar una comanda com a llesta per a recollida

`POST /api/prestecs/biblioteca/comandes/<id>/preparada/`

La biblioteca marca una comanda seva com a "Llesta per a recollida" (US15), que és l'estat `preparada` (P4). Només
ho pot fer una biblioteca amb el compte actiu; un usuari o un repartidor reben el 403 de
[Autenticació i permisos](#autenticació-i-permisos). La petició no porta cos.

Un cop preparada, l'usuari en rep la notificació (US8) i la comanda s'assigna a un repartidor si n'hi ha cap amb un
forat a les seves franges (vegeu [Assignació a un repartidor](#assignació-a-un-repartidor)). Si s'assigna, la
resposta ja porta la `data_lliurament`.

### Resposta correcta

**200 OK**. La comanda amb el format de [Comanda](#comanda) i l'estat `preparada`.

### Errors

| Cas | Estat | Resposta |
|---|---|---|
| La comanda no existeix o és d'una altra biblioteca | 404 | Cos sense contingut rellevant. |
| La comanda ja és `preparada` | 409 | `{"detail": "Aquesta comanda ja està llesta per a recollida."}` |
| La comanda és `en_cami`, `lliurada` o `cancellada` | 409 | `{"detail": "Aquesta comanda no es pot marcar com a llesta perquè està en camí."}` (o `lliurada`, `cancel·lada`) |

Una comanda d'una altra biblioteca rep el mateix 404 que una d'inexistent, perquè una biblioteca no pugui saber res
de les comandes de les altres.

## Lliurar una comanda de recollida

`POST /api/prestecs/biblioteca/comandes/<id>/recollida/`

Quan l'usuari ve a buscar una comanda de recollida, la biblioteca la marca com a lliurada (US7-T8). Només ho pot fer
la biblioteca de la comanda, amb el compte actiu; un usuari o un repartidor reben el 403 de
[Autenticació i permisos](#autenticació-i-permisos). La petició no porta cos.

Una comanda de recollida no passa per `en_cami`: va directament de `preparada` a `lliurada`. En lliurar-la, l'usuari
rep la notificació de lliurament (US8) i es creen els préstecs dels llibres (US19).

Al frontend, la pàgina de comandes pendents de la biblioteca mostra el botó "Lliurada a l'usuari" a les comandes de
recollida preparades (US7-T9). En marcar-la, la comanda surt de la llista.

### Resposta correcta

**200 OK**. La comanda amb el format de [Comanda](#comanda) i l'estat `lliurada`.

### Errors

| Cas | Estat | Resposta |
|---|---|---|
| La comanda no existeix o és d'una altra biblioteca | 404 | Cos sense contingut rellevant. |
| La comanda és a domicili | 409 | `{"detail": "Aquesta comanda és a domicili: la lliura el repartidor."}` |
| La comanda és `rebuda` | 409 | `{"detail": "Aquesta comanda encara no està llesta per a recollida."}` |
| La comanda ja és `lliurada` | 409 | `{"detail": "Aquesta comanda ja està lliurada."}` |
| La comanda és `cancellada` | 409 | `{"detail": "Aquesta comanda no es pot lliurar perquè està cancel·lada."}` |

Si la biblioteca la lliura alhora que l'usuari la cancel·la, només es fa una de les dues accions. L'altra rep el seu
409.

## Cancel·lar una comanda

`POST /api/prestecs/comandes/<id>/cancellar/`

L'usuari cancel·la una comanda seva mentre encara no ha sortit, és a dir, mentre és `rebuda` o `preparada` (US20). La
petició no porta cos. El frontend demana confirmació abans d'enviar-la: "Segur que vols cancel·lar aquesta comanda?".

### Resposta correcta

**200 OK**. La comanda amb el format de [Comanda](#comanda) i l'estat `cancellada`.

En cancel·lar-la, la biblioteca torna a tenir un exemplar més de cada llibre de la comanda, i la comanda li surt com
a cancel·lada a la llista de comandes pendents (US10). Si la biblioteca ha tret algun llibre del seu catàleg
mentrestant, aquell exemplar no s'hi torna.

Si la comanda ja estava assignada a un repartidor (US14), es queda sense repartidor ni `data_lliurament`, i el seu
forat torna a estar lliure per a altres comandes (US20-T8).

### Errors

| Cas | Estat | Resposta |
|---|---|---|
| La comanda no existeix o és d'un altre usuari | 404 | Cos sense contingut rellevant. |
| La comanda és `en_cami` o `lliurada` | 409 | `{"detail": "Aquesta comanda ja ha sortit i no es pot cancel·lar"}` |
| La comanda ja és `cancellada` | 409 | `{"detail": "Aquesta comanda ja està cancel·lada."}` |

El missatge de quan la comanda ja ha sortit és literal dels criteris d'acceptació de la US20.

Si l'enviament de la comanda s'havia pagat (US29-T4, PR #712), en cancel·lar-la el backend demana a Stripe que en
retorni l'import i el pagament passa a `retornat`. La resposta és la mateixa. Si Stripe no pot fer la devolució en
aquell moment, la comanda es cancel·la igualment, el pagament continua `pagat` i queda al registre d'errors del
backend perquè algú la faci des del tauler de Stripe. Les comandes de recollida no tenen res a retornar.

## Assignació a un repartidor

No té endpoint propi: el backend assigna les comandes `preparada` als repartidors (US14-T3), i la ruta del dia del
repartidor (US12) es farà a partir d'aquestes assignacions.

- Una comanda s'assigna quan la biblioteca la marca com a llesta. Les que en aquell moment no troben cap repartidor
  es queden `preparada` sense assignar, i l'ordre `python manage.py assigna_comandes` les torna a provar, de la més
  antiga a la més nova.
- Cada lliurament ocupa `DURADA_LLIURAMENT_MINUTS` minuts (30 per defecte) i ha de cabre sencer dins d'una franja
  de disponibilitat del repartidor (`docs/api-franges.md`), sense trepitjar els altres lliuraments que ja té aquell
  dia. Les comandes cancel·lades deixen el seu forat lliure.
- Es busca a partir de l'endemà i durant una setmana. Es tria el primer dia amb algun forat i, d'aquell dia, el
  forat que comença abans. Si dos repartidors poden començar a la mateixa hora, es tria el que té menys lliuraments
  aquell dia.
- Només es fan servir repartidors actius amb el perfil validat.
- Només s'assignen les comandes a domicili. Les de recollida no tenen repartidor ni `data_lliurament`: l'usuari les
  recull a la biblioteca i la biblioteca les marca com a lliurades (US7-T8, US14-T10). El frontend hi mostra
  "Recollida a la biblioteca" en lloc de la data.

En assignar-la, la comanda guarda el repartidor, la `data_lliurament` i l'hora d'inici i de final del lliurament. De
moment, d'aquests camps les respostes de l'API només mostren la `data_lliurament`.

## Flux del frontend

1. L'usuari afegeix llibres a la comanda des del detall del llibre (US5), on cada biblioteca amb estoc té el seu botó
   "Afegir a la comanda". Des dels resultats de la cerca, el botó porta al detall, perquè la cerca no diu de quina
   biblioteca és cada llibre (US6-T12). Una comanda només pot tenir llibres d'una biblioteca: per demanar-ne d'una
   altra, cal confirmar-la o treure'n els llibres primer.
   La comanda es desa al navegador (`localStorage`) per a cada usuari, i es conserva encara que es tanqui la pestanya.
2. Abans d'enviar, el frontend avisa si se supera el límit amb el mateix missatge. L'usuari tria domicili (amb
   l'adreça del perfil o una altra) o recollida, i veu el cost de cada opció (US7-T3).
3. En confirmar una recollida, envia `POST /api/prestecs/comandes/`. En confirmar una comanda a domicili, inicia el
   pagament amb `POST /api/prestecs/pagaments/` i porta l'usuari a `url_pagament` (US29-T7). En tots dos casos, si
   rep un 400, mostra els missatges i marca els llibres de `sense_estoc` amb l'opció d'apuntar-se a la llista
   d'espera (US6-T7).
4. Després de pagar, Stripe torna l'usuari a `/pagament/correcte` o `/pagament/cancellat` amb l'`id` del pagament.
   El frontend en consulta l'estat i mostra la comanda creada o el `motiu` (US29-T7).

## Decisions pendents

Decisions preses mentre el Product Owner no respongui els dubtes de la US6 i la US8. Si en decideix una altra cosa,
s'actualitzen aquí i al model abans d'implementar la resta d'endpoints.

- **P1. Una biblioteca per comanda.** Cada comanda és d'una sola biblioteca, que és la que la prepara (US10). Per
  demanar llibres de dues biblioteques, cal fer dues comandes.
- **P2. Límit de llibres.** El límit encara no està decidit. Mentre tant és de 5 llibres per comanda, configurable
  amb la variable d'entorn `LIMIT_LLIBRES_COMANDA`. Falta decidir si també compten els llibres que l'usuari ja té en
  préstec (US19).
- **P3. Quan es reserven els exemplars.** En confirmar la comanda, no en afegir els llibres. Mentre l'usuari prepara
  la comanda, un altre la pot avançar.
- **P4. "Llesta per a recollida".** És l'estat `preparada` de la US8, no un estat a part (US15).
- **P5. Un exemplar per llibre.** Cada llibre de la comanda és un exemplar; no se'n poden demanar dos del mateix.
- **P6. Parada fallida.** Quan una parada falla (US13), la comanda torna de `en_cami` a `preparada` per tornar-la
  a planificar. Falta confirmar amb el Product Owner que tornar a planificar vol dir això.
- **P7. Comandes pendents.** La llista de la biblioteca inclou les rebudes, les preparades i les cancel·lades. Falta
  confirmar amb el Product Owner si les preparades hi han de sortir.
- **P8. Cost d'enviament.** Mentre el Product Owner no ho decideixi, l'enviament a domicili costa 2,50 € per comanda,
  sigui quina sigui la distància o el nombre de llibres, configurable amb la variable d'entorn
  `COST_ENVIAMENT_DOMICILI`. La recollida és gratuïta i es fa a la biblioteca de la comanda.
- **P9. Notificacions (resolta a US27).** Les notificacions es mostren dins de l'aplicació i no s'envien per correu. Es mantenen els textos implementats per a les comandes a domicili i el text de cancel·lació `La teva comanda s'ha cancel·lat.`. Per a les comandes de recollida a la biblioteca, en passar a `preparada` s'utilitza `La teva comanda ja està llesta per recollir a {biblioteca}.` i en passar a `lliurada`, `Has recollit la teva comanda a {biblioteca}. Gaudeix del teu llibre!`.
- **P10. Assignació de comandes.** Mentre el Product Owner no digui qui assigna les comandes i quan, ho fa el
  sistema sol en marcar-les com a llestes, amb l'ordre `assigna_comandes` per a les que es queden sense repartidor.
  Cada lliurament ocupa 30 minuts i es busca a partir de l'endemà. En assignar-la, la comanda entra a la ruta del dia
  del repartidor (vegeu `docs/api-repartidor.md`).

## US29-T1 — Proveïdor de pagament

Per a la US29 es tria **Stripe**, començant pel sandbox i Stripe Checkout allotjat.
L'abast d'US29 és exclusivament el mode de prova: tots els pagaments seran
simulats, no mouran diners ni generaran comissions de processament. La selecció
prioritza una integració web amb fluxos de prova de pagament correcte, fallit,
autenticació i reemborsament, i evita recollir dades de targeta al frontend de
bookit.

| Proveïdor | Proves i integració | Cost publicat per una targeta de consum de l'EEE en un pagament de 2,50 € |
|---|---|---|
| Stripe | Sandbox aïllat, targetes de prova i Checkout allotjat; l'endpoint pot validar la signatura dels webhooks. | 1,5 % + 0,25 € = 0,2875 € (aprox. 0,29 €). |
| Mollie | Clau de prova, Checkout allotjat i webhooks; bon suport de mètodes locals com Bizum. | 1,8 % + 0,25 € = 0,295 €. |
| PayPal | Sandbox amb comptes simulats; API i credencials de sandbox separades de live. | Tarifa nacional publicada del 2,9 % + 0,35 € = 0,4225 €. |
| Redsys | Sandbox de TPV; la integració habitual depèn del comerç i de l'entitat bancària. El compte de prova temporal indicat per Redsys dura 7 dies. | Depèn de l'acord amb l'entitat bancària. |

Stripe és lleugerament més barat que Mollie per la categoria comparada i té
proves oficials de pagaments correctes, errors, 3D Secure i reemborsaments.
PayPal té una comissió fixa més alta per a l'import petit de l'enviament.
Redsys és una alternativa propera al mercat local, però afegeix dependència
d'un TPV i de l'entitat bancària. Les comissions són les tarifes públiques
consultades el 14/12/2026; depenen del tipus i origen del mètode de pagament i
cal revisar-les abans d'un desplegament real. Sobre els 2,50 € actuals, la
comissió estàndard de Stripe representa aproximadament l'11,5 % de l'import;
la selecció del proveïdor no canvia P8 ni decideix qui assumeix aquesta
comissió.

### Configuració i límits de l'entorn de prova

- En local, `STRIPE_SECRET_KEY` conté una clau del sandbox (`sk_test_...`) i
  `STRIPE_WEBHOOK_SECRET` el secret de signatura de l'endpoint de prova
  (`whsec_...`). Els valors d'exemple són a `.env.example`.
- En el Render Web Service del backend, afegiu aquestes dues variables com a
  secrets de prova. El secret del webhook només es pot obtenir després de
  crear l'endpoint quan T2/T3 en defineixin la ruta.
- La configuració de l'aplicació per a US29 només ha d'acceptar claus `sk_test_`
  i secrets de webhooks de prova. No configureu claus `sk_live_...` o
  `pk_live_...` ni activeu cobraments reals.
- Stripe Checkout allotjat torna al frontend amb l'URL de la sessió; bookit no
  necessita una clau publicable ni cap clau `VITE_`. Les claus privades mai no
  s'envien al navegador.
- El backend ha de calcular l'import amb `COST_ENVIAMENT_DOMICILI`, no confiar
  en un import enviat pel client, i crear la comanda només després de validar
  la notificació signada de pagament correcte. Aquest flux es concreta a T2/T3.
- Per començar, un membre de l'equip amb accés al compte Stripe ha de crear o
  seleccionar el sandbox al Dashboard, copiar-ne les claus de prova a `.env` i
  configurar-ne els secrets a Render. No s'han creat comptes ni claus
  personals com a part del canvi al repositori.
- Feu servir només targetes de prova; no feu servir targetes reals. Les claus
  de prova i el secret `whsec_...` són secrets igualment: no s'han de
  versionar ni registrar en logs.

Fonts oficials consultades el 14/12/2026:

- [Preus de Stripe a Espanya](https://stripe.com/es/pricing) i
  [proves de Stripe](https://docs.stripe.com/testing?locale=es-ES).
- [Preus de Mollie a Espanya](https://www.mollie.com/es/pricing) i
  [documentació del mode de prova](https://docs.mollie.com/reference/testing).
- [Tarifes de PayPal a Espanya](https://paypalmanager-v2.paypal.com/es/business/fees) i
  [guia del sandbox](https://developer.paypal.com/sandbox-testing/overview/).
- [Entorns de prova de Redsys](https://pagosonline.redsys.es/desarrolladores-inicio/integrate-con-nosotros/tarjetas-y-entornos-de-prueba/).
- [Webhooks de Stripe](https://docs.stripe.com/webhooks?lang=python&locale=en-GB).
