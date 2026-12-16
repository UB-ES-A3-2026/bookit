# Contracte de l'API de cerca del catàleg

Contracte entre el backend i el frontend per a la cerca pública de llibres i el catàleg de la pantalla d'inici (US4-T3, US4-T6 i US22-T3).

## Llistar o cercar llibres

`GET /api/cataleg/llibres/`

L'endpoint és públic (`AllowAny`) i no requereix autenticació.

### Paràmetres

| Paràmetre | Obligatori | Descripció |
|---        |---         |---         |
| `q`       | No         | Text de cerca. Si s'omet, és buit o només conté espais, retorna el catàleg complet. Si té contingut, cerca sense distingir majúscules al títol, l'autor o l'ISBN. S'ignoren els espais inicials i finals. |

| `page`    | No          | Número de pàgina, començant per `1`. |

| `page_size` | No | Resultats per pàgina. Per defecte són `10`; el màxim és `100`. Els valors superiors queden limitats a `100`. |

La llista i els resultats de cerca s'ordenen pel títol i, en cas d'empat, per l'identificador del llibre.

### Resposta amb resultats

**HTTP 200**

La resposta és paginada i té els camps `count`, `next`, `previous` i `results`. Cada element de `results` conté les dades del llibre.

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "titol": "La plaça del Diamant",
      "autor": "Mercè Rodoreda",
      "isbn": "9788429740011",
      "portada": "https://covers.openlibrary.org/b/isbn/9788429740011-L.jpg",
      "disponible": true,
      "mitjana_valoracions": 4.5,
      "nombre_valoracions": 2
    }
  ]
}
```

### Camps d'un resultat

| Camp | Tipus | Descripció |
|---|---|---|
| `id` | enter | Identificador del llibre. |
| `titol` | text | Títol del llibre. |
| `autor` | text | Autor o autors del llibre. |
| `isbn` | text | ISBN del llibre. |
| `portada` | text | URL de la portada; és una cadena buida si no n'hi ha. |
| `disponible` | booleà | `true` si hi ha algun exemplar amb quantitat superior a zero; `false` altrament. |
| `mitjana_valoracions` | decimal o `null` | Mitjana de les puntuacions, de `1` a `5`; `null` si el llibre no té valoracions. |
| `nombre_valoracions` | enter | Nombre de valoracions del llibre. |

### Paginació

Quan hi ha més d'una pàgina:

```json
{
  "count": 25,
  "next": "http://localhost:8000/api/cataleg/llibres/?q=historia&page=2",
  "previous": null,
  "results": []
}
```

`next` i `previous` són URLs absolutes o `null`. El frontend pot demanar la pàgina següent utilitzant la URL retornada o el paràmetre `page`.

### Sense resultats

**HTTP 200**

Si el catàleg és buit o la cerca no troba cap llibre:

```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": []
}
```

El frontend mostra el missatge següent quan una cerca retorna `results` buit:

> No s'ha trobat el llibre cercat, assegura't que l'informació introduïda sigui correcta

### Errors

**HTTP 404 Not Found** si `page` no és vàlid o demana una pàgina fora de rang. Per exemple:

```json
{
  "detail": "Invalid page."
}
```

## Biblioteques amb estoc i llista d'espera

Vegeu el contracte de la US5 a [api-us5.md](./api-us5.md).

## Fitxa del llibre i valoracions

La fitxa d'un llibre (`GET /api/cataleg/llibres/<id>/`) i els endpoints per
valorar-lo són al contracte de la US32, a [api-valoracions.md](./api-valoracions.md).

