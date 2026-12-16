# Casos de prova: recorregut pels carrers de la ruta (US23)

Casos de prova de la US23, elaborats a partir dels criteris d'acceptació i del
contracte de [`api-repartidor.md`](./api-repartidor.md). Serveixen de base per
als tests E2E (US23-T8) i la prova manual (US23-T9). El backend actual fa servir
OpenRouteService (ORS) per calcular la geometria, la distància i la durada; la
clau es configura només al backend. Qualsevol canvi d'aquest document passa
per pull request.

## Història i criteris d'acceptació

> **COM A** repartidor
> **VULL** veure al mapa el recorregut real pels carrers entre les parades de
> la meva ruta
> **PER AIXÍ** saber per on he d'anar d'una parada a la següent.

- **CA1**: el mapa dibuixa el recorregut pels carrers entre les parades, no una
  línia recta.
- **CA2**: el recorregut segueix l'ordre de les parades de la ruta del dia.
- **CA3**: es mostren la distància total i el temps estimat del recorregut.
- **CA4**: si no es pot calcular el recorregut, el mapa continua mostrant les
  parades i un avís.

El client consulta la ruta d'avui i, si conté parades, demana
`GET /api/prestecs/repartidor/ruta-avui/recorregut/`. El servei només té perfil
ORS aprovat per a bicicleta (`cycling-regular`) i cotxe (`driving-car`); no hi
ha perfil ORS aprovat per a moto, de manera que en aquest cas s'espera el flux
de fallback de CA4. Les proves han de simular ORS o l'endpoint del recorregut:
no han de dependre d'una clau real, de la xarxa externa ni de peticions reals
al proveïdor. La manca d'un perfil de moto és una limitació pendent d'acord
amb el Product Owner: el fallback es pot verificar, però no s'ha de considerar
que CA2 quedi satisfet per a motos fins que s'aprovi un perfil adequat.

## Entorn i precondicions generals

- Frontend, backend i base de dades disponibles amb les migracions aplicades.
- Repartidor de prova actiu, amb perfil validat i sessió iniciada.
- La ruta de prova correspon al dia local actual i al repartidor autenticat.
- La ruta té almenys dues parades amb coordenades vàlides, tret que el cas
  indiqui el contrari.
- La ruta i les seves parades es preparen de manera aïllada per a cada cas;
  les dades són sintètiques.
- Per a proves de pantalla, simular les respostes de l'API de ruta i del
  recorregut. No cal configurar una clau d'ORS real.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Repartidor | Repartidor de prova validat amb vehicle bicicleta o cotxe |
| Parada 1 | Recollida a `Biblioteca Central`, ordre 1, coordenades 41.386016, 2.169408 |
| Parada 2 | Lliurament a `C/ Major 1`, ordre 2, coordenades 41.403629, 2.174355 |
| Geometria | Línia de punts `[longitud, latitud]` amb almenys un punt intermedi pels carrers |
| Distància i durada | `2400` metres i `600` segons |
| Ruta sense recorregut | Dues parades amb coordenades i recorregut inexistent, nul o no calculable |

Cada cas parteix de l'estat de prova indicat. Els valors de la geometria
simulada han de permetre distingir el traçat de carrers d'una línia recta entre
les parades.

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US23-01 | Dibuixar el recorregut pels carrers al mapa | CA1 | Alta | Correcte | E2E |
| CP-US23-02 | Respectar l'ordre de les parades de la ruta | CA2 | Alta | Correcte | E2E |
| CP-US23-03 | Mostrar la distància i el temps estimat | CA3 | Alta | Correcte | E2E |
| CP-US23-04 | Mantenir les parades i mostrar un avís si no hi ha recorregut | CA4 | Alta | Error recuperable | E2E |
| CP-US23-05 | Mantenir les parades i mostrar un avís si falla la petició | CA4 | Alta | Error recuperable | E2E |
| CP-US23-06 | Recalcular el recorregut després de completar una parada | CA1, CA2, CA3 | Mitjana | Correcte | E2E |
| CP-US23-07 | No demanar el recorregut si no hi ha ruta avui | Contracte T4 | Mitjana | Sense parades | E2E |
| CP-US23-08 | Retornar recorregut buit si el servei no pot calcular-lo | Contracte T4 | Alta | Error recuperable | API |
| CP-US23-09 | Rebutjar l'accés al recorregut sense un repartidor validat | Contracte T4 | Alta | Error | API |
| CP-US23-10 | Gestionar una moto sense perfil ORS aprovat | CA2, CA4 | Alta | Limitació pendent | API i E2E |

## Casos

### CP-US23-01 · Dibuixar el recorregut pels carrers al mapa

