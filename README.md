# Biblioteca a domicili

Plataforma per demanar llibres i altres materials de la xarxa de biblioteques públiques de Catalunya i rebre'ls a casa.
Projecte d'Enginyeria del Software (UB), treballat amb Scrum i tauler Kanban.

## Contingut del repositori

| Ruta | Què hi ha |
|---|---|
| `backend/` | API REST (Django + DRF). Encara buida. |
| `frontend/` | SPA (Vue 3). Encara buida. |
| `docker-compose.yml` | Entorn de desenvolupament: PostgreSQL 16, backend (Django) i frontend (Vite) |
| `.env.example` | Variables d'entorn d'exemple (Django i base de dades) |
| `AGENTS.md` | Instruccions del projecte per als agents d'IA |
| `docs/plantilla-especificacio.md` | Plantilla per especificar tasques als agents |
| `docs/api-registre.md` | Contracte de l'API de registre entre backend i frontend (US1) |
| `docs/casos-prova-us0.md` | Casos de prova de la navegació com a convidat (US0) |
| `docs/prova-manual-us0.md` | Resultats de la prova manual i validació amb el Product Owner (US0) |
| `docs/casos-prova-us1.md` | Casos de prova del registre d'usuari (US1) |
| `docs/prova-manual-us1.md` | Resultats de la prova manual i validació amb el Product Owner (US1) |
| `.github/pull_request_template.md` | Plantilla de PR amb la Definition of Done ampliada |
| `.github/workflows/ci.yml` | CI amb GitHub Actions: tests del backend i build i tests del frontend a cada PR i a cada commit que arriba a `main` |
| `.vscode/` | Configuració compartida de VS Code: extensions recomanades i format en desar |

## Stack tecnològic

- **Backend**: API RESTful amb Python (framework Django + Django REST Framework), autenticació amb JWT (`djangorestframework-simplejwt`).
- **Frontend**: framework Vue 3 (Vite, Vue Router, Pinia, axios).
- **Base de dades**: PostgreSQL 16, executat amb Docker. Accés amb l'ORM de Django i migracions.
- **Entorn de desenvolupament**: VS Code com a IDE, Docker Compose (backend + frontend + PostgreSQL) i variables d'entorn en un fitxer `.env`.
- **Control de versions i CI**: GitHub i GitHub Actions per executar els tests a cada pull request i preparar el desplegament del frontend, el backend i la base de dades segons la secció "Desplegament".
- **Tests**: pytest-django (backend), Vitest (frontend) i Playwright (E2E).

### Configuració de VS Code

