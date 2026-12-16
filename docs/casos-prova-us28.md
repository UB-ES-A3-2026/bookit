# Casos de prova: coordenades de les biblioteques al mapa (US28)

Casos de prova de la US28, elaborats a partir dels criteris d'acceptació i de
la implementació de geocodificació i del mapa de les parades. Serveixen de
base per als tests automatitzats i la prova manual. Els tests han de simular
Nominatim: no han de fer peticions reals a Internet.

## Història i criteris d'acceptació

> **COM A** repartidor
> **VULL** veure les biblioteques al mapa de la meva ruta
> **PER AIXÍ** saber on he de recollir cada comanda.

- **CA1**: cada biblioteca té desades la latitud i la longitud de la seva
  adreça.
- **CA2**: les coordenades es calculen a partir de l'adreça quan es registra o
  es modifica la biblioteca, i també per a les biblioteques que ja existeixen.
- **CA3**: les parades de recollida surten al mapa al punt de la biblioteca.
- **CA4**: si no es poden calcular les coordenades d'una biblioteca, la parada
  surt a la llista amb un avís.

Quan s'introdueix o es modifica l'adreça d'una biblioteca, l'aplicació consulta
Nominatim i desa les coordenades en graus decimals. L'ordre
`python manage.py geocodifica_biblioteques` permet completar les coordenades de
biblioteques existents; per defecte no recalcula les que ja en tenen.

El registre públic actual de biblioteques no demana carrer ni número de porta.
Per tant, aquest flux no té una adreça per geocodificar fins que s'afegeix o es
modifica posteriorment. Si el CA2 exigeix geocodificar durant el registre
públic, caldrà acordar com s'hi introdueix l'adreça abans de considerar aquest
cas cobert.

## Entorn i precondicions generals

- Frontend, backend i base de dades disponibles amb les migracions aplicades.
- Usuari de biblioteca i repartidor de prova, amb les sessions necessàries per
  als casos d'admin i de ruta.
- Geocodificador simulat amb respostes controlades; no s'utilitza una xarxa
  externa ni una clau real.
- Per als casos de ruta, hi ha parades de recollida i lliurament amb adreces
  sintètiques.
- Els casos que proven errors parteixen d'un estat de coordenades conegut i
  comproven si les coordenades antigues s'han de conservar o esborrar.

## Dades de prova

| Dada | Valor o condició |
|---|---|
| Biblioteca | `Biblioteca Central` |
| Adreça de prova | `Plaça de Catalunya 1` |
| Consulta geocodificada | `Plaça de Catalunya 1, Catalunya, Espanya` |
| Resposta simulada | Latitud `41.387000`, longitud `2.170000` |
| Adreça no trobada | `Carrer que no existeix 9` |
| Biblioteca antiga | Biblioteca amb carrer i número, però sense una o totes dues coordenades |
| Parada de lliurament | Lliurament a `C/ Major 1`, independent de les coordenades de la biblioteca |

## Resum

| ID | Cas | Criteri / contracte | Prioritat | Tipus | Execució proposada |
|---|---|---|---|---|---|
| CP-US28-01 | Desar les coordenades de l'adreça geocodificada | CA1, CA2 | Alta | Correcte | Backend |
| CP-US28-02 | Recalcular les coordenades quan canvia l'adreça | CA1, CA2 | Alta | Correcte | Backend |
| CP-US28-03 | No geocodificar si no hi ha adreça o s'escriuen coordenades a mà | CA1, CA2 | Mitjana | Límit | Backend |
| CP-US28-04 | Geocodificar biblioteques existents sense coordenades | CA2 | Alta | Migració de dades | Backend |
| CP-US28-05 | Tractar errors del geocodificador sense deixar coordenades antigues | CA1, CA4 | Alta | Error recuperable | Backend |
| CP-US28-06 | Situar les recollides al punt de la biblioteca | CA3 | Alta | Correcte | Frontend |
| CP-US28-07 | Mantenir la recollida a la llista si no té coordenades | CA4 | Alta | Error recuperable | Frontend |
| CP-US28-08 | Rebutjar coordenades incompletes o no numèriques al mapa | CA3, CA4 | Mitjana | Dades invàlides | Frontend |
| CP-US28-09 | No mostrar l'avís de biblioteca a les parades de lliurament | CA4 | Mitjana | Límit | Frontend |
| CP-US28-10 | No geocodificar al registre públic si encara no hi ha adreça | CA2 | Mitjana | Límit / aclariment | Backend |

## Casos

### CP-US28-01 · Desar les coordenades de l'adreça geocodificada

- **Criteri d'acceptació**: CA1 i CA2.
- **Precondicions**:
  - Biblioteca sense coordenades.
  - Geocodificador simulat que retorna `41.387000`, `2.170000`.
- **Passos**:
  1. Modificar el carrer i el número de la biblioteca a l'admin.
  2. Desar els canvis.
