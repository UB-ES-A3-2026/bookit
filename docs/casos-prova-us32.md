# Casos de prova: valorar els llibres que he llegit (US32)

Casos de prova de la US32, elaborats a partir dels criteris d'acceptació, de
l'endpoint de valorar de la US32-T1, de la fitxa del llibre de la US32-T2 i de
la valoració des de la fitxa del frontend de la US32-T5. Serveixen de base per
als tests de l'API i E2E. Qualsevol canvi d'aquest document passa per pull request.

## Història i criteris d'acceptació

> **COM A** usuari
> **VULL** valorar els llibres que he llegit
> **PER AIXÍ** ajudar altres lectors a triar i veure què n'opinen ells.

- **CA1**: un usuari pot valorar d'1 a 5 un llibre que ha tingut en préstec i
  ja ha retornat. Una sola valoració per usuari i llibre.
- **CA2**: es valora des de la fitxa del llibre. Si ja l'havia valorat, hi veu
  la seva puntuació i la pot canviar o treure.
- **CA3**: si no l'ha tornat mai, la fitxa no ofereix valorar-lo i l'API ho
  rebutja.
- **CA4**: la mitjana i el nombre de valoracions de la cerca i de la fitxa
  tenen en compte les valoracions noves, canviades i esborrades.
- **CA5**: només els usuaris amb el rol d'usuari poden valorar.

## Entorn i precondicions generals

- Aplicació disponible en un entorn de proves amb la base de dades migrada.
- Backend, frontend i PostgreSQL disponibles. Per executar-los en local, seguir
  el README i `docker compose up -d --wait`.
- Llibres, biblioteques i comptes de prova amb dades sintètiques; no s'utilitzen
  dades personals reals.
- Endpoints:
  - `PUT /api/cataleg/llibres/<id>/valoracio/` amb `{"puntuacio": <1-5>}`:
    `201 Created` si crea la valoració, `200 OK` si la canvia (US32-T1).
  - `DELETE /api/cataleg/llibres/<id>/valoracio/`: `204 No Content`, també si
    no n'hi havia cap (US32-T1).
  - `GET /api/cataleg/llibres/<id>/`: fitxa pública del llibre amb
    `mitjana_valoracions`, `nombre_valoracions`, `la_meva_valoracio` i
    `pot_valorar` (US32-T2).
  - `GET /api/cataleg/llibres/?q=<text>`: cerca, amb la mitjana i el nombre de
    valoracions de cada llibre.
- Un llibre "s'ha tornat" quan l'usuari en té algun préstec amb data de
  devolució, és a dir, la biblioteca n'ha rebut la devolució (US9).

## Dades de prova

| Dada | Valor |
|---|---|
| Usuari A | Usuari actiu que ha tornat "Solitud" i no l'ha valorat |
| Usuari B | Usuari actiu que ha tornat "Solitud" i l'ha valorat amb un 2 |
| Usuari C | Usuari actiu que té "Solitud" en préstec i encara no l'ha tornat |
| Usuari D | Usuari actiu que no ha tingut mai "Solitud" i ha tornat "Mirall trencat" |
| Usuari desactivat | Usuari amb el compte desactivat que havia tornat "Solitud" |
| Biblioteca A | Biblioteca activa, amb un préstec retornat de "Solitud" al seu nom |
| Repartidor R | Repartidor validat |
| Llibre valorat | "Solitud": només té la valoració de l'usuari B |
| Altre llibre | "Mirall trencat": sense valoracions |

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US32-01 | Valorar un llibre retornat | CA1, CA2 | Alta | Correcte | API i E2E |
| CP-US32-02 | Canviar la valoració | CA1, CA2 | Alta | Correcte | API i E2E |
| CP-US32-03 | Treure la valoració | CA2 | Alta | Correcte | API i E2E |
| CP-US32-04 | La fitxa mostra la meva valoració i si puc valorar | CA2, T2 | Alta | Correcte | API i E2E |
| CP-US32-05 | No es pot valorar un llibre que no s'ha tornat | CA3 | Alta | Error | API i E2E |
| CP-US32-06 | Rebutjar una puntuació invàlida | CA1, T1 | Alta | Error | API i E2E |
| CP-US32-07 | La mitjana i el nombre es mantenen al dia | CA4 | Alta | Correcte | API |
| CP-US32-08 | Només els usuaris lectors poden valorar | CA5 | Alta | Error / permisos | API i E2E |
| CP-US32-09 | Un visitant veu les valoracions però no pot valorar | CA2, CA5, T2 | Mitjana | Correcte | API i E2E |
| CP-US32-10 | Rebutjar peticions sense autenticació o d'un llibre que no existeix | T1, T2 | Alta | Error | API |

## Casos de prova

### CP-US32-01 · Valorar un llibre retornat

