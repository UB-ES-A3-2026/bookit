# Casos de prova: ruta del dia següent (US25)

Casos de prova de la US25, elaborats a partir dels criteris d'acceptació i del
contracte de [`api-repartidor.md`](./api-repartidor.md). Serveixen de base per
als tests E2E i la prova manual. La ruta de demà és només de consulta: les
parades no es poden completar ni marcar com a fallides fins que siguin la ruta
d'avui.

## Història i criteris d'acceptació

> **COM A** repartidor
> **VULL** veure la ruta del dia següent, que es calcula amb antelació
> **PER AIXÍ** organitzar-me abans que comenci la jornada.

- **CA1**: a la pantalla de la ruta es pot triar entre la ruta d'avui i la de
  demà.
- **CA2**: la ruta de demà mostra les parades en ordre, amb la mateixa
  informació que la d'avui.
- **CA3**: les parades de la ruta de demà no es poden marcar com a completades
  ni fallides.
- **CA4**: si demà no hi ha cap parada, es mostra un missatge informatiu.

La ruta de demà es consulta a
`GET /api/prestecs/repartidor/ruta-dema/`. Només hi retorna les parades del
repartidor autenticat per a la data local de demà. La resposta és una llista
ordenada amb el mateix format que la ruta d'avui; si no hi ha parades, retorna
`200 OK` i `[]`.

## Entorn i precondicions generals

- Frontend, backend i base de dades disponibles amb les migracions aplicades.
- Repartidor de prova actiu, amb perfil validat i sessió iniciada.
- La data de prova del backend és la data local del servidor; la ruta de demà
  correspon a aquesta data més un dia.
- Les dades de cada cas són sintètiques i aïllades.
- Per a proves de pantalla, simular les respostes de l'API; no cal dependre de
  dades ni serveis externs.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Repartidor | Repartidor de prova validat |
| Parada 1 | Recollida a `Biblioteca Central`, ordre 1 |
| Parada 2 | Lliurament a `C/ Major 1`, ordre 2, mateixa comanda |
| Parada 3 | Lliurament d'una altra comanda, ordre 3 |
| Dia de les parades | Demà segons la data local del servidor |
| Ruta buida | Cap parada per a demà; pot existir una ruta sense parades |

Cada cas parteix de l'estat indicat. Per provar que avui i demà no es barregen,
preparar parades diferents per a cadascun dels dos dies.

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US25-01 | Triar entre la ruta d'avui i la de demà | CA1 | Alta | Correcte | E2E |
| CP-US25-02 | Mostrar les parades de demà en ordre i amb les dades completes | CA2 | Alta | Correcte | API i E2E |
| CP-US25-03 | No barrejar les parades d'avui amb les de demà | CA2 / contracte | Alta | Límit | API |
| CP-US25-04 | Consultar la ruta sense permetre accions sobre les parades | CA3 | Alta | Límit | API i E2E |
| CP-US25-05 | Rebutjar completar una parada de demà | CA3 / contracte | Alta | Error | API |
| CP-US25-06 | Rebutjar marcar com a fallida una parada de demà | CA3 / contracte | Alta | Error | API |
| CP-US25-07 | Informar que demà no hi ha parades | CA4 | Alta | Sense parades | API i E2E |
| CP-US25-08 | Gestionar errors en carregar la ruta de demà | Contracte frontend | Mitjana | Error recuperable | E2E |
| CP-US25-09 | Restringir la consulta al repartidor autenticat i validat | Contracte API | Alta | Permisos | API |
| CP-US25-10 | Tornar a avui sense barrejar estats ni respostes pendents | CA1 / CA2 | Mitjana | Actualització | E2E |

## Casos

### CP-US25-01 · Triar entre la ruta d'avui i la de demà

- **Criteri d'acceptació**: CA1.
- **Precondicions**:
  - Les generals.
  - Hi ha parades per a avui i per a demà.
- **Passos**:
  1. Obrir la pantalla de la ruta.
  2. Comprovar que l'opció `Avui` està seleccionada inicialment.
  3. Seleccionar `Demà` i després tornar a seleccionar `Avui`.
