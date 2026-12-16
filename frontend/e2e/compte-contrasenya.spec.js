import { expect, test } from "@playwright/test";
import {
  CONTRASENYA_PROVA,
  iniciarSessio,
  obrirPerfilDesDelMenu,
  simularApiCompte,
} from "./compte-helpers.js";

const CONTRASENYA_NOVA = "Llibres-de-primavera-25";

test.describe("canvi de contrasenya (US31)", () => {
  test("CP-US31-06 · canvia la contrasenya i permet iniciar sessió amb la nova", async ({
    page,
  }) => {
    await iniciarSessio(page);
    const api = await simularApiCompte(page);

    await obrirPerfilDesDelMenu(page);
    await page.getByLabel("Contrasenya actual", { exact: true }).fill(CONTRASENYA_PROVA);
    await page.getByLabel("Contrasenya nova", { exact: true }).fill(CONTRASENYA_NOVA);
    await page
      .getByLabel("Repeteix la contrasenya nova", { exact: true })
      .fill(CONTRASENYA_NOVA);
    await page.getByRole("button", { name: "Canviar la contrasenya", exact: true }).click();

    await expect(page.getByRole("status")).toHaveText("Has canviat la contrasenya.");
    expect(api.canvisContrasenya).toEqual([
      {
        contrasenya_actual: CONTRASENYA_PROVA,
        contrasenya_nova: CONTRASENYA_NOVA,
      },
    ]);

    await page.getByRole("button", { name: "Tancar sessió", exact: true }).click();
    await page.getByRole("link", { name: "Inicia sessió", exact: true }).click();
    await page.getByLabel("Correu electrònic / Nom d'usuari", { exact: true }).fill(
      "laia.e2e@example.com",
    );
    await page.getByLabel("Contrasenya", { exact: true }).fill(CONTRASENYA_PROVA);
    await page.getByRole("button", { name: "Iniciar Sessió", exact: true }).click();

    await expect(page.getByRole("alert")).toContainText(
      "El correu o la contrasenya no són correctes.",
    );
    await page.getByLabel("Contrasenya", { exact: true }).fill(CONTRASENYA_NOVA);
    await page.getByRole("button", { name: "Iniciar Sessió", exact: true }).click();

    await expect(page).toHaveURL("/");
    await expect(page.getByRole("button", { name: "Tancar sessió", exact: true })).toBeVisible();
    expect(api.inicisSessio.map(({ contrasenya }) => contrasenya)).toEqual([
      CONTRASENYA_PROVA,
      CONTRASENYA_NOVA,
    ]);
  });

  test("CP-US31-07 · rebutja les contrasenyes que no coincideixen o que l'API no accepta", async ({
    page,
  }) => {
    await iniciarSessio(page);
    const api = await simularApiCompte(page, {
      canviaContrasenya: async () => ({
        status: 400,
        body: { contrasenya_nova: ["Aquesta contrasenya és massa curta."] },
      }),
    });

    await obrirPerfilDesDelMenu(page);
    await page.getByLabel("Contrasenya actual", { exact: true }).fill(CONTRASENYA_PROVA);
    await page.getByLabel("Contrasenya nova", { exact: true }).fill("curta");
    await page.getByLabel("Repeteix la contrasenya nova", { exact: true }).fill("diferent");
    await page.getByRole("button", { name: "Canviar la contrasenya", exact: true }).click();

    await expect(page.getByText("Les contrasenyes no coincideixen.", { exact: true })).toBeVisible();
    expect(api.canvisContrasenya).toHaveLength(0);

    await page.getByLabel("Repeteix la contrasenya nova", { exact: true }).fill("curta");
    await page.getByRole("button", { name: "Canviar la contrasenya", exact: true }).click();

    await expect(page.getByText("Aquesta contrasenya és massa curta.", { exact: true })).toBeVisible();
    expect(api.canvisContrasenya).toHaveLength(1);
    await expect(page.getByRole("button", { name: "Tancar sessió", exact: true })).toBeVisible();
  });
});
