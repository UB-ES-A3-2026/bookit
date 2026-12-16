# Contracte de l'API: estoc i llista d'espera (US5 i US30)

Acord entre backend i frontend sobre les biblioteques que tenen estoc d'un
llibre, sobre apuntar-s'hi i desapuntar-s'hi de la llista d'espera, sobre
consultar-la i sobre l'avís quan el llibre torna a estar disponible.

**Estat**: les tasques T3, T4 i T5 de la US5 i les T1 i T2 de la US30 estan
implementades. Els punts indicats com a "[proposat]" o a "Pendent de decisió"
encara no estan tancats.

## Introducció

Base de l'API:

```text
/api/cataleg/
```

Les peticions i respostes utilitzen JSON.

Els endpoints protegits accepten un token JWT d'accés:

```text
Authorization: Bearer <access>
```

No apareixen tokens reals en aquesta documentació.

- `GET /api/cataleg/llibres/<id>/biblioteques/` és públic i accepta un usuari opcional.
- Els endpoints de llista d'espera exigeixen autenticació amb JWT i només els
  pot fer servir un usuari amb el rol `usuari` i el compte actiu (US30-T2).
  Sense token, la resposta és **401**. Una biblioteca, un repartidor o un
  compte desactivat reben **403** i no es desa ni s'esborra res:

```json
{
  "detail": "No té permisos per realitzar aquesta acció."
}
```

## Resum dels endpoints

| Mètode | Ruta | Descripció | Autenticació | Resposta correcta |
|---|---|---|---|---|
| `GET` | `/api/cataleg/llibres/<id>/biblioteques/` | Llista les biblioteques actives amb estoc | Opcional | 200 OK |
| `POST` | `/api/cataleg/llibres/<id>/llista-espera/` | Apunta l'usuari a la llista | Usuari | 201 Created; 200 OK si ja existia |
| `DELETE` | `/api/cataleg/llibres/<id>/llista-espera/` | Desapunta l'usuari | Usuari | 204 No Content |
| `GET` | `/api/cataleg/llista-espera/` | Llista els llibres de la llista d'espera de l'usuari | Usuari | 200 OK |

## Estat per tasca

| Tasca | Estat | Descripció |
|---|---|---|
| T3 | [implementat] | Model i restricció única d'usuari i llibre. |
| T4 | [implementat] | Cerca de biblioteques amb estoc i ordenació per distància. |
| T5 | [implementat] | Apuntar-se i desapuntar-se de la llista d'espera. |
| US30-T1 | [implementat] | Avís a la llista d'espera quan el llibre torna a estar disponible. |
| US30-T2 | [implementat] | Consultar la meva llista d'espera i limitar-la als usuaris. |

## GET: biblioteques amb estoc d'un llibre

`GET /api/cataleg/llibres/<id>/biblioteques/`

### Petició

El paràmetre `id` és l'identificador global del `Llibre`.

La capçalera és opcional:

```text
Authorization: Bearer <access>
```

No té cos.

### Resposta correcta

**200 OK**

La resposta és un objecte sense paginació:

```json
{
  "biblioteques": [
    {
      "id": 3,
      "nom": "Biblioteca del Centre",
      "carrer": "C/ d'exemple",
      "numero_porta": "12",
      "latitud": 41.385064,
      "longitud": 2.173403,
      "exemplars": 4,
      "distancia_km": 1.2
    }
  ],
  "ordenada_per_distancia": true,
  "missatge": null
}
```

Només apareixen biblioteques actives amb perfil i amb
`ExemplarBiblioteca.quantitat > 0` per al llibre indicat.

### Exemple: usuari anònim

```json
{
  "biblioteques": [
    {
      "id": 3,
      "nom": "Biblioteca del Centre",
      "carrer": "C/ d'exemple",
      "numero_porta": "12",
      "latitud": 41.385064,
      "longitud": 2.173403,
      "exemplars": 4
    }
  ],
  "ordenada_per_distancia": false,
  "missatge": "Registrat per ordenar les biblioteques per distància"
}
```

L'anònim no rep distàncies.

### Exemple: usuari autenticat sense adreça predeterminada

```json
{
  "biblioteques": [
    {
      "id": 3,
      "nom": "Biblioteca del Centre",
      "carrer": "C/ d'exemple",
      "numero_porta": "12",
      "latitud": 41.385064,
      "longitud": 2.173403,
      "exemplars": 4
    }
  ],
  "ordenada_per_distancia": false,
  "missatge": "Afegeix una adreça per continuar"
}
```

### Exemple: usuari autenticat amb adreça predeterminada

