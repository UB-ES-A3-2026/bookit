# Contracte de l'API: gestionar el meu compte (US31)

Acord entre backend i frontend sobre editar el perfil, canviar la contrasenya amb la sessió iniciada i esborrar
el compte. El backend l'implementa a US31-T1 (perfil), US31-T2 (contrasenya), US31-T3 (esborrat) i US31-T4
(tests); el frontend s'hi connecta a US31-T6 (pàgina "El meu perfil") i US31-T7 (esborrar el compte), i els casos
de prova són a `docs/casos-prova-us31.md`. Qualsevol canvi d'aquest document passa per pull request i s'avisa les
dues parts.

L'inici de sessió, la renovació del token i la consulta de l'usuari autenticat són a `docs/api-auth.md`.

**Estat**: implementat al backend. Les decisions pendents són al final del document.

## Resum

| Mètode i ruta | Qui | Per a què serveix |
|---|---|---|
| `GET /api/auth/me/` | Els tres rols | Dades de l'usuari. El rol `usuari` també rep `adreca` i `num_carnet`. |
| `PATCH /api/auth/me/` | Rol `usuari` | Canvia el nom, l'adreça o el carnet. |
| `POST /api/auth/contrasenya/` | Els tres rols | Canvia la contrasenya indicant l'actual. |
| `POST /api/auth/me/esborrar/` | Rol `usuari` | Esborra el compte, confirmant-ho amb la contrasenya. |
| `GET /api/auth/me/biblioteca/` | Rol `biblioteca` | Consulta la ubicació de la biblioteca. |
| `PATCH /api/auth/me/biblioteca/` | Rol `biblioteca` | Canvia el carrer o el número i en recalcula les coordenades. |

Tots requereixen la capçalera `Authorization: Bearer <access>`. Peticions i respostes en JSON
(`Content-Type: application/json`). Els noms dels camps són els de l'API, en català, com al registre.

## Errors comuns

| Cas | Estat | Resposta |
|---|---|---|
| Sense la capçalera `Authorization` | 401 | `{"detail": "Credencials d'autenticació no disponibles."}` |
| Token invàlid o caducat | 401 | `{"detail": "Given token not valid for any token type", "code": "token_not_valid", "messages": [...]}` |
| Compte desactivat o esborrat | 401 | `{"detail": "User is inactive", "code": "user_inactive"}` |
| Rol que no pot fer l'acció | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| Mètode no admès | 405 | Text de Django REST Framework. |

Com a la resta de l'API, el frontend no mostra els textos dels 401: davant d'un 401, el client HTTP intenta
renovar el token i, si no pot, tanca la sessió.

## Consultar el meu perfil

`GET /api/auth/me/`

**200 OK**. Els tres rols reben `id`, `nom`, `correu` i `rol`. El rol `usuari` rep també:

| Camp | Tipus | Descripció |
|---|---|---|
| `adreca` | text | Adreça que va donar al registre. És independent de "Les meves adreces" (US13). |
| `num_carnet` | text | Número de carnet de biblioteca, 10 dígits. |

```json
{
  "id": 1,
  "nom": "Anna Puig",
  "correu": "anna@example.com",
  "rol": "usuari",
  "adreca": "C/ Major 1, 08001 Barcelona",
  "num_carnet": "1234567890"
}
```

Els repartidors i les biblioteques no reben `adreca` ni `num_carnet`: tenen l'adreça buida o la de la biblioteca i
un carnet generat internament que no s'ha d'exposar. La contrasenya no s'inclou mai.

## Editar el perfil

`PATCH /api/auth/me/`

Només per al rol `usuari`. Tots els camps són opcionals: només canvien els que s'envien.

| Camp | Tipus | Validació |
|---|---|---|
| `nom` | text | No pot ser buit. Màxim 150 caràcters. S'ignoren els espais del voltant. |
| `adreca` | text | No pot ser buida. S'ignoren els espais del voltant. |
| `num_carnet` | text | Exactament 10 dígits, sense espais. Únic: no el pot tenir cap altre usuari. Enviar el que ja té no és un error. |

`correu`, `rol`, `id`, l'estat del compte i la contrasenya no es poden canviar per aquí: si arriben a la petició,
s'ignoren. Canviar l'adreça del perfil no canvia cap adreça de "Les meves adreces".

```json
{
  "nom": "Anna Puig Soler",
  "adreca": "C/ Nou 3, 17001 Girona"
}
```

