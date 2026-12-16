# Casos de prova: pagament de l'enviament (US29)

Casos de prova de la US29, basats en els criteris d'acceptació i el contracte
de [`api-comandes.md`](./api-comandes.md). Els textos literals són els del
contracte i la interfície actual. Les proves automatitzades han d'utilitzar
Stripe en mode de prova o simular-ne la sessió i els avisos: mai no s'han de
fer cobraments reals ni desar claus al repositori.

## Història i criteris d'acceptació

> **COM A** usuari
> **VULL** pagar el cost d'enviament des de l'aplicació quan confirmo una
> comanda a domicili
> **PER AIXÍ** completar la comanda sense haver de pagar en el moment del
> lliurament.

- **CA1**: en confirmar una comanda a domicili, es demana el pagament del cost
  d'enviament abans de crear-la.
- **CA2**: la comanda només es crea si el pagament s'ha fet correctament.
- **CA3**: si el pagament falla o es cancel·la, la comanda no es crea i es
  mostra el motiu.
- **CA4**: les comandes de recollida a la biblioteca no demanen cap pagament.
- **CA5**: si l'usuari cancel·la una comanda pagada abans que surti, se li
  retorna l'import.

El pagament a domicili es fa amb Stripe Checkout en mode de prova. El backend
calcula l'import a partir de `COST_ENVIAMENT_DOMICILI`; el client no pot
indicar-lo. Les comandes de recollida són gratuïtes i no creen cap pagament.

## Entorn i precondicions generals

- Frontend, backend i base de dades disponibles amb les migracions aplicades.
- Usuari actiu autenticat, biblioteca activa i llibres sintètics amb estoc.
- Stripe configurat en mode de prova (`sk_test_...`) o client de Stripe fals;
  webhooks simulats amb el secret de prova.
- El cost de prova a les dades següents és de `2,50 €` per comanda a domicili
  i `0,00 €` per recollida.
- Les proves E2E poden simular les respostes de l'API i la redirecció a Stripe.
  No han d'enviar dades de targeta a bookit ni a serveis externs reals.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Usuari | Usuari actiu autenticat, propietari de la cistella i del pagament |
| Biblioteca | Biblioteca activa amb estoc |
| Llibres | Un o més llibres sintètics de la mateixa biblioteca |
| Cost a domicili | `2.50` EUR, calculat al backend |
| Cost de recollida | `0.00` EUR |
| Adreça de lliurament | Adreça de prova del perfil o una altra adreça vàlida |
| Sessió de Stripe | Sessió de prova amb resultat controlat: pagat, cancel·lat o fallit |

Cada cas parteix d'una cistella i d'un estat de pagament independents. No es
reutilitzen pagaments ni identificadors entre casos.

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US29-01 | Iniciar el pagament abans de crear una comanda a domicili | CA1 | Alta | Correcte | API i E2E |
| CP-US29-02 | Crear la comanda quan el pagament s'ha completat | CA1, CA2 | Alta | Correcte | API i E2E |
| CP-US29-03 | No crear una comanda si l'usuari cancel·la el pagament | CA3 | Alta | Cancel·lació | API i E2E |
| CP-US29-04 | No crear una comanda si el pagament és rebutjat | CA2, CA3 | Alta | Error | API i E2E |
| CP-US29-05 | Confirmar una recollida sense passar per Stripe | CA4 | Alta | Límit | API i E2E |
| CP-US29-06 | Retornar l'import en cancel·lar una comanda pagada abans que surti | CA5 | Alta | Devolució | API i E2E |
| CP-US29-07 | No retornar l'import d'una comanda que ja ha sortit | CA5 / contracte | Alta | Límit | API |
| CP-US29-08 | Retornar el pagament si s'esgota l'estoc abans de confirmar la comanda | CA2 / contracte | Alta | Error recuperable | API |
| CP-US29-09 | Mostrar l'error si no es pot iniciar el pagament | Contracte frontend | Mitjana | Error recuperable | API i E2E |

## Casos

### CP-US29-01 · Iniciar el pagament abans de crear una comanda a domicili

- **Criteri d'acceptació**: CA1.
- **Precondicions**:
  - Les generals.
  - La cistella conté llibres disponibles d'una sola biblioteca.
  - El tipus de lliurament seleccionat és domicili i hi ha una adreça vàlida.
- **Passos**:
  1. Obrir la cistella i confirmar la comanda a domicili.
  2. Revisar la petició a `POST /api/prestecs/pagaments/` i la resposta.
  3. Consultar les comandes de l'usuari abans que Stripe confirmi el cobrament.
