# Casos de prova: avís de la llista d'espera (US30)

Casos de prova de la US30, elaborats a partir dels criteris d'acceptació, de
l'avís de la US30-T1, dels endpoints de la US30-T2 i de les pantalles de la
US30-T5 i la US30-T6. Serveixen de base per als tests de l'API i E2E.
Qualsevol canvi d'aquest document passa per pull request.

## Història i criteris d'acceptació

> **COM A** usuari
> **VULL** que m'avisin quan un llibre de la meva llista d'espera torni a estar disponible
> **PER AIXÍ** poder-lo demanar abans que s'esgoti de nou.

- **CA1**: des de la fitxa d'un llibre i des de la cistella, quan el llibre no
  té estoc, l'usuari es pot apuntar a la llista d'espera i el sistema ho desa.
- **CA2**: quan una biblioteca torna a tenir exemplars disponibles d'un llibre
  (una devolució rebuda, una comanda cancel·lada o la biblioteca n'afegeix al
  catàleg), els usuaris de la llista d'espera d'aquell llibre reben una
  notificació.
- **CA3**: la notificació diu quin llibre i a quina biblioteca està disponible,
  i es mostra a la capçalera com la resta de notificacions.
- **CA4**: un cop avisat, l'usuari surt de la llista d'espera d'aquell llibre.
- **CA5**: l'usuari pot consultar els llibres de la seva llista d'espera i
  sortir-ne.
- **CA6**: només els usuaris amb el rol d'usuari es poden apuntar a la llista
  d'espera.

## Entorn i precondicions generals

- Aplicació disponible en un entorn de proves amb la base de dades migrada.
- Backend, frontend i PostgreSQL disponibles. Per executar-los en local, seguir
  el README i `docker compose up -d --wait`.
- Llibres, biblioteques i comptes de prova amb dades sintètiques; no s'utilitzen
  dades personals reals.
- Endpoints:
  - `POST /api/cataleg/llibres/<id>/llista-espera/` per apuntar-se a la llista
    d'un llibre: `201 Created` si s'hi apunta, `200 OK` si ja hi era.
  - `DELETE /api/cataleg/llibres/<id>/llista-espera/` per sortir-ne:
    `204 No Content`, també si no hi era.
  - `GET /api/cataleg/llista-espera/` per consultar la llista de l'usuari
    (US30-T2).
  - `GET /api/prestecs/notificacions/`, on cada notificació porta el camp
    `llibre` (US30-T1).
- Un llibre "torna a estar disponible" a una biblioteca quan en tenia 0
  exemplars, o no el tenia al catàleg, i en passa a tenir algun.

## Dades de prova

| Dada | Valor |
|---|---|
| Usuari A | Usuari actiu, sense cap entrada a la llista d'espera |
| Usuari B | Un altre usuari actiu |
| Usuari desactivat | Usuari amb el compte desactivat |
| Biblioteca A | Biblioteca activa amb el nom "Biblioteca Montbau" |
| Biblioteca B | Una altra biblioteca activa |
| Repartidor R | Repartidor validat |
| Llibre esgotat | "Solitud": la Biblioteca A el té al catàleg amb 0 exemplars i cap altra biblioteca en té |
| Llibre amb estoc | "Mirall trencat": la Biblioteca A en té 2 exemplars |
| Préstec | Préstec de l'usuari B del llibre esgotat, de la Biblioteca A |
| Comanda | Comanda `rebuda` de l'usuari B que s'ha endut l'últim exemplar del llibre esgotat |

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US30-01 | Apuntar-se des de la fitxa del llibre | CA1 | Alta | Correcte | API i E2E |
| CP-US30-02 | Apuntar-se des de la cistella | CA1 | Alta | Correcte | E2E |
| CP-US30-03 | Avís en rebre una devolució | CA2, CA4 | Alta | Correcte | API |
| CP-US30-04 | Avís en cancel·lar una comanda | CA2, CA4 | Alta | Correcte | API |
| CP-US30-05 | Avís quan la biblioteca afegeix exemplars | CA2, CA4 | Alta | Correcte | API |
| CP-US30-06 | No s'avisa si el llibre ja estava disponible | CA2 | Alta | Error | API |
| CP-US30-07 | Text de la notificació i capçalera | CA3 | Alta | Correcte | API i E2E |
| CP-US30-08 | S'avisa tothom de la llista, només un cop | CA2, CA4 | Mitjana | Correcte | API |
| CP-US30-09 | Consultar la meva llista d'espera | CA5 | Alta | Correcte | API i E2E |
| CP-US30-10 | Sortir de la llista d'espera | CA5 | Alta | Correcte | API i E2E |
| CP-US30-11 | Només els usuaris lectors s'hi poden apuntar | CA6 | Alta | Error / permisos | API i E2E |
| CP-US30-12 | Els comptes que no són lectors actius no reben l'avís | CA6, T1 | Mitjana | Error | API |
| CP-US30-13 | Rebutjar peticions sense autenticació o d'un llibre que no existeix | T2 | Alta | Error | API |