- **Resultat esperat**:
  - El selector accessible `Dia de la ruta` mostra les opcions `Avui` i
    `Demà`.
  - Inicialment es mostra `La meva ruta d'avui` i només es demana l'endpoint
    de la ruta d'avui.
  - En seleccionar `Demà`, es demana
    `GET /api/prestecs/repartidor/ruta-dema/` i es mostra
    `La meva ruta de demà`.
  - L'opció seleccionada s'indica amb `aria-pressed="true"`.
- **Tipus**: correcte.
- **Automatització**: Playwright amb respostes simulades de les dues rutes.

### CP-US25-02 · Mostrar les parades de demà en ordre i amb les dades completes

- **Criteri d'acceptació**: CA2.
- **Precondicions**:
  - Les generals.
  - L'endpoint de demà retorna les tres parades de prova en ordre.
- **Passos**:
  1. Seleccionar `Demà`.
  2. Revisar la llista i el mapa de la ruta.
- **Resultat esperat**:
  - Les parades apareixen en l'ordre 1, 2 i 3; la recollida precedeix el
    lliurament de la mateixa comanda.
  - Es mostra el mateix tipus d'informació que a la ruta d'avui: tipus de
    parada, número de comanda, estat, lloc, llibres i mapa.
  - La recollida mostra `Biblioteca Central` i els lliuraments mostren
    `C/ Major 1`.
  - La llista s'anomena `Parades de la ruta de demà` i el mapa
    `Mapa amb les parades de la ruta de demà`.
  - Es mostra el resum corresponent, per exemple `3 parades`.
- **Tipus**: correcte.
- **Automatització**: pytest-django per a l'ordre i les dades de l'API;
  Playwright per a la presentació.

### CP-US25-03 · No barrejar les parades d'avui amb les de demà

- **Origen**: contracte de `GET /api/prestecs/repartidor/ruta-dema/`.
- **Precondicions**:
  - Les generals.
  - El repartidor té parades diferents per a avui i demà.
- **Passos**: consultar els endpoints de ruta d'avui i de demà amb el mateix
  repartidor.
- **Resultat esperat**:
  - Cada endpoint retorna només les parades de la seva data.
  - La ruta de demà no inclou parades d'avui, d'ahir ni de dates posteriors a
    demà.
  - La consulta repetida de demà conserva l'ordre de les parades mentre les
    dades no canviïn.
- **Tipus**: límit de dades.
- **Automatització**: pytest-django amb dates controlades.

### CP-US25-04 · Consultar la ruta sense permetre accions sobre les parades

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Les generals.
  - La ruta de demà conté almenys una parada pendent.
- **Passos**:
  1. Seleccionar `Demà`.
  2. Revisar els controls de les parades i la nota informativa.
- **Resultat esperat**:
  - Les parades i els seus estats es poden consultar, però no apareixen els
    botons `Completada` ni `Fallida`, ni el formulari de motiu.
  - Es mostra exactament la nota:
    `La ruta de demà és només per consultar: podràs marcar les parades demà. L'ordre encara pot canviar si s'assignen o es cancel·len comandes.`
  - Si una parada ja té un estat no pendent, es mostra el seu estat sense
    oferir accions.
- **Tipus**: límit de consulta.
- **Automatització**: Playwright.

### CP-US25-05 · Rebutjar completar una parada de demà

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Repartidor autenticat i validat.
  - Parada pendent assignada a la ruta de demà.
- **Passos**: enviar `POST /api/prestecs/repartidor/parades/<id>/completar/`
  amb l'identificador de la parada de demà.
- **Resultat esperat**:
  - L'API respon `409 Conflict` amb el detall exacte
    `Aquesta parada és d'una ruta d'un altre dia i encara no es pot marcar.`
  - La parada continua pendent i la comanda conserva l'estat anterior.
- **Tipus**: error / acció no permesa.
- **Automatització**: pytest-django.

### CP-US25-06 · Rebutjar marcar com a fallida una parada de demà

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Repartidor autenticat i validat.
  - Parada pendent assignada a la ruta de demà.
- **Passos**: enviar
  `POST /api/prestecs/repartidor/parades/<id>/fallida/` amb un motiu vàlid.
- **Resultat esperat**:
  - L'API respon `409 Conflict` amb el detall exacte
    `Aquesta parada és d'una ruta d'un altre dia i encara no es pot marcar.`
  - La parada continua pendent i la comanda conserva l'estat anterior.
