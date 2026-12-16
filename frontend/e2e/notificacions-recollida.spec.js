import { expect, test } from "@playwright/test";

const URL_NOTIFICACIONS = "**/api/prestecs/notificacions/";
const NOTIFICACIO_PREPARADA =
  "La teva comanda ja està llesta per recollir a Biblioteca Montbau.";
const NOTIFICACIO_RECOLLIDA =
  "Has recollit la teva comanda a Biblioteca Montbau. Gaudeix del teu llibre!";
const NOTIFICACIO_DOMICILI_PREPARADA =
  "La teva comanda ja està preparada i aviat sortirà cap a casa teva";
const NOTIFICACIO_DOMICILI_EN_CAMI =
  "El repartidor ja porta la teva comanda. Està en camí!";
const NOTIFICACIO_DOMICILI_LLIURADA =
  "La teva comanda s'ha lliurat correctament. Gaudeix del teu llibre!";

function notificacio(id, comanda, text) {
  return {
    id,
    comanda,
    text,
    llegida: false,
    creada: "2026-12-01T10:00:00Z",
  };
}

async function entrarComUsuari(page) {
  await page.addInitScript(() => {
    sessionStorage.setItem(
      "bookit.sessio",
      JSON.stringify({
        accessToken: "token-e2e-usuari",
        refreshToken: "refresh-e2e-usuari",
        usuari: { id: 25, nom: "Usuari E2E", rol: "usuari" },
        rol: "usuari",
      }),
    );
  });
}

async function simularNotificacions(page, notificacions) {
  let peticions = 0;
  await page.route(URL_NOTIFICACIONS, async (route) => {
    peticions += 1;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(notificacions),
    });
  });
  return () => peticions;
}

async function obrirPanell(page) {
  await page.goto("/");
  const boto = page.getByRole("button", { name: /Notificacions/ });
  await expect(boto).toBeVisible();
  await boto.click();
  return page.getByRole("region", { name: "Llista de notificacions" });
}

test.describe("notificacions de recollida a la biblioteca (US27)", () => {
  test("CP-US27-01 i CP-US27-02 · mostra els textos de recollida amb el nom de la biblioteca", async ({
    page,
  }) => {
    await entrarComUsuari(page);
    const peticions = await simularNotificacions(page, [
      notificacio(32, 12, NOTIFICACIO_RECOLLIDA),
      notificacio(31, 12, NOTIFICACIO_PREPARADA),
    ]);

    const panell = await obrirPanell(page);

    await expect(panell.getByText(NOTIFICACIO_RECOLLIDA, { exact: true })).toBeVisible();
    await expect(panell.getByText(NOTIFICACIO_PREPARADA, { exact: true })).toBeVisible();
    await expect(panell.locator(".notificacio .text")).toHaveText([
      NOTIFICACIO_RECOLLIDA,
      NOTIFICACIO_PREPARADA,
    ]);
    await expect(
      panell.getByText(NOTIFICACIO_DOMICILI_PREPARADA, { exact: true }),
    ).toHaveCount(0);
    await expect(
      panell.getByText(NOTIFICACIO_DOMICILI_LLIURADA, { exact: true }),
    ).toHaveCount(0);
    expect(peticions()).toBeGreaterThanOrEqual(2);
  });

  test("CP-US27-03 · manté els textos de les notificacions a domicili", async ({
    page,
  }) => {
    await entrarComUsuari(page);
    await simularNotificacions(page, [
      notificacio(43, 15, NOTIFICACIO_DOMICILI_LLIURADA),
      notificacio(42, 15, NOTIFICACIO_DOMICILI_EN_CAMI),
      notificacio(41, 15, NOTIFICACIO_DOMICILI_PREPARADA),
    ]);

    const panell = await obrirPanell(page);

    await expect(panell.locator(".notificacio .text")).toHaveText([
      NOTIFICACIO_DOMICILI_LLIURADA,
      NOTIFICACIO_DOMICILI_EN_CAMI,
      NOTIFICACIO_DOMICILI_PREPARADA,
    ]);
    await expect(
      panell.getByText(/Biblioteca Montbau|recollir a la biblioteca/, { exact: false }),
    ).toHaveCount(0);
  });
});
