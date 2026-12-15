# Casos de prova: programar la devolució (US9)

Casos de prova de la US9, elaborats a partir dels criteris d'acceptació i dels
endpoints de la US9-T1. Les parts de la biblioteca (T2) i de la recollida a casa
(T3) encara no tenen contracte: aquí se'n fixa el comportament i els missatges
que s'esperen, i quan es publiqui el contracte (T5) s'hi afegiran les rutes.
Serveixen de base per als tests de l'API i E2E. Qualsevol canvi d'aquest
document passa per pull request.

## Història i criteris d'acceptació

> **COM A** usuari
> **VULL** programar la devolució dels llibres que tinc en préstec
> **PER AIXÍ** tornar-los a la biblioteca o que me'ls vinguin a recollir a casa.

- **CA1**: des de cada llibre de "Els meus préstecs" es pot programar la
  devolució.
- **CA2**: l'usuari tria si porta el llibre a la biblioteca o si un repartidor
  el recull a casa seva.
- **CA3**: si el porta a la biblioteca, la biblioteca veu la devolució pendent i
  la marca com a rebuda quan li arriba el llibre.
- **CA4**: si es recull a casa, la devolució s'assigna a un repartidor i surt a
  la seva ruta: primer la recollida a casa de l'usuari i després el lliurament a
  la biblioteca.
- **CA5**: quan la biblioteca rep el llibre, el préstec es tanca, deixa de sortir
  a "Els meus préstecs" i l'exemplar torna a estar disponible.
- **CA6**: un llibre amb la devolució ja programada no es pot tornar a
  programar. La devolució es pot cancel·lar mentre el llibre no s'hagi recollit.
- **CA7**: l'usuari rep una notificació quan programa la devolució i quan la
  biblioteca rep el llibre.

## Entorn i precondicions generals

- Aplicació disponible en un entorn de proves amb la base de dades migrada.
- Backend, frontend i PostgreSQL disponibles. Per executar-los en local, seguir
  el README i `docker compose up -d --wait`.
- Llibres, biblioteques i comptes de prova amb dades sintètiques; no s'utilitzen
  dades personals reals.
- Endpoints de l'usuari (US9-T1):
  - `POST /api/prestecs/devolucions/` per programar una devolució.
  - `GET /api/prestecs/devolucions/` per llistar les devolucions de l'usuari.
  - `POST /api/prestecs/devolucions/<id>/cancellar/` per cancel·lar-ne una.
  - `GET /api/prestecs/prestecs/`, on cada préstec porta el camp `devolucio`.

## Dades de prova

| Dada | Valor |
|---|---|
| Usuari A | Usuari actiu amb adreça al perfil i tres préstecs actius: dos de la Biblioteca A i un de la Biblioteca B |
| Usuari B | Un altre usuari actiu, amb un préstec de la Biblioteca A |
| Usuari sense adreça | Usuari actiu amb un préstec i sense adreça al perfil |
| Biblioteca A i B | Biblioteques actives amb nom i adreça |
| Repartidor R | Repartidor validat amb franges disponibles els dies de la prova |
| Préstec retornat | Préstec de l'usuari A amb data de devolució informada |
| Estoc inicial | Exemplars disponibles de cada llibre a la seva biblioteca, anotats abans de la prova |

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US9-01 | Programar la devolució a la biblioteca | CA1, CA2 | Alta | Correcte | API i E2E |
| CP-US9-02 | Programar la recollida a casa | CA2 | Alta | Correcte | API i E2E |
| CP-US9-03 | Tornar diversos llibres de la mateixa biblioteca | CA1, T1 | Mitjana | Correcte | API |
| CP-US9-04 | Rebutjar llibres de biblioteques diferents | T1 | Mitjana | Error | API |
| CP-US9-05 | Rebutjar dades invàlides | T1 | Alta | Error | API |
| CP-US9-06 | No es poden tornar préstecs d'altri ni ja retornats | T1 | Alta | Error / permisos | API |
| CP-US9-07 | No es pot tornar a programar un llibre | CA6 | Alta | Error | API i E2E |
| CP-US9-08 | Cancel·lar una devolució programada | CA6 | Alta | Correcte | API i E2E |
| CP-US9-09 | No es pot cancel·lar una devolució recollida o ja cancel·lada | CA6 | Alta | Error | API |
| CP-US9-10 | La biblioteca veu les devolucions que li han d'arribar | CA3 | Alta | Correcte | API i E2E |
| CP-US9-11 | La biblioteca marca la devolució com a rebuda | CA3, CA5 | Alta | Correcte | API i E2E |
| CP-US9-12 | La biblioteca no pot rebre una devolució que no toca | CA3 | Alta | Error | API |
| CP-US9-13 | La recollida a casa surt a la ruta del repartidor | CA4 | Alta | Correcte | API i E2E |
| CP-US9-14 | El repartidor recull els llibres o la recollida falla | CA4 | Alta | Correcte / error | API |
| CP-US9-15 | Notificacions de la devolució | CA7 | Alta | Correcte | API i E2E |
| CP-US9-16 | Rebutjar peticions sense autenticació o amb rol no autoritzat | T1 | Alta | Error | API |

