# Casos de prova: catàleg de llibres a la pantalla d'inici (US22)

Casos de prova de la US22, elaborats a partir dels criteris d'acceptació i del
contracte de [`api-cerca.md`](./api-cerca.md). Serveixen de base per als tests
E2E (US22-T7) i la prova manual (US22-T8). El contracte actual fixa l'ordre
alfabètic per títol i identificador, i la càrrega horitzontal de pàgines a
mesura que l'usuari s'acosta al final de la llista. Qualsevol canvi d'aquest
document passa per pull request.

## Història i criteris d'acceptació

> **COM A** visitant o usuari
> **VULL** veure el catàleg de llibres a la pantalla d'inici, sota la barra de
> cerca
> **PER AIXÍ** descobrir llibres sense haver de fer una cerca.

- **CA1**: a la pantalla d'inici, sota la barra de cerca, es mostra una llista
  de llibres del catàleg.
- **CA2**: la llista es pot desplaçar per veure'n més.
- **CA3**: cada llibre mostra la portada, el títol, l'autor i si està
  disponible.
- **CA4**: en clicar un llibre s'obre el seu detall amb les biblioteques que
  el tenen.
- **CA5**: si el catàleg no té cap llibre, es mostra un missatge informatiu.

La llista es carrega des de l'endpoint públic
`GET /api/cataleg/llibres/`, sense paràmetre de cerca. La resposta és paginada
(10 llibres per defecte), ordenada pel títol i després per identificador. El
frontend carrega les pàgines següents quan falten 200 píxels o menys per al
final del desplaçament horitzontal.

## Entorn i precondicions generals

- Frontend, backend i base de dades disponibles, amb el catàleg en un estat de
  prova controlat.
- La pantalla d'inici és accessible sense iniciar sessió; els casos també es
  poden repetir amb un usuari autenticat.
- Per provar la paginació, preparar almenys 11 llibres al catàleg. Per provar
  el catàleg buit, utilitzar un entorn aïllat sense cap llibre.
- Les portades, títols, autors i estoc han de ser dades sintètiques de prova.
- Els casos d'error de xarxa s'executen simulant o interrompent la petició a
  l'API; no cal alterar dades de producció.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Catàleg paginat | Més de 10 llibres, amb títols ordenables |
| Llibre amb portada i estoc | `Els jugadors de whist`, Vicenç Pagès Jordà, disponible |
| Llibre sense portada ni estoc | `Mirall trencat`, Mercè Rodoreda, no disponible |
| Segona pàgina | Un o més llibres després dels primers 10 en ordre de títol i identificador |
| Llibre del detall | Llibre amb biblioteques conegudes i informació d'estoc |
| Catàleg buit | Cap llibre retornat per l'endpoint |

Cada cas parteix de l'estat de prova indicat i no depèn dels canvis fets en
altres casos.

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US22-01 | Mostrar el catàleg a l'inici sense iniciar sessió | CA1 | Alta | Correcte | E2E |
| CP-US22-02 | Mostrar portada, títol, autor i disponibilitat | CA1, CA3 | Alta | Correcte | E2E |
| CP-US22-03 | Carregar més llibres en desplaçar-se fins al final | CA2 | Alta | Correcte | E2E |
| CP-US22-04 | No demanar més pàgines quan ja no n'hi ha | CA2 | Mitjana | Correcte / límit | E2E |
| CP-US22-05 | Obrir el detall amb les biblioteques del llibre | CA4 | Alta | Correcte | E2E |
| CP-US22-06 | Informar quan el catàleg és buit | CA5 | Alta | Sense dades | E2E |
| CP-US22-07 | Mostrar error i permetre reintentar la càrrega inicial | Contracte T3 | Alta | Error | E2E |
| CP-US22-08 | Conservar els llibres i permetre reintentar una pàgina fallida | Contracte T3 | Mitjana | Error | E2E |
| CP-US22-09 | Rebutjar una pàgina invàlida a l'API | Contracte T3 | Mitjana | Error | API |

## Casos

### CP-US22-01 · Mostrar el catàleg a l'inici sense iniciar sessió

