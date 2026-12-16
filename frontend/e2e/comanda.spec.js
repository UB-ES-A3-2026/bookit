import { test, expect } from "@playwright/test";

// Tests E2E de la comanda amb diversos llibres (US6-T10).
// Els resultats i la confirmació es simulen amb page.route perquè no hi ha
// una fixture E2E estable amb catàlegs, biblioteques i estoc.

const URL_CERCA = "**/api/cataleg/llibres/**";
const URL_COMANDA = "**/api/prestecs/comandes/";
const URL_COSTOS = "**/api/prestecs/comandes/cost-enviament/";
const URL_NOTIFICACIONS = "**/api/prestecs/notificacions/";
const URL_ADRECES = "**/api/usuaris/adreces/";

async function entrarComUsuari(page) {
  // La capçalera demana les notificacions (US8) i la comanda, el cost d'enviament (US7).
  // Amb el token de prova el backend respondria 401 i es tancaria la sessió.
  await page.route(URL_NOTIFICACIONS, (ruta) =>
    ruta.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
  await page.route(URL_COSTOS, (ruta) =>
    ruta.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ domicili: "2.50", recollida: "0.00" }),
    }),
  );
  // La cistella busca l'adreça predeterminada (US33): sense cap, fa servir la del perfil.
  await page.route(URL_ADRECES, (ruta) =>
    ruta.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
  await page.addInitScript(() => {
    sessionStorage.setItem(
      "bookit.sessio",
      JSON.stringify({
        accessToken: "token-e2e-usuari",
        refreshToken: "refresh-e2e-usuari",
        usuari: {
          id: 25,
          nom: "Usuari E2E",
          correu: "usuari.e2e@example.com",
          adreca: "C/ Major 1",
          rol: "usuari",
        },
        rol: "usuari",
      }),
    );
  });
}

function llibre({ id, titol, disponible = true }) {
  return {
    id,
    titol,
    autor: `Autor ${id}`,
    portada: "",
    disponible,
    mitjana_valoracions: null,
    nombre_valoracions: 0,
    biblioteca: disponible ? { id: 3, nom: "Biblioteca Montbau" } : null,
  };
}

async function obrirCerca(page, llibres) {
  await page.route(URL_CERCA, async (ruta) => {
    await ruta.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        count: llibres.length,
        next: null,
        previous: null,
        results: llibres,
      }),
    });
  });
  await page.goto("/cerca?q=llibre");
  await expect(page.getByRole("heading", { name: "Resultats de la cerca", exact: true })).toBeVisible();
}

// El detall del llibre (US5) diu quines biblioteques el tenen. Des d'allà es tria
// de quina biblioteca s'afegeix a la comanda (US6-T12).
async function simularBiblioteques(page) {
  await page.route("**/api/cataleg/llibres/*/biblioteques/", (ruta) =>
    ruta.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        biblioteques: [
          { id: 3, nom: "Biblioteca Montbau", carrer: "C/ Arquitecte Moragas", numero_porta: "6", exemplars: 2 },
        ],
        ordenada_per_distancia: false,
        missatge: null,
      }),
    }),
  );
}

function targeta(page, titol) {
  return page
    .getByRole("list", { name: "Resultats de la cerca" })
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name: titol, exact: true }) });
}

