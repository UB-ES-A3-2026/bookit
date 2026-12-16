import { expect, test } from "@playwright/test";

const URL_RUTA = "**/api/prestecs/repartidor/ruta-avui/";
const URL_RECORREGUT = "**/api/prestecs/repartidor/ruta-avui/recorregut/";
const URL_COMPLETA = "**/api/prestecs/repartidor/parades/18/completar/";
const URL_TILES = "**/geoserveis.icgc.cat/**";
const CAPCALERES_CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization,content-type",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
};
const TILE_TRANSPARENT = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jN8sAAAAASUVORK5CYII=",
  "base64",
);

function parada({ id, ordre, tipus, latitud, longitud, estatParada = "pendent" }) {
  return {
    id,
    ordre,
    tipus,
    comanda: 12,
    estat: "preparada",
    estat_parada: estatParada,
    motiu: "",
    llibres: [],
    adreca:
      tipus === "recollida"
        ? {
            biblioteca: { id: 3, nom: "Biblioteca Central" },
            text: null,
            latitud,
            longitud,
          }
        : {
            biblioteca: null,
            text: "C/ Major 1",
            latitud,
            longitud,
          },
  };
}

const PARADES = [
  parada({
    id: 18,
    ordre: 1,
    tipus: "recollida",
    latitud: 41.386016,
    longitud: 2.169408,
  }),
  parada({
    id: 19,
    ordre: 2,
    tipus: "lliurament",
    latitud: 41.403629,
    longitud: 2.174355,
  }),
];

const RECORREGUT = {
  geometria: [
    [2.169408, 41.386016],
    [2.171, 41.394],
    [2.174355, 41.403629],
  ],
  distancia_m: 2400,
  durada_s: 600,
};
const SENSE_RECORREGUT = {
  geometria: null,
  distancia_m: null,
  durada_s: null,
};

async function entrarComRepartidor(page) {
  await page.addInitScript(() => {
    sessionStorage.setItem(
      "bookit.sessio",
      JSON.stringify({
        accessToken: "token-e2e-repartidor",
        refreshToken: "refresh-e2e-repartidor",
        usuari: { id: 1, nom: "Repartidor E2E", rol: "repartidor" },
        rol: "repartidor",
      }),
    );
  });
}

async function interceptaApi(page, { rutes = [PARADES], recorreguts = [RECORREGUT] } = {}) {
  const peticions = { ruta: 0, recorregut: 0, completa: 0 };

  await page.route(URL_RUTA, async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: CAPCALERES_CORS });
      return;
    }

    const index = Math.min(peticions.ruta, rutes.length - 1);
    peticions.ruta += 1;
    await route.fulfill({
      status: 200,
      headers: CAPCALERES_CORS,
      json: rutes[index],
    });
  });

  await page.route(URL_RECORREGUT, async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: CAPCALERES_CORS });
      return;
    }

    const index = Math.min(peticions.recorregut, recorreguts.length - 1);
    peticions.recorregut += 1;
    const resposta = recorreguts[index];
    if (resposta.aborta) {
      await route.abort();
      return;
    }
    await route.fulfill({
      status: resposta.status ?? 200,
      headers: CAPCALERES_CORS,
      json: resposta.body ?? resposta,
    });
  });

  await page.route(URL_COMPLETA, async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: CAPCALERES_CORS });
      return;
    }
    peticions.completa += 1;
    await route.fulfill({
      status: 200,
      headers: CAPCALERES_CORS,
      json: { id: 18, estat_parada: "completada" },
    });
  });

  await page.route(URL_TILES, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body: TILE_TRANSPARENT,
    });
  });

  return peticions;
}

async function obrirRuta(page) {
  await page.goto("/repartidor/ruta");
  await expect(
    page.getByRole("heading", { name: "La meva ruta d'avui", exact: true }),
  ).toBeVisible();
}