## Casos de prova

### CP-US9-01 · Programar la devolució a la biblioteca

- **Criteris d'acceptació**: CA1, CA2.
- **Precondicions**: les generals. L'usuari A té un préstec actiu de la
  Biblioteca A sense devolució.
- **Passos**:
  1. Iniciar sessió com a usuari A i obrir "Els meus préstecs".
  2. Al llibre de prova, programar la devolució triant portar-lo a la
     biblioteca. A l'API: `POST /api/prestecs/devolucions/` amb
     `{"prestecs": [<id>], "tipus": "biblioteca"}`.
- **Resultat esperat**:
  - L'API retorna `201 Created` amb la devolució en estat `programada`, tipus
    `biblioteca`, la biblioteca del préstec, el llibre i `adreca_recollida`
    buida.
  - El préstec continua sortint a "Els meus préstecs", ara amb la devolució en
    curs (`devolucio` amb l'id, el tipus i l'estat).
  - L'estoc de la Biblioteca A encara no canvia.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-02 · Programar la recollida a casa

- **Criteri d'acceptació**: CA2.
- **Precondicions**: les generals. L'usuari A té un préstec actiu sense
  devolució.
- **Passos**:
  1. Programar la devolució amb `tipus` `domicili` i una adreça concreta.
  2. Repetir-ho amb un altre préstec sense enviar `adreca_recollida`.
- **Resultat esperat**:
  - Totes dues peticions retornen `201 Created` amb tipus `domicili`.
  - En el primer cas, `adreca_recollida` és l'adreça enviada, sense espais al
    principi ni al final.
  - En el segon, `adreca_recollida` és l'adreça del perfil de l'usuari A.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-03 · Tornar diversos llibres de la mateixa biblioteca

- **Origen**: CA1 i US9-T1.
- **Precondicions**: l'usuari A té dos préstecs actius de la Biblioteca A.
- **Passos**: programar una sola devolució amb tots dos préstecs.
- **Resultat esperat**:
  - `201 Created` amb una devolució que conté els dos préstecs, ordenats per
    data límit.
  - Tots dos préstecs mostren la mateixa devolució en curs.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US9-04 · Rebutjar llibres de biblioteques diferents

- **Origen**: US9-T1.
- **Precondicions**: l'usuari A té un préstec de la Biblioteca A i un de la B.
- **Passos**: programar una sola devolució amb tots dos préstecs.
- **Resultat esperat**:
  - `400 Bad Request` amb el missatge exacte a `prestecs`:
    `Tots els llibres d'una devolució han de ser de la mateixa biblioteca.`
  - No es crea cap devolució.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US9-05 · Rebutjar dades invàlides

