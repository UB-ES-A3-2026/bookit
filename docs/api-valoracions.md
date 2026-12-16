# Contracte de l'API: fitxa del llibre i valoracions (US32)

Acord entre backend i frontend sobre la fitxa d'un llibre i sobre valorar els
llibres que s'han llegit.

**Estat**: la T1 (valorar) i la T2 (fitxa) estan implementades a la branca
`US32`. Els punts de "Pendent de decisió" encara no estan tancats.

## Introducció

Base de l'API:

```text
/api/cataleg/
```

Les peticions i respostes utilitzen JSON. Els endpoints de valorar exigeixen un
token JWT d'accés:

```text
Authorization: Bearer <access>
```

No apareixen tokens reals en aquesta documentació.

Un llibre "s'ha tornat" quan l'usuari en té algun préstec amb `data_devolucio`,
és a dir, quan la biblioteca n'ha rebut la devolució (vegeu
[api-prestecs.md](./api-prestecs.md)). Una devolució programada però encara no
rebuda no compta.

## Resum dels endpoints

| Mètode | Ruta | Descripció | Autenticació | Resposta correcta |
|---|---|---|---|---|
| `GET` | `/api/cataleg/llibres/<id>/` | Fitxa del llibre amb les valoracions | Opcional | 200 OK |
| `PUT` | `/api/cataleg/llibres/<id>/valoracio/` | Crea o canvia la valoració de l'usuari | Sí, usuari lector | 201 Created; 200 OK si ja existia |
| `DELETE` | `/api/cataleg/llibres/<id>/valoracio/` | Treu la valoració de l'usuari | Sí, usuari lector | 204 No Content |

## Estat per tasca

| Tasca | Estat | Descripció |
|---|---|---|
| T1 | [implementat] | Valorar, canviar i treure la valoració d'un llibre retornat. |
| T2 | [implementat] | Fitxa del llibre amb la mitjana, el nombre, la valoració pròpia i si es pot valorar. |
| T5 | [pendent] | La fitxa del frontend fa servir aquests endpoints. |

## GET: fitxa d'un llibre

`GET /api/cataleg/llibres/<id>/`

### Petició

El paràmetre `id` és l'identificador global del `Llibre`. No té cos.

La capçalera `Authorization` és opcional. Si falta o el token no és vàlid, la
petició es tracta com una visita anònima: no es retorna cap error.

### Resposta correcta

**200 OK**

```json
{
  "id": 12,
  "titol": "Solitud",
  "autor": "Víctor Català",
  "isbn": "9788475882574",
  "portada": "",
  "disponible": true,
  "mitjana_valoracions": 3.5,
  "nombre_valoracions": 2,
  "la_meva_valoracio": 4,
  "pot_valorar": true
}
```

| Camp | Tipus | Descripció |
|---|---|---|
| `id`, `titol`, `autor`, `isbn`, `portada`, `disponible` | | Igual que a la cerca ([api-cerca.md](./api-cerca.md)). |
| `mitjana_valoracions` | decimal o `null` | Mitjana de les puntuacions; `null` si el llibre no té valoracions. Sense arrodonir. |
| `nombre_valoracions` | enter | Nombre de valoracions del llibre. |
| `la_meva_valoracio` | enter o `null` | Puntuació de l'usuari del token, de `1` a `5`; `null` si no l'ha valorat o si és una visita anònima. |
| `pot_valorar` | booleà | `true` només si l'usuari del token és un lector actiu que ha tornat el llibre. |

Els sis primers camps, la mitjana i el nombre de valoracions es calculen igual
que a la cerca: la fitxa i la cerca sempre donen els mateixos valors.

Valors de `pot_valorar`:

| Qui mira la fitxa | `pot_valorar` |
|---|---|
| Visita anònima o token invàlid | `false` |
| Usuari lector que ha tornat el llibre | `true` (també si ara el torna a tenir en préstec) |
| Usuari lector que el té en préstec i no l'ha tornat mai | `false` |
| Usuari lector que no l'ha tingut mai | `false` |
| Biblioteca, repartidor o compte desactivat | `false` |