### Resposta correcta

**200 OK** amb les dades del perfil ja canviades, com a `GET /api/auth/me/`.

### Errors

**400 Bad Request**, amb els errors agrupats per camp i els mateixos missatges que el registre
(`docs/api-registre.md`). Si un camp és invàlid, no es desa cap dels altres.

| Cas | Camp | Missatge |
|---|---|---|
| Camp buit o només amb espais | el camp | `Aquest camp és obligatori.` |
| Carnet que no té exactament 10 dígits | `num_carnet` | `El format d'aquest carnet no és vàlid` |
| Carnet d'un altre usuari | `num_carnet` | `Aquest usuari ja està registrat` |

```json
{
  "num_carnet": ["Aquest usuari ja està registrat"]
}
```

Si dos usuaris demanen el mateix carnet alhora, només un el rep; l'altre rep el 400 de carnet repetit.

Una biblioteca o un repartidor reben **403**. `PUT` no s'admet (**405**): el perfil s'edita camp a camp.

## Ubicació de la biblioteca

`GET /api/auth/me/biblioteca/` i `PATCH /api/auth/me/biblioteca/`

Només per a una biblioteca activa. És l'adreça on els repartidors recullen i tornen els llibres; abans només la
podia canviar l'administrador.

**200 OK** amb la ubicació:

| Camp | Tipus | Descripció |
|---|---|---|
| `nom` | text | Nom de la biblioteca. Només de lectura. |
| `carrer` | text | Carrer de la biblioteca. |
| `numero_porta` | text | Número. Pot ser buit. |
| `latitud`, `longitud` | text decimal o `null` | Coordenades calculades a partir de l'adreça. Només de lectura. |

```json
{
  "nom": "Biblioteca Central",
  "carrer": "Plaça de Catalunya",
  "numero_porta": "1",
  "latitud": "41.387000",
  "longitud": "2.170000"
}
```

### Editar la ubicació

`PATCH` amb els camps que canvien. `PUT` no s'admet (**405**). `nom`, `latitud` i `longitud` s'ignoren si arriben.

| Camp | Tipus | Validació |
|---|---|---|
| `carrer` | text | No pot ser buit. Màxim 255 caràcters. S'ignoren els espais del voltant. |
| `numero_porta` | text | Pot ser buit. Màxim 20 caràcters. S'ignoren els espais del voltant. |

Si el carrer o el número canvien, es tornen a calcular les coordenades amb el mateix geocodificador que fa servir
l'administrador. Si no es troba l'adreça, es desa igualment i la resposta porta `latitud` i `longitud` a `null`:
el frontend avisa la biblioteca que la revisi. Si no canvia res, les coordenades es mantenen.

**200 OK** amb la ubicació desada, com al `GET`. **400 Bad Request** amb els errors per camp, p. ex.
`{"carrer": ["Aquest camp és obligatori."]}`. Un usuari o un repartidor reben **403**.

## Canviar la contrasenya

`POST /api/auth/contrasenya/`

Per als tres rols.

| Camp | Tipus | Obligatori | Validació |
|---|---|---|---|
| `contrasenya_actual` | text | Sí | Ha de ser la contrasenya del compte. No es retalla. |
| `contrasenya_nova` | text | Sí | Les regles del registre: els validadors de contrasenya de Django. No es retalla. |

```json
{
  "contrasenya_actual": "una-contrasenya-segura",
  "contrasenya_nova": "una-altra-clau-ben-llarga"
}
```

### Resposta correcta

**200 OK**.

```json
{
  "detail": "Has canviat la contrasenya."
}
```

A partir d'aquí, per iniciar sessió només serveix la contrasenya nova. Com que els tokens no tenen llista negra,
la sessió oberta i els tokens que ja s'havien emès continuen valent fins que caduquen (15 minuts l'accés i 1 dia
el de refresc).

### Errors

**400 Bad Request**, amb l'error al camp. Cap resposta no conté cap contrasenya.

| Cas | Camp | Missatge |
|---|---|---|
| Camp absent o buit | el camp | `Aquest camp és obligatori.` |
| Contrasenya actual incorrecta | `contrasenya_actual` | `La contrasenya actual no és correcta.` |
| Contrasenya nova que no compleix les regles | `contrasenya_nova` | Els missatges dels validadors, en català, els mateixos que al registre. |

Si la contrasenya actual és incorrecta, només es retorna aquest error: la nova no es valida.