```json
{
  "biblioteques": [
    {
      "id": 3,
      "nom": "Biblioteca Propera",
      "carrer": "Avinguda d'exemple",
      "numero_porta": "1",
      "latitud": 41.390000,
      "longitud": 2.175000,
      "exemplars": 2,
      "distancia_km": 0.6
    },
    {
      "id": 7,
      "nom": "Biblioteca Llunyana",
      "carrer": "Carrer d'exemple",
      "numero_porta": "9",
      "latitud": 41.979400,
      "longitud": 2.821400,
      "exemplars": 1,
      "distancia_km": 85.1
    }
  ],
  "ordenada_per_distancia": true,
  "missatge": null
}
```

La distància s'obté amb la fórmula de Haversine i el radi mitjà de la Terra
de `6371,0 km`. El codi arrodoneix el resultat a una xifra decimal.

### Exemple: llibre sense estoc

```json
{
  "biblioteques": [],
  "ordenada_per_distancia": false,
  "missatge": "Cap biblioteca te aquest llibre en estoc"
}
```

### Exemple: token invàlid o caducat

```json
{
  "biblioteques": [
    {
      "id": 3,
      "nom": "Biblioteca del Centre",
      "carrer": "C/ d'exemple",
      "numero_porta": "12",
      "latitud": 41.385064,
      "longitud": 2.173403,
      "exemplars": 4
    }
  ],
  "ordenada_per_distancia": false,
  "missatge": "Registrat per ordenar les biblioteques per distància"
}
```

El comportament és idèntic al d'un usuari anònim i no retorna 401.

### Errors

**404 Not Found** si el llibre no existeix:

```json
{
  "detail": "No s'ha trobat."
}
```

## POST: apuntar-se a la llista d'espera

`POST /api/cataleg/llibres/<id>/llista-espera/`

### Petició

```text
Authorization: Bearer <access>
Content-Type: application/json
```

L'usuari s'obté de la sessió JWT. No s'ha d'enviar al cos.

El cos pot estar buit. Si s'envia un camp `usuari`, el codi l'ignora i la
entrada queda associada a l'usuari autenticat.

### Exemple de petició

```text
POST /api/cataleg/llibres/12/llista-espera/
Authorization: Bearer <access>
```

### Resposta quan es crea

**201 Created**

```json
{
  "llibre": 12,
  "data_alta": "2026-11-24T12:00:00Z"
}
```

### Resposta quan ja existia

**200 OK**

```json
{
  "llibre": 12,
  "data_alta": "2026-11-24T12:00:00Z"
}
```

[implementat] La segona petició no duplica l'entrada perquè usa
`get_or_create` i la restricció única de base de dades.

### Errors

**401 Unauthorized** sense token:

```json
{
  "detail": "Credencials d'autenticació no disponibles."
}
```

**401 Unauthorized** amb token invàlid o caducat:

```json
{
  "detail": "Given token not valid for any token type",
  "code": "token_not_valid",
  "messages": []
}
```

**403 Forbidden** si el compte no és un usuari actiu (vegeu la introducció).

**404 Not Found** si el llibre no existeix:

```json
{
  "detail": "No s'ha trobat."
}
```

## DELETE: desapuntar-se de la llista d'espera

`DELETE /api/cataleg/llibres/<id>/llista-espera/`

### Petició

```text
Authorization: Bearer <access>
```

No té cos. S'esborra només l'entrada de l'usuari autenticat i del llibre
indicat.

### Exemple de petició

```text
DELETE /api/cataleg/llibres/12/llista-espera/
Authorization: Bearer <access>
```

### Resposta correcta

**204 No Content**

No retorna cos.

[implementat] Si l'usuari no estava apuntat, retorna igualment 204.

### Errors

**401 Unauthorized** sense token o amb token invàlid o caducat.

**403 Forbidden** si el compte no és un usuari actiu.

**404 Not Found** si el llibre no existeix:

```json
{
  "detail": "No s'ha trobat."
}
```

## GET: la meva llista d'espera (US30)

`GET /api/cataleg/llista-espera/`

### Petició

```text
Authorization: Bearer <access>
```

No té cos ni paràmetres.

### Resposta correcta

**200 OK**. Els llibres de la llista d'espera de l'usuari autenticat, del més
recent al més antic. Sense paginació. Si no està apuntat a cap llibre, retorna
`[]`. Cada usuari només veu les seves entrades.

```json
[
  {
    "llibre": {
      "id": 12,
      "titol": "Solitud",
      "autor": "Víctor Català",
      "portada": "https://example.com/portades/solitud.jpg"
    },
    "data_alta": "2026-12-15T10:00:00Z"
  },
  {
    "llibre": {
      "id": 7,
      "titol": "Mirall trencat",
      "autor": "Mercè Rodoreda",
      "portada": ""
    },
    "data_alta": "2026-12-12T18:30:00Z"
  }
]
```

`portada` pot ser una cadena buida si el llibre no en té.

