# Casos de prova: recuperació de la contrasenya (US26)

Casos de prova de la US26, elaborats a partir dels criteris d'acceptació i del
contracte d'autenticació de [`api-auth.md`](./api-auth.md). Cobreixen la petició
de l'enllaç, el restabliment de la contrasenya, les validacions i els errors.
Les proves automatitzades han d'utilitzar correu en memòria i tokens de prova:
no s'envien correus reals ni s'utilitzen credencials de producció.

## Història i criteris d'acceptació

> **COM A** usuari registrat
> **VULL** crear una contrasenya nova si he oblidat la meva
> **PER AIXÍ** tornar a accedir al meu compte.

- **CA1**: a la caixa d'inici de sessió hi ha l'enllaç `He oblidat la
  contrasenya`.
- **CA2**: en escriure el correu, s'hi envia un enllaç per crear una
  contrasenya nova.
- **CA3**: l'enllaç caduca i només es pot fer servir una vegada.
- **CA4**: la contrasenya nova compleix les mateixes regles que la del
  registre.
- **CA5**: el missatge de confirmació és el mateix tant si el correu té compte
  com si no, per no revelar quins correus estan registrats.

La petició d'enllaç es fa a `POST /api/auth/contrasenya/oblidada/` i el canvi
de contrasenya a `POST /api/auth/contrasenya/restablir/<uidb64>/<token>/`.
Tots dos endpoints són públics. El token caduca segons
`PASSWORD_RESET_TIMEOUT` (86.400 segons per defecte); després d'un canvi
correcte queda invalidat.

## Entorn i precondicions generals

- Frontend, backend i base de dades disponibles amb les migracions aplicades.
- Per als casos de correu, configuració de correu en memòria o una bústia de
  prova controlada.
- Comptes sintètics actius, inactius i adreces que no corresponen a cap compte.
- Per als casos del token, generar un enllaç vàlid i tokens invàlids o caducats
  de manera controlada.
- No fer servir contrasenyes reals ni publicar els tokens generats a logs o
  informes.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Compte actiu | `anna@example.com` |
| Compte inactiu | `inactiu@example.com` |
| Correu inexistent | `inexistent@example.com` |
| Correu mal format | `correu-invalid` |
| Contrasenya vàlida de prova | Una contrasenya de prova que superi les regles del registre |
| Contrasenya massa curta | `curta1` |
| Contrasenya massa comuna | `password123` |
| Enllaç | URL de `FRONTEND_URL` amb `/canviar-contrasenya/<uidb64>/<token>` |

Cada cas parteix de l'estat indicat i fa servir un token propi, excepte quan el
cas comprova expressament que el token només es pot fer servir una vegada.

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US26-01 | Obrir el formulari de recuperació des de l'inici de sessió | CA1 | Alta | Correcte | E2E |
| CP-US26-02 | Enviar l'enllaç a un compte actiu | CA2, CA5 | Alta | Correcte | API i E2E |
| CP-US26-03 | No revelar si un correu té compte | CA5 | Alta | Seguretat / privacitat | API |
| CP-US26-04 | Normalitzar el correu abans de cercar el compte | Contracte API | Mitjana | Correcte | API |
| CP-US26-05 | Rebutjar correus absents, buits o invàlids | CA2 | Alta | Error de validació | API i E2E |
| CP-US26-06 | Gestionar una fallada en demanar l'enllaç | Contracte frontend | Mitjana | Error recuperable | E2E |
| CP-US26-07 | Canviar la contrasenya i iniciar sessió amb la nova | CA2, CA4 | Alta | Correcte | API i E2E |
| CP-US26-08 | Validar els camps i la confirmació de la contrasenya | CA4 | Alta | Error de formulari | E2E |
| CP-US26-09 | Rebutjar contrasenyes que no compleixen les regles | CA4 | Alta | Error de validació | API i E2E |
| CP-US26-10 | Rebutjar enllaços invàlids, caducats o ja utilitzats | CA3 | Alta | Error | API i E2E |
| CP-US26-11 | No canviar la contrasenya si l'enllaç no identifica el compte | CA3 | Alta | Error | API |
| CP-US26-12 | Gestionar una fallada en desar la contrasenya nova | Contracte frontend | Mitjana | Error recuperable | E2E |

## Casos

### CP-US26-01 · Obrir el formulari de recuperació des de l'inici de sessió

- **Criteri d'acceptació**: CA1.
- **Precondicions**: la pantalla d'inici de sessió està disponible.
- **Passos**:
  1. Obrir la caixa d'inici de sessió.
  2. Activar `He oblidat la contrasenya`.
- **Resultat esperat**:
  - Es mostra el formulari de recuperació amb el camp de correu.
  - No es demana la contrasenya actual per demanar l'enllaç.
- **Tipus**: correcte.
- **Automatització**: Playwright.

### CP-US26-02 · Enviar l'enllaç a un compte actiu

