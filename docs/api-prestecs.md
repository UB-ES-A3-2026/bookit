# Contracte de l'API: llibres en préstec i devolucions (US19 i US9)

Acord entre backend i frontend sobre els llibres que l'usuari té en préstec i la seva devolució. El backend
l'implementa a US19-T1 i US19-T2 (préstecs) i a US9-T1, US9-T2 i US9-T3 (devolucions); el frontend s'hi connecta a la
pàgina "Els meus préstecs" (US19-T4 i US9-T6) i a les pantalles de la biblioteca i del repartidor (US9-T7), i QA en
treu els casos de prova (`docs/casos-prova-us19.md` i `docs/casos-prova-us9.md`). Qualsevol canvi d'aquest document
passa per pull request i s'avisa les dues parts.

## Resum

| Mètode i ruta | Per a què serveix | Qui |
|---|---|---|
| `GET /api/prestecs/prestecs/` | Llista els llibres que l'usuari té en préstec. | Usuari |
| `GET /api/prestecs/devolucions/` | Llista les devolucions de l'usuari. | Usuari |
| `POST /api/prestecs/devolucions/` | Programa la devolució d'un o més préstecs. | Usuari |
| `POST /api/prestecs/devolucions/<id>/cancellar/` | Cancel·la una devolució que encara no s'ha recollit. | Usuari |
| `GET /api/prestecs/biblioteca/devolucions/` | Llista les devolucions que han d'arribar a la biblioteca. | Biblioteca |
| `POST /api/prestecs/biblioteca/devolucions/<id>/rebuda/` | Marca que la biblioteca ha rebut els llibres. | Biblioteca |

Respostes en JSON. Les parades de les recollides a casa surten a la ruta del repartidor: vegeu
`docs/api-repartidor.md`.

## Autenticació i permisos

Totes les rutes requereixen la capçalera `Authorization: Bearer <access>` (vegeu `docs/api-auth.md`). Les de l'usuari
demanen un usuari actiu amb el rol `usuari`, i cadascú només veu els seus préstecs i les seves devolucions. Les de la
biblioteca demanen una biblioteca activa amb el perfil creat, i cada biblioteca només veu les devolucions dels seus
llibres.

| Cas | Estat | Resposta |
|---|---|---|
| Sense la capçalera `Authorization`, o amb un token invàlid o caducat | 401 | La de `docs/api-auth.md`. |
| Rutes de l'usuari amb una biblioteca, un repartidor o un usuari desactivat | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| Rutes de la biblioteca amb un usuari, un repartidor o una biblioteca desactivada | 403 | `{"detail": "No té permisos per realitzar aquesta acció."}` |
| Una devolució d'un altre usuari o d'una altra biblioteca, o que no existeix | 404 | `{"detail": "No trobat."}` |

## Quan hi ha un préstec

Quan una comanda es lliura, es crea un préstec per cada llibre de la comanda. El préstec comença el dia del
lliurament i la data límit és 30 dies després (decisió D1). Quan la biblioteca rep el llibre que l'usuari torna (US9),
el préstec es tanca (`data_devolucio`) i deixa de sortir a la llista.

Els préstecs es creen quan la comanda passa a `lliurada`, dins de `canvia_estat` (US8) i en la mateixa transacció
que el canvi d'estat (US19-T9). Si no es poden crear, la comanda no queda lliurada. Per això no importa qui marqui el
lliurament (la parada completada de la US13 o qualsevol altre camí): sempre hi haurà els préstecs. Cap altre canvi
d'estat en crea.

## Els meus préstecs

`GET /api/prestecs/prestecs/`

**200 OK**. Una llista amb els llibres que l'usuari encara no ha tornat, ordenats per data límit, del més proper al
més llunyà. Si dos préstecs tenen la mateixa data límit, surt primer el més antic. Si l'usuari no té cap llibre en préstec, la
llista és buida i el frontend mostra "No tens cap llibre en préstec".

