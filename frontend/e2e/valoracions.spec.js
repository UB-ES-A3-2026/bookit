import { test, expect } from "@playwright/test";

// Tests E2E de les valoracions (US32-T8). Cada test correspon a un cas de
// docs/casos-prova-us32.md marcat per automatitzar amb Playwright. L'API se
// simula amb page.route, com als altres E2E, i es desa cada petició que no és un
// GET per comprovar què envia la fitxa.

const NOMES_TORNATS = "Només pots valorar els llibres que has tingut en préstec i ja has tornat.";

async function entrarCom(page, rol, nom = "Laia Vidal") {
  await page.addInitScript(
    ({ rol, nom }) => {
      sessionStorage.setItem(
        "bookit.sessio",
        JSON.stringify({
          accessToken: `token-e2e-${rol}`,
          refreshToken: `refresh-e2e-${rol}`,
          usuari: { id: 25, nom, rol, address: "C/ Major 1, Girona" },
          rol,
        }),
      );
    },
    { rol, nom },
  );
}

function fitxa(camps = {}) {
  return {
    id: 12,
    titol: "Solitud",
    autor: "Víctor Català",
    isbn: "9788475882574",
    portada: "",
    disponible: true,
    mitjana_valoracions: 2,
    nombre_valoracions: 1,
    la_meva_valoracio: null,
    pot_valorar: false,
    ...camps,
  };
}

// `fitxes` és la llista de fitxes que retorna l'API, una per petició (l'última es
// repeteix). `altres` respon les peticions que no són GET, per mètode i camí.
async function simula(page, fitxes, altres = {}) {
  const peticions = [];
  const pendents = [...fitxes];
  await page.route("**/api/**", async (ruta) => {
    const peticio = ruta.request();
    const cami = new URL(peticio.url()).pathname.replace(/^\/api/, "");
    if (peticio.method() === "GET") {
      if (cami === "/cataleg/llibres/12/") {
        const dades = pendents.length > 1 ? pendents.shift() : pendents[0];
        return ruta.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(dades) });
      }
      if (cami === "/cataleg/llibres/12/biblioteques/") {
        return ruta.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            biblioteques: [
              { id: 3, nom: "Biblioteca Montbau", carrer: "C/ Major", numero_porta: "1", exemplars: 2 },
            ],
            ordenada_per_distancia: false,
            missatge: null,
          }),
        });
      }
      return ruta.fulfill({ status: 200, contentType: "application/json", body: "[]" });
    }

    const cos = peticio.postData();
    peticions.push({ metode: peticio.method(), cami, cos: cos ? JSON.parse(cos) : null });
    const resposta = altres[`${peticio.method()} ${cami}`];
    if (!resposta) {
      return ruta.fulfill({ status: 404, contentType: "application/json", body: '{"detail": "No trobat"}' });
    }
    const { status, dades } = resposta();
    if (status === 204) {
      return ruta.fulfill({ status });
    }
    return ruta.fulfill({ status, contentType: "application/json", body: JSON.stringify(dades) });
  });
  return peticions;
}

async function obrirFitxa(page) {
  await page.goto("/llibres/12");
  await expect(page.getByRole("heading", { name: "Solitud", exact: true })).toBeVisible();
}

const estrelles = (page) => page.getByRole("group", { name: "La teva valoració" });
const estrella = (page, n) =>
  page.getByRole("button", { name: `Valorar amb ${n === 1 ? "1 estrella" : `${n} estrelles`}`, exact: true });