test.describe("recorregut real de la ruta (US23)", () => {
  test("CP-US23-01, CP-US23-02 i CP-US23-03 · dibuixa els carrers en ordre amb distància i durada", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    const peticions = await interceptaApi(page, {
      rutes: [[...PARADES].reverse()],
    });

    await obrirRuta(page);

    const llista = page.getByRole("list", {
      name: "Parades de la ruta d'avui",
    });
    await expect(llista.locator(".parada h2")).toHaveText([
      "Parada 1: Recollida",
      "Parada 2: Lliurament",
    ]);
    await expect(page.locator(".marcador-parada")).toHaveCount(2);

    const traçat = page.locator("path.recorregut-ruta");
    await expect(traçat).toBeVisible();
    const ordrePunts = await traçat.getAttribute("d");
    expect((ordrePunts.match(/L/g) ?? []).length).toBeGreaterThanOrEqual(2);

    const resum = page.getByTestId("resum-recorregut");
    await expect(resum).toContainText("Distància: 2,4 km");
    await expect(resum).toContainText("Temps estimat: 10 min");
    await expect(page.locator(".avis-recorregut")).toHaveCount(0);
    expect(peticions).toEqual({ ruta: 1, recorregut: 1, completa: 0 });
  });

  test("CP-US23-04 · manté les parades i no dibuixa cap línia si no hi ha recorregut", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    await interceptaApi(page, { recorreguts: [SENSE_RECORREGUT] });

    await obrirRuta(page);

    const llista = page.getByRole("list", {
      name: "Parades de la ruta d'avui",
    });
    await expect(llista.locator(".parada")).toHaveCount(2);
    await expect(page.locator(".marcador-parada")).toHaveCount(2);
    await expect(page.locator("path.recorregut-ruta")).toHaveCount(0);
    await expect(page.getByTestId("resum-recorregut")).toHaveCount(0);
    await expect(page.locator(".avis-recorregut")).toHaveText(
      "No s'ha pogut calcular el recorregut pels carrers. Les parades surten al mapa numerades en l'ordre de la ruta.",
    );
  });

  test("CP-US23-05 · manté la ruta i mostra l'avís quan falla la petició del recorregut", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    await interceptaApi(page, { recorreguts: [{ aborta: true }] });

    await obrirRuta(page);

    await expect(
      page.getByRole("list", { name: "Parades de la ruta d'avui" }).locator(".parada"),
    ).toHaveCount(2);
    await expect(page.locator(".marcador-parada")).toHaveCount(2);
    await expect(page.locator("path.recorregut-ruta")).toHaveCount(0);
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(page.locator(".avis-recorregut")).toContainText(
      "No s'ha pogut calcular el recorregut pels carrers.",
    );
  });

  test("CP-US23-06 · torna a calcular el recorregut després de completar una parada", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    const rutesActualitzades = [
      PARADES,
      PARADES.map((item) =>
        item.id === 18 ? { ...item, estat_parada: "completada" } : item,
      ),
    ];
    const recorregutsActualitzats = [
      RECORREGUT,
      {
        ...RECORREGUT,
        distancia_m: 900,
        durada_s: 240,
      },
    ];
    const peticions = await interceptaApi(page, {
      rutes: rutesActualitzades,
      recorreguts: recorregutsActualitzats,
    });

    await obrirRuta(page);
    await expect(page.getByTestId("resum-recorregut")).toContainText(
      "Distància: 2,4 km",
    );

    await page
      .getByRole("button", { name: "Marcar la parada 1 com a completada" })
      .click();

    await expect(page.getByText("Parada 1 marcada com a completada.")).toBeVisible();
    await expect(page.getByTestId("resum-recorregut")).toContainText(
      "Distància: 900 m",
    );
    await expect(page.getByTestId("resum-recorregut")).toContainText(
      "Temps estimat: 4 min",
    );
    await expect(
      page.getByRole("button", { name: "Marcar la parada 1 com a completada" }),
    ).toHaveCount(0);
    expect(peticions).toEqual({ ruta: 2, recorregut: 2, completa: 1 });
  });

  test("CP-US23-07 · no consulta el recorregut quan avui no hi ha parades", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    const peticions = await interceptaApi(page, {
      rutes: [[]],
    });

    await obrirRuta(page);

    await expect(page.getByText("Avui no tens cap parada.")).toBeVisible();
    await expect(page.locator('[data-testid="mapa-parades"]')).toHaveCount(0);
    expect(peticions).toEqual({ ruta: 1, recorregut: 0, completa: 0 });
  });
});