- **Resultat esperat**:
  - La consulta enviada al geocodificador és exactament
    `Plaça de Catalunya 1, Catalunya, Espanya`.
  - La biblioteca desa latitud `41.387000` i longitud `2.170000`.
  - L'admin mostra exactament
    `S'han calculat les coordenades a partir de l'adreça nova.`
- **Tipus**: correcte.
- **Automatització**: pytest-django, substituint la crida a Nominatim per una
  resposta simulada.

### CP-US28-02 · Recalcular les coordenades quan canvia l'adreça

- **Criteri d'acceptació**: CA1 i CA2.
- **Precondicions**:
  - Biblioteca amb coordenades d'una adreça anterior.
  - Geocodificador simulat amb coordenades diferents per a l'adreça nova.
- **Passos**: canviar el carrer o el número de porta a l'admin i desar.
- **Resultat esperat**:
  - Es consulta l'adreça nova, inclòs quan només canvia el número.
  - Se substitueixen les dues coordenades per les del resultat nou.
  - No es conserven coordenades que corresponguin a l'adreça anterior.
- **Tipus**: correcte / actualització.
- **Automatització**: pytest-django.

### CP-US28-03 · No geocodificar si no hi ha adreça o s'escriuen coordenades a mà

- **Criteri d'acceptació**: CA1 i CA2.
- **Precondicions**:
  - Geocodificador simulat amb un comptador de peticions.
- **Passos**:
  1. Esborrar el carrer i el número d'una biblioteca amb coordenades.
  2. En un altre cas, editar les coordenades manualment mentre es canvia
     l'adreça.
  3. En un tercer cas, canviar un camp no relacionat amb l'adreça.
- **Resultat esperat**:
  - En esborrar l'adreça, les coordenades se substitueixen per `null` i no es
    consulta el geocodificador.
  - Si s'escriuen coordenades a mà, es respecten i no es consulta el
    geocodificador.
  - Si l'adreça no canvia, un canvi de nom no inicia una consulta nova.
- **Tipus**: límit / dades introduïdes manualment.
- **Automatització**: pytest-django.

### CP-US28-04 · Geocodificar biblioteques existents sense coordenades

- **Criteri d'acceptació**: CA2.
- **Precondicions**:
  - Biblioteca existent amb carrer i número, però sense coordenades.
  - Una biblioteca amb coordenades completes i una altra sense adreça.
  - Geocodificador simulat.
- **Passos**: executar
  `python manage.py geocodifica_biblioteques --pausa 0`.
- **Resultat esperat**:
  - Es geocodifica la biblioteca amb adreça que no té una o totes dues
    coordenades i s'actualitzen latitud i longitud.
  - Per defecte, no es geocodifiquen les biblioteques amb coordenades completes
    ni les que no tenen carrer.
  - La sortida resumeix el resultat; per una adreça trobada mostra
    `Biblioteques processades: 1. Amb coordenades: 1.`
  - Amb l'opció `--totes`, es tornen a calcular també les coordenades ja
    existents.
- **Tipus**: càrrega de dades existents.
- **Automatització**: pytest-django amb crides externes simulades i pausa a
  zero.

### CP-US28-05 · Tractar errors del geocodificador sense deixar coordenades antigues

- **Criteris d'acceptació**: CA1 i CA4.
- **Precondicions**:
  - Biblioteca amb una adreça nova i, opcionalment, coordenades antigues.
  - Simular adreça no trobada, timeout, error de xarxa, resposta no JSON,
    coordenades no numèriques o coordenades fora de rang.
- **Passos**: desar l'adreça amb l'admin i executar el cas amb cadascuna de les
  respostes simulades.
- **Resultat esperat**:
  - No es desen coordenades invàlides; les coordenades antigues s'esborren si
    corresponen a l'adreça que ja no s'ha pogut geocodificar.
  - L'admin mostra exactament
    `No s'han pogut calcular les coordenades d'aquesta adreça. Revisa-la o escriu les coordenades a mà: fins llavors, les recollides d'aquesta biblioteca no surten al mapa de la ruta.`
  - L'ordre de càrrega continua amb les altres biblioteques quan una adreça no
    es pot geocodificar.
  - Per a una biblioteca no trobada, la sortida de l'ordre inclou
    `No s'ha trobat l'adreça de Biblioteca Central: revisa-la a l'admin.`
- **Tipus**: error recuperable.
- **Automatització**: pytest-django; mai fer peticions reals a Nominatim.

### CP-US28-06 · Situar les recollides al punt de la biblioteca

- **Criteri d'acceptació**: CA3.
- **Precondicions**:
  - L'endpoint de ruta retorna una parada de recollida amb les coordenades de
    `Biblioteca Central`.
  - La ruta també pot contenir una parada de lliurament.
- **Passos**: obrir la ruta i inspeccionar els marcadors i les seves finestres
  d'informació.