- **Origen**: US9-T1.
- **Passos i resultat esperat** (sempre `400 Bad Request` i cap devolució
  creada):

| Petició | Camp | Missatge exacte |
|---|---|---|
| Sense `prestecs` | `prestecs` | `Aquest camp és obligatori.` |
| `prestecs` buit | `prestecs` | `Tria almenys un llibre per tornar.` |
| El mateix préstec dues vegades | `prestecs` | `Un llibre no pot sortir dues vegades a la mateixa devolució.` |
| Sense `tipus` | `tipus` | `Aquest camp és obligatori.` |
| `tipus` diferent de `biblioteca` i `domicili` | `tipus` | `Tria portar els llibres a la biblioteca o la recollida a casa.` |
| Recollida a casa d'un usuari sense adreça, sense enviar-ne cap | `adreca_recollida` | `Indica l'adreça on s'han de recollir els llibres.` |

- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US9-06 · No es poden tornar préstecs d'altri ni ja retornats

- **Origen**: US9-T1.
- **Passos**:
  1. Com a usuari A, programar la devolució del préstec de l'usuari B.
  2. Com a usuari A, programar la del seu préstec ja retornat.
  3. Com a usuari A, programar-ne una amb un id que no existeix.
- **Resultat esperat**:
  - Tots tres casos retornen `400 Bad Request` amb el mateix missatge a
    `prestecs`: `Algun dels préstecs no existeix.`
  - La resposta no revela si el préstec existeix i és d'un altre usuari.
- **Tipus**: error / permisos.
- **Automatització**: pytest-django.

### CP-US9-07 · No es pot tornar a programar un llibre

- **Criteri d'acceptació**: CA6.
- **Precondicions**: l'usuari A té una devolució programada d'un préstec.
- **Passos**:
  1. A "Els meus préstecs", comprovar l'opció de programar la devolució
     d'aquell llibre.
  2. A l'API, programar una altra devolució amb aquest préstec i un altre.
- **Resultat esperat**:
  - A la pàgina, el llibre mostra que ja té la devolució programada i no ofereix
    programar-la de nou.
  - L'API retorna `400 Bad Request` amb
    `{"prestecs": ["Algun dels llibres ja té la devolució programada."], "ja_programats": [<id>]}`.
  - No es crea cap devolució nova.
- **Tipus**: error.
- **Automatització**: pytest-django i Playwright.

### CP-US9-08 · Cancel·lar una devolució programada

- **Criteri d'acceptació**: CA6.
- **Precondicions**: l'usuari A té una devolució en estat `programada`.
- **Passos**:
  1. Cancel·lar-la des de "Els meus préstecs" o amb
     `POST /api/prestecs/devolucions/<id>/cancellar/`.
  2. Tornar a programar la devolució dels mateixos préstecs.
- **Resultat esperat**:
  - La cancel·lació retorna `200 OK` amb la devolució en estat `cancellada`.
  - Els préstecs continuen actius i ja no mostren cap devolució en curs.
  - Si era una recollida a casa, les parades desapareixen de la ruta del
    repartidor.
  - La segona programació retorna `201 Created`.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-09 · No es pot cancel·lar una devolució recollida o ja cancel·lada

- **Criteri d'acceptació**: CA6.
- **Passos**:
  1. Cancel·lar una devolució ja cancel·lada.
  2. Cancel·lar una devolució a casa que el repartidor ja ha recollit.
  3. Cancel·lar una devolució ja rebuda per la biblioteca.
  4. Cancel·lar, com a usuari B, una devolució de l'usuari A.
- **Resultat esperat**:
  - Pas 1: `409 Conflict` amb `{"detail": "Aquesta devolució ja està cancel·lada."}`.
  - Passos 2 i 3: `409 Conflict` amb
    `{"detail": "Els llibres ja s'han recollit i la devolució no es pot cancel·lar."}`.
  - Pas 4: `404 Not Found`, i la devolució no canvia.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US9-10 · La biblioteca veu les devolucions que li han d'arribar

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Devolucions de la Biblioteca A: una a la biblioteca programada, una a casa
    recollida, una cancel·lada i una rebuda.
  - Una devolució programada de la Biblioteca B.