- **Tipus**: error / acció no permesa.
- **Automatització**: pytest-django.

### CP-US25-07 · Informar que demà no hi ha parades

- **Criteri d'acceptació**: CA4.
- **Precondicions**:
  - Les generals.
  - L'endpoint de demà respon amb una llista buida.
- **Passos**: seleccionar `Demà` i esperar la resposta.
- **Resultat esperat**:
  - L'API respon `200 OK` amb `[]`.
  - La interfície mostra exactament `Demà no tens cap parada.`
  - No es mostren el mapa, el resum de parades ni la nota de ruta de només
    consulta.
  - No es mostra per error el missatge d'avui `Avui no tens cap parada.`
- **Tipus**: sense parades.
- **Automatització**: pytest-django i Playwright.

### CP-US25-08 · Gestionar errors en carregar la ruta de demà

- **Origen**: comportament de la interfície i contracte de la ruta.
- **Precondicions**:
  - Les generals.
  - La resposta simulada de la ruta de demà és una fallada de xarxa, un error
    5xx o un `409 Conflict` per dades inconsistents.
- **Passos**:
  1. Seleccionar `Demà`.
  2. Llegir l'alerta i, per a una fallada recuperable, seleccionar
     `Tornar-ho a provar`.
- **Resultat esperat**:
  - En una fallada de xarxa o 5xx, es mostra exactament
    `No s'ha pogut carregar la teva ruta. Torna-ho a provar més tard.`
  - En un `409 Conflict`, es mostra exactament
    `La teva ruta de demà té dades inconsistents. Avisa l'equip de bookit.`
  - `Tornar-ho a provar` torna a demanar la ruta de demà; no demana de nou la
    ruta d'avui.
  - Si la ruta respon `403 Forbidden`, la interfície torna a l'inici.
- **Tipus**: error recuperable / permisos.
- **Automatització**: Playwright amb errors HTTP i de xarxa simulats.

### CP-US25-09 · Restringir la consulta al repartidor autenticat i validat

- **Origen**: permisos del contracte de
  `GET /api/prestecs/repartidor/ruta-dema/`.
- **Precondicions**: token absent o invàlid, usuari d'un altre rol, o
  repartidor pendent, rebutjat o desactivat.
- **Passos**: consultar l'endpoint de demà amb cada condició.
- **Resultat esperat**:
  - Sense autenticació o amb token invàlid/caducat, respon `401 Unauthorized`.
  - Amb un usuari sense el rol de repartidor o un repartidor no validat,
    respon `403 Forbidden`.
  - Un repartidor no rep les parades d'un altre repartidor, encara que inclogui
    un identificador de repartidor com a paràmetre.
- **Tipus**: error / permisos i aïllament de dades.
- **Automatització**: pytest-django.

### CP-US25-10 · Tornar a avui sense barrejar estats ni respostes pendents

- **Criteris d'acceptació**: CA1 i CA2.
- **Precondicions**:
  - Les generals.
  - Les dues rutes tenen parades diferents, i una resposta de l'API d'avui es
    pot retardar mentre es canvia a demà.
- **Passos**:
  1. Obrir la ruta d'avui i seleccionar `Demà`.
  2. Tornar a seleccionar `Avui`.
  3. Repetir-ho amb una resposta d'avui que arribi després de seleccionar
     `Demà`.
- **Resultat esperat**:
  - En tornar a `Avui`, es mostren només les parades d'avui i les seves accions
    habituals.
  - Una resposta o error tardà de l'altre dia no substitueix ni esborra les
    dades del dia actualment seleccionat.
  - La nota de consulta exclusiva de demà no apareix quan es mostra avui.
- **Tipus**: canvi de dia / resposta asíncrona.
- **Automatització**: Playwright amb promeses controlades.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US25-01, CP-US25-10 |
| CA2 | CP-US25-02, CP-US25-03, CP-US25-10 |
| CA3 | CP-US25-04, CP-US25-05, CP-US25-06 |
| CA4 | CP-US25-07 |

## Fora d'abast

- Consultar rutes de dies diferents d'avui i demà.
- Validar manualment la funcionalitat a l'entorn desplegat.
- Modificar l'ordre calculat de les parades: la ruta es torna a calcular en
  consultar-la i pot canviar si s'assignen o es cancel·len comandes.