## Casos de prova

### CP-US30-01 · Apuntar-se des de la fitxa del llibre

- **Criteri d'acceptació**: CA1.
- **Precondicions**: les generals.
- **Passos**:
  1. Iniciar sessió com a usuari A i obrir la fitxa del llibre esgotat.
  2. Clicar "Llista d'espera". A l'API:
     `POST /api/cataleg/llibres/<id>/llista-espera/`.
  3. Tornar-ho a fer.
- **Resultat esperat**:
  - La fitxa diu que el llibre no té estoc i ofereix la llista d'espera.
  - La primera petició retorna `201 Created` i la pàgina mostra "T'has apuntat
    a la llista d'espera d'aquest llibre.".
  - La segona retorna `200 OK` i no crea cap entrada nova.
  - El llibre surt a la llista d'espera de l'usuari A (CP-US30-09).
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US30-02 · Apuntar-se des de la cistella

- **Criteri d'acceptació**: CA1.
- **Precondicions**: l'usuari A té el llibre esgotat a la cistella.
- **Passos**:
  1. Obrir la cistella i confirmar la comanda.
  2. Quan la pàgina avisa que el llibre no té estoc, apuntar-se a la llista
     d'espera des del mateix llibre.
- **Resultat esperat**:
  - La cistella crida `POST /api/cataleg/llibres/<id>/llista-espera/`.
  - Mostra la confirmació o l'error que retorna l'API.
  - El llibre surt a la llista d'espera de l'usuari A.
- **Tipus**: correcte.
- **Automatització**: Playwright i Vitest.

### CP-US30-03 · Avís en rebre una devolució

- **Criteris d'acceptació**: CA2, CA4.
- **Precondicions**: l'usuari A és a la llista d'espera del llibre esgotat.
  L'usuari B té el préstec i en programa la devolució a la biblioteca.
- **Passos**:
  1. Com a Biblioteca A, marcar la devolució com a rebuda.
  2. Consultar les notificacions i la llista d'espera de l'usuari A.
  3. Repetir-ho amb la Biblioteca A sense el llibre al catàleg (l'havia tret
     mentre era en préstec).
- **Resultat esperat**:
  - L'usuari A té una notificació nova del llibre esgotat.
  - L'usuari A ja no és a la llista d'espera d'aquell llibre.
  - En el segon cas, el llibre torna al catàleg amb un exemplar i també s'avisa.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US30-04 · Avís en cancel·lar una comanda

- **Criteris d'acceptació**: CA2, CA4.
- **Precondicions**: l'usuari A és a la llista d'espera del llibre esgotat.
  L'usuari B té la comanda que s'ha endut l'últim exemplar.
- **Passos**: l'usuari B cancel·la la comanda.
- **Resultat esperat**:
  - La Biblioteca A torna a tenir 1 exemplar del llibre.
  - L'usuari A rep la notificació i surt de la llista d'espera.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US30-05 · Avís quan la biblioteca afegeix exemplars

- **Criteris d'acceptació**: CA2, CA4.
- **Precondicions**: l'usuari A és a la llista d'espera del llibre esgotat.
- **Passos**:
  1. Com a Biblioteca A, canviar els exemplars del llibre de 0 a 3
     (`PATCH /api/cataleg/biblioteca/llibres/<id>/exemplars/`).
  2. En una altra prova, com a Biblioteca B, afegir el llibre al seu catàleg amb
     2 exemplars (`POST /api/cataleg/biblioteca/llibres/`).