- **Criteri d'acceptació**: CA1.
- **Precondicions**:
  - Les generals.
  - L'API de ruta retorna les parades de prova en ordre.
  - L'API del recorregut retorna una geometria vàlida amb punts intermedis.
- **Passos**:
  1. Iniciar sessió com a repartidor i obrir la ruta d'avui.
  2. Esperar que es carreguin les parades i el recorregut.
  3. Comparar la línia dibuixada amb la geometria retornada.
- **Resultat esperat**:
  - El mapa mostra els marcadors de les dues parades i una línia que segueix
    els punts de la geometria del recorregut pels carrers.
  - La línia inclou els punts intermedis retornats; no es dibuixa una línia
    recta que uneixi només els marcadors.
  - No es mostra l'avís de recorregut no disponible.
- **Tipus**: correcte.
- **Automatització**: Playwright, amb respostes simulades per als dos
  endpoints.

### CP-US23-02 · Respectar l'ordre de les parades de la ruta

- **Criteri d'acceptació**: CA2.
- **Precondicions**:
  - Les generals.
  - La resposta de la ruta conté recollida abans de lliurament per a la mateixa
    comanda i el recorregut inclou els seus punts en aquest ordre.
- **Passos**:
  1. Obrir la ruta d'avui.
  2. Revisar l'ordre de la llista, la numeració dels marcadors i la seqüència
     de punts de la geometria.
- **Resultat esperat**:
  - La recollida es mostra com a parada 1 i el lliurament com a parada 2.
  - El traçat segueix l'ordre establert per les parades de la ruta; no s'inverteix
    l'origen i el destí.
  - Les coordenades del recorregut s'interpreten en l'ordre API
    `[longitud, latitud]` i es mostren al lloc correcte al mapa.
- **Tipus**: correcte.
- **Automatització**: Playwright amb coordenades diferents i dades d'API
  controlades.

### CP-US23-03 · Mostrar la distància i el temps estimat

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - Les generals.
  - L'API retorna la geometria de prova, `distancia_m: 2400` i
    `durada_s: 600`.
- **Passos**: obrir la ruta d'avui i esperar que el resum del recorregut aparegui.
- **Resultat esperat**:
  - Es mostra exactament `Distància: 2,4 km`.
  - Es mostra exactament `Temps estimat: 10 min`.
  - La distància i el temps corresponen a la resposta del recorregut, no a una
    estimació calculada a partir de la línia recta entre parades.
- **Tipus**: correcte.
- **Automatització**: Playwright.

### CP-US23-04 · Mantenir les parades i mostrar un avís si no hi ha recorregut

- **Criteri d'acceptació**: CA4.
- **Precondicions**:
  - Les generals.
  - Hi ha almenys dues parades amb coordenades vàlides.
  - L'endpoint respon `200 OK` amb `geometria`, `distancia_m` i `durada_s` a
    `null`.
- **Passos**:
  1. Obrir la ruta d'avui.
  2. Esperar la resposta sense recorregut.
- **Resultat esperat**:
  - Els marcadors i la llista de parades continuen visibles, numerats en l'ordre
    de la ruta.
  - No es dibuixa cap línia recta com si fos un recorregut pels carrers.
  - No es mostra el resum de distància ni de temps.
  - Es mostra exactament l'avís:
    `No s'ha pogut calcular el recorregut pels carrers. Les parades surten al mapa numerades en l'ordre de la ruta.`
- **Tipus**: error recuperable / límit del servei.
- **Automatització**: Playwright, simulant una resposta nul·la.

### CP-US23-05 · Mantenir les parades i mostrar un avís si falla la petició

- **Criteri d'acceptació**: CA4.
- **Precondicions**:
  - Les generals.
  - La ruta s'ha carregat amb dues o més parades.
  - La petició de recorregut falla per xarxa, timeout, resposta 5xx o error
    409 de dades incoherents.
- **Passos**:
  1. Obrir la ruta d'avui amb la petició de recorregut simulada com a fallida.
  2. Revisar la llista i el mapa.
- **Resultat esperat**:
  - La pàgina de ruta no redirigeix ni mostra un error general de càrrega de
    la ruta.
  - La llista i els marcadors de les parades continuen visibles en l'ordre
    correcte.
  - No es dibuixa una línia recta ni un traçat invàlid.
  - Es mostra exactament l'avís de CP-US23-04.
- **Tipus**: error recuperable.
- **Automatització**: Playwright, simulant errors de xarxa i respostes HTTP.

### CP-US23-06 · Recalcular el recorregut després de completar una parada

- **Criteris d'acceptació**: CA1, CA2 i CA3.
- **Precondicions**:
  - Les generals.
  - La ruta i el primer recorregut s'han carregat.
  - Completar la parada canvia la resposta de la ruta o el recorregut.