Un llibre surt de la llista quan l'usuari en surt amb el `DELETE` o quan rep
l'avís que torna a estar disponible (vegeu més avall).

### Errors

**401 Unauthorized** sense token o amb token invàlid o caducat.

**403 Forbidden** si el compte no és un usuari actiu.

## Avís quan el llibre torna a estar disponible (US30)

No és un endpoint: és el que passa quan una biblioteca torna a tenir exemplars
disponibles d'un llibre, és a dir, quan en tenia 0 (o no el tenia al catàleg)
i en passa a tenir algun. Això passa en tres casos:

- la biblioteca rep una devolució (US9, `POST /api/prestecs/biblioteca/devolucions/<id>/rebuda/`),
  també si havia tret el llibre del catàleg mentre era en préstec;
- es cancel·la una comanda que s'havia endut l'últim exemplar
  (`POST /api/prestecs/comandes/<id>/cancellar/`);
- la biblioteca afegeix el llibre al seu catàleg amb exemplars
  (`POST /api/cataleg/biblioteca/llibres/`) o en canvia els exemplars de 0 a
  algun (`PATCH /api/cataleg/biblioteca/llibres/<id>/exemplars/`).

En aquests casos, i dins de la mateixa operació:

- Cada usuari de la llista d'espera del llibre rep una notificació, en l'ordre
  en què es va apuntar. Només els usuaris actius amb el rol `usuari`.
- Els usuaris avisats surten de la llista d'espera d'aquell llibre. La llista
  d'altres llibres no canvia.
- La notificació surt a `GET /api/prestecs/notificacions/` amb el camp
  `llibre` informat i `comanda` i `devolucio` a `null` (vegeu
  `docs/api-comandes.md`). El text és:

```text
El llibre "<títol>" ja està disponible a <nom de la biblioteca>. Ja el pots demanar.
```

Si la biblioteca ja en tenia de disponibles, no s'avisa ningú i la llista no
canvia. Tampoc s'avisa quan els exemplars passen d'un nombre positiu a un
altre, ni quan es cancel·la una comanda d'un llibre que la biblioteca ja no
ofereix.

## Camps de les respostes

### Biblioteca amb estoc

| Camp | Tipus | Nul | Només lectura | Descripció |
|---|---|---|---|---|
| `id` | enter | No | Sí | Identificador de l'usuari que representa la biblioteca. |
| `nom` | text | No | Sí | Nom públic de la biblioteca. |
| `carrer` | text | No | Sí | Carrer de la biblioteca; pot ser una cadena buida. |
| `numero_porta` | text | No | Sí | Número de porta de la biblioteca; pot ser una cadena buida. |
| `latitud` | decimal o `null` | Sí | Sí | Latitud pública de la biblioteca. |
| `longitud` | decimal o `null` | Sí | Sí | Longitud pública de la biblioteca. |
| `exemplars` | enter | No | Sí | Quantitat de `ExemplarBiblioteca.quantitat`. |
| `distancia_km` | decimal o omès | Sí | Sí | Distància en quilòmetres des de l'adreça predeterminada, arrodonida a una xifra decimal. Només apareix quan es pot calcular. |

### Entrada de la llista d'espera

| Camp | Tipus | Nul | Només lectura | Descripció |
|---|---|---|---|---|
| `llibre` | enter | No | Sí | Identificador global del llibre. |
| `data_alta` | data i hora ISO 8601 | No | Sí | Moment en què es va crear l'entrada. |

El camp d'usuari no forma part de la resposta.

### Llibre de la meva llista d'espera (US30)

| Camp | Tipus | Nul | Només lectura | Descripció |
|---|---|---|---|---|
| `llibre.id` | enter | No | Sí | Identificador global del llibre. |
| `llibre.titol` | text | No | Sí | Títol del llibre. |
| `llibre.autor` | text | No | Sí | Autor del llibre. |
| `llibre.portada` | text | No | Sí | URL de la portada; pot ser una cadena buida. |
| `data_alta` | data i hora ISO 8601 | No | Sí | Moment en què l'usuari s'hi va apuntar. |

## Missatges literals