- **Resultat esperat**: en tots dos casos l'usuari A rep la notificació, amb el
  nom de la biblioteca que n'ha afegit, i surt de la llista d'espera.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US30-06 · No s'avisa si el llibre ja estava disponible

- **Criteri d'acceptació**: CA2.
- **Precondicions**: l'usuari A és a la llista d'espera del llibre amb estoc
  (per exemple, s'hi va apuntar quan la Biblioteca A no en tenia).
- **Passos**: provar cadascun d'aquests canvis:
  1. Rebre la devolució d'un llibre del qual la biblioteca ja tenia exemplars.
  2. Cancel·lar una comanda quan en quedaven exemplars.
  3. Canviar els exemplars de 2 a 3, de 3 a 0 i de 0 a 0.
  4. Canviar els exemplars a -1.
  5. Cancel·lar una comanda d'un llibre que la biblioteca ha tret del catàleg.
- **Resultat esperat**:
  - Cap d'aquests canvis crea notificacions de la llista d'espera.
  - L'usuari A continua a la llista.
  - El canvi a -1 retorna `400 Bad Request` i no modifica l'estoc.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US30-07 · Text de la notificació i capçalera

- **Criteri d'acceptació**: CA3.
- **Precondicions**: l'usuari A ha rebut l'avís de CP-US30-03.
- **Passos**:
  1. Consultar `GET /api/prestecs/notificacions/` com a usuari A.
  2. Obrir les notificacions de la capçalera.
- **Resultat esperat**:
  - La notificació té el text exacte
    `El llibre "Solitud" ja està disponible a Biblioteca Montbau. Ja el pots demanar.`
  - Té `llibre` amb l'id del llibre, `comanda` i `devolucio` a `null`, i
    `llegida` a `false`.
  - A la capçalera es mostra com la resta de notificacions, sense fer
    referència a cap comanda.
- **Tipus**: correcte.
- **Automatització**: pytest-django, Playwright i Vitest.

### CP-US30-08 · S'avisa tothom de la llista, només un cop

- **Criteris d'acceptació**: CA2, CA4.
- **Precondicions**: els usuaris A i B són a la llista d'espera del llibre
  esgotat, en aquest ordre. L'usuari A també és a la llista d'un altre llibre.
- **Passos**:
  1. Fer que el llibre esgotat torni a estar disponible (CP-US30-04).
  2. Fer que la biblioteca n'afegeixi un altre exemplar.
- **Resultat esperat**:
  - Els dos usuaris reben la notificació, en l'ordre en què es van apuntar.
  - Tots dos surten de la llista del llibre; la de l'altre llibre de l'usuari A
    no canvia.
  - El segon canvi no envia cap avís més: ja no hi ha ningú a la llista i, a
    més, el llibre ja estava disponible.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US30-09 · Consultar la meva llista d'espera

- **Criteri d'acceptació**: CA5.
- **Precondicions**: l'usuari A s'ha apuntat a dos llibres en dies diferents.
  L'usuari B és a la llista d'un altre llibre.
- **Passos**: com a usuari A, consultar `GET /api/cataleg/llista-espera/` i la
  pàgina de la llista d'espera.
- **Resultat esperat**:
  - `200 OK` amb els dos llibres, del més recent al més antic.
  - Cada entrada té `llibre` (`id`, `titol`, `autor`, `portada`) i
    `data_alta`, i res més.
  - No hi surt el llibre de l'usuari B.
  - Si l'usuari no s'ha apuntat a res, la llista és buida.
- **Tipus**: correcte.
- **Automatització**: pytest-django, Playwright i Vitest.

### CP-US30-10 · Sortir de la llista d'espera

- **Criteri d'acceptació**: CA5.
- **Precondicions**: l'usuari A és a la llista d'espera del llibre esgotat.
- **Passos**:
  1. Sortir de la llista des de la pàgina de la llista d'espera. A l'API:
     `DELETE /api/cataleg/llibres/<id>/llista-espera/`.
  2. Tornar-ho a fer.
  3. Fer que el llibre torni a estar disponible.
- **Resultat esperat**:
  - Les dues peticions retornen `204 No Content`.
  - El llibre ja no surt a la llista de l'usuari A.
  - L'usuari A no rep cap avís d'aquell llibre.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US30-11 · Només els usuaris lectors s'hi poden apuntar

- **Criteri d'acceptació**: CA6.
- **Passos**:
  1. Com a Biblioteca A, com a repartidor R i com a usuari desactivat, cridar
     `POST` i `DELETE /api/cataleg/llibres/<id>/llista-espera/` i
     `GET /api/cataleg/llista-espera/`.
  2. Com a Biblioteca A i com a repartidor R, obrir la fitxa del llibre esgotat.
- **Resultat esperat**:
  - Totes les peticions retornen `403 Forbidden` amb
    `{"detail": "No té permisos per realitzar aquesta acció."}`.
  - No es crea ni s'esborra cap entrada.
  - La fitxa no ofereix la llista d'espera.
- **Tipus**: error / permisos.
- **Automatització**: pytest-django, Playwright i Vitest.

### CP-US30-12 · Els comptes que no són lectors actius no reben l'avís

- **Criteris d'acceptació**: CA6, US30-T1.
- **Precondicions**: a la llista d'espera del llibre esgotat hi ha entrades
  antigues d'un usuari desactivat, d'un repartidor i d'una biblioteca (d'abans
  que la US30-T2 ho impedís).