| Camp | Tipus | Descripció |
|---|---|---|
| `id` | enter | Identificador del préstec. És el que s'envia per programar-ne la devolució. |
| `llibre` | objecte | `id`, `titol`, `autor` i `portada` (`""` si no en té). |
| `biblioteca` | objecte | La biblioteca a la qual pertany el llibre: `id` i `nom`. |
| `data_inici` | text | Dia en què es va lliurar el llibre (`AAAA-MM-DD`). |
| `data_limit` | text | Últim dia per tornar el llibre (`AAAA-MM-DD`). |
| `termini_superat` | booleà | `true` si avui ja ha passat la data límit. El mateix dia de la data límit encara és `false`. |
| `devolucio` | objecte o `null` | La devolució en curs del préstec (programada o recollida): `id`, `tipus` i `estat`. `null` si no en té cap. |

Quan `termini_superat` és `true`, el frontend destaca el llibre amb l'avís "Termini de devolució superat". El
backend no retorna aquest text perquè és part de la pantalla.

```json
[
  {
    "id": 21,
    "llibre": {
      "id": 7,
      "titol": "La plaça del Diamant",
      "autor": "Mercè Rodoreda",
      "portada": "https://example.com/portades/placa.jpg"
    },
    "biblioteca": { "id": 3, "nom": "Biblioteca Montbau" },
    "data_inici": "2026-10-10",
    "data_limit": "2026-11-09",
    "termini_superat": true,
    "devolucio": { "id": 4, "tipus": "domicili", "estat": "programada" }
  },
  {
    "id": 22,
    "llibre": { "id": 9, "titol": "Solitud", "autor": "Víctor Català", "portada": "" },
    "biblioteca": { "id": 3, "nom": "Biblioteca Montbau" },
    "data_inici": "2026-11-18",
    "data_limit": "2026-12-18",
    "termini_superat": false,
    "devolucio": null
  }
]
```

La llista no està paginada: un usuari no tindrà mai gaires llibres en préstec alhora.

Quan `devolucio` no és `null`, el frontend mostra que el llibre ja té la devolució programada i no n'ofereix una altra.

# Devolucions (US9)

## Com funciona

L'usuari tria un o més llibres en préstec d'una mateixa biblioteca i diu com els tornarà:

- **A la biblioteca** (`tipus: "biblioteca"`): l'usuari porta els llibres. La biblioteca veu la devolució pendent i la
  marca com a rebuda quan li arriben.
- **Recollida a casa** (`tipus: "domicili"`): un repartidor passa a recollir els llibres per l'adreça de recollida i
  els porta a la biblioteca. En programar-la, s'assigna a un repartidor amb el mateix criteri que les comandes (primer
  forat lliure a partir de demà) i entra a la seva ruta amb dues parades: la recollida a casa i el lliurament a la
  biblioteca. Si no hi ha cap forat, es queda programada sense repartidor fins que l'ordre `assigna_comandes` la pot
  assignar. La recollida és gratuïta.

En tots dos casos, és la biblioteca qui confirma que ha rebut els llibres. Llavors els préstecs es tanquen, deixen de
sortir a "Els meus préstecs" i els exemplars tornen a l'estoc de la biblioteca.

Els préstecs continuen oberts mentre la devolució està programada o recollida: si l'usuari la cancel·la, segueix
tenint els llibres en préstec.

### Estats d'una devolució

| Estat | Quan | Es pot cancel·lar | La biblioteca la pot rebre |
|---|---|---|---|
| `programada` | En programar-la. | Sí | Només si és `biblioteca` |
| `recollida` | El repartidor ha completat la recollida a casa (només `domicili`). | No | Sí |
| `rebuda` | La biblioteca ha marcat que ha rebut els llibres. Estat final. | No | No |
| `cancellada` | L'usuari l'ha cancel·lada. Estat final. | No | No |

### Format d'una devolució