- **Resultat esperat**:
  - El frontend demana el pagament i redirigeix a `url_pagament`.
  - L'API respon `201 Created` amb `estat: "pendent"`, `cost_enviament:
    "2.50"` i una `url_pagament` de Stripe de prova.
  - Encara no existeix cap comanda i no s'ha reservat cap exemplar.
  - El backend ignora qualsevol import enviat pel client i cobra el cost
    configurat.
- **Tipus**: correcte.
- **Automatització**: pytest-django per al càlcul del cost i la creació de la
  sessió; Playwright amb l'API simulada per comprovar el flux de pantalla.

### CP-US29-02 · Crear la comanda quan el pagament s'ha completat

- **Criteris d'acceptació**: CA1 i CA2.
- **Precondicions**:
  - Les generals.
  - El pagament és pendent i Stripe envia un avís signat de cobrament complet.
- **Passos**:
  1. Iniciar el pagament de la comanda a domicili.
  2. Simular o completar el cobrament al sandbox i lliurar
     `checkout.session.completed` al webhook.
  3. Tornar a `/pagament/correcte?pagament=<id>` i esperar la consulta de
     l'estat.
- **Resultat esperat**:
  - El pagament passa a `pagat` i es crea una sola comanda a domicili en estat
    `rebuda`.
  - La comanda queda associada al pagament, conté els llibres i l'adreça
    triats, i reserva els exemplars.
  - La interfície mostra `Pagament completat` i confirma que la comanda està
    registrada.
  - Si l'avís arriba després de la redirecció, el frontend torna a consultar
    l'estat mentre el pagament és `pendent`.
- **Tipus**: correcte.
- **Automatització**: pytest-django per al webhook i la persistència;
  Playwright amb respostes simulades per a la confirmació visual.

### CP-US29-03 · No crear una comanda si l'usuari cancel·la el pagament

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Les generals.
  - Hi ha un pagament pendent i l'usuari cancel·la o abandona Checkout fins
    que la sessió de Stripe caduca.
- **Passos**:
  1. Iniciar el pagament a domicili.
  2. Cancel·lar el Checkout o simular `checkout.session.expired`.
  3. Tornar a `/pagament/cancellat?pagament=<id>`.
- **Resultat esperat**:
  - El pagament passa a `cancellat`; no es crea cap comanda, no es reserva
    estoc ni s'emet cap devolució.
  - L'API de consulta retorna el motiu exacte
    `El pagament no s'ha completat a temps i s'ha cancel·lat.`
  - La interfície mostra `Pagament cancel·lat`, el motiu i el botó
    `Tornar-ho a provar`.
  - Tornar enrere o tancar Checkout sense avisar el backend manté el pagament
    pendent fins que la sessió caduca.
- **Tipus**: cancel·lació.
- **Automatització**: pytest-django amb webhook simulat; Playwright amb l'estat
  de pagament simulat.

### CP-US29-04 · No crear una comanda si el pagament és rebutjat

- **Criteris d'acceptació**: CA2 i CA3.
- **Precondicions**:
  - Les generals.
  - El pagament és pendent i Stripe envia
    `checkout.session.async_payment_failed`.
- **Passos**:
  1. Iniciar el pagament.
  2. Simular el rebuig del pagament.
  3. Consultar l'estat i tornar a la pàgina de resultat.
- **Resultat esperat**:
  - El pagament passa a `fallit`, no es crea cap comanda i l'estoc es manté.
  - L'API retorna el motiu exacte `El pagament no s'ha pogut fer.`
  - La interfície mostra `Pagament fallit` i el motiu retornat pel servidor.
- **Tipus**: error.
- **Automatització**: pytest-django amb webhook simulat; Playwright amb la
  resposta de consulta simulada.

### CP-US29-05 · Confirmar una recollida sense passar per Stripe

- **Criteri d'acceptació**: CA4.
- **Precondicions**:
  - Les generals.
  - La cistella conté llibres amb estoc i el tipus de lliurament seleccionat
    és recollida a la biblioteca.
- **Passos**:
  1. Seleccionar `Recollida a la biblioteca`.
  2. Confirmar la comanda i revisar les peticions emeses.