- `"Cap biblioteca te aquest llibre en estoc"`
- `"Afegeix una adreça per continuar"`
- `"Registrat per ordenar les biblioteques per distància"`
- `"No té permisos per realitzar aquesta acció."` (403 de la llista d'espera)
- `El llibre "<títol>" ja està disponible a <biblioteca>. Ja el pots demanar.`
  (notificació de l'avís)

## Regles de negoci

- [implementat] El GET d'estoc és públic i accepta un usuari opcional.
- [implementat] Només apareixen biblioteques actives, amb perfil i amb estoc.
- [implementat] Si no hi ha estoc, la resposta retorna el missatge d'estoc.
- [implementat] Si l'usuari té una adreça predeterminada amb coordenades,
  la resposta s'ordena per Haversine.
- [implementat] Les biblioteques sense coordenades van al final i no tenen
  `distancia_km`.
- [implementat] Una adreça predeterminada sense coordenades no permet calcular
  distàncies i mostra el missatge d'adreça.
- [implementat] Les entrades pertanyen a l'usuari autenticat.
- [implementat] Només es pot crear o esborrar l'entrada pròpia.
- [implementat] La restricció única impedeix un duplicat per usuari i llibre.
- [implementat] La resposta no inclou l'adreça ni les coordenades de l'usuari.
- [implementat] Els POST i DELETE no validen estoc ni zona de repartiment.
- [implementat] Només els usuaris actius amb el rol `usuari` es poden apuntar
  a la llista d'espera, sortir-ne i consultar-la (US30-T2).
- [implementat] Quan el llibre torna a estar disponible en una biblioteca,
  s'avisa tothom de la llista i en surten (US30-T1).

## Pendent de decisió

### Zona de repartiment i CA6

[proposat] La zona de repartiment encara no està definida. El backend no té
codi que la comprovi i no afecta els endpoints actuals.

### Quan permetre apuntar-se

[proposat] No està decidit si només cal permetre-ho sense estoc o sempre.
Ara mateix el `POST` no comprova l'estoc i sempre el permet.

[decisió frontend US5-T9] L'opció de llista d'espera només es mostra quan el
llibre no té estoc. L'opció per a biblioteques fora de la zona queda pendent
fins que es defineixi la regla i l'API indiqui quines biblioteques en queden
fora.

### Saber si l'usuari ja és a la llista

[implementat] `GET /api/cataleg/llista-espera/` (US30-T2) retorna els llibres
on l'usuari està apuntat. El `POST` també ho indica: `200 OK` si ja hi era.

### Estoc disponible

[implementat] Ara mateix es considera disponible
`ExemplarBiblioteca.quantitat > 0`.

[proposat] No s'ha decidit si cal descomptar comandes o préstecs en curs.

### Missatges literals

[proposat] Els textos segueixen els criteris literalment. S'ha de confirmar
si cal corregir els possibles errors ortogràfics sense alterar el contracte.

### Precisió i arrodoniment

[implementat] El resultat s'arrodoneix a una xifra decimal.

[proposat] S'ha de confirmar si aquesta precisió és suficient per al frontend.

### Codis de casos repetits i resposta POST

[implementat] El `POST` repetit retorna `200 OK`, el nou `201 Created` i el
`DELETE` absent `204 No Content`.

[proposat] S'ha de confirmar que aquests codis compleixen el contracte del
frontend.

### Notificació quan torna l'estoc

[implementat] Vegeu [Avís quan el llibre torna a estar disponible](#avís-quan-el-llibre-torna-a-estar-disponible-us30).

[proposat] S'avisa tothom de la llista i no es reserva cap exemplar per a qui
rep l'avís. Totes dues coses estan pendents del Product Owner (issue de la
US30). L'avís és per llibre, no per biblioteca: l'usuari rep l'avís de la
primera biblioteca on torna a estar disponible.

[proposat] Les entrades d'abans de la US30-T2 de comptes que no són usuaris
actius (biblioteques, repartidors o comptes desactivats) ni s'avisen ni
s'esborren.

### Retirada del llibre i entrades

[proposat] Si es retira físicament el `Llibre`, el `CASCADE` pot eliminar les
entrades. No està decidit si la retirada ha de preservar-les.

### Límit d'entrades

[proposat] No existeix cap límit d'entrades per usuari.

## Per al frontend

### Tractament de la resposta d'estoc

- Si `biblioteques` és buida i `missatge` és
  `"Cap biblioteca te aquest llibre en estoc"`, mostra el missatge de sense estoc.
- Si `ordenada_per_distancia` és `true`, les biblioteques ja estan ordenades i
  poden mostrar `distancia_km`.
- Si `ordenada_per_distancia` és `false`, no ha de presentar distàncies.
- Si `missatge` és `"Afegeix una adreça per continuar"`, demana afegir una
  adreça predeterminada amb coordenades.
- Si `missatge` és `"Registrat per ordenar les biblioteques per distància"`,
  mostra el missatge i la llista sense distàncies.

### Estat de la llista d'espera

- Per saber a quins llibres està apuntat l'usuari, el frontend crida
  `GET /api/cataleg/llista-espera/`.
- Només s'ha d'oferir la llista d'espera als usuaris amb el rol `usuari` (o
  sense sessió, per portar-los a iniciar-la). Una biblioteca o un repartidor
  rebrien 403.
- Les notificacions de l'avís tenen `llibre` informat i `comanda` a `null`.
  La capçalera no les ha de mostrar com a notificacions d'una comanda.