1. Obriu la carpeta arrel del repositori (no `backend/` ni `frontend/` per separat); si no, VS Code no aplica la configuració de `.vscode/`.
2. Instal·leu les extensions recomanades quan VS Code ho proposi (o a la vista d'extensions, filtre `@recommended`): Python, Ruff, Vue (Official), ESLint, Prettier i Docker.
3. El codi es formata en desar: Ruff per a Python i Prettier per a JavaScript, Vue, JSON, CSS, HTML i YAML. ESLint corregeix el que pot en desar.

Les preferències personals (tema, tipus de lletra...) van a la configuració d'usuari, no a `.vscode/settings.json`.

## Aixecar la base de dades

Requisits: Docker Desktop en marxa.

```bash
cp .env.example .env              # canvieu la contrasenya
docker compose up -d --wait db    # espera fins que la BD està llesta
docker compose ps                 # ha de sortir "healthy"
```

Per entrar a la consola de PostgreSQL: `docker compose exec db psql -U biblioteca -d biblioteca` (o l'usuari i la BD del vostre `.env`).
Per aturar-la: `docker compose down` (les dades es conserven al volum). Per esborrar-ho tot, dades incloses: `docker compose down -v`.

## Aixecar tot l'entorn amb Docker

Aixeca la base de dades, el backend i el frontend alhora, sense instal·lar Python ni Node a la màquina local.

```bash
cp .env.example .env               # si encara no el teniu
docker compose up -d --build --wait
docker compose ps                  # els tres serveis han de sortir "healthy"
```

| Servei | URL |
|---|---|
| Backend | http://localhost:8000/api/health/ (o el `BACKEND_PORT` del `.env`) |
| Frontend | http://localhost:5173 (o el `FRONTEND_PORT` del `.env`) |

- El codi de `backend/` i `frontend/` es munta als contenidors: en desar, Django i Vite es recarreguen sols.
- Dins de Docker el backend es connecta a la BD pel servei `db`; el `POSTGRES_HOST` del `.env` només s'aplica quan Django corre fora de Docker.
- Tests del backend dins del contenidor: `docker compose exec backend pytest`.
- Logs: `docker compose logs -f backend` (o `frontend`).
- Si canvieu `requirements*.txt` o `package.json`, reconstruïu la imatge: `docker compose up -d --build -V`.
- El frontend només pot cridar l'API des dels orígens de `CORS_ALLOWED_ORIGINS` del `.env`. Si el vostre `.env`
  és anterior a US1-T17, afegiu-hi la variable de `.env.example`.
- En arrencar, el contenidor del backend aplica les migracions pendents (`migrate`) abans d'aixecar el servidor.
  Si creeu migracions noves, reinicieu-lo (`docker compose restart backend`) o executeu
  `docker compose exec backend python manage.py migrate`.
- Per carregar el catàleg de demostració (biblioteques, llibres, exemplars i valoracions), executeu:
  `docker compose exec backend python manage.py carrega_dades_exemple`.
  L'ordre és idempotent i es pot repetir sense duplicar dades.
- Les biblioteques que tenen adreça però no coordenades (per exemple, les creades abans de la US28) es
  poden geocodificar amb `docker compose exec backend python manage.py geocodifica_biblioteques`.
  Amb `--totes` es recalculen també les que ja en tenen.

## Tests del frontend

Quan US0-T21 hagi configurat Vitest i l'script, executeu els tests unitaris des de `frontend/`:

```bash
npm run test
```

Els tests E2E amb Playwright s'executen des de `frontend/` amb `npm run test:e2e`.

---

## Tauler Kanban

Format de referència del tauler (Trello). L'estat viu es porta al tauler; aquest document es revisa a cada Sprint Planning.

### Columnes i límits de WIP

| Columna | Què hi ha | Límit de WIP |
|---|---|---|
| **Backlog** | Tasques definides, encara no seleccionades per al sprint. | — |
| **To Do** | Seleccionades al Sprint Planning, amb les dependències resoltes i l'etiqueta de delegació posada. | — |
| **In Progress** | Algú hi treballa i té la branca de la tasca creada. | 1 per persona |
| **Code Review** | PR oberta, esperant la revisió d'una persona (no de l'agent). | 3 |
| **Testing** | QA comprova els criteris d'acceptació. | 3 |
| **Done** | Compleix la Definition of Done ampliada i està fusionada a la branca del seu bloc (`config` o la seva US). | — |

### Regles

- **Branques**: una per bloc (`config`, cada `US`, `deploy`) i una per tasca, creada des de la branca del seu bloc. Vegeu "Flux de branques".
- **Pull, no push**: només s'agafa una tasca de To Do si no superes el teu límit d'In Progress.
- **Columna plena = ajudar a buidar-la**: si Code Review o Testing estan al límit, abans d'agafar feina nova cal revisar o provar.
- **Dependències**: una tasca no passa a To Do fins que totes les de "Depèn de" són a Done.
- **Done** només si es compleix la DoD ampliada (checklist de la plantilla de PR). Una US es tanca quan totes les seves tasques són a Done i la seva branca s'ha fusionat a `develop`.
- **Bloquejos**: una tasca bloquejada es marca en vermell i es comenta al seguiment.

### Flux de branques

```
main  ←  develop  ←  config  ←  C13-agents-readme
                             ←  C3-projecte-django
                  ←  US0     ←  US0-T10-pagina-inici
                  ←  US1     ←  US1-T3-serializer-registre
                             ←  US1-T4-endpoint-registre
                  ←  deploy  ←  D1-tria-allotjament
```

| Branca | Es crea des de | La PR va cap a | Quan |
|---|---|---|---|
| `config` | `develop` | `develop` | Cada cop que s'hi tanca una tasca que necessita alguna US (p. ex. C3, C6, C7) |
| `US<n>` | `develop` | `develop` | Quan totes les tasques de la US són a Done |
| `deploy` | `develop` | `develop` | Quan totes les tasques de desplegament són a Done |
| `C<n>-<descripcio>` | `config` | `config` | Quan la tasca està acabada |
| `US<n>-T<m>-<descripcio>` | `US<n>` | `US<n>` | Quan la tasca està acabada |
| `D<n>-<descripcio>` | `deploy` | `deploy` | Quan la tasca està acabada |
| `develop` | — | `main` | Al final de cada sprint |

Les branques de tasca no porten barra (`config/C13` no és vàlid si ja existeix la branca `config`: git no permet una branca i una "carpeta" amb el mateix nom).
Ningú fa push directe a `main`, `develop` ni a les branques de bloc.

**Norma de fusió** (C9): tota PR necessita l'aprovació d'una persona diferent de l'autora i els checks de la CI (C8)
en verd abans de fer el merge. GitHub no ho bloqueja: les regles de
protecció de branques no estan disponibles en repositoris privats amb el pla gratuït, així que és una norma de l'equip.

Abans de començar una US, porta-hi el que hi hagi de nou a `develop` (p. ex. la configuració): `git switch US1`, `git merge develop`.

### Etiquetes

- **Rol**: Backend, Frontend, QA, DevOps (columna "Rol").
- **Delegació** (es posa al Sprint Planning amb la matriu de decisió): **Delegable** (l'agent la fa de cap a cap, revisió lleugera), **Mixta** (l'agent en fa una part), **Humana** (no es delega).
- **Referències**: `US1-T2` vol dir la tasca T2 de la US1; `C` són tasques de configuració inicial i `D` de desplegament.

### Camí crític

C1 → C3 → **US1-T1** (model d'usuari) → C7 → US1-T2 (primera migració) → US1-T4 (endpoint de registre).
El model d'usuari ha d'existir abans de la primera migració: no executeu `migrate` abans de US1-T1.

---

## Tasques

### Configuració inicial (tasques d'un sol cop)

Es fan una única vegada al Sprint 0 i no pertanyen a cap història d'usuari. C1–C8 són les antigues T1–T8 de la US0.

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| C1 | Crear el repositori a GitHub amb l'estructura `backend/` i `frontend/`, `.gitignore`, README i normes de branques i pull requests. | DevOps | — | | Done |
| C2 | Configurar VS Code per a l'equip: extensions recomanades (Python, Vue, Docker, ESLint, Prettier) i format automàtic compartit (`.vscode/settings.json`). | DevOps | C1 | | Backlog |
| C3 | Crear el projecte Django amb Django REST Framework i l'estructura d'apps per mòduls (usuaris, catàleg, préstecs...). | Backend | C1 | | Backlog |
| C4 | Crear el projecte Vue 3 amb Vite, Vue Router, Pinia i axios. | Frontend | C1 | Sergi Garcia | Backlog |
| C5 | Crear el `docker-compose.yml` amb els serveis backend, frontend i PostgreSQL 16. | DevOps | C3, C4 | | Backlog |
| C6 | Crear la base de dades PostgreSQL (usuari, contrasenya i nom de la base de dades) amb volum persistent per no perdre les dades. | DevOps | C1 | | Backlog |
| C7 | Connectar Django amb PostgreSQL (`psycopg`) llegint les credencials del fitxer `.env`, i afegir un `.env.example` al repositori. Instal·lar la dependència `django-environ` per llegir el fitxer `.env`. | Backend | C3, C6 | | Backlog |
| C8 | Configurar la CI amb GitHub Actions: instal·lar dependències i executar els tests de backend i frontend a cada pull request. | DevOps | C3, C4 | | Backlog |
| C9 | Norma d'equip per a `main`, `develop` i les branques de bloc: pull request obligatòria, 1 aprovació d'una altra persona i CI en verd (vegeu "Norma de fusió"). GitHub no permet protegir branques en repositoris privats amb el pla gratuït. | DevOps | — | | Code Review |
| C10 | Afegir tots els membres de l'equip com a col·laboradors del repositori. | DevOps | C1 | | Backlog |
| C11 | Crear el tauler Kanban (Trello) amb les columnes, els límits de WIP i les etiquetes d'aquest document. | Scrum Master | — | | Backlog |
| C12 | Triar l'eina d'agent de cada rol (Backend, Frontend, QA, DevOps) i instal·lar-la a VS Code. | Tot l'equip | — | | Backlog |
| C13 | Consensuar l'`AGENTS.md`. *(Esborrany al repositori.)* | Tot l'equip | C1 | | Code Review |
| C14 | Acordar la plantilla d'especificació de tasques per a l'agent. *(Esborrany a `docs/plantilla-especificacio.md`.)* | Tot l'equip | — | | Code Review |
| C15 | Acordar la Definition of Done ampliada. *(Esborrany a la plantilla de PR.)* | Tot l'equip | — | | Code Review |
| C16 | Tasca trivial de cap a cap amb un agent: `GET /api/health/` amb test. L'especificació és a `docs/plantilla-especificacio.md`. | Backend | C3, C7, C12, C13, C14 | | Code Review |
| C17 | Lliurar l'entregable del Sprint 0: eines per rol, AGENTS.md, plantilla d'especificació, DoD ampliada i enllaç a la PR de C16. | Scrum Master | C12–C16 | | Backlog |
| C19 | Configurar els tests del backend amb pytest-django (`requirements-dev.txt` amb `pytest` i `pytest-django`, `pytest.ini` i un test de configuració). | Backend | C7 | | Done |
| C22 | Actualitzar l'AGENTS.md i el README per al sprint 2 | Tot l'equip | — | | Backlog |

### US0 — Navegació com a convidat

Comença a T9 per mantenir la numeració del document de tasques; T1–T8 són ara C1–C8.

**Abast al Sprint 0**: la pàgina principal només té el botó "Registra't". El cercador, els filtres, "Buscar llibres" i "Veure tot el catàleg" queden fora i tornaran a la US de cerca del catàleg; per això s'ha eliminat la T12.
Amb aquest abast, la T11 (component d'avís) passa a la US1 com a US1-T18, la T15 (permisos de DRF) passa a la US1 com a US1-T19 i la T14 (guard de rutes de comanda) queda fora de la planificació fins que hi hagi comandes i inici de sessió.

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T9 | Configurar el router amb rutes públiques: `/` (inici) i `/registre`. | Frontend | C4 | Pau Albert | Backlog |
| T10 | Maquetar la pantalla d'inici (responsive) amb la capçalera i el botó "Registra't". | Frontend | T9 | Pau Albert | Backlog |
| T13 | Connectar el botó "Registra't" a la pantalla de registre (US1). Si encara no existeix, crear una pàgina buida (placeholder). | Frontend | T9, T10 | Pau Albert | Backlog |
| T16 | Escriure els casos de prova a partir dels criteris d'acceptació. | QA | — | | Backlog |
| T17 | Tests E2E de navegació (Playwright): el botó "Registra't" porta a la pantalla de registre. | QA | T10, T13, T16, T20 | | Backlog |
| T18 | Prova manual en local i validació amb el Product Owner. | QA | T9–T20 | | Backlog |
| T19 | Configurar Vitest al frontend (script `npm run test`, que ja executa la CI) amb un test d'exemple. | Frontend | C4 | | Backlog |
| T20 | Configurar Playwright per als tests E2E amb un test d'exemple. | QA | C4 | | Backlog |
| T21 | Configurar Vitest al frontend | Frontend | C4 | | Backlog |
| T22 | Tests unitaris (Vitest) de la pàgina d'inici i del router | Frontend | T21 | | Backlog |
| T23 | Revisió d'accessibilitat i de mòbil de la pàgina d'inici | Frontend | — | | Backlog |
| T24 | Actualitzar els tests de navegació amb la capçalera nova | QA | US2-T7, US4-T7 | | Backlog |

### US1 — Registre d'usuari

El contracte de l'endpoint de registre és a `docs/api-registre.md`. La US24 actualitza el flux: després d'un registre correcte, el frontend desa els tokens i el perfil retornats per l'API i inicia la sessió automàticament.

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T1 | Model d'usuari personalitzat (`AbstractUser`) amb correu únic com a identificador, nom, adreça, número de carnet únic i rol (Usuari / Repartidor / Biblioteca). S'ha de fer abans de la primera migració del projecte. | Backend | C3 | Roger | Backlog |
| T2 | Crear i aplicar la migració inicial a la base de dades PostgreSQL (taula d'usuaris). | Backend | T1, C7 | Roger | Backlog |
| T3 | Serializer de registre amb validacions segons `docs/api-registre.md`: camps obligatoris, format del correu, format del carnet, unicitat del correu i del carnet, i contrasenya. | Backend | T1 | Alejandro | Backlog |
| T4 | Endpoint `POST /api/auth/register/` segons `docs/api-registre.md`, amb els missatges d'error exactes dels criteris ("Aquest correu electrònic ja està registrat", "Aquest usuari ja està registrat", "El format d'aquest carnet no és vàlid"). | Backend | T2, T3 | Alejandro | Backlog |
| T6 | Tests unitaris del backend: registre correcte, correu duplicat, carnet duplicat, camps buits, format invàlid. | Backend | T4 | Alejandro | Backlog |
| T7 | Maquetar el formulari de registre (responsive) amb el selector de tipus de compte (Usuari / Repartidor / Biblioteca). | Frontend | US0-T9 | Sergi Garcia | Backlog |
| T8 | Validació al client: camps obligatoris, format del correu, coincidència de contrasenyes. | Frontend | T7 | Sergi Garcia | Backlog |
| T9 | Connectar el formulari amb l'endpoint i mostrar els errors del backend al camp corresponent. | Frontend | T4, T8, T17 | Sergi Garcia | Backlog |
| T10 | Redirigir a la pàgina principal si el registre és correcte. | Frontend | T9 | Sergi Garcia | Backlog |
| T11 | Opcions "Repartidor" i "Biblioteca" mostren "Funcionalitat no implementada" (component de la T18). | Frontend | T7, T18 | Sergi Garcia | Backlog |
| T12 | Casos de prova a partir dels criteris d'acceptació. | QA | — | | Backlog |
| T13 | Tests E2E (Playwright): registre correcte amb redirecció, correu duplicat, carnet duplicat, Repartidor/Biblioteca. | QA | T10, T11, T12, US0-T20 | | Backlog |
| T14 | Validació manual en local amb el Product Owner. | QA | T1–T19 | | Backlog |
| T15 | Executar `migrate` automàticament en arrencar el contenidor del backend. | DevOps | C5, T2 | | Backlog |
| T17 | Configurar CORS amb `django-cors-headers` i els orígens permesos al fitxer `.env` (mai al repositori). | DevOps | C3 | | Backlog |
| T18 | Crear un component reutilitzable de missatge/avís (toast o modal) per a "Funcionalitat no implementada". *(Abans US0-T11.)* | Frontend | C4 | Pau Albert | Backlog |
| T19 | Configurar els permisos per defecte de DRF: `IsAuthenticated` per defecte i `AllowAny` explícit als endpoints públics (registre i salut). *(Abans US0-T15.)* | Backend | C3 | Alejandro | Backlog |
| T20 | Tancar la caixa de registre clicant fora (CA6) | Frontend | — | | Backlog |
| T21 | Passar els camps del model d'usuari a català | Backend | — | | Backlog |
| T22 | Registres simultanis no han de donar error 500 | Backend | — | | Backlog |
| T23 | Actualitzar el contracte del registre | Backend | T21 | | Backlog |
| T24 | Missatge quan el backend no respon | Frontend | — | | Backlog |
| T25 | Tests unitaris (Vitest) del formulari de registre | Frontend | US0-T21 | | Backlog |
| T26 | Activar el test de CA6 i afegir casos nous | QA | T20, T24 | | Backlog |

### US1.1 — Registre de repartidor

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T1 | Model del perfil de repartidor i migració | Backend | US1-T21 | | Backlog |
| T2 | Validadors de DNI/NIE, telèfon, matrícula i número de la Seguretat Social | Backend | — | | Backlog |
| T3 | Serializer de registre de repartidor | Backend | T1, T2 | | Backlog |
| T4 | Endpoint POST /api/auth/register/repartidor/ | Backend | T3 | | Backlog |
| T5 | Validar o rebutjar repartidors des de l'admin | Backend | T1 | | Backlog |
| T6 | Tests del backend del registre de repartidor | Backend | T4, T5 | | Backlog |
| T7 | Contracte de l'API de registre de repartidor | Backend | — | | Backlog |
| T8 | Formulari de registre de repartidor | Frontend | US1-T20 | | Backlog |
| T9 | Validació al client del registre de repartidor | Frontend | T8 | | Backlog |
| T10 | Connectar el registre de repartidor amb l'API | Frontend | T4, T9 | | Backlog |
| T11 | Pantalla de confirmació de la sol·licitud | Frontend | T10 | | Backlog |
| T12 | Vista de repartidor i missatge de validació incompleta | Frontend | US2-T11 | | Backlog |
| T13 | Tests unitaris (Vitest) del registre de repartidor | Frontend | T11, US0-T21 | | Backlog |
| T14 | Casos de prova del registre de repartidor | QA | — | | Backlog |
| T15 | Tests E2E del registre de repartidor | QA | T11, T12, T14 | | Backlog |
| T16 | Prova manual i validació amb el Product Owner | QA | T1–T15 | | Backlog |

### US1.2 — Registre de biblioteca

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T1 | Model de biblioteca i compte inactiu fins a la verificació | Backend | US1-T21 | | Backlog |
| T2 | Serializer de registre de biblioteca | Backend | T1 | | Backlog |
| T3 | Endpoint POST /api/auth/register/biblioteca/ | Backend | T2 | | Backlog |
| T4 | Enviar el correu de verificació | Backend | T3, T12 | | Backlog |
| T5 | Endpoint de verificació del correu | Backend | T4 | | Backlog |
| T6 | Tests del backend del registre de biblioteca | Backend | T5 | | Backlog |
| T7 | Contracte de l'API de registre de biblioteca | Backend | — | | Backlog |
| T8 | Botó "Registrar-se com a biblioteca" i formulari | Frontend | US1-T20 | | Backlog |
| T9 | Validació al client del registre de biblioteca | Frontend | T8 | | Backlog |
| T10 | Connectar el registre de biblioteca amb l'API | Frontend | T3, T9 | | Backlog |
| T11 | Pàgina de verificació del correu | Frontend | T5 | | Backlog |
| T12 | Configurar l'enviament de correus | DevOps | — | | Backlog |
| T13 | Tests unitaris (Vitest) del registre de biblioteca | Frontend | T11, US0-T21 | | Backlog |
| T14 | Casos de prova del registre de biblioteca | QA | — | | Backlog |
| T15 | Tests E2E del registre de biblioteca | QA | T10, T11, T14 | | Backlog |
| T16 | Prova manual i validació amb el Product Owner | QA | T1–T15 | | Backlog |

### US2 — Inici de sessió

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T1 | Configurar l'autenticació amb JWT | Backend | US1-T21 | | Backlog |
| T2 | Endpoints d'inici de sessió i renovació del token | Backend | T1 | | Backlog |
| T3 | Inici de sessió segons l'estat del compte | Backend | T2, US1.1-T1, US1.2-T1 | | Backlog |
| T4 | Endpoint GET /api/auth/me/ | Backend | T1 | | Backlog |
| T5 | Tests del backend de l'inici de sessió | Backend | T2, T3, T4 | | Backlog |
| T6 | Contracte de l'API d'autenticació | Backend | — | | Backlog |
| T7 | Caixa d'inici de sessió | Frontend | — | | Backlog |
| T8 | Formulari d'inici de sessió | Frontend | T7 | | Backlog |
| T9 | Estat de la sessió (Pinia) | Frontend | — | | Backlog |
| T10 | Enviar el token a cada petició | Frontend | T9 | | Backlog |
| T11 | Connectar l'inici de sessió amb l'API | Frontend | T2, T8, T9 | | Backlog |
| T12 | Capçalera segons la sessió | Frontend | T9 | | Backlog |
| T13 | Tests unitaris (Vitest) de l'inici de sessió | Frontend | T11, US0-T21 | | Backlog |
| T14 | Casos de prova de l'inici de sessió | QA | — | | Backlog |
| T15 | Tests E2E de l'inici de sessió | QA | T11, T12, T14 | | Backlog |
| T16 | Prova manual i validació amb el Product Owner | QA | T1–T15 | | Backlog |

### US4 — Cerca de llibres

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T1 | Models del catàleg: llibre i exemplars per biblioteca | Backend | US1.2-T1 | | Backlog |
| T2 | Model de valoracions | Backend | T1 | | Backlog |
| T3 | Endpoint de cerca GET /api/cataleg/llibres/?q= | Backend | T1, T2 | | Backlog |
| T4 | Dades d'exemple del catàleg | Backend | T1, T2 | | Backlog |
| T5 | Tests del backend de la cerca | Backend | T3 | | Backlog |
| T6 | Contracte de l'API de cerca | Backend | — | | Backlog |
| T7 | Cercador a la pàgina d'inici | Frontend | — | | Backlog |
| T8 | Pàgina de resultats de la cerca | Frontend | T3, T7 | | Backlog |
| T9 | Missatge quan no hi ha resultats | Frontend | T8 | | Backlog |
| T10 | Tests unitaris (Vitest) de la cerca | Frontend | T9, US0-T21 | | Backlog |
| T11 | Casos de prova de la cerca | QA | — | | Backlog |
| T12 | Tests E2E de la cerca | QA | T4, T9, T11 | | Backlog |
| T13 | Prova manual i validació amb el Product Owner | QA | T1–T12 | | Backlog |

### US17 — Gestió del catàleg de biblioteca

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| T1 | Permisos del catàleg | Backend | US2-T1, US1.2-T1 | | Backlog |
| T2 | Validació de l'ISBN | Backend | — | | Backlog |
| T3 | Endpoints per llistar i afegir llibres al catàleg | Backend | T1, T2, US4-T1 | | Backlog |
| T4 | Endpoints per editar, canviar exemplars i retirar llibres | Backend | T3 | | Backlog |
| T5 | Desar i mostrar la portada | Backend | US4-T1 | | Backlog |
| T6 | Tests del backend del catàleg | Backend | T4, T5 | | Backlog |
| T7 | Contracte de l'API del catàleg | Backend | — | | Backlog |
| T8 | Pàgina "El meu catàleg" | Frontend | US2-T11 | | Backlog |
| T9 | Formulari per afegir un llibre | Frontend | T3, T8 | | Backlog |
| T10 | Editar, canviar exemplars i retirar llibres | Frontend | T4, T8 | | Backlog |
| T11 | Tests unitaris (Vitest) del catàleg | Frontend | T10, US0-T21 | | Backlog |
| T12 | Casos de prova del catàleg | QA | — | | Backlog |
| T13 | Tests E2E del catàleg | QA | T10, T12, US4-T9 | | Backlog |
| T14 | Prova manual i validació amb el Product Owner | QA | T1–T13 | | Backlog |

### Desplegament

| ID | Tasca | Rol | Depèn de | Delegació | Estat |
|---|---|---|---|---|---|
| D1 | Triar on es desplega l'aplicació | DevOps | — | | Backlog |
| D2 | Configuració de producció de Django | Backend | D1 | | Backlog |
| D3 | Servidor de producció del backend | DevOps | D2 | | Backlog |
| D4 | Build i publicació del frontend | DevOps | D1 | | Backlog |
| D5 | Base de dades de producció | DevOps | D1 | | Backlog |
| D6 | Secrets i variables de producció | DevOps | D1 | | Backlog |
| D7 | Desplegament automàtic des de main | DevOps | D3, D4, D5, D6 | | Backlog |
| D8 | Adreça pública amb HTTPS | DevOps | D4 | | Backlog |
| D9 | Correu i portades en producció | DevOps | D3, US1.2-T12, US17-T5 | | Backlog |
| D10 | Prova de l'aplicació desplegada | QA | D7, D8 | | Backlog |
| D11 | Documentar el desplegament | DevOps | D7 | | Backlog |





## Desplegament

La decisió d'equip per al desplegament de l'aplicació és la següent:

| Component | Servei triat | Motiu | Alternativa descartada |
|---|---|---|---|
| Frontend (Vue 3 + Vite) | Render Static Site | Servei gratuït i senzill d'utilitzar per desplegar un frontend estàtic. | Vercel i Netlify: no s'han triat perquè l'equip ha acordat utilitzar Render per al frontend. |
| Backend (Django + DRF) | Render Web Service | Servei gratuït i senzill d'utilitzar per desplegar una aplicació web amb Django. | Azure: més complex per a un projecte petit. |
| Base de dades (PostgreSQL 16) | Neon | Servei gratuït, senzill d'utilitzar i compatible amb PostgreSQL i amb l'ORM de Django. | Firebase: és NoSQL i no encaixa amb l'ORM de Django; Azure: més complex per a un projecte petit; Render PostgreSQL: el servei gratuït caduca als 30 dies. |

Aquesta és una decisió de l'equip per a aquest projecte. Es revisarà si canvien les condicions, els plans gratuïts o les necessitats de l'aplicació.

### Limitacions conegudes

- Els serveis gratuïts poden tenir limitacions d'ús, rendiment, emmagatzematge o disponibilitat: [verificar segons el pla vigent abans del desplegament].
- Render PostgreSQL no s'utilitzarà perquè el servei gratuït caduca als 30 dies.

### Backend a Render Web Service

El backend Django s'executa en producció amb Gunicorn i utilitza WhiteNoise per servir els fitxers estàtics.

A la configuració del servei de Render, l'ordre de compilació ha d'instal·lar les dependències del backend:

pip install -r backend/requirements.txt

cd backend && python manage.py collectstatic --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT

Si el servei de Render es crea com a servei Docker (és el cas del backend de develop), Render construeix la imatge amb `backend/Dockerfile`, que ja recull els fitxers estàtics en construir-se. Configuració del servei:

| Camp a Render | Valor |
|---|---|
| Root Directory | `backend` |
| Dockerfile Path | `Dockerfile` |
| Docker Command | `sh arrenca.sh` |

`arrenca.sh` aplica les migracions pendents i aixeca Gunicorn al port de Render. El Docker Command de Render no passa per cap shell, així que no admet `&&`: per això les ordres són a l'script. Si `migrate` falla, el servei no arrenca i el desplegament queda en error.

### Frontend a Render Static Site

El frontend es publica com a lloc estàtic: Render fa el build de Vue i serveix els fitxers de `frontend/dist`. Configuració del servei:

| Camp a Render | Valor |
|---|---|
| Root Directory | `frontend` |
| Build Command | `npm ci && npm run build` |
| Publish Directory | `dist` |
| Variable `VITE_API_URL` | `https://<backend>.onrender.com`, sense `/api` al final |

`VITE_API_URL` s'incrusta al codi en fer el build, així que si es canvia cal tornar a desplegar el frontend. Si no està definida, el build de Render s'atura amb un error, perquè el frontend publicat no busqui l'API a `localhost`.

Perquè rutes com `/registre` funcionin en recarregar la pàgina o en obrir-les des d'un enllaç, cal afegir aquesta regla a "Redirects/Rewrites":

| Source | Destination | Action |
|---|---|---|
| `/*` | `/index.html` | Rewrite |

Sense la regla, Render busca un fitxer `/registre` que no existeix i respon 404. Amb la regla, sempre serveix `index.html` i és Vue Router qui mostra la pàgina. Els fitxers que sí existeixen (JavaScript, CSS, imatges) es continuen servint normalment.

Per provar el build de producció en local abans de desplegar (des de `frontend/`):

```bash
VITE_API_URL=http://localhost:8000 npm run build
npm run preview
```

### Variables d'entorn del desplegament

Variables del Render Web Service del backend. `<backend>` i `<frontend>` són els noms dels serveis a Render. Els secrets es posen només al panell de Render, mai al repositori.

| Variable | Valor a Render |
|---|---|
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | Clau aleatòria de 32 caràcters com a mínim |
| `DJANGO_ALLOWED_HOSTS` | `<backend>.onrender.com` |
| `CORS_ALLOWED_ORIGINS` | `https://<frontend>.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://<frontend>.onrender.com` |
| `DJANGO_PROXY_HTTPS` | `True`, perquè Render acaba l'HTTPS abans d'arribar a Django |
| `FRONTEND_URL` | `https://<frontend>.onrender.com`, sense `/` al final. És l'adreça dels enllaços dels correus |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Dades de connexió de Neon |
| `POSTGRES_HOST` | Host directe de Neon, sense `-pooler` |
| `EMAIL_HOST`, `EMAIL_PORT` | Servidor SMTP. Amb Brevo: `smtp-relay.brevo.com` i `2525` (el 2525 per si el pla gratuït de Render bloqueja els ports SMTP habituals) |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Login i clau SMTP del proveïdor de correu |
| `OPENROUTESERVICE_API_KEY` | Clau privada del compte d'OpenRouteService (US23); només al backend, mai al frontend |
| `EMAIL_USE_TLS` | `True` |
| `DEFAULT_FROM_EMAIL` | Remitent verificat al proveïdor, p. ex. `bookit <adreça@exemple.cat>` |
| `STRIPE_SECRET_KEY` | Clau secreta del sandbox de Stripe (`sk_test_...`), només al backend |
| `STRIPE_WEBHOOK_SECRET` | Secret de signatura del webhook de prova (`whsec_...`), només al backend |

Amb `DJANGO_DEBUG=False`, les cookies segures, la redirecció a HTTPS, HSTS i `POSTGRES_SSLMODE=require` s'activen sols. Si s'afegeix un domini propi, cal afegir-lo a les variables de domini.
La clau d'OpenRouteService s'ha de crear al compte HeiGIT i afegir manualment com a secret del Render Web Service del backend; no s'ha de desar al repositori ni exposar-la al codi Vue.

Per a US29, creeu o seleccioneu el sandbox de Stripe, copieu-ne la clau `sk_test_...` i afegiu-la al `.env` local i a les variables del Render Web Service del backend. Tot el flux d'US29 s'ha de mantenir en mode de prova: els pagaments són simulats, no mouen diners i no generen comissions de processament. Al sandbox de Stripe, creeu un endpoint de webhook a `https://<backend>/api/prestecs/pagaments/webhook/` amb els esdeveniments `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed` i `checkout.session.expired`, i afegiu el seu secret `whsec_...` a Render. En local, `stripe listen --forward-to localhost:8000/api/prestecs/pagaments/webhook/` dona un secret de prova per al `.env`. No configureu claus `sk_live_...` ni `pk_live_...`, ni deseu claus reals al repositori.

### Pendent

- [Configurar les variables d'entorn del desplegament](#variables-dentorn-del-desplegament).
- [Configurar la CI/CD](#cicd).
- [Documentar la configuració dels serveis de desplegament](#configuració-dels-serveis-de-desplegament).