- **Criteri d'acceptació**: CA2 i CA5.
- **Precondicions**:
  - Hi ha un compte actiu per al correu de prova.
  - El correu de sortida està configurat en memòria.
- **Passos**:
  1. Demanar recuperar la contrasenya del compte actiu.
  2. Revisar la resposta i la bústia de prova.
  3. Obrir l'enllaç rebut.
- **Resultat esperat**:
  - L'API respon `200 OK` amb exactament:
    `{"detail": "Si el compte existeix i està actiu, rebràs un correu amb les instruccions per canviar la contrasenya."}`
  - Es lliura un correu al compte actiu amb l'assumpte exacte
    `Canvi de contrasenya del teu compte`.
  - El cos inclou l'enllaç a
    `/canviar-contrasenya/<uidb64>/<token>`; el token no apareix a la resposta
    HTTP.
  - En obrir l'enllaç vàlid, es mostra `Crear una contrasenya nova`.
- **Tipus**: correcte.
- **Automatització**: pytest-django amb backend de correu en memòria; Playwright
  amb l'enllaç de prova.

### CP-US26-03 · No revelar si un correu té compte

- **Criteri d'acceptació**: CA5.
- **Precondicions**:
  - Un compte actiu, un correu inexistent i un compte inactiu.
  - Bústia de correu en memòria.
- **Passos**: demanar recuperar la contrasenya amb cadascun dels tres correus.
- **Resultat esperat**:
  - Els tres casos responen `200 OK` amb exactament el mateix detall:
    `Si el compte existeix i està actiu, rebràs un correu amb les instruccions per canviar la contrasenya.`
  - Només el compte actiu rep un correu.
  - La resposta no indica si el compte existeix, està inactiu ni si s'ha enviat
    un correu.
- **Tipus**: privacitat / protecció contra enumeració de comptes.
- **Automatització**: pytest-django, comparant codi, cos de resposta i
  contingut de la bústia.

### CP-US26-04 · Normalitzar el correu abans de cercar el compte

- **Origen**: contracte de `POST /api/auth/contrasenya/oblidada/`.
- **Precondicions**: hi ha un compte actiu amb el correu `anna@example.com`.
- **Passos**: demanar l'enllaç amb `"  ANNA@EXAMPLE.COM  "`.
- **Resultat esperat**:
  - El correu s'elimina els espais del voltant i es converteix a minúscules
    abans de cercar el compte.
  - L'API respon amb el missatge genèric de CP-US26-02 i s'envia un únic
    correu a `anna@example.com`.
- **Tipus**: correcte / normalització.
- **Automatització**: pytest-django.

### CP-US26-05 · Rebutjar correus absents, buits o invàlids

- **Criteri d'acceptació**: CA2.
- **Precondicions**: cap compte ni configuració de correu especial.
- **Passos**: enviar el formulari sense correu, amb el camp buit i amb
  `correu-invalid`.
- **Resultat esperat**:
  - El formulari no envia la petició si el camp és buit i mostra exactament
    `Aquest camp és obligatori.`
  - Per a un correu invàlid, el formulari no envia la petició i mostra
    exactament `Introduïu una adreça de correu electrònic vàlida.`
  - Si l'API rep un camp absent, buit o invàlid, respon `400 Bad Request` amb
    l'error agrupat al camp `correu`; per al format invàlid, el detall és
    `Introduïu una adreça de correu electrònic vàlida.`
  - No s'envia cap correu.
- **Tipus**: error de validació.
- **Automatització**: pytest-django i Playwright.

### CP-US26-06 · Gestionar una fallada en demanar l'enllaç

- **Origen**: comportament de la interfície davant d'un error de xarxa o del
  servidor.
- **Precondicions**: la petició a l'endpoint de recuperació falla per xarxa o
  retorna un error no recuperable automàticament.
- **Passos**: demanar l'enllaç i observar el formulari.
- **Resultat esperat**:
  - Es mostra exactament
    `No s'ha pogut enviar la sol·licitud. Torna-ho a provar més tard.`
  - La interfície no mostra una confirmació d'èxit ni revela si el correu té
    compte.
  - Es pot tornar a enviar la sol·licitud després de corregir o restablir la
    connexió.
- **Tipus**: error recuperable.
- **Automatització**: Playwright amb fallada de xarxa simulada.

### CP-US26-07 · Canviar la contrasenya i iniciar sessió amb la nova

- **Criteris d'acceptació**: CA2 i CA4.
- **Precondicions**:
  - Compte actiu amb contrasenya coneguda de prova.
  - Enllaç vàlid, no caducat ni utilitzat.
- **Passos**:
  1. Obrir l'enllaç.
  2. Escriure una contrasenya vàlida i repetir-la al camp de confirmació.
  3. Enviar el formulari.
  4. Iniciar sessió amb el correu del compte i la contrasenya nova.
