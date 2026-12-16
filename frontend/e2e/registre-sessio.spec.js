import { test, expect } from "@playwright/test";

// Tests E2E dels casos automatitzables de US24 (docs/casos-prova-us24.md).
// Les respostes de l'API se simulen per no dependre de dades persistents ni del correu de proves.

const URL_REGISTRE = "/api/auth/register/";
const URL_REGISTRE_REPARTIDOR = "/api/auth/register/repartidor/";
const URL_REGISTRE_BIBLIOTECA = "/api/auth/register/biblioteca/";
const URL_LOGIN = "/api/auth/login/";
const CLAU_SESSIO = "bookit.sessio";
const CONTRASENYA = "Llibres-de-tardor-24";

const CAPCALERES_CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "Content-Type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

function identificadorUnic() {
  return `${Date.now()}${Math.floor(Math.random() * 1e6)}`;
}

function dadesLector(canvis = {}) {
  const id = identificadorUnic();
  return {
    correu: `e2e.us24.${id}@example.com`,
    nom: "Anna Puig",
    adreca: "C/ Major 1, 08001 Barcelona",
    num_carnet: id.slice(-10).padStart(10, "0"),
    contrasenya: CONTRASENYA,
    ...canvis,
  };
}

const camp = (page, nom) => page.getByLabel(nom, { exact: true });
const botoEnviar = (page) =>
  page.getByRole("button", { name: "Completar Registre", exact: true });
const botonsTipus = (page, nom) =>
  page.getByRole("button", { name: nom, exact: true });

async function obrirRegistre(page) {
  await page.addInitScript((clau) => sessionStorage.removeItem(clau), CLAU_SESSIO);
  await page.goto("/");
  await page.getByRole("link", { name: "Registra't", exact: true }).click();
  await expect(page).toHaveURL("/registre");
}

async function omplirLector(page, dades) {
  await camp(page, "Correu electrònic").fill(dades.correu);
  await camp(page, "Nom complet").fill(dades.nom);
  await camp(page, "Adreça física").fill(dades.adreca);
  await camp(page, "Número de carnet de biblioteca").fill(dades.num_carnet);
  await camp(page, "Contrasenya").fill(dades.contrasenya);
  await camp(page, "Confirmar contrasenya").fill(dades.contrasenya);
  await page.getByRole("checkbox", { name: /Accepto els termes d'ús/ }).check();
}

async function simulaResposta(page, url, resultat) {
  const peticions = [];
  await page.route(`**${url}`, async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: CAPCALERES_CORS });
      return;
    }

    peticions.push(route.request().method());
    await route.fulfill({
      status: resultat.status,
      headers: CAPCALERES_CORS,
      json: resultat.json,
    });
  });
  return peticions;
}

async function enviaIespera(page, url) {
  const resposta = page.waitForResponse(
    (r) => r.url().endsWith(url) && r.request().method() === "POST",
  );
  await botoEnviar(page).click();
  return resposta;
}

async function sessioDesada(page) {
  return page.evaluate((clau) => sessionStorage.getItem(clau), CLAU_SESSIO);
}

