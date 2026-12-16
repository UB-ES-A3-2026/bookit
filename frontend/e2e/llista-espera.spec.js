import { test, expect } from "@playwright/test";

// Tests E2E de la llista d'espera (US30-T9). Cada test correspon a un cas de
// docs/casos-prova-us30.md marcat per automatitzar amb Playwright. L'API se
// simula amb page.route, com als E2E de la US5 i la US9, i es desa cada petició
// que no és un GET per comprovar què envia el frontend.

const AVIS = 'El llibre "Solitud" ja està disponible a Biblioteca Montbau. Ja el pots demanar.';
const SENSE_ESTOC = "Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera";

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

function json(ruta, dades, status = 200) {
  if (status === 204) {
    return ruta.fulfill({ status });
  }
  return ruta.fulfill({ status, contentType: "application/json", body: JSON.stringify(dades) });
}

// `gets` i `altres` van per camí (sense /api) i retornen { status, dades } o
// directament les dades d'un GET. Les rutes que no hi són reben [] o 404.
async function simula(page, gets = {}, altres = {}) {
  const peticions = [];
  await page.route("**/api/**", async (ruta) => {
    const peticio = ruta.request();
    const cami = new URL(peticio.url()).pathname.replace(/^\/api/, "");
    if (peticio.method() === "GET") {
      return json(ruta, gets[cami] ? gets[cami]() : []);
    }
    peticions.push({ metode: peticio.method(), cami });
    const resposta = altres[`${peticio.method()} ${cami}`];
    if (!resposta) {
      return json(ruta, { detail: "No s'ha trobat." }, 404);
    }
    const { status = 200, dades } = resposta();
    return json(ruta, dades, status);
  });
  return peticions;
}

const LLIBRE = { id: 12, titol: "Solitud", autor: "Víctor Català", isbn: "9788466421126", portada: "" };
const SENSE_BIBLIOTEQUES = {
  biblioteques: [],
  ordenada_per_distancia: false,
  missatge: "Cap biblioteca te aquest llibre en estoc",
};

function entrada(id, titol, data_alta) {
  return { llibre: { id, titol, autor: "Víctor Català", portada: "" }, data_alta };
}

async function obrirFitxa(page) {
  await page.goto("/llibres/12?titol=Solitud&autor=V%C3%ADctor%20Catal%C3%A0");
  await expect(page.getByRole("heading", { name: "Solitud", exact: true })).toBeVisible();
}