- **Passos**: iniciar sessió com a Biblioteca A i consultar les devolucions
  pendents.
- **Resultat esperat**:
  - Surten les devolucions programada i recollida de la Biblioteca A, amb el nom
    de l'usuari, els llibres i el tipus.
  - No surten la cancel·lada, la rebuda ni la de la Biblioteca B.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-11 · La biblioteca marca la devolució com a rebuda

- **Criteris d'acceptació**: CA3, CA5.
- **Precondicions**: una devolució programada a la biblioteca de dos llibres de
  l'usuari A. Estoc inicial anotat.
- **Passos**:
  1. Com a Biblioteca A, marcar la devolució com a rebuda.
  2. Com a usuari A, obrir "Els meus préstecs".
  3. Cercar els dos llibres al catàleg.
- **Resultat esperat**:
  - La devolució passa a `rebuda`.
  - Els dos préstecs tenen la data de devolució d'avui i deixen de sortir a "Els
    meus préstecs".
  - Cada llibre té un exemplar disponible més que a l'estoc inicial.
  - El mateix es compleix amb una devolució a casa que el repartidor ja ha
    recollit.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-12 · La biblioteca no pot rebre una devolució que no toca

- **Criteri d'acceptació**: CA3.
- **Passos**: com a Biblioteca A, marcar com a rebuda:
  1. una devolució cancel·lada;
  2. una devolució ja rebuda;
  3. una devolució a casa que el repartidor encara no ha recollit;
  4. una devolució de la Biblioteca B.
- **Resultat esperat**:
  - Pas 1: `409 Conflict` amb `{"detail": "Aquesta devolució està cancel·lada."}`.
  - Pas 2: `409 Conflict` amb `{"detail": "Aquesta devolució ja s'ha rebut."}`.
  - Pas 3: `409 Conflict` amb
    `{"detail": "El repartidor encara no ha recollit els llibres."}`.
  - Pas 4: `404 Not Found`.
  - En cap cas canvien els préstecs ni l'estoc.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US9-13 · La recollida a casa surt a la ruta del repartidor

- **Criteri d'acceptació**: CA4.
- **Precondicions**: el repartidor R té franges disponibles. L'usuari A programa
  una recollida a casa.
- **Passos**: com a repartidor R, consultar la ruta del dia de la recollida
  (avui o demà) i el mapa.
- **Resultat esperat**:
  - La devolució queda assignada al repartidor R.
  - A la ruta hi ha dues parades de la devolució: primer la recollida a
    l'adreça de recollida i després el lliurament a l'adreça de la Biblioteca A.
  - Cada parada indica que és d'una devolució, amb els llibres i l'adreça, i
    surt al mapa si l'adreça té coordenades.
  - Les parades de devolució no es barregen amb les comandes ni amb les rutes
    d'altres repartidors.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-14 · El repartidor recull els llibres o la recollida falla

- **Criteri d'acceptació**: CA4.
- **Passos**:
  1. Com a repartidor R, completar la parada de recollida.
  2. En una altra devolució, marcar la parada de recollida com a fallida amb un
     motiu.
- **Resultat esperat**:
  - Pas 1: la devolució passa a `recollida`, l'usuari ja no la pot cancel·lar i
    la Biblioteca A la veu pendent de rebre.
  - Pas 2: la devolució continua `programada`, l'usuari la pot cancel·lar o
    esperar que es torni a planificar, i el motiu queda registrat a la parada.
- **Tipus**: correcte / error.
- **Automatització**: pytest-django.

### CP-US9-15 · Notificacions de la devolució

