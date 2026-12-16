# Casos de prova: sessió iniciada després del registre (US24)

Casos de prova de la US24 (tasca US24-T6), elaborats a partir dels criteris
d'acceptació de la història i dels contractes de
[`api-registre.md`](./api-registre.md),
[`api-registre-repartidor.md`](./api-registre-repartidor.md),
[`api-registre-biblioteca.md`](./api-registre-biblioteca.md) i
[`api-auth.md`](./api-auth.md). Els tests E2E (US24-T7) i la prova manual amb
el Product Owner (US24-T8) en surten. Qualsevol canvi d'aquest document passa
per pull request.

## Història i criteris d'acceptació

> **COM A** usuari nou **VULL** quedar amb la sessió iniciada després de
> registrar-me **PER AIXÍ** no haver de tornar a escriure el correu i la
> contrasenya just després del registre.

- **CA1**: després d'un registre correcte com a usuari, la sessió queda
  iniciada sense haver d'iniciar-la a part.
- **CA2**: després del registre, l'usuari arriba a la pantalla d'inici amb la
  seva sessió.
- **CA3**: si el registre falla, no s'inicia cap sessió i es mostren els
  errors.
- **CA4**: els comptes de repartidor i de biblioteca, que s'han de validar, no
  inicien sessió fins que estan validats.

La resposta correcta del registre d'usuari és `201 Created` i conté els
tokens `access` i `refresh`. El contracte resol la navegació de CA2: el
frontend desa la sessió i porta l'usuari directament a `/`. Aquesta resposta
amb tokens només correspon al rol `usuari`; els registres de repartidor i
biblioteca no n'inclouen.

## Entorn i precondicions generals

- Aplicació disponible en local amb la base de dades migrada; frontend a
  `http://localhost:5173` i backend a `http://localhost:8000` (o als ports
  definits al `.env`).
- Backend i frontend de la US24 integrats a la branca de la història.
- Navegador sense sessió iniciada; comprovar `sessionStorage` abans de cada
  cas.
- Per a les proves del registre de biblioteca, backend amb el correu de
  verificació disponible a la consola.
- Fer servir un correu i un número de carnet nous per a cada registre correcte.
  La base de dades local es conserva entre execucions.
- En comprovar respostes HTTP, inspeccionar només els camps necessaris i no
  copiar ni publicar els valors reals dels JWT.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Usuari vàlid | Nom: `Anna Puig`; correu i carnet nous; adreça: `C/ Major 1, 08001 Barcelona`; contrasenya: `Llibres-de-tardor-24` |
| Compte existent | Usuari creat prèviament, amb correu i carnet coneguts |
| Contrasenya invàlida | Una contrasenya de menys de 8 caràcters: `1234` |
| Repartidor vàlid | Dades úniques, vehicle `moto`, matrícula `1234 BCD`, contrasenya `Llibres-de-tardor-24` |
| Biblioteca vàlida | Nom `Biblioteca de prova` i correu únic; fer servir l'adreça de correu de proves |

## Resum

| ID | Cas | Criteri | Prioritat | Execució proposada |
|---|---|---|---|---|
| CP-US24-01 | Registre correcte inicia sessió i porta a l'inici | CA1, CA2 | Alta | E2E (T7) i manual (T8) |
| CP-US24-02 | Camps obligatoris buits | CA3 | Alta | E2E (T7) i manual (T8) |
| CP-US24-03 | Correu o carnet ja registrats | CA3 | Alta | E2E (T7) i manual (T8) |
| CP-US24-04 | Dades rebutjades pel backend | CA3 | Alta | E2E (T7) |
| CP-US24-05 | Error de connexió durant el registre | CA3 | Mitjana | E2E (T7) i manual (T8) |
| CP-US24-06 | Repartidor pendent no inicia sessió | CA4 | Alta | E2E (T7) i manual (T8) |
| CP-US24-07 | Biblioteca pendent de verificació no inicia sessió | CA4 | Alta | E2E (T7) i manual (T8) |

## Casos

### CP-US24-01 · Registre correcte inicia sessió i porta a l'inici

- **Origen**: CA1 i CA2.
- **Precondicions**: les generals. No existeix cap compte amb el correu ni el
  carnet de les dades de prova.
- **Passos**:
  1. Obrir `/registre` i seleccionar el tipus de compte `Lector`.
  2. Omplir els camps obligatoris amb dades vàlides i acceptar els termes.
  3. Enviar el formulari.
  4. Comprovar la ruta, la capçalera i l'estat de sessió al navegador.
- **Resultat esperat**:
  - `POST /api/auth/register/` respon `201 Created`, amb `rol: "usuari"` i
    valors no buits als camps `access` i `refresh`.
  - La contrasenya no apareix a la resposta.
  - El navegador navega directament a `/`; no cal obrir ni enviar el formulari
    d'inici de sessió.
  - La capçalera mostra el nom de l'usuari i l'acció `Tancar sessió`; no mostra
    l'enllaç `Inicia sessió`.
  - `sessionStorage["bookit.sessio"]` conté els tokens d'accés i de refresc,
    les dades del compte i el rol `usuari`.
  - No es mostren errors al formulari.

### CP-US24-02 · Camps obligatoris buits

- **Origen**: CA3.
- **Passos**:
  1. Obrir `/registre` amb el tipus de compte `Lector`.
  2. Deixar buits els camps obligatoris i enviar el formulari.