- **Criteri d'acceptació**: CA1.
- **Precondicions**:
  - Les generals.
  - Hi ha almenys un llibre al catàleg.
  - El navegador no té cap sessió iniciada.
- **Passos**:
  1. Obrir la pàgina d'inici.
  2. Esperar que acabi la càrrega inicial del catàleg.
- **Resultat esperat**:
  - Sota la barra de cerca es mostra la secció `Descobreix llibres`.
  - Es mostren els llibres retornats per la primera pàgina de
    `GET /api/cataleg/llibres/`.
  - La petició és pública i no redirigeix a l'inici de sessió.
- **Tipus**: correcte.
- **Automatització**: Playwright, amb la resposta de l'API simulada.

### CP-US22-02 · Mostrar portada, títol, autor i disponibilitat

- **Criteris d'acceptació**: CA1 i CA3.
- **Precondicions**:
  - Les generals.
  - La primera pàgina inclou un llibre amb portada i disponibilitat, i un
    llibre sense portada ni disponibilitat.
- **Passos**:
  1. Obrir la pàgina d'inici.
  2. Revisar la targeta de cada llibre de prova.
- **Resultat esperat**:
  - El llibre amb portada mostra la imatge amb text alternatiu
    `Portada de Els jugadors de whist`, el títol, l'autor i `Disponible`.
  - El llibre sense portada mostra el títol com a substitut visual de la
    portada, sense una imatge trencada; també mostra l'autor i `No disponible`.
  - El llibre no disponible rep l'estil visual d'indisponibilitat.
  - Les targetes respecten l'ordre del contracte: títol i, en cas d'empat,
    identificador.
- **Tipus**: correcte.
- **Automatització**: Playwright.

### CP-US22-03 · Carregar més llibres en desplaçar-se fins al final

- **Criteris d'acceptació**: CA1 i CA2.
- **Precondicions**:
  - Les generals.
  - Hi ha més d'una pàgina de llibres i la primera resposta conté un enllaç
    `next`.
- **Passos**:
  1. Obrir la pàgina d'inici i esperar que es mostri la primera pàgina.
  2. Desplaçar horitzontalment la llista fins que quedin 200 píxels o menys
     per arribar al final.
  3. Esperar la resposta de la pàgina següent.
- **Resultat esperat**:
  - Es demana la pàgina següent de `GET /api/cataleg/llibres/`.
  - Els llibres nous s'afegeixen al final de la llista, sense eliminar els ja
    carregats ni duplicar-los.
  - Mentre la petició està pendent, es mostra `Carregant llibres...` i no
    s'envien peticions duplicades per a la mateixa pàgina.
- **Tipus**: correcte.
- **Automatització**: Playwright, simulant pàgines amb llibres diferents.

### CP-US22-04 · No demanar més pàgines quan ja no n'hi ha

- **Criteri d'acceptació**: CA2.
- **Precondicions**:
  - Les generals.
  - La resposta de l'última pàgina té `next: null`.
- **Passos**:
  1. Obrir la pàgina d'inici.
  2. Desplaçar la llista fins al final.
  3. Continuar generant esdeveniments de desplaçament.
- **Resultat esperat**:
  - No es demana cap pàgina addicional després de l'última.
  - Els llibres ja carregats continuen visibles i no es dupliquen.
- **Tipus**: correcte / límit.
- **Automatització**: Playwright.

### CP-US22-05 · Obrir el detall amb les biblioteques del llibre

- **Criteri d'acceptació**: CA4.
- **Precondicions**:
  - Les generals.
  - El llibre de prova té disponibilitat coneguda en una o més biblioteques.
- **Passos**:
  1. Obrir la pàgina d'inici.
  2. Clicar el llibre de prova a la llista.
  3. Consultar la informació de disponibilitat del detall.
- **Resultat esperat**:
  - S'obre el detall corresponent a l'identificador del llibre seleccionat.
  - El detall mostra les biblioteques que tenen el llibre segons la
    disponibilitat retornada per l'API, i no biblioteques alienes al resultat.
  - El títol, l'autor i la portada corresponen al llibre seleccionat.