- **Criteri d'acceptació**: CA7.
- **Passos**: seguir una devolució a la biblioteca i una a casa de principi a
  fi, i consultar les notificacions de l'usuari A després de cada pas.
- **Resultat esperat** (textos exactes):

| Moment | Notificació |
|---|---|
| Programar a la biblioteca | `Has programat la devolució. Porta els llibres a <nom de la biblioteca>.` |
| Programar a casa | `Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva.` |
| Cancel·lar | `Has cancel·lat la devolució.` |
| El repartidor recull els llibres | `El repartidor ha recollit els llibres i els porta a la biblioteca.` |
| La biblioteca els rep | `La biblioteca ha rebut els llibres que has tornat.` |

  - Cada notificació té `devolucio` amb l'id de la devolució i `comanda` a
    `null`.
  - A la capçalera de l'aplicació, la notificació es mostra sense fer referència
    a cap comanda.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US9-16 · Rebutjar peticions sense autenticació o amb rol no autoritzat

- **Origen**: US9-T1 i `docs/api-auth.md`.
- **Passos**:
  1. Cridar els tres endpoints de l'usuari sense capçalera `Authorization` i amb
     un token invàlid.
  2. Cridar-los autenticat com a biblioteca i com a repartidor.
  3. Cridar els de la biblioteca autenticat com a usuari i com a repartidor.
- **Resultat esperat**:
  - Sense autenticació: `401 Unauthorized`, amb el format de `docs/api-auth.md`.
  - Amb un rol no autoritzat: `403 Forbidden` amb
    `{"detail": "No té permisos per realitzar aquesta acció."}`.
  - No es crea ni es modifica cap devolució.
- **Tipus**: error.
- **Automatització**: pytest-django.

## Matriu de traçabilitat

| Criteri d'acceptació | Casos que el cobreixen | Cobertura |
|---|---|---|
| CA1: programar des de cada llibre | CP-US9-01, CP-US9-03 | Cobert |
| CA2: triar biblioteca o casa | CP-US9-01, CP-US9-02 | Cobert |
| CA3: la biblioteca veu i rep la devolució | CP-US9-10, CP-US9-11, CP-US9-12 | Cobert |
| CA4: recollida a casa a la ruta del repartidor | CP-US9-13, CP-US9-14 | Cobert |
| CA5: es tanca el préstec i torna l'exemplar | CP-US9-11 | Cobert |
| CA6: no reprogramar i cancel·lar | CP-US9-07, CP-US9-08, CP-US9-09 | Cobert |
| CA7: notificacions | CP-US9-15 | Cobert |

Els casos marcats amb API són als tests del backend de `backend/prestecs/`
(`test_programar_devolucio.py`, `test_rebre_devolucio.py`,
`test_recollida_devolucio.py` i `test_flux_devolucio.py`), i els marcats amb E2E
a `frontend/e2e/devolucio.spec.js`, amb l'API simulada.

Aquests casos també cobreixen el criteri CA5 de la US19 ("Des de cada llibre es
pot accedir a programar-ne la devolució"), que el document
`docs/casos-prova-us19.md` (CP-US19-05) tenia pendent de la US9.

## Decisions i abast

- Una devolució agrupa un o més préstecs d'una sola biblioteca. Si l'usuari vol
  tornar llibres de dues biblioteques, en programa dues.
- La recollida a casa és gratuïta mentre el Product Owner no decideixi el
  contrari.
- En una recollida a casa, és la biblioteca qui confirma que ha rebut els
  llibres, igual que quan l'usuari els porta. Completar la parada de lliurament a
  la biblioteca no tanca els préstecs per si sol.
- Quan una recollida falla, la devolució segueix programada. Com es torna a
  planificar està pendent del Product Owner, igual que per a les comandes (P6 de
  `docs/api-comandes.md`).
- Les rutes dels endpoints i els missatges són els del contracte
  (`docs/api-prestecs.md` i `docs/api-repartidor.md`).