test.describe("comanda amb diversos llibres (US6)", () => {
  test("CP-US6-01 · afegeix diversos llibres i confirma la comanda", async ({ page }) => {
    await entrarComUsuari(page);
    await obrirCerca(page, [
      llibre({ id: 7, titol: "Solitud" }),
      llibre({ id: 9, titol: "La plaça del Diamant" }),
    ]);

    await simularBiblioteques(page);
    const afegirDesDeMontbau = page.getByRole("button", {
      name: "Afegir a la comanda des de Biblioteca Montbau",
      exact: true,
    });

    // El botó de la cerca porta al detall, on es tria la biblioteca.
    await targeta(page, "Solitud").getByRole("button", { name: "Afegir a la comanda", exact: true }).click();
    await expect(page).toHaveURL(/\/llibres\/7/);
    await afegirDesDeMontbau.click();
    await expect(page.getByText("Aquest llibre ja és a la teva comanda.")).toBeVisible();

    await page.goBack();
    await targeta(page, "La plaça del Diamant").getByRole("button", { name: "Afegir a la comanda", exact: true }).click();
    await afegirDesDeMontbau.click();

    await page.getByRole("link", { name: "Veure la comanda", exact: true }).click();

    await expect(page).toHaveURL("/comanda");
    await expect(page.getByRole("heading", { name: "Solitud", exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "La plaça del Diamant", exact: true })).toBeVisible();

    let cosEnviat;
    await page.route(URL_COMANDA, async (ruta) => {
      cosEnviat = ruta.request().postDataJSON();
      await ruta.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({ id: 12, estat: "rebuda", llibres: [] }),
      });
    });

    // El lliurament a domicili passa pel pagament (US29, pagament-enviament.spec.js):
    // aquí es prova la comanda de diversos llibres amb recollida a la biblioteca.
    await page.getByLabel(/Recollida a la biblioteca/).check();
    await page.getByRole("button", { name: "Confirmar comanda", exact: true }).click();

    await expect(page.getByText("Encara no has afegit cap llibre a la comanda.", { exact: true })).toBeVisible();
    expect(cosEnviat).toEqual({
      biblioteca: 3,
      llibres: [7, 9],
      tipus_lliurament: "recollida",
      adreca_lliurament: "",
    });
  });

  test("CP-US6-09 · impedeix confirmar quan se supera el límit", async ({ page }) => {
    await entrarComUsuari(page);
    await page.addInitScript(() => {
      localStorage.setItem("bookit.comanda.25", JSON.stringify([
        { id: 1, titol: "Llibre 1", autor: "Autor 1", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
        { id: 2, titol: "Llibre 2", autor: "Autor 2", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
        { id: 3, titol: "Llibre 3", autor: "Autor 3", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
        { id: 4, titol: "Llibre 4", autor: "Autor 4", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
        { id: 5, titol: "Llibre 5", autor: "Autor 5", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
        { id: 6, titol: "Llibre 6", autor: "Autor 6", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
      ]));
    });

    await page.goto("/comanda");

    await expect(page.getByText("Has superat el límit de llibres per aquesta comanda, elimina un per continuar", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Confirmar comanda", exact: true })).toBeDisabled();
  });

  // Des de la US30-T5 el botó crida l'API de la llista d'espera.
  async function simulaLlistaEspera(page) {
    const crides = [];
    await page.route("**/api/cataleg/llibres/*/llista-espera/", async (ruta) => {
      crides.push(ruta.request().url());
      await ruta.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify({ llibre: 9, data_alta: "2026-12-15T10:00:00Z" }) });
    });
    return crides;
  }

  test("CP-US6-10 · no permet afegir un llibre sense estoc i ofereix l'espera", async ({ page }) => {
    await entrarComUsuari(page);
    await obrirCerca(page, [llibre({ id: 9, titol: "Solitud sense estoc", disponible: false })]);
    // Es registra després de la cerca, que captura totes les rutes de /llibres/.
    const crides = await simulaLlistaEspera(page);

    const senseEstoc = targeta(page, "Solitud sense estoc");
    await expect(senseEstoc.getByText(/Aquest llibre no te estoc en aquest moment/)).toBeVisible();
    await expect(senseEstoc.getByRole("button", { name: "No disponible", exact: true })).toBeDisabled();

    await senseEstoc.getByRole("button", { name: "Apuntar-me a la llista d'espera", exact: true }).click();
    await expect(senseEstoc.getByRole("button", { name: "Apuntat a la llista d'espera", exact: true })).toBeDisabled();
    expect(crides).toEqual([expect.stringContaining("/api/cataleg/llibres/9/llista-espera/")]);
  });

  test("CP-US6-10 · mostra estoc rebutjat en confirmar i permet apuntar-s'hi", async ({ page }) => {
    await entrarComUsuari(page);
    const crides = await simulaLlistaEspera(page);
    await page.addInitScript(() => {
      localStorage.setItem("bookit.comanda.25", JSON.stringify([
        { id: 9, titol: "Solitud", autor: "Víctor Català", biblioteca: { id: 3, nom: "Biblioteca Montbau" } },
      ]));
    });

    await page.route(URL_COMANDA, async (ruta) => {
      await ruta.fulfill({
        status: 400,
        contentType: "application/json",
        body: JSON.stringify({
          llibres: ["Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera"],
          sense_estoc: [9],
        }),
      });
    });

    await page.goto("/comanda");
    await page.getByLabel(/Recollida a la biblioteca/).check();
    await page.getByRole("button", { name: "Confirmar comanda", exact: true }).click();

    await expect(page.getByRole("alert").getByText("Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Apuntar-me a la llista d'espera", exact: true }).click();
    await expect(page.getByRole("button", { name: "Apuntat a la llista d'espera", exact: true })).toBeDisabled();
    await expect(page.getByText("T'has apuntat a la llista d'espera d'aquest llibre. T'avisarem quan torni a estar disponible.", { exact: true })).toBeVisible();
    expect(crides).toEqual([expect.stringContaining("/api/cataleg/llibres/9/llista-espera/")]);
  });

  test("redirigeix un usuari sense sessió quan obre la comanda", async ({ page }) => {
    await page.goto("/comanda");
    await expect(page).toHaveURL("/inicia-sessio");
  });
});
