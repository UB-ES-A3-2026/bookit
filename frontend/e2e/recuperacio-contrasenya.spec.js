import { expect, test } from "@playwright/test";

const URL_SOLLICITUD = "**/api/auth/contrasenya/oblidada/";
const URL_RESTABLIMENT =
  "**/api/auth/contrasenya/restablir/dXN1YXJpLTI1/token-de-prova/";
const MISSATGE_GENERIC =
  "Si el compte existeix i està actiu, rebràs un correu amb les instruccions per canviar la contrasenya.";
const MISSATGE_TOKEN_INVALID =
  "L'enllaç per canviar la contrasenya no és vàlid o ha caducat.";
const MISSATGE_CONTRASENYA_CURTA =
  "Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters.";
const MISSATGE_CONTRASENYA_COMUNA =
  "Aquesta contrasenya és massa comuna.";

async function obrirRecuperacio(page) {
  await page.goto("/inicia-sessio");
  await page.getByRole("button", { name: "He oblidat la contrasenya" }).click();
  await expect(page.getByLabel("Correu electrònic", { exact: true })).toBeVisible();
}

async function obrirRestabliment(page) {
  await page.goto("/canviar-contrasenya/dXN1YXJpLTI1/token-de-prova");
  await expect(
    page.getByRole("heading", { name: "Crear una contrasenya nova", exact: true }),
  ).toBeVisible();
}

async function omplirNovaContrasenya(page, contrasenya, confirmacio = contrasenya) {
  await page.getByLabel("Contrasenya nova", { exact: true }).fill(contrasenya);
  await page.getByLabel("Confirmar contrasenya", { exact: true }).fill(confirmacio);
}