test.describe("registre amb sessió (US24)", () => {
  test("CP-US24-01 · el registre de lector inicia sessió i porta a l'inici", async ({
    page,
  }) => {
    const dades = dadesLector();
    const intentsLogin = [];
    page.on("request", (peticio) => {
      if (peticio.url().endsWith(URL_LOGIN) && peticio.method() === "POST") {
        intentsLogin.push(true);
      }
    });
    const peticions = await simulaResposta(page, URL_REGISTRE, {
      status: 201,
      json: {
        id: 24,
        nom: dades.nom,
        correu: dades.correu,
        adreca: dades.adreca,
        num_carnet: dades.num_carnet,
        rol: "usuari",
        access: "access-de-prova",
        refresh: "refresh-de-prova",
      },
    });

    await obrirRegistre(page);
    await botonsTipus(page, "Lector").click();
    await omplirLector(page, dades);
    const resposta = await enviaIespera(page, URL_REGISTRE);

    expect(resposta.status()).toBe(201);
    const cos = await resposta.json();
    expect(cos).toMatchObject({
      rol: "usuari",
      access: "access-de-prova",
      refresh: "refresh-de-prova",
    });
    expect(cos).not.toHaveProperty("contrasenya");
    await expect(page).toHaveURL("/");
    await expect(
      page.getByRole("button", { name: "Tancar sessió", exact: true }),
    ).toBeVisible();
    await expect(page.getByText(dades.nom, { exact: true })).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Inicia sessió", exact: true }),
    ).toBeHidden();

    expect(peticions).toHaveLength(1);
    expect(intentsLogin).toEqual([]);
    const sessio = JSON.parse(await sessioDesada(page));
    expect(sessio).toMatchObject({
      accessToken: "access-de-prova",
      refreshToken: "refresh-de-prova",
      usuari: {
        id: 24,
        nom: dades.nom,
        correu: dades.correu,
        rol: "usuari",
      },
      rol: "usuari",
    });
  });

  test("CP-US24-02 · els camps obligatoris buits no creen cap sessió", async ({
    page,
  }) => {
    const peticions = await simulaResposta(page, URL_REGISTRE, {
      status: 201,
      json: {},
    });

    await obrirRegistre(page);
    await botoEnviar(page).click();

    for (const etiqueta of [
      "Correu electrònic",
      "Nom complet",
      "Adreça física",
      "Número de carnet de biblioteca",
      "Contrasenya",
      "Confirmar contrasenya",
    ]) {
      await expect(camp(page, etiqueta), etiqueta).toHaveAccessibleDescription(
        /Aquest camp és obligatori\./,
      );
    }
    await expect(page).toHaveURL("/registre");
    expect(peticions).toEqual([]);
    expect(await sessioDesada(page)).toBeNull();
  });

  for (const cas of [
    {
      nom: "correu duplicat",
      camp: "Correu electrònic",
      missatge: "Aquest correu electrònic ja està registrat",
      error: { correu: ["Aquest correu electrònic ja està registrat"] },
      canvi: (dades) => ({ ...dades, correu: "existent@example.com" }),
    },
    {
      nom: "carnet duplicat",
      camp: "Número de carnet de biblioteca",
      missatge: "Aquest usuari ja està registrat",
      error: { num_carnet: ["Aquest usuari ja està registrat"] },
      canvi: (dades) => ({ ...dades, num_carnet: "1234567890" }),
    },
  ]) {
    test(`CP-US24-03 · rebutja el ${cas.nom} sense iniciar sessió`, async ({
      page,
    }) => {
      const peticions = await simulaResposta(page, URL_REGISTRE, {
        status: 400,
        json: cas.error,
      });

      await obrirRegistre(page);
      const dades = cas.canvi(dadesLector());
      await omplirLector(page, dades);
      const resposta = await enviaIespera(page, URL_REGISTRE);

      expect(resposta.status()).toBe(400);
      await expect(camp(page, cas.camp)).toHaveAccessibleDescription(
        new RegExp(cas.missatge),
      );
      await expect(page).toHaveURL("/registre");
      expect(peticions).toHaveLength(1);
      expect(await sessioDesada(page)).toBeNull();
    });
  }

  test("CP-US24-04 · el backend rebutja una contrasenya curta sense iniciar sessió", async ({
    page,
  }) => {
    const dades = dadesLector({ contrasenya: "1234" });
    const peticions = await simulaResposta(page, URL_REGISTRE, {
      status: 400,
      json: {
        contrasenya: [
          "Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters.",
        ],
      },
    });

    await obrirRegistre(page);
    await omplirLector(page, dades);
    const resposta = await enviaIespera(page, URL_REGISTRE);

    expect(resposta.status()).toBe(400);
    await expect(camp(page, "Contrasenya")).toHaveAccessibleDescription(
      "Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters.",
    );
    await expect(page).toHaveURL("/registre");
    expect(peticions).toHaveLength(1);
    expect(await sessioDesada(page)).toBeNull();
  });

  test("CP-US24-04 · el formulari rebutja un correu invàlid abans de cridar l'API", async ({
    page,
  }) => {
    const peticions = await simulaResposta(page, URL_REGISTRE, {
      status: 201,
      json: {},
    });

    await obrirRegistre(page);
    await omplirLector(page, dadesLector({ correu: "correu-invalid" }));
    await botoEnviar(page).click();

    await expect(camp(page, "Correu electrònic")).toHaveAccessibleDescription(
      /El correu ha de ser una adreça vàlida/,
    );
    expect(peticions).toEqual([]);
    expect(await sessioDesada(page)).toBeNull();
  });

  test("CP-US24-05 · un error de connexió manté el formulari i la sessió tancada", async ({
    page,
  }) => {
    await page.route(`**${URL_REGISTRE}`, async (route) => {
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers: CAPCALERES_CORS });
        return;
      }
      await route.abort("failed");
    });

    await obrirRegistre(page);
    await omplirLector(page, dadesLector());
    await botoEnviar(page).click();

    await expect(
      page.getByRole("alert").filter({
        hasText:
          "No s'ha pogut completar el registre. Torna-ho a provar més tard.",
      }),
    ).toBeVisible();
    await expect(page).toHaveURL("/registre");
    await expect(botoEnviar(page)).toBeEnabled();
    expect(await sessioDesada(page)).toBeNull();
  });

  test("CP-US24-06 · un repartidor pendent no inicia sessió", async ({
    page,
  }) => {
    const peticions = await simulaResposta(page, URL_REGISTRE_REPARTIDOR, {
      status: 201,
      json: { id: 25, nom: "Pol", correu: "pol@example.com", rol: "repartidor", estat: "pendent" },
    });
    await simulaResposta(page, URL_LOGIN, {
      status: 403,
      json: { detail: "Pendent de validació" },
    });

    await obrirRegistre(page);
    await botonsTipus(page, "Repartidor").click();
    await camp(page, "Correu electrònic").fill("pol@example.com");
    await camp(page, "Nom").fill("Pol");
    await camp(page, "Cognoms").fill("Ferrer Soler");
    await camp(page, "DNI / NIE").fill("12345678Z");
    await camp(page, "Telèfon").fill("612345678");
    await camp(page, "Tipus de vehicle").selectOption({ label: "Moto" });
    await camp(page, "Matrícula").fill("1234 BCD");
    await camp(page, "Número de la Seguretat Social").fill("28/12345678/90");
    await camp(page, "Contrasenya").fill(CONTRASENYA);
    await camp(page, "Confirmar contrasenya").fill(CONTRASENYA);
    const respostaRegistre = page.waitForResponse(
      (r) =>
        r.url().endsWith(URL_REGISTRE_REPARTIDOR) &&
        r.request().method() === "POST",
    );
    await botoEnviar(page).click();

    const registre = await respostaRegistre;
    expect(registre.status()).toBe(201);
    const cosRegistre = await registre.json();
    expect(cosRegistre).not.toHaveProperty("access");
    expect(cosRegistre).not.toHaveProperty("refresh");
    await expect(page).toHaveURL("/registre/confirmacio");
    await expect(page.getByText("Pendent de validació")).toBeVisible();
    expect(peticions).toHaveLength(1);
    expect(await sessioDesada(page)).toBeNull();

    await page.getByRole("link", { name: "Tornar a l'inici" }).click();
    await page.getByRole("link", { name: "Inicia sessió", exact: true }).click();
    await camp(page, "Correu electrònic / Nom d'usuari").fill("pol@example.com");
    await camp(page, "Contrasenya").fill(CONTRASENYA);
    const respostaLogin = page.waitForResponse(
      (r) => r.url().endsWith(URL_LOGIN) && r.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Iniciar Sessió", exact: true }).click();

    const login = await respostaLogin;
    expect(login.status()).toBe(403);
    expect(await login.json()).toEqual({ detail: "Pendent de validació" });
    await expect(page.getByRole("alert")).toContainText("Pendent de validació");
    await expect(page).toHaveURL("/inicia-sessio");
    expect(await sessioDesada(page)).toBeNull();
  });

  test("CP-US24-07 · una biblioteca pendent de verificació no inicia sessió", async ({
    page,
  }) => {
    const dades = {
      nom: "Biblioteca de prova",
      correu: `biblioteca.${identificadorUnic()}@example.com`,
    };
    const peticions = await simulaResposta(page, URL_REGISTRE_BIBLIOTECA, {
      status: 201,
      json: dades,
    });

    await obrirRegistre(page);
    await botonsTipus(page, "Biblioteca").click();
    await camp(page, "Correu electrònic oficial").fill(dades.correu);
    await camp(page, "Nom de la biblioteca").fill(dades.nom);
    await camp(page, "DNI / NIE del responsable").fill("12345678Z");
    const resposta = page.waitForResponse(
      (r) =>
        r.url().endsWith(URL_REGISTRE_BIBLIOTECA) &&
        r.request().method() === "POST",
    );
    await botoEnviar(page).click();

    const registre = await resposta;
    expect(registre.status()).toBe(201);
    const cosRegistre = await registre.json();
    expect(cosRegistre).not.toHaveProperty("access");
    expect(cosRegistre).not.toHaveProperty("refresh");
    await expect(
      page.getByRole("heading", { name: "Revisa el teu correu" }),
    ).toBeVisible();
    await expect(page.getByText(dades.correu, { exact: true })).toBeVisible();
    await expect(page).toHaveURL("/registre");
    expect(peticions).toHaveLength(1);
    expect(await sessioDesada(page)).toBeNull();
  });
});
