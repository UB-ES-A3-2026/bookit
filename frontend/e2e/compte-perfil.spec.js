import { expect, test } from "@playwright/test";
import {
  iniciarSessio,
  obrirPerfilDesDelMenu,
  PERFIL_PROVA,
  simularApiCompte,
} from "./compte-helpers.js";

test.describe("perfil del compte (US31)", () => {
  test("CP-US31-01 · consulta el perfil des del menú i no pot editar el correu", async ({
    page,
  }) => {
    await iniciarSessio(page);
    const api = await simularApiCompte(page);

    await obrirPerfilDesDelMenu(page);

    await expect(page.getByLabel("Nom i cognoms", { exact: true })).toHaveValue(PERFIL_PROVA.nom);
    await expect(page.getByLabel("Adreça", { exact: true })).toHaveValue(PERFIL_PROVA.adreca);
    await expect(
      page.getByLabel("Número de carnet de biblioteca", { exact: true }),
    ).toHaveValue(PERFIL_PROVA.num_carnet);
    await expect(page.getByLabel("Correu electrònic", { exact: true })).toHaveValue(
      PERFIL_PROVA.correu,
    );
    await expect(page.getByLabel("Correu electrònic", { exact: true })).toHaveAttribute(
      "readonly",
      "",
    );
    expect(api.canvisPerfil).toHaveLength(0);
  });

  test("CP-US31-02 · desa els canvis, els conserva en recarregar i actualitza la capçalera", async ({
    page,
  }) => {
    await iniciarSessio(page);
    const api = await simularApiCompte(page);

    await obrirPerfilDesDelMenu(page);
    await page.getByLabel("Nom i cognoms", { exact: true }).fill("Laia Vidal Puig");
    await page.getByLabel("Adreça", { exact: true }).fill("C/ Nou 3, Girona");
    await page.getByRole("button", { name: "Desar els canvis", exact: true }).click();

    await expect(page.getByRole("status")).toHaveText("Has desat el perfil.");
    await expect(page.locator(".profile-summary")).toContainText("Laia Vidal Puig");
    expect(api.canvisPerfil).toEqual([
      { nom: "Laia Vidal Puig", adreca: "C/ Nou 3, Girona" },
    ]);

    await page.reload();

    await expect(page.getByLabel("Nom i cognoms", { exact: true })).toHaveValue(
      "Laia Vidal Puig",
    );
    await expect(page.getByLabel("Adreça", { exact: true })).toHaveValue("C/ Nou 3, Girona");
    await expect(page.locator(".profile-summary")).toContainText("Laia Vidal Puig");
  });

  test("CP-US31-04 · valida camps buits i mostra el carnet duplicat rebutjat per l'API", async ({
    page,
  }) => {
    await iniciarSessio(page);
    const api = await simularApiCompte(page, {
      editaPerfil: async () => ({
        status: 400,
        body: { num_carnet: ["Aquest usuari ja està registrat"] },
      }),
    });

    await obrirPerfilDesDelMenu(page);
    await page.getByLabel("Adreça", { exact: true }).fill("   ");
    await page.getByRole("button", { name: "Desar els canvis", exact: true }).click();

    await expect(page.getByText("Aquest camp és obligatori.", { exact: true })).toBeVisible();
    expect(api.canvisPerfil).toHaveLength(0);

    await page.getByLabel("Adreça", { exact: true }).fill(PERFIL_PROVA.adreca);
    await page.getByLabel("Número de carnet de biblioteca", { exact: true }).fill("0987654321");
    await page.getByRole("button", { name: "Desar els canvis", exact: true }).click();

    await expect(page.getByText("Aquest usuari ja està registrat", { exact: true })).toBeVisible();
    expect(api.canvisPerfil).toEqual([{ num_carnet: "0987654321" }]);
  });

  test("CP-US31-13 · sense sessió redirigeix a iniciar sessió", async ({ page }) => {
    await page.goto("/perfil");

    await expect(page).toHaveURL("/inicia-sessio");
    await expect(page.getByRole("dialog", { name: "Inicia Sessió" })).toBeVisible();
  });
});