- **Resultat esperat**:
  - La interfície mostra un cost de `0,00 €` i no demana adreça.
  - S'envia `POST /api/prestecs/comandes/` amb
    `tipus_lliurament: "recollida"` i `adreca_lliurament: ""`.
  - La comanda es crea sense cap petició a `POST /api/prestecs/pagaments/`;
    no s'inicia cap sessió de Stripe ni es crea cap registre de pagament.
- **Tipus**: límit.
- **Automatització**: pytest-django i Playwright amb comprovació de les
  peticions de xarxa.

### CP-US29-06 · Retornar l'import en cancel·lar una comanda pagada abans que surti

- **Criteri d'acceptació**: CA5.
- **Precondicions**:
  - Les generals.
  - El pagament s'ha completat i la comanda és `rebuda` o `preparada`.
- **Passos**:
  1. Cancel·lar la comanda des de `POST /api/prestecs/comandes/<id>/cancellar/`.
  2. Consultar la comanda i el pagament.
- **Resultat esperat**:
  - L'API respon `200 OK`, la comanda passa a `cancellada` i es retornen els
    exemplars a l'estoc.
  - Stripe rep una única sol·licitud de devolució; el pagament passa a
    `retornat`.
  - L'API de consulta retorna el motiu exacte
    `Has cancel·lat la comanda i se t'ha retornat l'import de l'enviament.`
- **Tipus**: devolució.
- **Automatització**: pytest-django amb Stripe fals.

### CP-US29-07 · No retornar l'import d'una comanda que ja ha sortit

- **Origen**: contracte de cancel·lació de comandes.
- **Precondicions**:
  - Les generals.
  - La comanda pagada ja és `en_cami`.
- **Passos**: intentar cancel·lar-la amb
  `POST /api/prestecs/comandes/<id>/cancellar/`.
- **Resultat esperat**:
  - L'API respon `409 Conflict` amb el detall exacte
    `Aquesta comanda ja ha sortit i no es pot cancel·lar`.
  - La comanda i el pagament es mantenen sense canvis; Stripe no rep cap
    sol·licitud de devolució.
- **Tipus**: límit.
- **Automatització**: pytest-django.

### CP-US29-08 · Retornar el pagament si s'esgota l'estoc abans de confirmar la comanda

- **Origen**: contracte del webhook de pagament.
- **Precondicions**:
  - Dos usuaris inicien el pagament de l'últim exemplar disponible.
  - El primer cobrament reserva l'exemplar abans que es confirmi el segon.
- **Passos**:
  1. Completar el pagament del primer usuari.
  2. Completar el pagament del segon usuari.
  3. Consultar el segon pagament i la llista de comandes.
- **Resultat esperat**:
  - No es crea una comanda per al segon usuari i el pagament queda `fallit`.
  - Stripe rep la devolució del segon cobrament.
  - L'API retorna el motiu exacte
    `Mentre pagaves s'han esgotat alguns dels llibres. No s'ha creat la comanda i se't retornarà l'import.`
- **Tipus**: error recuperable / concurrència d'estoc.
- **Automatització**: pytest-django amb Stripe fals.

### CP-US29-09 · Mostrar l'error si no es pot iniciar el pagament

- **Origen**: contracte de `POST /api/prestecs/pagaments/` i comportament del
  frontend.
- **Precondicions**:
  - Les generals.
  - Stripe no està configurat amb una clau de prova vàlida o el servei no
    respon.
- **Passos**:
  1. Confirmar una comanda a domicili.
  2. Simular `503 Service Unavailable` a l'API d'inici del pagament.
- **Resultat esperat**:
  - L'API retorna el detall exacte
    `Ara mateix no es pot pagar. Torna-ho a provar d'aquí a una estona.`
  - El frontend mostra
    `No s'ha pogut confirmar la comanda. Torna-ho a provar.`
  - No s'obre Stripe ni es crea una comanda.
- **Tipus**: error recuperable.
- **Automatització**: pytest-django i Playwright amb resposta de servidor
  simulada.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US29-01, CP-US29-02 |
| CA2 | CP-US29-01, CP-US29-02, CP-US29-04, CP-US29-08 |
| CA3 | CP-US29-03, CP-US29-04 |
| CA4 | CP-US29-05 |
| CA5 | CP-US29-06, CP-US29-07 |

## Fora d'abast

- Cobraments o devolucions reals; les proves només poden utilitzar el sandbox
  o un client fals de Stripe.
- Provar la infraestructura de Stripe, les claus o els secrets reals del
  webhook. El webhook s'ha de provar amb credencials locals sintètiques.
- Lliurar una comanda recollida a la biblioteca; aquest flux no té pagament.