- **Resultat esperat**:
  - El formulari no envia cap petició a `POST /api/auth/register/`.
  - Cada camp obligatori afectat mostra exactament `Aquest camp és obligatori.`
  - Es manté la ruta `/registre` i no s'inicia cap sessió: no apareix la clau
    `bookit.sessio` a `sessionStorage`.

### CP-US24-03 · Correu o carnet ja registrats

- **Origen**: CA3.
- **Precondicions**: existeix el compte de prova indicat a les dades.
- **Passos**:
  1. Obrir `/registre` amb el tipus de compte `Lector`.
  2. Enviar un registre amb el correu existent i un carnet nou.
  3. Repetir el cas amb un correu nou i el carnet existent.
- **Resultat esperat**:
  - Cada petició respon `400 Bad Request`.
  - Per al correu duplicat, es mostra exactament
    `Aquest correu electrònic ja està registrat` sota el camp del correu.
  - Per al carnet duplicat, es mostra exactament
    `Aquest usuari ja està registrat` sota el camp del carnet.
  - El formulari continua a `/registre`, no es navega a l'inici i no es desa
    cap sessió ni token.

### CP-US24-04 · Dades rebutjades pel backend

- **Origen**: CA3.
- **Passos**:
  1. Obrir `/registre` i omplir els camps amb dades noves.
  2. Enviar un correu amb format incorrecte al backend (si el formulari no el
     rebutja abans) i, en una execució separada, una contrasenya massa curta.
- **Resultat esperat**:
  - Cada petició rebutjada respon `400 Bad Request`.
  - Per a un correu invàlid, es mostra exactament
    `Introduïu una adreça de correu electrònic vàlida.`
  - Per a una contrasenya massa curta, es mostra exactament
    `Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters.`
  - No es crea cap compte ni s'inicia cap sessió; no hi ha tokens a la resposta
    ni a `sessionStorage`.
  - Es manté el formulari i els errors apareixen associats als camps afectats.

### CP-US24-05 · Error de connexió durant el registre

- **Origen**: CA3.
- **Passos**:
  1. Obrir `/registre`, omplir dades vàlides i interrompre o simular la fallada
     de la petició a `POST /api/auth/register/`.
  2. Enviar el formulari.
- **Resultat esperat**:
  - Es mostra exactament
    `No s'ha pogut completar el registre. Torna-ho a provar més tard.`
  - Es manté `/registre`, el botó es pot tornar a fer servir i no es desa cap
    sessió ni token.

### CP-US24-06 · Repartidor pendent no inicia sessió

- **Origen**: CA4.
- **Precondicions**: no hi ha cap compte amb les dades del repartidor.
- **Passos**:
  1. Obrir `/registre`, seleccionar `Repartidor` i omplir el formulari amb
     dades vàlides.
  2. Enviar el formulari i comprovar la resposta i la navegació.
  3. Des de la pantalla d'inici de sessió, provar d'entrar amb el correu i la
     contrasenya del compte pendent.
- **Resultat esperat**:
  - El registre respon `201 Created`, amb `rol: "repartidor"` i
    `estat: "pendent"`, però sense `access` ni `refresh`.
  - El frontend mostra la confirmació de sol·licitud a
    `/registre/confirmacio`; no inicia sessió ni desa
    `bookit.sessio` a `sessionStorage`.
  - L'inici de sessió respon `403 Forbidden` amb
    `{"detail": "Pendent de validació"}` i no retorna tokens.
  - La sessió continua tancada.

### CP-US24-07 · Biblioteca pendent de verificació no inicia sessió

- **Origen**: CA4.
- **Precondicions**: servei de correu de desenvolupament disponible a la
  consola del backend; no existeix cap compte amb el correu de prova.
- **Passos**:
  1. Obrir `/registre`, seleccionar `Biblioteca` i omplir els camps requerits
     amb un nom i correu vàlids.
  2. Enviar el formulari i comprovar la resposta, el missatge i la sessió.
- **Resultat esperat**:
  - El registre respon `201 Created`, sense `access` ni `refresh`.
  - Es mostra el missatge `Revisa el teu correu` i s'indica el correu on s'ha
    enviat l'enllaç de verificació.
  - El compte queda pendent de verificar; no s'inicia sessió ni es desa
    `bookit.sessio` a `sessionStorage`.
  - L'enllaç de verificació es lliura al correu de proves. La verificació i
    l'inici de sessió posterior a l'activació queden fora d'aquest cas.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US24-01 |
| CA2 | CP-US24-01 |
| CA3 | CP-US24-02, CP-US24-03, CP-US24-04, CP-US24-05 |
| CA4 | CP-US24-06, CP-US24-07 |

## Fora d'abast

- Validar manualment la US24 en l'entorn desplegat i obtenir l'acord del
  Product Owner: correspon a US24-T8.
- Desenvolupar els tests E2E: correspon a US24-T7.
- Provar l'activació de biblioteca o validació de repartidor i l'inici de
  sessió posterior a aquesta validació: correspon a les històries de registre
  i inici de sessió respectives.

## Validació del document

- Tots quatre criteris d'acceptació tenen almenys un cas associat.
- Els identificadors `CP-US24-01` a `CP-US24-07` són únics.
- Els casos cobreixen registre correcte, errors de validació i de servei, i
  els dos tipus de compte pendents de validació.
- Els missatges d'error provenen dels contractes vigents del projecte.
- No s'han modificat criteris d'acceptació ni codi d'aplicació.