| Camp | Tipus | Descripció |
|---|---|---|
| `id` | enter | Identificador de la devolució. |
| `estat` | text | Un dels estats de la taula anterior. |
| `tipus` | text | `biblioteca` o `domicili`. |
| `usuari` | objecte | Només a les rutes de la biblioteca: `id` i `nom` de l'usuari que torna els llibres. |
| `biblioteca` | objecte | `id` i `nom` de la biblioteca on van els llibres. |
| `prestecs` | llista | Els préstecs que es tornen, ordenats per data límit: `id`, `llibre` (`id`, `titol`, `autor`, `portada`) i `data_limit`. |
| `adreca_recollida` | text | On es recullen els llibres. Text buit si és `biblioteca`. |
| `creada` | text | Data i hora en què es va programar (ISO 8601). |

```json
{
  "id": 4,
  "estat": "programada",
  "tipus": "domicili",
  "biblioteca": { "id": 3, "nom": "Biblioteca Montbau" },
  "prestecs": [
    {
      "id": 21,
      "llibre": { "id": 7, "titol": "La plaça del Diamant", "autor": "Mercè Rodoreda", "portada": "" },
      "data_limit": "2026-11-09"
    }
  ],
  "adreca_recollida": "C/ de la Muntanya 12, Barcelona",
  "creada": "2026-11-05T10:12:00Z"
}
```

## Programar una devolució

`POST /api/prestecs/devolucions/`

| Camp | Obligatori | Descripció |
|---|---|---|
| `prestecs` | Sí | Llista d'`id` de préstecs oberts de l'usuari, tots de la mateixa biblioteca. |
| `tipus` | Sí | `biblioteca` o `domicili`. |
| `adreca_recollida` | No | Només per a `domicili`. Si no s'envia, és `null` o és buida, es fa servir l'adreça predeterminada de l'usuari (`carrer, pis, codi_postal municipi`) i, si no en té, la del perfil (US33). Amb `biblioteca` s'ignora. |

```json
{ "prestecs": [21, 22], "tipus": "domicili", "adreca_recollida": "C/ de la Muntanya 12, Barcelona" }
```

**201 Created** amb la devolució. L'usuari rep una notificació (vegeu [Notificacions](#notificacions-de-les-devolucions)).

Errors (**400 Bad Request**; no es crea cap devolució):

| Cas | Resposta |
|---|---|
| Sense `prestecs` | `{"prestecs": ["Aquest camp és obligatori."]}` |
| `prestecs` és una llista buida | `{"prestecs": ["Tria almenys un llibre per tornar."]}` |
| El mateix préstec dues vegades | `{"prestecs": ["Un llibre no pot sortir dues vegades a la mateixa devolució."]}` |
| Un préstec que no existeix, és d'un altre usuari o ja s'ha retornat, o `prestecs` no és una llista d'enters | `{"prestecs": ["Algun dels préstecs no existeix."]}` |
| Préstecs de biblioteques diferents | `{"prestecs": ["Tots els llibres d'una devolució han de ser de la mateixa biblioteca."]}` |
| Algun préstec ja té una devolució programada o recollida | `{"prestecs": ["Algun dels llibres ja té la devolució programada."], "ja_programats": [21]}` |
| Sense `tipus` | `{"tipus": ["Aquest camp és obligatori."]}` |
| `tipus` diferent de `biblioteca` i `domicili` | `{"tipus": ["Tria portar els llibres a la biblioteca o la recollida a casa."]}` |
| `domicili` sense adreça ni a la petició, ni predeterminada, ni al perfil | `{"adreca_recollida": ["Indica l'adreça on s'han de recollir els llibres."]}` |

`ja_programats` diu quins préstecs ja tenen una devolució en curs, perquè el frontend els pugui assenyalar.

## Les meves devolucions

`GET /api/prestecs/devolucions/`