- **Passos**: fer que el llibre torni a estar disponible.
- **Resultat esperat**: cap d'aquests comptes rep la notificació i les seves
  entrades es queden a la llista.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US30-13 · Rebutjar peticions sense autenticació o d'un llibre que no existeix

- **Origen**: US30-T2 i `docs/api-auth.md`.
- **Passos**:
  1. Cridar els tres endpoints de la llista d'espera sense capçalera
     `Authorization`, amb un token invàlid i amb un token caducat.
  2. Com a usuari A, apuntar-se i sortir de la llista d'un llibre que no existeix.
- **Resultat esperat**:
  - Sense autenticació: `401 Unauthorized`, amb el format de `docs/api-auth.md`.
  - Amb un llibre que no existeix: `404 Not Found`.
  - No es crea ni s'esborra cap entrada.
- **Tipus**: error.
- **Automatització**: pytest-django.

## Matriu de traçabilitat

| Criteri d'acceptació | Casos que el cobreixen | Cobertura |
|---|---|---|
| CA1: apuntar-se des de la fitxa i la cistella | CP-US30-01, CP-US30-02 | Cobert |
| CA2: avís quan torna l'estoc | CP-US30-03, CP-US30-04, CP-US30-05, CP-US30-06, CP-US30-08 | Cobert |
| CA3: text i capçalera | CP-US30-07 | Cobert |
| CA4: surt de la llista en ser avisat | CP-US30-03, CP-US30-04, CP-US30-05, CP-US30-08 | Cobert |
| CA5: consultar la llista i sortir-ne | CP-US30-09, CP-US30-10 | Cobert |
| CA6: només usuaris | CP-US30-11, CP-US30-12 | Cobert |

Els casos marcats amb pytest-django són als tests del backend:
`backend/prestecs/test_avis_llista_espera.py` (US30-T1),
`backend/cataleg/test_meva_llista_espera.py` i
`backend/cataleg/test_llista_espera_api.py` (US30-T2) i
`backend/prestecs/test_flux_llista_espera.py` (US30-T3, flux complet i
operacions alhora). Els marcats amb Playwright són a
`frontend/e2e/llista-espera.spec.js` (US30-T9), un test per cas:
CP-US30-01, CP-US30-02, CP-US30-07, CP-US30-09, CP-US30-10 i CP-US30-11. Els
marcats amb Vitest són a `frontend/src/tests/` (US30-T5 a T7).

## Decisions i abast

- S'avisa tothom de la llista d'espera, no només el primer que s'hi va apuntar,
  i no es reserva cap exemplar per a qui rep l'avís. Totes dues coses estan
  pendents del Product Owner (dubtes de la issue de la US30).
- L'avís és per llibre, no per biblioteca: un usuari de la llista rep l'avís de
  la primera biblioteca on el llibre torna a estar disponible.
- Les entrades de comptes que no són lectors actius no s'avisen ni s'esborren.
  Des de la US30-T2 aquests comptes ja no s'hi poden apuntar.
- L'avís només es mostra dins de l'aplicació, com la resta de notificacions
  (decisió P9 de `docs/api-comandes.md`).