- **Resultat esperat**:
  - L'API de restabliment respon `200 OK` amb exactament
    `{"detail": "La contrasenya s'ha canviat correctament."}`
  - La interfície mostra `La contrasenya s'ha canviat correctament.` i el
    botó `Iniciar sessió`.
  - La contrasenya antiga deixa de funcionar i la nova permet iniciar sessió.
- **Tipus**: correcte.
- **Automatització**: pytest-django i Playwright.

### CP-US26-08 · Validar els camps i la confirmació de la contrasenya

- **Criteri d'acceptació**: CA4.
- **Precondicions**: pàgina oberta amb un enllaç de prova vàlid.
- **Passos**:
  1. Enviar el formulari amb els dos camps buits.
  2. Escriure una contrasenya nova i deixar buida la confirmació.
  3. Escriure dues contrasenyes diferents i enviar el formulari.
- **Resultat esperat**:
  - Per cada camp buit, es mostra exactament `Aquest camp és obligatori.`
  - Si els valors no coincideixen, el camp de confirmació mostra exactament
    `Les contrasenyes no coincideixen.`
  - En tots aquests casos no s'envia cap petició de restabliment.
- **Tipus**: error de formulari.
- **Automatització**: Playwright.

### CP-US26-09 · Rebutjar contrasenyes que no compleixen les regles

- **Criteri d'acceptació**: CA4.
- **Precondicions**: enllaç vàlid i contrasenya actual coneguda.
- **Passos**: provar una contrasenya massa curta, una de comuna i una de massa
  similar a les dades del compte.
- **Resultat esperat**:
  - L'API respon `400 Bad Request` i agrupa l'error al camp `contrasenya`.
  - Per a `curta1`, mostra exactament
    `Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters.`
  - Per a `password123`, mostra exactament
    `Aquesta contrasenya és massa comuna.`
  - El frontend mostra els errors al costat del camp de contrasenya.
  - La contrasenya existent no canvia; si el token encara és vàlid, es pot
    tornar a provar amb una contrasenya vàlida.
- **Tipus**: error de validació.
- **Automatització**: pytest-django i Playwright.

### CP-US26-10 · Rebutjar enllaços invàlids, caducats o ja utilitzats

- **Criteri d'acceptació**: CA3.
- **Precondicions**: preparar un token manipulat, caducat i un token vàlid que
  ja s'hagi utilitzat correctament.
- **Passos**: intentar desar una contrasenya amb cada enllaç.
- **Resultat esperat**:
  - Cada petició respon `400 Bad Request` amb exactament
    `{"detail": "L'enllaç per canviar la contrasenya no és vàlid o ha caducat."}`
  - El frontend mostra el mateix detall a l'alerta del formulari.
  - No es canvia la contrasenya del compte.
- **Tipus**: error / token invàlid o caducat.
- **Automatització**: pytest-django amb `PASSWORD_RESET_TIMEOUT` controlat i
  Playwright amb resposta simulada.

### CP-US26-11 · No canviar la contrasenya si l'enllaç no identifica el compte

- **Criteri d'acceptació**: CA3.
- **Precondicions**: compte actiu amb contrasenya coneguda i URL amb UID mal
  format, inexistent o manipulat per correspondre a un altre compte.
- **Passos**: enviar una contrasenya vàlida a l'endpoint de restabliment.
- **Resultat esperat**:
  - L'API respon `400 Bad Request` amb el mateix detall exacte de CP-US26-10.
  - No es modifica la contrasenya de cap dels comptes.
- **Tipus**: error / integritat del compte.
- **Automatització**: pytest-django.

### CP-US26-12 · Gestionar una fallada en desar la contrasenya nova

- **Origen**: comportament de la interfície davant d'un error de xarxa o del
  servidor.
- **Precondicions**: pàgina oberta amb token de prova i petició de canvi de
  contrasenya simulada com a fallida.
- **Passos**: escriure dues contrasenyes vàlides iguals i enviar el formulari.
- **Resultat esperat**:
  - Es mostra exactament
    `No s'ha pogut canviar la contrasenya. Torna-ho a provar més tard.`
  - No es mostra la confirmació d'èxit.
  - El botó torna a estar disponible quan acaba la petició fallida i es pot
    tornar a provar.
- **Tipus**: error recuperable.
- **Automatització**: Playwright amb error de xarxa simulat.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US26-01 |
| CA2 | CP-US26-02, CP-US26-05, CP-US26-07 |
| CA3 | CP-US26-10, CP-US26-11 |
| CA4 | CP-US26-07, CP-US26-08, CP-US26-09 |
| CA5 | CP-US26-02, CP-US26-03 |

## Fora d'abast

- Canviar el temps de validesa del token, que es configura amb
  `PASSWORD_RESET_TIMEOUT`; els casos de caducitat el controlen a l'entorn de
  proves.
- Lliurar correus a proveïdors externs o utilitzar bústies reals.
- Mostrar si el correu existeix o si s'ha enviat efectivament un missatge.
