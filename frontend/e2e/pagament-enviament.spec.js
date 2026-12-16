import { expect, test } from "@playwright/test";

const BASE_URL = "http://localhost:5173";
const URL_COSTOS = "**/api/prestecs/comandes/cost-enviament/";
const URL_PAGAMENTS = "**/api/prestecs/pagaments/";
const URL_COMANDES = "**/api/prestecs/comandes/";
const URL_NOTIFICACIONS = "**/api/prestecs/notificacions/";
const URL_ADRECES = "**/api/usuaris/adreces/";
const URL_CHECKOUT = "https://checkout.stripe.com/c/pay/cs_test_e2e";
const LLIBRE = {
  id: 7,
  titol: "La plaça del Diamant",
  autor: "Mercè Rodoreda",
  portada: "",
  biblioteca: { id: 3, nom: "Biblioteca Montbau" },
};

async function prepararUsuari(page) {
  await page.addInitScript((llibre) => {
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
    localStorage.setItem("bookit.comanda.25", JSON.stringify([llibre]));
  }, LLIBRE);

  await page.route(URL_NOTIFICACIONS, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: "[]",
    });
  });
  await page.route(URL_COSTOS, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ domicili: "2.50", recollida: "0.00" }),
    });
  });
  // La cistella busca l'adreça predeterminada (US33): sense cap, fa servir la del perfil.
  await page.route(URL_ADRECES, async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
}

async function obrirCistella(page) {
  await page.goto("/comanda");
  await expect(
    page.getByRole("heading", { name: "La meva cistella", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: LLIBRE.titol, exact: true })).toBeVisible();
}

async function simularCheckout(page) {
  await page.route(URL_CHECKOUT, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "text/html",
      body: `<!doctype html>
        <html lang="ca">
          <body>
            <h1>Stripe Checkout de prova</h1>
            <a href="${BASE_URL}/pagament/correcte?pagament=15">Completar pagament</a>
            <a href="${BASE_URL}/pagament/cancellat?pagament=15">Cancel payment</a>
          </body>
        </html>`,
    });
  });
}

function dadesComanda(id, estat = "rebuda") {
  return {
    id,
    estat,
    biblioteca: { id: 3, nom: "Biblioteca Montbau" },
    llibres: [{ id: LLIBRE.id, titol: LLIBRE.titol, autor: LLIBRE.autor, portada: "" }],
    tipus_lliurament: "domicili",
    adreca_lliurament: "C/ Major 1",
    cost_enviament: "2.50",
    data_lliurament: "2026-12-17",
    creada: "2026-12-16T10:00:00Z",
  };
}