- **Criteris d'acceptació**: CA1, CA2.
- **Precondicions**: les generals.
- **Passos**:
  1. Iniciar sessió com a usuari A i obrir la fitxa de "Solitud".
  2. Triar 4 estrelles. A l'API: `PUT /api/cataleg/llibres/<id>/valoracio/`
     amb `{"puntuacio": 4}`.
- **Resultat esperat**:
  - La fitxa ofereix valorar el llibre.
  - La petició retorna `201 Created` amb `{"llibre": <id>, "puntuacio": 4}`.
  - La fitxa mostra les 4 estrelles com a valoració de l'usuari A.
  - Hi ha una sola valoració de l'usuari A per a "Solitud".
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US32-02 · Canviar la valoració

- **Criteris d'acceptació**: CA1, CA2.
- **Precondicions**: l'usuari B ha valorat "Solitud" amb un 2.
- **Passos**:
  1. Com a usuari B, obrir la fitxa de "Solitud".
  2. Triar 5 estrelles.
- **Resultat esperat**:
  - Abans de canviar-la, la fitxa mostra el 2 com a valoració de l'usuari B.
  - La petició retorna `200 OK` amb `{"llibre": <id>, "puntuacio": 5}`.
  - L'usuari B continua tenint una sola valoració de "Solitud", ara amb un 5.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US32-03 · Treure la valoració

- **Criteri d'acceptació**: CA2.
- **Precondicions**: l'usuari B ha valorat "Solitud" amb un 2.
- **Passos**:
  1. Com a usuari B, treure la valoració des de la fitxa. A l'API:
     `DELETE /api/cataleg/llibres/<id>/valoracio/`.
  2. Tornar-ho a fer.
  3. Tornar a valorar el llibre amb un 3.
- **Resultat esperat**:
  - Les dues peticions de treure retornen `204 No Content`.
  - La fitxa ja no mostra cap valoració de l'usuari B i torna a oferir valorar.
  - Les valoracions d'altres usuaris no canvien.
  - En tornar a valorar, la petició retorna `201 Created`.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US32-04 · La fitxa mostra la meva valoració i si puc valorar

- **Criteri d'acceptació**: CA2, US32-T2.
- **Passos**: cridar `GET /api/cataleg/llibres/<id>/` de "Solitud" com a usuari
  A, B, C i D.
- **Resultat esperat**:

  | Compte | `la_meva_valoracio` | `pot_valorar` |
  |---|---|---|
  | Usuari A | `null` | `true` |
  | Usuari B | `2` | `true` |
  | Usuari C | `null` | `false` |
  | Usuari D | `null` | `false` |

  - La valoració d'un altre llibre (la de l'usuari D a "Mirall trencat", si en
    té) no surt a la fitxa de "Solitud".
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US32-05 · No es pot valorar un llibre que no s'ha tornat

