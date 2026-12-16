import { expect, test } from "@playwright/test";
import {
  CONTRASENYA_PROVA,
  iniciarSessio,
  obrirPerfilDesDelMenu,
  simularApiCompte,
} from "./compte-helpers.js";

test.describe("esborrar el compte (US31)", () => {
  test("CP-US31-08 · confirma l'esborrat, buida la cistella i tanca la sessió", async ({
    page,
  }) => {
    await iniciarSessio(page, { comanda: [{ id: 7, titol: "Solitud" }] });
    const api = await simularApiCompte(page);

    await obrirPerfilDesDelMenu(page);
    await page.getByRole("button", { name: "Esborrar el meu compte", exact: true }).click();
    await page.getByLabel("Escriu la teva contrasenya per confirmar-ho", { exact: true }).fill(
      CONTRASENYA_PROVA,
    );
    await page.getByRole("button", { name: "Esborrar definitivament", exact: true }).click();

    await expect(page).toHaveURL("/");
    await expect(page.getByRole("link", { name: "Inicia sessió", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Tancar sessió", exact: true })).toHaveCount(0);
    expect(api.esborrats).toEqual([{ contrasenya: CONTRASENYA_PROVA }]);
    expect(await page.evaluate(() => sessionStorage.getItem("bookit.sessio"))).toBeNull();
    expect(await page.evaluate(() => localStorage.getItem("bookit.comanda.25"))).toBeNull();
  });

  test("CP-US31-10 · manté la sessió si el compte no es pot esborrar amb operacions en curs", async ({
    page,
  }) => {
    const motiu =
      "No pots esborrar el compte mentre tinguis llibres en préstec. Torna'ls primer.";
    await iniciarSessio(page);
    const api = await simularApiCompte(page, {
      esborraCompte: async () => ({
        status: 409,
        body: { detail: motiu },
      }),
    });

    await obrirPerfilDesDelMenu(page);
    await page.getByRole("button", { name: "Esborrar el meu compte", exact: true }).click();
    await page.getByLabel("Escriu la teva contrasenya per confirmar-ho", { exact: true }).fill(
      CONTRASENYA_PROVA,
    );
    await page.getByRole("button", { name: "Esborrar definitivament", exact: true }).click();

    await expect(page.getByRole("alert")).toHaveText(motiu);
    await expect(page.getByRole("button", { name: "Tancar sessió", exact: true })).toBeVisible();
    expect(await page.evaluate(() => sessionStorage.getItem("bookit.sessio"))).not.toBeNull();
    expect(api.esborrats).toEqual([{ contrasenya: CONTRASENYA_PROVA }]);
  });

  test("CP-US31-11 · mostra l'error de contrasenya incorrecta i conserva la sessió", async ({
    page,
  }) => {
    await iniciarSessio(page);
    await simularApiCompte(page, {
      esborraCompte: async () => ({
        status: 400,
        body: { contrasenya: ["La contrasenya no és correcta."] },
      }),
    });

    await obrirPerfilDesDelMenu(page);
    await page.getByRole("button", { name: "Esborrar el meu compte", exact: true }).click();
    await page.getByLabel("Escriu la teva contrasenya per confirmar-ho", { exact: true }).fill(
      "incorrecta",
    );
    await page.getByRole("button", { name: "Esborrar definitivament", exact: true }).click();

    await expect(page.getByText("La contrasenya no és correcta.", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Tancar sessió", exact: true })).toBeVisible();
    expect(await page.evaluate(() => sessionStorage.getItem("bookit.sessio"))).not.toBeNull();
  });
});