```json
{
  "contrasenya_nova": [
    "Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters."
  ]
}
```

Només s'admet `POST`.

## Esborrar el compte

`POST /api/auth/me/esborrar/`

Només per al rol `usuari`. Es fa servir `POST` i no `DELETE` perquè la petició porta la contrasenya al cos.

| Camp | Tipus | Obligatori | Validació |
|---|---|---|---|
| `contrasenya` | text | Sí | Ha de ser la contrasenya del compte. No es retalla. |

```json
{
  "contrasenya": "una-contrasenya-segura"
}
```

### Ordre de les comprovacions

1. Autenticació i rol: 401 o 403.
2. Contrasenya: 400.
3. Préstecs i comandes en curs: 409.

### Resposta correcta

**204 No Content**, sense cos. A partir d'aquí:

- El compte queda desactivat i sense contrasenya vàlida. El token d'accés i el de refresc reben 401
  (`user_inactive`) i iniciar sessió amb el correu i la contrasenya d'abans retorna 401
  `El correu o la contrasenya no són correctes.`.
- Se n'esborren les dades personals: el nom passa a ser `Compte esborrat`, l'adreça queda buida, i el correu i el
  carnet se substitueixen per valors que no són de ningú. El correu i el carnet originals queden lliures per a
  un registre nou.
- S'esborren les adreces de "Les meves adreces" i la llista d'espera.
- Les comandes, els préstecs i les devolucions passades es conserven per a les biblioteques, sense l'adreça de
  lliurament o de recollida ni les coordenades. Les valoracions i les notificacions també es conserven.

### Errors

| Cas | Estat | Resposta |
|---|---|---|
| Contrasenya absent o buida | 400 | `{"contrasenya": ["Aquest camp és obligatori."]}` |
| Contrasenya incorrecta | 400 | `{"contrasenya": ["La contrasenya no és correcta."]}` |
| Algun préstec sense tornar, també amb la devolució programada però no rebuda | 409 | `{"detail": "No pots esborrar el compte mentre tinguis llibres en préstec. Torna'ls primer."}` |
| Alguna comanda `rebuda`, `preparada` o `en_cami` | 409 | `{"detail": "No pots esborrar el compte mentre tinguis comandes en curs. Espera que t'arribin o cancel·la-les primer."}` |

Si hi ha préstecs i comandes en curs alhora, es retorna el missatge dels préstecs. Amb un 400 o un 409 no canvia
res i la sessió continua oberta. Les comandes lliurades o cancel·lades i els préstecs tornats no impedeixen
esborrar el compte. Només s'admet `POST`.

## Peticions alhora

- Si s'esborra el compte mentre arriba una edició del perfil o un canvi de contrasenya, l'esborrat no es desfà:
  la petició que arriba després rep 401 `user_inactive` i no canvia res.
- Dues peticions d'esborrat alhora esborren el compte una sola vegada; la segona rep 401.

## Flux del frontend

1. "El meu perfil" (US31-T6) carrega les dades amb `GET /api/auth/me/`. El correu es mostra però no es pot editar.
   Les biblioteques hi veuen el formulari de la ubicació (`GET /api/auth/me/biblioteca/`) i el de la
   contrasenya; els repartidors, només el de la contrasenya.
2. En desar el perfil, envia només els camps que han canviat amb `PATCH /api/auth/me/`, mostra els errors al
   costat de cada camp i, si va bé, actualitza el nom de la sessió (es veu a la capçalera).
3. El canvi de contrasenya envia `POST /api/auth/contrasenya/` i mostra `detail` si va bé o l'error del camp.
4. Per esborrar el compte (US31-T7), demana confirmació i la contrasenya, envia `POST /api/auth/me/esborrar/` i:
   - amb un 204, tanca la sessió i porta a l'inici;
   - amb un 409, mostra `detail`;
   - amb un 400, mostra l'error de la contrasenya.

## Decisions pendents

- **P1. Canviar el correu.** De moment no es pot: és l'identificador per iniciar sessió. Pendent del Product Owner.
- **P2. Perfil de les biblioteques i els repartidors.** Resolta en part: les biblioteques ja poden canviar la
  ubicació. La resta de les seves dades i l'esborrat, i les dades dels repartidors, els continua gestionant
  l'administrador. Pendent del Product Owner.
- **P3. Pagaments pendents.** Quan s'integri el pagament de la US29, caldrà decidir si un pagament pendent també
  impedeix esborrar el compte.
