# Casos de prova: gestionar el meu compte (US31)

Casos de prova de la US31, elaborats a partir dels criteris d'acceptació, dels
endpoints de la US31-T1 a T3 i del contracte `docs/api-compte.md` (US31-T5).
Serveixen de base per als tests de l'API i E2E.
Qualsevol canvi d'aquest document passa per pull request.

## Història i criteris d'acceptació

> **COM A** usuari
> **VULL** gestionar les dades del meu compte, canviar-ne la contrasenya i poder-lo esborrar
> **PER AIXÍ** mantenir-les al dia i deixar el servei quan vulgui.

- **CA1**: l'usuari pot consultar i editar el nom, l'adreça i el número de
  carnet des de la pàgina "El meu perfil". El carnet ha de continuar sent únic.
- **CA2**: qualsevol compte (usuari, biblioteca o repartidor) pot canviar la
  contrasenya amb la sessió iniciada, indicant la contrasenya actual. La nova ha
  de complir les mateixes regles que al registre.
- **CA3**: l'usuari pot esborrar el seu compte, confirmant-ho amb la
  contrasenya. Només es pot fer si no té préstecs ni comandes en curs.
- **CA4**: en esborrar el compte, es desactiva i se n'esborren les dades
  personals (nom, correu, adreça, carnet, adreces i llista d'espera). Les
  comandes i els préstecs passats es conserven per a les biblioteques, sense
  dades personals.
- **CA5**: després d'esborrar el compte, la sessió es tanca i ja no es pot
  iniciar amb aquell correu i contrasenya.

## Entorn i precondicions generals

- Aplicació disponible en un entorn de proves amb la base de dades migrada.
- Backend, frontend i PostgreSQL disponibles. Per executar-los en local, seguir
  el README i `docker compose up -d --wait`.
- Comptes de prova amb dades sintètiques; no s'utilitzen dades personals reals.
- Endpoints:
  - `GET /api/auth/me/`: dades de l'usuari del token. Retorna `id`, `nom`,
    `correu` i `rol` i, per al rol `usuari`, també `adreca` i `num_carnet`.
  - `PATCH /api/auth/me/`: editar el nom, l'adreça i el carnet (US31-T1).
  - `POST /api/auth/contrasenya/`: canviar la contrasenya amb la sessió
    iniciada (US31-T2).
  - `POST /api/auth/me/esborrar/`: esborrar el compte amb la contrasenya
    (US31-T3).
  - `POST /api/auth/login/`: inici de sessió (`docs/api-auth.md`).
- Les regles de la contrasenya són les del registre (`docs/api-registre.md`): els
  validadors de Django configurats (llargada mínima, no massa semblant a les
  dades de l'usuari, no comuna i no només numèrica).
- El carnet té el format del registre: exactament 10 dígits.
- Un préstec és "en curs" mentre no s'ha tornat (no té data de devolució). Una
  comanda és "en curs" si està `rebuda`, `preparada` o `en_cami`.

## Dades de prova

| Dada | Valor |
|---|---|
| Usuari A | Usuari actiu, nom "Laia Vidal", carnet `1234567890`, dues adreces, un llibre a la llista d'espera, una comanda `lliurada` i un préstec ja tornat |
| Usuari B | Usuari actiu amb el carnet `0987654321` |
| Usuari C | Usuari actiu amb un préstec en curs |
| Usuari D | Usuari actiu amb una comanda `en_cami` |
| Biblioteca A | Biblioteca activa, on l'usuari A va fer la comanda |
| Repartidor R | Repartidor validat |
| Contrasenya | Cada compte té una contrasenya de prova coneguda, diferent de les dades del compte |

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US31-01 | Consultar el meu perfil | CA1 | Alta | Correcte | API i E2E |
| CP-US31-02 | Editar el nom i l'adreça | CA1 | Alta | Correcte | API i E2E |
| CP-US31-03 | Canviar el número de carnet | CA1 | Alta | Correcte | API |
| CP-US31-04 | Rebutjar un carnet repetit o mal format i camps buits | CA1 | Alta | Error | API i E2E |
| CP-US31-05 | No es pot canviar el correu ni el rol | CA1, dubte del PO | Mitjana | Error | API |
| CP-US31-06 | Canviar la contrasenya i iniciar sessió amb la nova | CA2 | Alta | Correcte | API i E2E |
| CP-US31-07 | Rebutjar la contrasenya actual incorrecta o una nova que no compleix les regles | CA2 | Alta | Error | API i E2E |
| CP-US31-08 | Esborrar el compte | CA3, CA4, CA5 | Alta | Correcte | API i E2E |
| CP-US31-09 | Les comandes i els préstecs passats es conserven sense dades personals | CA4 | Alta | Correcte | API |
| CP-US31-10 | No es pot esborrar amb préstecs o comandes en curs | CA3 | Alta | Error | API i E2E |
| CP-US31-11 | Rebutjar l'esborrat amb la contrasenya incorrecta | CA3 | Alta | Error | API i E2E |
| CP-US31-12 | Permisos per rol | CA1, CA2, CA3, dubte del PO | Alta | Error / permisos | API i E2E |
| CP-US31-13 | Peticions sense autenticació | T1, T2, T3 | Alta | Error | API |

## Casos de prova

### CP-US31-01 · Consultar el meu perfil

- **Criteri d'acceptació**: CA1.
- **Precondicions**: les generals.
- **Passos**:
  1. Iniciar sessió com a usuari A.
  2. Obrir "El meu perfil" des del menú de l'usuari.
- **Resultat esperat**:
  - La pàgina mostra el nom, el correu, l'adreça i el carnet de l'usuari A.
  - El correu es mostra però no es pot editar.
  - L'API retorna les mateixes dades i no retorna mai la contrasenya.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US31-02 · Editar el nom i l'adreça

- **Criteri d'acceptació**: CA1.
- **Passos**:
  1. Com a usuari A, canviar el nom per "Laia Vidal Puig" i l'adreça per
     "C/ Nou 3, Girona", i desar.
  2. Tornar a carregar la pàgina.
  3. Enviar només un dels camps (`PATCH` parcial).
- **Resultat esperat**:
  - La petició retorna `200 OK` amb les dades noves.
  - La pàgina mostra una confirmació i, en tornar-la a carregar, les dades noves.
  - El nom nou es veu a la capçalera.
  - Amb un `PATCH` parcial, els camps que no s'envien no canvien.
  - Les adreces de "Les meves adreces" no canvien: l'adreça del perfil és un
    camp a part.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US31-03 · Canviar el número de carnet

- **Criteri d'acceptació**: CA1.
- **Passos**: com a usuari A, canviar el carnet per `1111111111`. Tornar-lo a
  enviar amb el mateix valor que ja té.
- **Resultat esperat**:
  - La petició retorna `200 OK` amb el carnet nou.
  - Enviar el mateix carnet que ja té no és un error.
  - Un altre usuari ja no es pot registrar amb `1111111111`, i sí amb
    `1234567890`.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US31-04 · Rebutjar un carnet repetit o mal format i camps buits

- **Criteri d'acceptació**: CA1.
- **Passos**: com a usuari A, intentar desar:
  1. El carnet de l'usuari B (`0987654321`).
  2. Un carnet de 9 dígits i un amb lletres.
  3. El nom o l'adreça buits o només amb espais.
- **Resultat esperat**:
  - Totes les peticions retornen `400 Bad Request` amb l'error al camp, amb els
    mateixos missatges que el registre:
    - Carnet repetit: `Aquest usuari ja està registrat`.
    - Carnet mal format: `El format d'aquest carnet no és vàlid`.
    - Camp buit: `Aquest camp és obligatori.`
  - La pàgina mostra l'error al costat del camp i no canvia cap dada.
- **Tipus**: error.
- **Automatització**: pytest-django i Playwright.

### CP-US31-05 · No es pot canviar el correu ni el rol

- **Criteris d'acceptació**: CA1 i dubte del Product Owner sobre el correu.
- **Passos**: com a usuari A, enviar a `PATCH /api/auth/me/` els camps `correu`,
  `rol`, `id` i `is_active` amb valors diferents.
- **Resultat esperat**:
  - Aquests camps no es fan servir: el correu, el rol i l'estat del compte no
    canvien. La petició no es rebutja: aquests camps s'ignoren i, si porta
    altres camps vàlids, es desen i retorna `200 OK`.
  - L'usuari A continua iniciant sessió amb el mateix correu.
- **Tipus**: error.
- **Automatització**: pytest-django.

### CP-US31-06 · Canviar la contrasenya i iniciar sessió amb la nova

- **Criteri d'acceptació**: CA2.
- **Passos**:
  1. Com a usuari A, des de "El meu perfil", indicar la contrasenya actual i una
     de nova que compleixi les regles.
  2. Tancar la sessió i iniciar-la amb la contrasenya nova.
  3. Intentar iniciar sessió amb l'antiga.
  4. Repetir els passos 1 i 2 amb la biblioteca A i el repartidor R.
- **Resultat esperat**:
  - El canvi retorna `200 OK` amb `{"detail": "Has canviat la contrasenya."}`
    i la pàgina en mostra la confirmació.
  - Amb la contrasenya nova s'inicia sessió; amb l'antiga, `401` amb
    `El correu o la contrasenya no són correctes.`.
  - Els tres rols poden canviar la contrasenya.
  - La sessió oberta en fer el canvi continua funcionant: els tokens no tenen
    llista negra i valen fins que caduquen.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US31-07 · Rebutjar la contrasenya actual incorrecta o una nova que no compleix les regles

- **Criteri d'acceptació**: CA2.
- **Passos**: com a usuari A, intentar canviar la contrasenya:
  1. Amb una contrasenya actual incorrecta.
  2. Sense la contrasenya actual o sense la nova.
  3. Amb una nova massa curta, comuna, només numèrica o semblant al nom o al
     correu.
- **Resultat esperat**:
  - Totes les peticions retornen `400 Bad Request` amb l'error al camp
    corresponent. Una contrasenya actual incorrecta dona
    `{"contrasenya_actual": ["La contrasenya actual no és correcta."]}`, un camp
    absent o buit, `Aquest camp és obligatori.`, i les regles de la nova, els
    missatges dels validadors de Django, com al registre.
  - La contrasenya no canvia: l'usuari A continua iniciant sessió amb l'antiga.
  - Cap resposta no conté cap contrasenya.
- **Tipus**: error.
- **Automatització**: pytest-django i Playwright.

### CP-US31-08 · Esborrar el compte

- **Criteris d'acceptació**: CA3, CA4, CA5.
- **Precondicions**: l'usuari A no té préstecs ni comandes en curs.
- **Passos**:
  1. Com a usuari A, des de "El meu perfil", demanar esborrar el compte,
     confirmar-ho i indicar la contrasenya.
  2. Intentar fer servir el token que tenia (per exemple, `GET /api/auth/me/`).
  3. Intentar iniciar sessió amb el correu i la contrasenya de l'usuari A.
- **Resultat esperat**:
  - L'esborrat retorna `204 No Content`.
  - El frontend tanca la sessió i porta l'usuari a l'inici.
  - El token antic ja no serveix: `401` (`User is inactive`, codi
    `user_inactive`).
  - L'inici de sessió retorna `401` amb
    `El correu o la contrasenya no són correctes.`.
  - El compte queda desactivat i sense nom, correu, adreça ni carnet originals.
    Les seves adreces i les entrades de la llista d'espera s'han esborrat.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US31-09 · Les comandes i els préstecs passats es conserven sense dades personals

- **Criteri d'acceptació**: CA4.
- **Precondicions**: l'usuari A ha esborrat el compte (CP-US31-08).
- **Passos**:
  1. Com a biblioteca A, consultar la comanda `lliurada` i el préstec tornat de
     l'usuari A, també a l'admin.
  2. Registrar un compte nou amb el correu i el carnet que tenia l'usuari A.
- **Resultat esperat**:
  - La comanda i el préstec continuen existint, amb els llibres, les dates i la
    biblioteca.
  - Enlloc no surten el nom, el correu, l'adreça ni el carnet de l'usuari A
    L'usuari de les comandes es mostra com a `Compte esborrat`, i les comandes i
    les devolucions ja no tenen l'adreça de lliurament o de recollida.
  - El correu i el carnet queden lliures i el registre nou funciona.
- **Tipus**: correcte.
- **Automatització**: pytest-django.

### CP-US31-10 · No es pot esborrar amb préstecs o comandes en curs

- **Criteri d'acceptació**: CA3.
- **Passos**:
  1. Com a usuari C (préstec en curs), demanar esborrar el compte amb la
     contrasenya correcta.
  2. El mateix com a usuari D (comanda `en_cami`), i amb una comanda `rebuda` i
     una `preparada`.
  3. Com a usuari A amb comandes `lliurada` i `cancellada` i préstecs tornats.
- **Resultat esperat**:
  - En els passos 1 i 2, la petició retorna un error que explica el motiu
    (`409 Conflict`): `No pots esborrar el compte mentre tinguis llibres en
    préstec. Torna'ls primer.` o `No pots esborrar el compte mentre tinguis
    comandes en curs. Espera que t'arribin o cancel·la-les primer.`. El compte i
    totes les dades es queden
    igual i la sessió continua oberta.
  - La pàgina mostra el motiu.
  - En el pas 3, el compte es pot esborrar: les comandes acabades i els
    préstecs tornats no ho impedeixen.
- **Tipus**: error.
- **Automatització**: pytest-django i Playwright.

### CP-US31-11 · Rebutjar l'esborrat amb la contrasenya incorrecta

- **Criteri d'acceptació**: CA3.
- **Passos**: com a usuari A, demanar esborrar el compte amb una contrasenya
  incorrecta i sense contrasenya.
- **Resultat esperat**:
  - La petició retorna `400 Bad Request` amb
    `{"contrasenya": ["La contrasenya no és correcta."]}`, o amb
    `Aquest camp és obligatori.` si no n'hi ha.
  - El compte no s'esborra i la sessió continua oberta.
  - La pàgina mostra l'error.
- **Tipus**: error.
- **Automatització**: pytest-django i Playwright.

### CP-US31-12 · Permisos per rol

- **Criteris d'acceptació**: CA1, CA2, CA3 i dubte del Product Owner.
- **Passos**: com a biblioteca A i com a repartidor R:
  1. Obrir "El meu perfil".
  2. Cridar `PATCH /api/auth/me/` i l'endpoint d'esborrar el compte.
  3. Canviar la contrasenya.
- **Resultat esperat**:
  - Només poden canviar la contrasenya: la pàgina no ofereix editar les dades ni
    esborrar el compte. L'única excepció és la biblioteca, que també hi pot canviar la
    ubicació (`/api/auth/me/biblioteca/`, a `docs/api-compte.md`).
  - L'edició i l'esborrat retornen `403 Forbidden` amb
    `{"detail": "No té permisos per realitzar aquesta acció."}` i no canvien res.
  - El canvi de contrasenya funciona (CP-US31-06).
- **Tipus**: error / permisos.
- **Automatització**: pytest-django i Playwright.

### CP-US31-13 · Peticions sense autenticació

- **Origen**: US31-T1, T2, T3 i `docs/api-auth.md`.
- **Passos**: cridar l'edició, el canvi de contrasenya i l'esborrat sense
  capçalera `Authorization`, amb un token invàlid i amb un token caducat.
- **Resultat esperat**:
  - Totes retornen `401 Unauthorized` amb el format de `docs/api-auth.md`.
  - No es canvia ni s'esborra res.
  - Al frontend, "El meu perfil" només s'obre amb la sessió iniciada; sense,
    porta a iniciar sessió.
- **Tipus**: error.
- **Automatització**: pytest-django.

## Matriu de traçabilitat

| Criteri d'acceptació | Casos que el cobreixen | Cobertura |
|---|---|---|
| CA1: consultar i editar el perfil, carnet únic | CP-US31-01 a CP-US31-05, CP-US31-12 | Cobert a l'API, la pàgina pendent de la T6 |
| CA2: canviar la contrasenya, tots els rols | CP-US31-06, CP-US31-07, CP-US31-12 | Cobert a l'API, la pàgina pendent de la T6 |
| CA3: esborrar el compte amb la contrasenya, sense res en curs | CP-US31-08, CP-US31-10, CP-US31-11, CP-US31-12 | Cobert a l'API, la pàgina pendent de la T7 |
| CA4: dades personals esborrades i historial conservat | CP-US31-08, CP-US31-09 | Cobert |
| CA5: la sessió es tanca i no es pot tornar a entrar | CP-US31-08 | Cobert a l'API, el tancament de sessió del frontend pendent de la T7 |

Els casos de l'API els cobreixen `backend/usuaris/test_editar_perfil.py`
(US31-T1), `test_canvi_contrasenya.py` (US31-T2), `test_esborrar_compte.py`
(US31-T3) i `test_flux_compte.py` (US31-T4, flux complet i operacions alhora).
Els E2E seran els de la US31-T10.

## Decisions i abast

- El correu no es pot canviar: és l'identificador per iniciar sessió. Pendent
  del Product Owner (dubte de la issue de la US31).
- Les biblioteques i els repartidors només poden canviar la contrasenya des de
  l'aplicació; la resta de les seves dades i l'esborrat els gestiona
  l'administrador. Pendent del Product Owner.
- L'adreça del perfil és la que es va donar al registre, i és diferent de les
  adreces de lliurament de "Les meves adreces" (US13): editar-la no en canvia
  cap altra.
- Esborrar el compte l'anonimitza: no s'esborra el registre de l'usuari, perquè
  les comandes i els préstecs passats en depenen. El correu i el carnet queden
  lliures per a un registre nou.
- Una devolució programada però no rebuda vol dir que el préstec encara és en
  curs, i per tant impedeix esborrar el compte.
- El model d'usuari i l'autenticació són àrees sensibles (AGENTS.md): les
  tasques T1 a T3 han d'explicar el pla abans de fer canvis.