### Errors

| Situació | Codi | Cos |
|---|---|---|
| El llibre no existeix | 404 | `{"detail": "No Llibre matches the given query."}` |

## PUT: valorar un llibre

`PUT /api/cataleg/llibres/<id>/valoracio/`

### Petició

```json
{
  "puntuacio": 4
}
```

| Camp | Obligatori | Descripció |
|---|---:|---|
| `puntuacio` | Sí | Enter de `1` a `5`. També s'accepta com a text (`"4"`). |

L'usuari és el del token i el llibre, el de la ruta: si el cos porta `usuari` o
`llibre`, no es fan servir.

### Resposta correcta

**201 Created** si l'usuari no havia valorat el llibre; **200 OK** si ja l'havia
valorat i se'n canvia la puntuació. En tots dos casos:

```json
{
  "llibre": 12,
  "puntuacio": 4
}
```

Cada usuari té com a màxim una valoració per llibre. Si arriben dues peticions
alhora del mateix usuari i llibre, una respon `201` i l'altra `200`, i només en
queda una.

### Errors

Les comprovacions es fan en aquest ordre: autenticació, permís, llibre, llibre
tornat i puntuació.

| Situació | Codi | Cos |
|---|---|---|
| Sense capçalera `Authorization` | 401 | `{"detail": "Credencials d'autenticació no disponibles."}` |
| Token invàlid o caducat | 401 | `{"detail": "Given token not valid for any token type", "code": "token_not_valid", ...}` |
| Biblioteca, repartidor o compte desactivat | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| El llibre no existeix | 404 | `{"detail": "No Llibre matches the given query."}` |
| L'usuari no ha tornat el llibre | 403 | `{"detail": "Només pots valorar els llibres que has tingut en préstec i ja has tornat."}` |
| Falta `puntuacio` o no és un enter de l'1 al 5 (0, 6, 3.5, text, `null`, `""`, booleà) | 400 | `{"puntuacio": ["La puntuació ha de ser un nombre enter de l'1 al 5."]}` |

Si la petició falla, la valoració que hi hagués no canvia.

## DELETE: treure la valoració

`DELETE /api/cataleg/llibres/<id>/valoracio/`

### Petició

No té cos.

### Resposta correcta

**204 No Content**, sense cos. També si l'usuari no havia valorat el llibre.
Només s'esborra la valoració de l'usuari del token. No cal haver tornat el
llibre per treure-la.

### Errors

| Situació | Codi | Cos |
|---|---|---|
| Sense capçalera `Authorization` o token invàlid | 401 | Com al `PUT`. |
| Biblioteca, repartidor o compte desactivat | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| El llibre no existeix | 404 | `{"detail": "No Llibre matches the given query."}` |

## Flux del frontend

1. La fitxa del llibre demana `GET /api/cataleg/llibres/<id>/` amb el token,
   si n'hi ha, i mostra la mitjana i el nombre de valoracions.
2. Si `pot_valorar` és `true`, mostra les estrelles de l'1 al 5 marcades amb
   `la_meva_valoracio`, i l'opció de treure-la si n'hi ha.
3. En triar una puntuació, envia el `PUT`. Amb la resposta, actualitza la
   valoració pròpia i torna a demanar la fitxa per tenir la mitjana nova.
4. En treure-la, envia el `DELETE` i torna a demanar la fitxa.
5. Si l'API retorna un error, el mostra (`detail` o `puntuacio[0]`) i deixa les
   estrelles com estaven.

## Pendent de decisió

- La valoració només porta la puntuació, sense comentari. Pendent del Product
  Owner (dubte de la issue de la US32).
- Les valoracions de les dades d'exemple es mantenen. Pendent del Product Owner.
- Les valoracions d'un compte desactivat continuen comptant a la mitjana.