test.describe("recuperació de la contrasenya (US26)", () => {
  test("CP-US26-01 · obre el formulari de recuperació des de l'inici de sessió", async ({
    page,
  }) => {
    await page.goto("/inicia-sessio");
    await expect(
      page.getByRole("button", { name: "He oblidat la contrasenya", exact: true }),
    ).toBeVisible();

    await page.getByRole("button", { name: "He oblidat la contrasenya" }).click();

    await expect(page.getByLabel("Correu electrònic", { exact: true })).toBeVisible();
    await expect(page.getByLabel("Contrasenya", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Enviar enllaç" })).toBeVisible();
  });

  test("CP-US26-02 i CP-US26-05 · envia una sol·licitud i manté el missatge genèric", async ({
    page,
  }) => {
    const sol·licituds = [];
    await page.route(URL_SOLLICITUD, async (route) => {
      sol·licituds.push(route.request().postDataJSON());
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: MISSATGE_GENERIC }),
      });
    });

    await obrirRecuperacio(page);
    const correu = page.getByLabel("Correu electrònic", { exact: true });
    const enviar = page.getByRole("button", { name: "Enviar enllaç" });

    await enviar.click();
    await expect(page.getByText("Aquest camp és obligatori.", { exact: true })).toBeVisible();
    expect(sol·licituds).toHaveLength(0);

    await correu.fill("correu-invalid");
    await enviar.click();
    await expect(
      page.getByText("Introduïu una adreça de correu electrònic vàlida.", {
        exact: true,
      }),
    ).toBeVisible();
    expect(sol·licituds).toHaveLength(0);

    await correu.fill("anna@example.com");
    await enviar.click();
    await expect(page.getByRole("status")).toHaveText(MISSATGE_GENERIC);
    expect(sol·licituds).toEqual([{ correu: "anna@example.com" }]);
    await expect(page.getByText(/canviar-contrasenya\/|token-de-prova/)).toHaveCount(0);
  });

  test("CP-US26-03 · mostra la mateixa confirmació per a un correu existent i un d'inexistent", async ({
    page,
  }) => {
    const correus = [];
    await page.route(URL_SOLLICITUD, async (route) => {
      const { correu } = route.request().postDataJSON();
      correus.push(correu);
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: MISSATGE_GENERIC }),
      });
    });

    await obrirRecuperacio(page);
    const campCorreu = page.getByLabel("Correu electrònic", { exact: true });
    const enviar = page.getByRole("button", { name: "Enviar enllaç" });

    await campCorreu.fill("anna@example.com");
    await enviar.click();
    await expect(page.getByRole("status")).toHaveText(MISSATGE_GENERIC);

    await campCorreu.fill("inexistent@example.com");
    await enviar.click();
    await expect(page.getByRole("status")).toHaveText(MISSATGE_GENERIC);
    expect(correus).toEqual(["anna@example.com", "inexistent@example.com"]);
  });

  test("CP-US26-06 · informa de l'error i permet reintentar l'enviament", async ({
    page,
  }) => {
    let intents = 0;
    await page.route(URL_SOLLICITUD, async (route) => {
      intents += 1;
      if (intents === 1) {
        await route.abort();
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: MISSATGE_GENERIC }),
      });
    });

    await obrirRecuperacio(page);
    await page.getByLabel("Correu electrònic", { exact: true }).fill("anna@example.com");
    await page.getByRole("button", { name: "Enviar enllaç" }).click();

    await expect(
      page.getByText("No s'ha pogut enviar la sol·licitud. Torna-ho a provar més tard.", {
        exact: true,
      }),
    ).toBeVisible();
    await expect(page.getByRole("status")).toHaveCount(0);

    await page.getByRole("button", { name: "Enviar enllaç" }).click();
    await expect(page.getByRole("status")).toHaveText(MISSATGE_GENERIC);
    expect(intents).toBe(2);
  });

  test("CP-US26-07 · envia el token i la contrasenya nova i mostra la confirmació", async ({
    page,
  }) => {
    let cosPetició;
    let urlPetició;
    await page.route(URL_RESTABLIMENT, async (route) => {
      cosPetició = route.request().postDataJSON();
      urlPetició = new URL(route.request().url());
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: "La contrasenya s'ha canviat correctament." }),
      });
    });

    await obrirRestabliment(page);
    await omplirNovaContrasenya(page, "Llibres-de-tardor-24");
    await page.getByRole("button", { name: "Canviar contrasenya" }).click();

    await expect(page.getByRole("status")).toContainText(
      "La contrasenya s'ha canviat correctament.",
    );
    await expect(page.getByRole("button", { name: "Iniciar sessió" })).toBeVisible();
    expect(urlPetició.pathname).toBe(
      "/api/auth/contrasenya/restablir/dXN1YXJpLTI1/token-de-prova/",
    );
    expect(cosPetició).toEqual({ contrasenya: "Llibres-de-tardor-24" });
  });

  test("CP-US26-08 · valida els camps buits i la confirmació abans de cridar l'API", async ({
    page,
  }) => {
    let peticions = 0;
    await page.route(URL_RESTABLIMENT, async (route) => {
      peticions += 1;
      await route.fulfill({ status: 200, json: { detail: "Correcte" } });
    });

    await obrirRestabliment(page);
    await page.getByRole("button", { name: "Canviar contrasenya" }).click();
    await expect(
      page.locator("#nova-contrasenya-error"),
    ).toHaveText("Aquest camp és obligatori.");
    await expect(page.locator("#confirmar-nova-contrasenya-error")).toHaveText(
      "Aquest camp és obligatori.",
    );
    expect(peticions).toBe(0);

    await omplirNovaContrasenya(page, "Llibres-de-tardor-24", "Una-altra-contrasenya");
    await page.getByRole("button", { name: "Canviar contrasenya" }).click();
    await expect(page.locator("#confirmar-nova-contrasenya-error")).toHaveText(
      "Les contrasenyes no coincideixen.",
    );
    expect(peticions).toBe(0);
  });

  test("CP-US26-09 · mostra els errors de contrasenya rebutjats pel servidor", async ({
    page,
  }) => {
    const errors = [
      {
        value: "curta1",
        message: MISSATGE_CONTRASENYA_CURTA,
      },
      {
        value: "password123",
        message: MISSATGE_CONTRASENYA_COMUNA,
      },
    ];
    let index = 0;
    await page.route(URL_RESTABLIMENT, async (route) => {
      await route.fulfill({
        status: 400,
        contentType: "application/json",
        body: JSON.stringify({ contrasenya: [errors[index].message] }),
      });
      index += 1;
    });

    await obrirRestabliment(page);
    for (const cas of errors) {
      await omplirNovaContrasenya(page, cas.value);
      await page.getByRole("button", { name: "Canviar contrasenya" }).click();
      await expect(page.locator("#nova-contrasenya-error")).toHaveText(cas.message);
    }
    expect(index).toBe(2);
    await expect(page.getByRole("status")).toHaveCount(0);
  });

  test("CP-US26-10 · mostra el mateix error si el token és invàlid o ha caducat", async ({
    page,
  }) => {
    await page.route(URL_RESTABLIMENT, async (route) => {
      await route.fulfill({
        status: 400,
        contentType: "application/json",
        body: JSON.stringify({ detail: MISSATGE_TOKEN_INVALID }),
      });
    });

    await obrirRestabliment(page);
    await omplirNovaContrasenya(page, "Llibres-de-tardor-24");
    await page.getByRole("button", { name: "Canviar contrasenya" }).click();

    await expect(page.getByRole("alert")).toHaveText(MISSATGE_TOKEN_INVALID);
    await expect(page.getByRole("status")).toHaveCount(0);
  });

  test("CP-US26-12 · permet reintentar després d'una fallada en desar la contrasenya", async ({
    page,
  }) => {
    let intents = 0;
    await page.route(URL_RESTABLIMENT, async (route) => {
      intents += 1;
      if (intents === 1) {
        await route.abort();
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: "La contrasenya s'ha canviat correctament." }),
      });
    });

    await obrirRestabliment(page);
    await omplirNovaContrasenya(page, "Llibres-de-tardor-24");
    await page.getByRole("button", { name: "Canviar contrasenya" }).click();

    await expect(page.getByRole("alert")).toHaveText(
      "No s'ha pogut canviar la contrasenya. Torna-ho a provar més tard.",
    );
    await page.getByRole("button", { name: "Canviar contrasenya" }).click();
    await expect(page.getByRole("status")).toContainText(
      "La contrasenya s'ha canviat correctament.",
    );
    expect(intents).toBe(2);
  });
});
