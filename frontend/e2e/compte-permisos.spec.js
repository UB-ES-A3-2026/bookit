import { expect, test } from "@playwright/test";
import {
  CONTRASENYA_PROVA,
  iniciarSessio,
  simularApiCompte,
} from "./compte-helpers.js";

test.describe("permisos del compte per rol (US31)", () => {
  for (const rol of ["biblioteca", "repartidor"]) {
    test(`CP-US31-12 · ${rol} només pot canviar la contrasenya`, async ({ page }) => {
      await iniciarSessio(page, { rol });
      const api = await simularApiCompte(page);

      await page.goto("/perfil");

      await expect(
        page.getByRole("heading", { name: "Canviar la contrasenya", exact: true }),
      ).toBeVisible();
      await expect(page.getByLabel("Nom i cognoms", { exact: true })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Esborrar el meu compte", exact: true })).toHaveCount(
        0,
      );
      await expect(page.getByLabel("Contrasenya actual", { exact: true })).toBeVisible();

      await page.getByLabel("Contrasenya actual", { exact: true }).fill(CONTRASENYA_PROVA);
      await page.getByLabel("Contrasenya nova", { exact: true }).fill("Llibres-de-tardor-25");
      await page
        .getByLabel("Repeteix la contrasenya nova", { exact: true })
        .fill("Llibres-de-tardor-25");
      await page.getByRole("button", { name: "Canviar la contrasenya", exact: true }).click();

      await expect(page.getByRole("status")).toHaveText("Has canviat la contrasenya.");
      expect(api.canvisContrasenya).toEqual([
        {
          contrasenya_actual: CONTRASENYA_PROVA,
          contrasenya_nova: "Llibres-de-tardor-25",
        },
      ]);
      expect(api.canvisPerfil).toHaveLength(0);
      expect(api.esborrats).toHaveLength(0);
    });
  }
});