- **Passos**:
  1. Completar una parada pendent.
  2. Esperar que es torni a carregar la ruta i el seu recorregut.
- **Resultat esperat**:
  - Es torna a consultar el recorregut per a l'estat actualitzat de la ruta.
  - El mapa i el resum mostren la nova geometria, distància i durada.
  - Una resposta antiga que arribi després de la nova no substitueix les dades
    més recents.
- **Tipus**: correcte / actualització.
- **Automatització**: Playwright.

### CP-US23-07 · No demanar el recorregut si no hi ha ruta avui

- **Origen**: comportament acordat al contracte de la ruta d'avui.
- **Precondicions**:
  - Les generals.
  - L'endpoint de ruta d'avui respon amb una llista buida.
- **Passos**: obrir la ruta d'avui i esperar que es carregui.
- **Resultat esperat**:
  - No es demana l'endpoint del recorregut.
  - La pantalla conserva el comportament informatiu existent per a una ruta
    sense parades; no mostra una línia, un resum ni un avís de fallada del
    servei de recorregut.
- **Tipus**: límit / sense parades.
- **Automatització**: Playwright.

### CP-US23-08 · Retornar recorregut buit si el servei no pot calcular-lo

- **Origen**: contracte de
  `GET /api/prestecs/repartidor/ruta-avui/recorregut/`.
- **Precondicions**:
  - Repartidor actiu i validat amb ruta d'avui.
  - Proveïdor de routing simulat com a unavailable, amb timeout o resposta
    invàlida; o menys de dues parades amb coordenades vàlides.
- **Passos**: consultar l'endpoint del recorregut amb el token del repartidor.
- **Resultat esperat**:
  - L'endpoint respon `200 OK` amb el cos exacte:
    `{"geometria": null, "distancia_m": null, "durada_s": null}`
  - El detall intern del proveïdor no es retorna a la resposta.
- **Tipus**: error recuperable.
- **Automatització**: pytest-django, simulant la fallada sense crides de xarxa.

### CP-US23-09 · Rebutjar l'accés al recorregut sense un repartidor validat

- **Origen**: permisos del contracte de
  `GET /api/prestecs/repartidor/ruta-avui/recorregut/`.
- **Precondicions**:
  - Capçalera absent o token d'un usuari que no sigui un repartidor actiu i
    validat.
- **Passos**: consultar l'endpoint del recorregut.
- **Resultat esperat**:
  - Sense autenticació o amb token invàlid/caducat, respon `401 Unauthorized`
    amb `{"detail": "Credencials d'autenticació no disponibles."}`.
  - Amb un rol o perfil no autoritzat, respon `403 Forbidden` amb
    `{"detail": "No té permisos per realitzar aquesta acció."}`.
  - No s'invoca el servei extern de routing.
- **Tipus**: error / permisos.
- **Automatització**: pytest-django.

### CP-US23-10 · Gestionar una moto sense perfil ORS aprovat

- **Criteris d'acceptació**: CA2 i CA4.
- **Precondicions**:
  - Les generals.
  - El vehicle del repartidor és una moto i no s'ha aprovat cap perfil ORS
    específic per a aquest vehicle.
  - La ruta té dues o més parades amb coordenades vàlides.
- **Passos**:
  1. Consultar el recorregut de la ruta del repartidor amb vehicle moto.
  2. Revisar la resposta de l'API i el mapa.
- **Resultat esperat amb la implementació actual**:
  - L'API no envia una petició a ORS amb un perfil de cotxe presentat com si
    fos un perfil de moto.
  - L'API respon amb el recorregut nul del CP-US23-08.
  - El mapa manté les parades i mostra l'avís exacte del CP-US23-04.
- **Tipus**: limitació pendent de decisió del Product Owner; el resultat actual
  no confirma el compliment de CA2 per a motos.
- **Automatització**: pytest-django i Playwright, amb ORS simulat.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US23-01, CP-US23-06 |
| CA2 | CP-US23-02, CP-US23-06 |
| CA3 | CP-US23-03, CP-US23-06 |
| CA4 | CP-US23-04, CP-US23-05, CP-US23-10 |

## Fora d'abast

- Geocodificar les adreces i desar coordenades de les biblioteques: correspon
  a la US28.
- Visualitzar rutes d'altres dies: correspon a la US25; aquí només es prova la
  ruta d'avui.
- Validar manualment la funcionalitat a l'entorn desplegat: correspon a
  US23-T9.
- L'ús de la clau real, les quotes i la disponibilitat de l'ORS: no s'han de
  provar amb crides reals als tests automatitzats.
- El perfil de routing per a moto: pendent d'acord amb el Product Owner i
  necessari per donar CA2 per complert en aquest vehicle; CP-US23-10 documenta
  el fallback actual però no compta com a cobertura satisfactòria de CA2.