test.describe("valorar un llibre retornat (US32)", () => {
  test("CP-US32-01 · valora el llibre i la fitxa mostra la puntuació", async ({ page }) => {
    await entrarCom(page, "usuari");
    const peticions = await simula(
      page,
      [
        fitxa({ pot_valorar: true }),
        fitxa({ pot_valorar: true, la_meva_valoracio: 4, mitjana_valoracions: 3, nombre_valoracions: 2 }),
      ],
      { "PUT /cataleg/llibres/12/valoracio/": () => ({ status: 201, dades: { llibre: 12, puntuacio: 4 } }) },
    );
    await obrirFitxa(page);

    await expect(page.getByText("2 de 5 · 1 valoració", { exact: true })).toBeVisible();
    await expect(page.getByText("Ja l'has llegit. Quantes estrelles li poses?", { exact: true })).toBeVisible();
    await estrella(page, 4).click();

    await expect(page.getByRole("status").getByText("Has valorat el llibre amb 4 estrelles.")).toBeVisible();
    await expect(page.getByText("3 de 5 · 2 valoracions", { exact: true })).toBeVisible();
    await expect(page.getByText("La teva valoració: 4 estrelles.", { exact: true })).toBeVisible();
    await expect(estrella(page, 4)).toHaveAttribute("aria-pressed", "true");
    await expect(estrelles(page).locator(".star--on")).toHaveCount(4);
    expect(peticions).toEqual([{ metode: "PUT", cami: "/cataleg/llibres/12/valoracio/", cos: { puntuacio: 4 } }]);
  });

  test("CP-US32-02 · canvia la valoració que ja tenia", async ({ page }) => {
    await entrarCom(page, "usuari");
    const peticions = await simula(
      page,
      [
        fitxa({ pot_valorar: true, la_meva_valoracio: 2 }),
        fitxa({ pot_valorar: true, la_meva_valoracio: 5, mitjana_valoracions: 5 }),
      ],
      { "PUT /cataleg/llibres/12/valoracio/": () => ({ status: 200, dades: { llibre: 12, puntuacio: 5 } }) },
    );
    await obrirFitxa(page);

    await expect(page.getByText("La teva valoració: 2 estrelles.", { exact: true })).toBeVisible();
    await estrella(page, 5).click();

    await expect(page.getByRole("status").getByText("Has canviat la teva valoració a 5 estrelles.")).toBeVisible();
    await expect(page.getByText("La teva valoració: 5 estrelles.", { exact: true })).toBeVisible();
    await expect(page.getByText("5 de 5 · 1 valoració", { exact: true })).toBeVisible();
    expect(peticions).toEqual([{ metode: "PUT", cami: "/cataleg/llibres/12/valoracio/", cos: { puntuacio: 5 } }]);
  });

  test("CP-US32-03 · treu la valoració i la pot tornar a posar", async ({ page }) => {
    await entrarCom(page, "usuari");
    const peticions = await simula(
      page,
      [
        fitxa({ pot_valorar: true, la_meva_valoracio: 2 }),
        fitxa({ pot_valorar: true, mitjana_valoracions: null, nombre_valoracions: 0 }),
        fitxa({ pot_valorar: true, la_meva_valoracio: 3, mitjana_valoracions: 3 }),
      ],
      {
        "DELETE /cataleg/llibres/12/valoracio/": () => ({ status: 204 }),
        "PUT /cataleg/llibres/12/valoracio/": () => ({ status: 201, dades: { llibre: 12, puntuacio: 3 } }),
      },
    );
    await obrirFitxa(page);

    await page.getByRole("button", { name: "Treure la meva valoració", exact: true }).click();

    await expect(page.getByRole("status").getByText("Has tret la teva valoració.")).toBeVisible();
    await expect(page.getByText("Sense valoracions", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Treure la meva valoració" })).toHaveCount(0);
    await expect(estrelles(page).locator(".star--on")).toHaveCount(0);

    await estrella(page, 3).click();
    await expect(page.getByRole("status").getByText("Has valorat el llibre amb 3 estrelles.")).toBeVisible();
    expect(peticions.map((p) => `${p.metode} ${p.cami}`)).toEqual([
      "DELETE /cataleg/llibres/12/valoracio/",
      "PUT /cataleg/llibres/12/valoracio/",
    ]);
  });

  test("CP-US32-04 · la fitxa mostra la valoració pròpia sense haver de fer res", async ({ page }) => {
    await entrarCom(page, "usuari");
    await simula(page, [fitxa({ pot_valorar: true, la_meva_valoracio: 2 })]);

    await obrirFitxa(page);

    await expect(page.getByText("La teva valoració: 2 estrelles.", { exact: true })).toBeVisible();
    await expect(estrella(page, 2)).toHaveAttribute("aria-pressed", "true");
    await expect(estrella(page, 3)).toHaveAttribute("aria-pressed", "false");
    await expect(estrelles(page).locator(".star--on")).toHaveCount(2);
  });
});

test.describe("qui no pot valorar (US32)", () => {
  test("CP-US32-05 · un lector que no l'ha tornat no veu les estrelles", async ({ page }) => {
    await entrarCom(page, "usuari");
    const peticions = await simula(page, [fitxa()]);

    await obrirFitxa(page);

    await expect(page.getByText("2 de 5 · 1 valoració", { exact: true })).toBeVisible();
    await expect(page.getByText("Podràs valorar aquest llibre quan l'hagis tornat.", { exact: true })).toBeVisible();
    await expect(estrelles(page)).toHaveCount(0);
    expect(peticions).toEqual([]);
  });

  test("CP-US32-05 · si l'API rebutja la valoració, la fitxa en mostra el motiu", async ({ page }) => {
    await entrarCom(page, "usuari");
    await simula(page, [fitxa({ pot_valorar: true, la_meva_valoracio: 2 })], {
      "PUT /cataleg/llibres/12/valoracio/": () => ({ status: 403, dades: { detail: NOMES_TORNATS } }),
    });
    await obrirFitxa(page);

    await estrella(page, 5).click();

    await expect(page.getByRole("alert").getByText(NOMES_TORNATS, { exact: true })).toBeVisible();
    await expect(page.getByText("La teva valoració: 2 estrelles.", { exact: true })).toBeVisible();
    await expect(estrelles(page).locator(".star--on")).toHaveCount(2);
  });

  for (const rol of ["biblioteca", "repartidor"]) {
    test(`CP-US32-08 · amb el rol ${rol} no s'ofereix valorar`, async ({ page }) => {
      await entrarCom(page, rol, "Compte E2E");
      const peticions = await simula(page, [fitxa()]);

      await obrirFitxa(page);

      await expect(page.getByText("2 de 5 · 1 valoració", { exact: true })).toBeVisible();
      await expect(estrelles(page)).toHaveCount(0);
      await expect(page.getByText("Podràs valorar aquest llibre")).toHaveCount(0);
      expect(peticions).toEqual([]);
    });
  }

  test("CP-US32-09 · un visitant veu la mitjana i les biblioteques, però no pot valorar", async ({ page }) => {
    const peticions = await simula(page, [fitxa({ mitjana_valoracions: 3.5, nombre_valoracions: 2 })]);

    await obrirFitxa(page);

    await expect(page.getByText("Víctor Català")).toBeVisible();
    await expect(page.getByText("3,5 de 5 · 2 valoracions", { exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Biblioteca Montbau" })).toBeVisible();
    await expect(estrelles(page)).toHaveCount(0);
    await expect(page.getByText("Podràs valorar aquest llibre")).toHaveCount(0);
    expect(peticions).toEqual([]);
  });
});