test.describe("apuntar-se a la llista d'espera (US30)", () => {
  test("CP-US30-01 · des de la fitxa d'un llibre sense estoc", async ({ page }) => {
    await entrarCom(page, "usuari");
    let vegades = 0;
    const peticions = await simula(
      page,
      { "/cataleg/llibres/12/": () => LLIBRE, "/cataleg/llibres/12/biblioteques/": () => SENSE_BIBLIOTEQUES },
      {
        "POST /cataleg/llibres/12/llista-espera/": () => ({
          status: ++vegades === 1 ? 201 : 200,
          dades: { llibre: 12, data_alta: "2026-12-15T10:00:00Z" },
        }),
      },
    );
    await obrirFitxa(page);

    await expect(page.getByText("Aquest llibre no té estoc disponible.", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Llista d'espera", exact: true }).click();

    await expect(page.getByText("T'has apuntat a la llista d'espera d'aquest llibre.", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Sol·licitud registrada", exact: true })).toBeDisabled();
    expect(peticions).toEqual([{ metode: "POST", cami: "/cataleg/llibres/12/llista-espera/" }]);

    // Si ja hi era, l'API respon 200 i la fitxa ho diu.
    await obrirFitxa(page);
    await page.getByRole("button", { name: "Llista d'espera", exact: true }).click();
    await expect(page.getByText("Ja estaves apuntat a la llista d'espera d'aquest llibre.", { exact: true })).toBeVisible();
  });

  test("CP-US30-02 · des de la cistella quan la comanda no té estoc", async ({ page }) => {
    await entrarCom(page, "usuari");
    await page.addInitScript(() => {
      localStorage.setItem(
        "bookit.comanda.25",
        JSON.stringify([{ id: 12, titol: "Solitud", autor: "Víctor Català", biblioteca: { id: 3, nom: "Biblioteca Montbau" } }]),
      );
    });
    const peticions = await simula(
      page,
      { "/prestecs/comandes/cost-enviament/": () => ({ domicili: "2.50", recollida: "0.00" }) },
      {
        "POST /prestecs/comandes/": () => ({ status: 400, dades: { llibres: [SENSE_ESTOC], sense_estoc: [12] } }),
        "POST /cataleg/llibres/12/llista-espera/": () => ({
          status: 201,
          dades: { llibre: 12, data_alta: "2026-12-15T10:00:00Z" },
        }),
      },
    );
    await page.goto("/comanda");

    await page.getByLabel(/Recollida a la biblioteca/).check();
    await page.getByRole("button", { name: /Confirmar comanda/ }).click();
    await expect(page.getByRole("alert").getByText(SENSE_ESTOC, { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Apuntar-me a la llista d'espera", exact: true }).click();

    await expect(page.getByRole("button", { name: "Apuntat a la llista d'espera", exact: true })).toBeDisabled();
    await expect(
      page.getByText("T'has apuntat a la llista d'espera d'aquest llibre. T'avisarem quan torni a estar disponible.", { exact: true }),
    ).toBeVisible();
    expect(peticions.map((p) => `${p.metode} ${p.cami}`)).toEqual([
      "POST /prestecs/comandes/",
      "POST /cataleg/llibres/12/llista-espera/",
    ]);
  });

  test("CP-US30-02 · si l'API falla, la cistella mostra l'error i es pot tornar a provar", async ({ page }) => {
    await entrarCom(page, "usuari");
    await page.addInitScript(() => {
      localStorage.setItem(
        "bookit.comanda.25",
        JSON.stringify([{ id: 12, titol: "Solitud", autor: "Víctor Català", biblioteca: { id: 3, nom: "Biblioteca Montbau" } }]),
      );
    });
    let vegades = 0;
    await simula(
      page,
      { "/prestecs/comandes/cost-enviament/": () => ({ domicili: "2.50", recollida: "0.00" }) },
      {
        "POST /prestecs/comandes/": () => ({ status: 400, dades: { llibres: [SENSE_ESTOC], sense_estoc: [12] } }),
        "POST /cataleg/llibres/12/llista-espera/": () =>
          ++vegades === 1
            ? { status: 500, dades: {} }
            : { status: 201, dades: { llibre: 12, data_alta: "2026-12-15T10:00:00Z" } },
      },
    );
    await page.goto("/comanda");
    await page.getByLabel(/Recollida a la biblioteca/).check();
    await page.getByRole("button", { name: /Confirmar comanda/ }).click();

    const boto = page.getByRole("button", { name: "Apuntar-me a la llista d'espera", exact: true });
    await boto.click();
    await expect(page.getByText("No s'ha pogut apuntar a la llista d'espera. Torna-ho a provar.", { exact: true })).toBeVisible();
    await boto.click();
    await expect(page.getByRole("button", { name: "Apuntat a la llista d'espera", exact: true })).toBeDisabled();
  });
});

test.describe("l'avís a la capçalera (US30)", () => {
  test("CP-US30-07 · la notificació d'un llibre es mostra com a llista d'espera", async ({ page }) => {
    await entrarCom(page, "usuari");
    const peticions = await simula(
      page,
      {
        "/prestecs/notificacions/": () => [
          { id: 41, comanda: null, devolucio: null, llibre: 12, text: AVIS, llegida: false, creada: "2026-12-15T11:00:00Z" },
        ],
      },
      {
        "POST /prestecs/notificacions/41/llegida/": () => ({
          dades: { id: 41, comanda: null, devolucio: null, llibre: 12, text: AVIS, llegida: true, creada: "2026-12-15T11:00:00Z" },
        }),
      },
    );
    await page.goto("/llista-espera");

    await expect(page.locator(".notificacions-boto")).toContainText("1");
    await page.locator(".notificacions-boto").click();

    const llista = page.getByRole("region", { name: "Llista de notificacions" });
    await expect(llista.locator(".text")).toHaveText([AVIS]);
    await expect(llista.locator(".detall")).toContainText("Llista d'espera");
    await expect(llista).not.toContainText("Comanda");
    await expect(llista).not.toContainText("null");

    await llista.locator(".llegeix").click();
    await expect(llista.locator(".llegeix")).toHaveCount(0);
    expect(peticions).toEqual([{ metode: "POST", cami: "/prestecs/notificacions/41/llegida/" }]);
  });
});

test.describe("la meva llista d'espera (US30)", () => {
  test("CP-US30-09 · s'hi arriba des del menú i en surten els llibres", async ({ page }) => {
    await entrarCom(page, "usuari");
    await simula(page, {
      "/cataleg/llista-espera/": () => [
        entrada(12, "Solitud", "2026-12-15T10:00:00Z"),
        entrada(7, "Mirall trencat", "2026-12-12T18:30:00Z"),
      ],
    });
    await page.goto("/prestecs");

    await page.locator(".menu-usuari__boto").click();
    await page.getByRole("link", { name: "La meva llista d'espera", exact: true }).first().click();

    await expect(page).toHaveURL("/llista-espera");
    const llista = page.getByRole("list", { name: "Llibres de la llista d'espera" });
    await expect(llista.getByRole("heading")).toHaveText(["Solitud", "Mirall trencat"]);
    await expect(llista.getByRole("listitem").first()).toContainText("Apuntat el 15/12/2026");
    await expect(llista.getByRole("link", { name: "Solitud", exact: true })).toHaveAttribute("href", "/llibres/12");
  });

  test("CP-US30-09 · amb la llista buida ho diu i proposa cercar llibres", async ({ page }) => {
    await entrarCom(page, "usuari");
    await simula(page, { "/cataleg/llista-espera/": () => [] });
    await page.goto("/llista-espera");

    await expect(page.getByText("No estàs apuntat a la llista d'espera de cap llibre.", { exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: "Cercar llibres", exact: true })).toBeVisible();
  });

  test("CP-US30-10 · sortir de la llista d'espera", async ({ page }) => {
    await entrarCom(page, "usuari");
    let entrades = [entrada(12, "Solitud", "2026-12-15T10:00:00Z")];
    const peticions = await simula(
      page,
      { "/cataleg/llista-espera/": () => entrades },
      {
        "DELETE /cataleg/llibres/12/llista-espera/": () => {
          entrades = [];
          return { status: 204 };
        },
      },
    );
    await page.goto("/llista-espera");

    await page.getByRole("button", { name: "Sortir de la llista d'espera de Solitud", exact: true }).click();

    await expect(page.getByText("No estàs apuntat a la llista d'espera de cap llibre.", { exact: true })).toBeVisible();
    expect(peticions).toEqual([{ metode: "DELETE", cami: "/cataleg/llibres/12/llista-espera/" }]);

    // En tornar a la pàgina, l'API ja no el retorna.
    await page.reload();
    await expect(page.getByText("No estàs apuntat a la llista d'espera de cap llibre.", { exact: true })).toBeVisible();
  });
});

test.describe("només els usuaris (US30)", () => {
  for (const rol of ["biblioteca", "repartidor"]) {
    test(`CP-US30-11 · un compte amb el rol ${rol} no veu la llista d'espera`, async ({ page }) => {
      await entrarCom(page, rol, "Compte E2E");
      const peticions = await simula(page, {
        "/cataleg/llibres/12/": () => LLIBRE,
        "/cataleg/llibres/12/biblioteques/": () => SENSE_BIBLIOTEQUES,
      });

      await obrirFitxa(page);
      await expect(page.getByText("Cap biblioteca te aquest llibre en estoc", { exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Llista d'espera", exact: true })).toHaveCount(0);

      await page.goto("/llista-espera");
      await expect(page).not.toHaveURL("/llista-espera");
      expect(peticions).toEqual([]);
    });
  }
});