- **Tipus**: correcte.
- **Automatització**: Playwright, simulant les respostes de l'API del catàleg i
  de la disponibilitat descrites a `api-us5.md`.

### CP-US22-06 · Informar quan el catàleg és buit

- **Criteri d'acceptació**: CA5.
- **Precondicions**:
  - Les generals.
  - `GET /api/cataleg/llibres/` respon `200 OK` amb `count: 0` i `results: []`.
- **Passos**: obrir la pàgina d'inici i esperar que acabi la càrrega.
- **Resultat esperat**:
  - No es mostra cap targeta ni llista de llibres.
  - Es mostra exactament el missatge:
    `Encara no hi ha cap llibre al catàleg.`
  - No es mostra un error ni el missatge de catàleg buit abans de rebre una
    resposta correcta buida.
- **Tipus**: sense dades.
- **Automatització**: Playwright.

### CP-US22-07 · Mostrar error i permetre reintentar la càrrega inicial

- **Origen**: comportament d'error implementat per a la càrrega del catàleg.
- **Precondicions**:
  - Les generals.
  - La primera petició de l'API falla o no obté resposta.
- **Passos**:
  1. Obrir la pàgina d'inici amb la petició inicial simulada com a fallida.
  2. Comprovar l'error i activar `Tornar-ho a provar`.
  3. Fer que el reintent retorni correctament un llibre.
- **Resultat esperat**:
  - Es mostra exactament:
    `No s'ha pogut carregar el catàleg. Torna-ho a provar més tard.`
  - L'error es presenta com a avís; no es mostra el missatge de catàleg buit.
  - El botó `Tornar-ho a provar` torna a demanar la primera pàgina.
  - Quan la resposta és correcta, desapareix l'avís i es mostren els llibres.
- **Tipus**: error recuperable.
- **Automatització**: Playwright, simulant la fallada i la resposta posterior.

### CP-US22-08 · Conservar els llibres i permetre reintentar una pàgina fallida

- **Origen**: comportament d'error implementat per a la càrrega paginada.
- **Precondicions**:
  - Les generals.
  - La primera pàgina s'ha carregat i conté llibres.
  - La petició de la pàgina següent falla.
- **Passos**:
  1. Desplaçar-se fins al final de la primera pàgina.
  2. Simular una fallada en la petició de la pàgina següent.
  3. Comprovar la llista i activar `Tornar-ho a provar`.
  4. Fer que la petició repetida retorni correctament la pàgina següent.
- **Resultat esperat**:
  - Els llibres carregats a la primera pàgina continuen visibles.
  - Es mostra l'avís exacte
    `No s'ha pogut carregar el catàleg. Torna-ho a provar més tard.`
  - El reintent demana la pàgina que havia fallat, sense saltar-se-la ni
    duplicar els llibres de les pàgines anteriors.
  - En cas d'èxit, s'afegeixen els llibres següents i desapareix l'avís.
- **Tipus**: error recuperable.
- **Automatització**: Playwright, simulant les respostes paginades.

### CP-US22-09 · Rebutjar una pàgina invàlida a l'API

- **Origen**: contracte de `GET /api/cataleg/llibres/`.
- **Precondicions**:
  - Les generals.
  - El catàleg té almenys un llibre.
- **Passos**: enviar `GET /api/cataleg/llibres/?page=999999`.
- **Resultat esperat**:
  - L'API respon `404 Not Found` amb el cos exacte:
    `{"detail": "Invalid page."}`
  - No es retorna una pàgina d'èxit buida que es pugui confondre amb un
    catàleg sense llibres.
- **Tipus**: error.
- **Automatització**: pytest-django.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US22-01, CP-US22-02, CP-US22-03 |
| CA2 | CP-US22-03, CP-US22-04 |
| CA3 | CP-US22-02 |
| CA4 | CP-US22-05 |
| CA5 | CP-US22-06 |

## Fora d'abast

- Cerca per títol, autor o ISBN: correspon a la funcionalitat de cerca.
- El detall complet del llibre i les regles de disponibilitat de cada
  biblioteca: es verifiquen també amb els casos i el contracte de la US5.
- La prova manual en l'entorn desplegat: correspon a US22-T8.