- **Resultat esperat**:
  - El marcador de recollida utilitza latitud `41.387000` i longitud
    `2.170000`, en aquest ordre per a la posició del mapa.
  - La finestra del marcador mostra el nom de la biblioteca.
  - Les coordenades del lliurament continuen sent les de l'adreça de lliurament
    i no es substitueixen per les de la biblioteca.
- **Tipus**: correcte.
- **Automatització**: Vitest amb el mapa i les coordenades de l'API controlats.

### CP-US28-07 · Mantenir la recollida a la llista si no té coordenades

- **Criteri d'acceptació**: CA4.
- **Precondicions**:
  - Una parada de recollida amb biblioteca i coordenades `null`.
  - Una altra parada amb coordenades vàlides per comprovar el mapa parcial.
- **Passos**: obrir la ruta i revisar la llista, el mapa i l'avís de la
  recollida sense coordenades.
- **Resultat esperat**:
  - La parada continua a la llista amb el nom de la biblioteca.
  - No es crea cap marcador al mapa per a aquesta parada.
  - A la parada es mostra exactament
    `Aquesta biblioteca no surt al mapa perquè no en tenim la ubicació.`
  - Si hi ha una altra parada amb coordenades, sota el mapa es mostra el resum
    corresponent, per exemple
    `1 parada no surt al mapa perquè no en tenim la ubicació. La tens a la llista.`
  - Si cap parada no té coordenades, no es dibuixa el mapa i es mostra
    exactament
    `Encara no tenim la ubicació de cap parada, per això no es pot mostrar el mapa. Les tens totes a la llista.`
- **Tipus**: error recuperable / informació incompleta.
- **Automatització**: Vitest.

### CP-US28-08 · Rebutjar coordenades incompletes o no numèriques al mapa

- **Criteris d'acceptació**: CA3 i CA4.
- **Precondicions**: parada de recollida amb una coordenada absent, ambdues
  buides o valors de text no numèrics.
- **Passos**: obrir la ruta amb cada variant de coordenades.
- **Resultat esperat**:
  - No es crea un marcador quan falta la latitud o la longitud, o quan algun
    valor no és un número finit.
  - La parada continua a la llista amb l'avís exacte de CP-US28-07.
  - No es col·loca el marcador a `0, 0` ni s'interpreten les coordenades de
    text invàlides com una ubicació.
- **Tipus**: dades invàlides.
- **Automatització**: Vitest.

### CP-US28-09 · No mostrar l'avís de biblioteca a les parades de lliurament

- **Criteri d'acceptació**: CA4.
- **Precondicions**: parada de lliurament amb coordenades `null` i biblioteca
  amb coordenades vàlides.
- **Passos**: obrir la ruta i inspeccionar la parada de lliurament.
- **Resultat esperat**:
  - No es mostra l'avís
    `Aquesta biblioteca no surt al mapa perquè no en tenim la ubicació.`
    en una parada de lliurament.
  - La manca de coordenades del lliurament no s'atribueix a la biblioteca ni
    n'altera les coordenades.
- **Tipus**: límit entre recollida i lliurament.
- **Automatització**: Vitest.

### CP-US28-10 · No geocodificar al registre públic si encara no hi ha adreça

- **Criteri d'acceptació**: CA2.
- **Precondicions**:
  - Registre públic de biblioteca amb nom i correu, sense carrer ni número de
    porta.
  - Geocodificador simulat amb comptador de peticions.
- **Passos**: registrar la biblioteca i, un cop creada, introduir-ne l'adreça
  des de l'admin.
- **Resultat esperat**:
  - El registre sense adreça no consulta el geocodificador i desa les
    coordenades com a `null`.
  - En introduir i desar una adreça posteriorment, es consulta el
    geocodificador i se'n desen les coordenades si la consulta té èxit.
  - Si s'espera geocodificar durant el registre públic, la manca de camps de
    carrer i número queda identificada com una decisió pendent de flux, no com
    una fallada del geocodificador.
- **Tipus**: límit / aclariment de requisit.
- **Automatització**: pytest-django amb geocodificador simulat.

## Traçabilitat

| Criteri d'acceptació | Casos coberts |
|---|---|
| CA1 | CP-US28-01, CP-US28-02, CP-US28-03, CP-US28-05 |
| CA2 | CP-US28-01, CP-US28-02, CP-US28-04, CP-US28-10 |
| CA3 | CP-US28-06, CP-US28-08 |
| CA4 | CP-US28-05, CP-US28-07, CP-US28-08, CP-US28-09 |

## Fora d'abast

- Dependència de Nominatim, disponibilitat externa, límits d'ús o geocodificació
  de dades reals als tests automatitzats.
- Geocodificar adreces de lliurament de les comandes; no són coordenades de
  biblioteques.
- Resoldre la decisió de producte sobre recollir carrer i número durant el
  registre públic de biblioteques.