test.describe("pagament de l'enviament (US29)", () => {
  test("CP-US29-01 i CP-US29-02 · paga abans de crear la comanda i mostra la confirmació", async ({
    page,
  }) => {
    await prepararUsuari(page);
    await simularCheckout(page);
    let dadesEnviades;
    let comandesCreades = 0;
    await page.route(URL_PAGAMENTS, async (route) => {
      if (route.request().method() !== "POST") {
        await route.continue();
        return;
      }
      dadesEnviades = route.request().postDataJSON();
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          id: 15,
          estat: "pendent",
          cost_enviament: "2.50",
          url_pagament: URL_CHECKOUT,
        }),
      });
    });
    await page.route(URL_COMANDES, async (route) => {
      if (route.request().method() === "POST") {
        comandesCreades += 1;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([]),
      });
    });
    await page.route("**/api/prestecs/pagaments/15/", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: 15,
          estat: "pagat",
          cost_enviament: "2.50",
          motiu: "",
          comanda: 42,
        }),
      });
    });

    await obrirCistella(page);
    await expect(page.locator(".cost-total strong")).toHaveText("2,50 €");
    await page.getByRole("button", { name: "Confirmar comanda" }).click();

    await expect(page).toHaveURL(URL_CHECKOUT);
    expect(dadesEnviades).toEqual({
      biblioteca: 3,
      llibres: [7],
      tipus_lliurament: "domicili",
      adreca_lliurament: "C/ Major 1",
    });
    expect(comandesCreades).toBe(0);

    await page.getByRole("link", { name: "Completar pagament" }).click();
    await expect(page).toHaveURL(`${BASE_URL}/pagament/correcte?pagament=15`);
    await expect(page.getByRole("heading", { name: "Pagament completat" })).toBeVisible();
    await expect(page.getByText("està registrada.", { exact: false })).toContainText("#42");
    await expect
      .poll(() => page.evaluate(() => localStorage.getItem("bookit.comanda.25")))
      .toBeNull();
  });

  test("CP-US29-03 · mostra el motiu de cancel·lació i permet tornar-ho a provar", async ({
    page,
  }) => {
    await prepararUsuari(page);
    await simularCheckout(page);
    await page.route(URL_PAGAMENTS, async (route) => {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          id: 15,
          estat: "pendent",
          cost_enviament: "2.50",
          url_pagament: URL_CHECKOUT,
        }),
      });
    });
    await page.route("**/api/prestecs/pagaments/15/", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: 15,
          estat: "cancellat",
          cost_enviament: "2.50",
          motiu: "El pagament no s'ha completat a temps i s'ha cancel·lat.",
          comanda: null,
        }),
      });
    });

    await obrirCistella(page);
    await page.getByRole("button", { name: "Confirmar comanda" }).click();
    await page.getByRole("link", { name: "Cancel payment" }).click();

    await expect(page.getByRole("heading", { name: "Pagament cancel·lat" })).toBeVisible();
    await expect(
      page.getByText("El pagament no s'ha completat a temps i s'ha cancel·lat.", {
        exact: true,
      }),
    ).toBeVisible();
    await expect(page.getByRole("button", { name: "Tornar-ho a provar" })).toBeVisible();
    await expect
      .poll(() => page.evaluate(() => localStorage.getItem("bookit.comanda.25")))
      .not.toBeNull();
  });

  test("CP-US29-04 · mostra el rebuig de pagament sense crear una comanda", async ({
    page,
  }) => {
    await prepararUsuari(page);
    await simularCheckout(page);
    let comandesCreades = 0;
    await page.route(URL_PAGAMENTS, async (route) => {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          id: 15,
          estat: "pendent",
          cost_enviament: "2.50",
          url_pagament: URL_CHECKOUT,
        }),
      });
    });
    await page.route(URL_COMANDES, async (route) => {
      if (route.request().method() === "POST") {
        comandesCreades += 1;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([]),
      });
    });
    await page.route("**/api/prestecs/pagaments/15/", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: 15,
          estat: "fallit",
          cost_enviament: "2.50",
          motiu: "El pagament no s'ha pogut fer.",
          comanda: null,
        }),
      });
    });

    await obrirCistella(page);
    await page.getByRole("button", { name: "Confirmar comanda" }).click();
    await page.getByRole("link", { name: "Completar pagament" }).click();

    await expect(page.getByRole("heading", { name: "Pagament fallit" })).toBeVisible();
    await expect(page.getByText("El pagament no s'ha pogut fer.", { exact: true })).toBeVisible();
    expect(comandesCreades).toBe(0);
  });

  test("CP-US29-05 · confirma la recollida sense iniciar cap pagament", async ({ page }) => {
    await prepararUsuari(page);
    let pagamentsIniciats = 0;
    let dadesEnviades;
    await page.route(URL_PAGAMENTS, async (route) => {
      if (route.request().method() === "POST") {
        pagamentsIniciats += 1;
      }
      await route.fulfill({ status: 404, body: "" });
    });
    await page.route(URL_COMANDES, async (route) => {
      if (route.request().method() === "POST") {
        dadesEnviades = route.request().postDataJSON();
        await route.fulfill({
          status: 201,
          contentType: "application/json",
          body: JSON.stringify({ id: 42, estat: "rebuda", tipus_lliurament: "recollida" }),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([]),
      });
    });

    await obrirCistella(page);
    await page.getByRole("radio", { name: /Recollida a la biblioteca/ }).check();
    await expect(page.locator(".cost-total strong")).toHaveText("0,00 €");
    await expect(page.getByLabel("Adreça de lliurament")).toHaveCount(0);
    await page.getByRole("button", { name: "Confirmar comanda" }).click();

    await expect(page.getByText("Encara no has afegit cap llibre a la comanda.", { exact: true })).toBeVisible();
    expect(dadesEnviades).toEqual({
      biblioteca: 3,
      llibres: [7],
      tipus_lliurament: "recollida",
      adreca_lliurament: "",
    });
    expect(pagamentsIniciats).toBe(0);
  });

  test("CP-US29-09 · mostra un error quan Stripe no pot iniciar el pagament", async ({
    page,
  }) => {
    await prepararUsuari(page);
    await page.route(URL_PAGAMENTS, async (route) => {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          detail: "Ara mateix no es pot pagar. Torna-ho a provar d'aquí a una estona.",
        }),
      });
    });

    await obrirCistella(page);
    await page.getByRole("button", { name: "Confirmar comanda" }).click();

    await expect(page.getByRole("alert")).toHaveText(
      "No s'ha pogut confirmar la comanda. Torna-ho a provar.",
    );
    await expect(page).toHaveURL(/\/comanda$/);
    await expect(page.getByRole("heading", { name: LLIBRE.titol, exact: true })).toBeVisible();
  });

  test("CP-US29-06 · mostra la comanda cancel·lada després de demanar-ne el retorn", async ({
    page,
  }) => {
    await prepararUsuari(page);
    await page.route(URL_COMANDES, async (route) => {
      if (route.request().method() === "POST") {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ ...dadesComanda(42), estat: "cancellada" }),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([dadesComanda(42)]),
      });
    });
    await page.route("**/api/prestecs/comandes/42/cancellar/", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ ...dadesComanda(42), estat: "cancellada" }),
      });
    });

    await page.goto("/comandes");
    const comanda = page
      .getByRole("list", { name: "Les meves comandes" })
      .getByRole("listitem")
      .filter({ hasText: "Comanda 42" });
    await expect(comanda).toBeVisible();
    page.once("dialog", (dialog) => dialog.accept());
    await comanda.getByRole("button", { name: "Cancel·lar comanda" }).click();

    await expect(comanda.getByText("Cancel·lada", { exact: true })).toBeVisible();
    await expect(comanda.getByRole("button", { name: "Cancel·lar comanda" })).toHaveCount(0);
  });
});