**200 OK** amb totes les devolucions de l'usuari, de la més nova a la més antiga, en qualsevol estat. Llista buida si
no en té cap. No està paginada.

## Cancel·lar una devolució

`POST /api/prestecs/devolucions/<id>/cancellar/`

La petició no porta cos. **200 OK** amb la devolució en estat `cancellada`. Els préstecs continuen oberts i ja no
mostren cap devolució en curs. Si era una recollida a casa, les seves parades surten de la ruta del repartidor i el
forat queda lliure. L'usuari rep una notificació.

| Cas | Estat | Resposta |
|---|---|---|
| Ja estava cancel·lada | 409 | `{"detail": "Aquesta devolució ja està cancel·lada."}` |
| Recollida o rebuda | 409 | `{"detail": "Els llibres ja s'han recollit i la devolució no es pot cancel·lar."}` |

## Devolucions pendents de la biblioteca

`GET /api/prestecs/biblioteca/devolucions/`

**200 OK** amb les devolucions `programada` i `recollida` dels llibres de la biblioteca, de la més antiga a la més
nova, amb el camp `usuari`. Les cancel·lades, les rebudes i les d'altres biblioteques no hi surten. Llista buida si no
n'hi ha cap. No està paginada.

Una devolució `domicili` encara `programada` surt a la llista perquè la biblioteca sàpiga que li arribarà, però no
la pot rebre fins que el repartidor l'hagi recollida.

## Marcar una devolució com a rebuda

`POST /api/prestecs/biblioteca/devolucions/<id>/rebuda/`

La petició no porta cos. **200 OK** amb la devolució en estat `rebuda` (amb el camp `usuari`). En la mateixa
operació:

- els préstecs de la devolució tenen `data_devolucio` a la data d'avui i deixen de sortir a "Els meus préstecs";
- cada exemplar torna a l'estoc de la biblioteca. Si la biblioteca havia tret el llibre del catàleg mentre era en
  préstec, hi torna amb els exemplars rebuts;
- l'usuari rep una notificació.

| Cas | Estat | Resposta |
|---|---|---|
| Cancel·lada | 409 | `{"detail": "Aquesta devolució està cancel·lada."}` |
| Ja rebuda | 409 | `{"detail": "Aquesta devolució ja s'ha rebut."}` |
| `domicili` que el repartidor encara no ha recollit | 409 | `{"detail": "El repartidor encara no ha recollit els llibres."}` |

En cap d'aquests casos canvien els préstecs ni l'estoc.

## Notificacions de les devolucions

Les notificacions de les devolucions surten a `GET /api/prestecs/notificacions/` (vegeu `docs/api-comandes.md`) amb
`devolucio` a l'`id` de la devolució i `comanda` a `null`. Textos:

| Moment | Text |
|---|---|
| Programar-la a la biblioteca | `Has programat la devolució. Porta els llibres a <nom de la biblioteca>.` |
| Programar-la amb recollida a casa | `Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva.` |
| Cancel·lar-la | `Has cancel·lat la devolució.` |
| El repartidor recull els llibres | `El repartidor ha recollit els llibres i els porta a la biblioteca.` |
| La biblioteca els rep | `La biblioteca ha rebut els llibres que has tornat.` |

## Decisions pendents

- **D1. Durada del préstec.** Mentre el Product Owner no ho decideixi, un préstec dura 30 dies des del lliurament,
  configurable amb la variable d'entorn `DURADA_PRESTEC_DIES`.
- **D3. Cost de la recollida a casa.** Mentre el Product Owner no ho decideixi, la recollida a casa d'una devolució és
  gratuïta.
- **D4. Recollida a casa fallida.** Si falla la recollida, la devolució continua programada i es torna a planificar com
  les comandes. Està pendent del Product Owner, igual que la P6 de `docs/api-comandes.md`.

La decisió D2 (què feia el botó de programar la devolució mentre no hi havia la US9) ja no aplica: des de la US9, el
botó programa la devolució.