- **Criteri d'acceptació**: CA3.
- **Passos**:
  1. Com a usuari C (el té en préstec) i com a usuari D (no l'ha tingut mai),
     obrir la fitxa de "Solitud".
  2. Cridar `PUT /api/cataleg/llibres/<id>/valoracio/` amb `{"puntuacio": 4}`.
- **Resultat esperat**:
  - La fitxa mostra la mitjana i el nombre de valoracions, però no ofereix
    valorar.
  - L'API retorna `403 Forbidden` amb
    `{"detail": "Només pots valorar els llibres que has tingut en préstec i ja has tornat."}`.
  - El préstec retornat d'un altre usuari o d'un altre llibre no compta.
  - No es crea cap valoració.
- **Tipus**: error.
- **Automatització**: pytest-django i Playwright.

### CP-US32-06 · Rebutjar una puntuació invàlida

- **Criteris d'acceptació**: CA1, US32-T1.
- **Precondicions**: l'usuari B ha valorat "Solitud" amb un 2.
- **Passos**: com a usuari A i com a usuari B, cridar
  `PUT /api/cataleg/llibres/<id>/valoracio/` sense `puntuacio` i amb 0, 6, -1,
  3.5, `null`, `""`, un text i un booleà.
- **Resultat esperat**:
  - Totes les peticions retornen `400 Bad Request` amb
    `{"puntuacio": ["La puntuació ha de ser un nombre enter de l'1 al 5."]}`.
  - L'usuari A continua sense valoració i la de l'usuari B continua sent un 2.
  - La fitxa només permet triar de l'1 al 5 i, si l'API retorna un error, el
    mostra sense canviar les estrelles.
- **Tipus**: error.
- **Automatització**: pytest-django i Vitest.

### CP-US32-07 · La mitjana i el nombre es mantenen al dia

- **Criteri d'acceptació**: CA4.
- **Passos**:
  1. Cercar "Solitud" i obrir-ne la fitxa: mitjana 2 i 1 valoració.
  2. L'usuari A el valora amb un 4: mitjana 3 i 2 valoracions.
  3. L'usuari B canvia el 2 per un 5: mitjana 4,5 i 2 valoracions.
  4. L'usuari A treu la valoració: mitjana 5 i 1 valoració.
  5. L'usuari B també la treu.
- **Resultat esperat**:
  - Després de cada pas, la cerca i la fitxa donen la mateixa mitjana i el
    mateix nombre de valoracions.
  - Al final, la mitjana és `null` i el nombre, 0. La cerca ho mostra com un
    llibre sense valoracions.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US32-08 · Només els usuaris lectors poden valorar

- **Criteri d'acceptació**: CA5.
- **Passos**:
  1. Com a Biblioteca A, com a repartidor R i com a usuari desactivat, cridar
     `PUT` i `DELETE /api/cataleg/llibres/<id>/valoracio/`.
  2. Com a Biblioteca A i com a repartidor R, obrir la fitxa de "Solitud".
- **Resultat esperat**:
  - Totes les peticions retornen `403 Forbidden` amb
    `{"detail": "No té permisos per realitzar aquesta acció."}`, encara que el
    compte tingui un préstec retornat del llibre.
  - A la fitxa, `pot_valorar` és `false` i no s'ofereix valorar.
  - No es crea ni s'esborra cap valoració.
- **Tipus**: error / permisos.
- **Automatització**: pytest-django i Playwright.

### CP-US32-09 · Un visitant veu les valoracions però no pot valorar

- **Criteris d'acceptació**: CA2, CA5, US32-T2.
- **Passos**: sense iniciar sessió, i també amb un token invàlid, obrir la fitxa
  de "Solitud".
- **Resultat esperat**:
  - `GET /api/cataleg/llibres/<id>/` retorna `200 OK` amb la mitjana i el
    nombre de valoracions, `la_meva_valoracio: null` i `pot_valorar: false`.
  - La fitxa mostra la mitjana i no ofereix valorar.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US32-10 · Rebutjar peticions sense autenticació o d'un llibre que no existeix

- **Origen**: US32-T1, US32-T2 i `docs/api-auth.md`.
- **Passos**:
  1. Cridar `PUT` i `DELETE /api/cataleg/llibres/<id>/valoracio/` sense
     capçalera `Authorization` i amb un token invàlid.
  2. Com a usuari A, cridar `PUT`, `DELETE` i `GET` d'un llibre que no existeix.
  3. Com a usuari A, enviar al `PUT` els camps `usuari` i `llibre` d'un altre
     usuari i d'un altre llibre.
- **Resultat esperat**:
  - Sense autenticació: `401 Unauthorized`, amb el format de `docs/api-auth.md`.
  - Amb un llibre que no existeix: `404 Not Found`.
  - Els camps `usuari` i `llibre` del cos no es fan servir: la valoració és de
    l'usuari del token i del llibre de la ruta.
- **Tipus**: error.
- **Automatització**: pytest-django.

## Matriu de traçabilitat

| Criteri d'acceptació | Casos que el cobreixen | Cobertura |
|---|---|---|
| CA1: valorar d'1 a 5 un llibre retornat, una vegada | CP-US32-01, CP-US32-02, CP-US32-06 | Cobert |
| CA2: valorar, canviar i treure des de la fitxa | CP-US32-01 a CP-US32-04, CP-US32-09 | Cobert |
| CA3: no es pot valorar sense haver-lo tornat | CP-US32-05 | Cobert |
| CA4: mitjana i nombre al dia | CP-US32-07 | Cobert |
| CA5: només usuaris lectors | CP-US32-08, CP-US32-09 | Cobert |

Els casos marcats amb pytest-django són als tests del backend:
`backend/cataleg/test_valoracions.py` (US32-T1),
`backend/cataleg/test_detall_llibre.py` (US32-T2) i
`backend/cataleg/test_flux_valoracions.py` (US32-T3, flux complet i operacions
alhora). Els marcats amb Playwright són a `frontend/e2e/valoracions.spec.js`
(US32-T8): CP-US32-01, CP-US32-02, CP-US32-03, CP-US32-04, CP-US32-05,
CP-US32-08 i CP-US32-09. Els marcats amb Vitest són a `frontend/src/tests/`
(US32-T5 i T6); l'error d'una puntuació invàlida a la fitxa (CP-US32-06) el
cobreix `llibre-detall-view.test.js`.

## Decisions i abast

- Només es pot valorar un llibre que s'ha tornat, no un que encara es té en
  préstec. N'hi ha prou amb haver-lo tornat una vegada.
- La valoració només porta la puntuació, sense comentari, i les valoracions de
  les dades d'exemple es mantenen. Totes dues coses estan pendents del Product
  Owner (dubtes de la issue de la US32).
- Treure una valoració que no existeix no és un error (`204`), com sortir de la
  llista d'espera.
- La comprovació de "llibre tornat" es fa abans de validar la puntuació: un
  usuari que no el pot valorar rep el `403` encara que la puntuació sigui
  invàlida.
