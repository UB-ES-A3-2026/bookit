import { expect, test } from "@playwright/test";

const URL_RUTA_AVUI = "**/api/prestecs/repartidor/ruta-avui/";
const URL_RUTA_DEMA = "**/api/prestecs/repartidor/ruta-dema/";
const URL_COMPLETA = "**/api/prestecs/repartidor/parades/*/completar/";
const URL_FALLIDA = "**/api/prestecs/repartidor/parades/*/fallida/";
const URL_TILES = "**/geoserveis.icgc.cat/**";
const TILE_TRANSPARENT = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jN8sAAAAASUVORK5CYII=",
  "base64",
);

function parada({
  id,
  ordre,
  tipus,
  comanda,
  lloc,
  estatParada = "pendent",
}) {
  const esRecollida = tipus === "recollida";
  return {
    id,
    ordre,
    tipus,
    comanda,
    estat: estatParada === "completada" ? "lliurada" : esRecollida ? "preparada" : "en_cami",
    estat_parada: estatParada,
    motiu: "",
    llibres: [
      {
        id: 7,
        titol: "La plaça del Diamant",
        autor: "Mercè Rodoreda",
        portada: "",
      },
    ],
    adreca: {
      biblioteca: esRecollida ? { id: 3, nom: lloc } : null,
      text: esRecollida ? null : lloc,
      latitud: 41.385064 + ordre / 1000,
      longitud: 2.173404 + ordre / 1000,
    },
  };
}

const RUTA_AVUI = [
  parada({
    id: 30,
    ordre: 1,
    tipus: "recollida",
    comanda: 20,
    lloc: "Biblioteca d'avui",
  }),
];
const RUTA_DEMA = [
  parada({
    id: 18,
    ordre: 1,
    tipus: "recollida",
    comanda: 12,
    lloc: "Biblioteca Central",
  }),
  parada({
    id: 19,
    ordre: 2,
    tipus: "lliurament",
    comanda: 12,
    lloc: "C/ Major 1",
  }),
  parada({
    id: 20,
    ordre: 3,
    tipus: "lliurament",
    comanda: 15,
    lloc: "C/ Major 1",
    estatParada: "completada",
  }),
];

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

async function interceptaTiles(page) {
  await page.route(URL_TILES, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body: TILE_TRANSPARENT,
    });
  });
}

async function respon(route, body, status = 200) {
  await route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  });
}

async function interceptaRutes(page, { avui = [RUTA_AVUI], dema = [RUTA_DEMA] } = {}) {
  const peticions = { avui: 0, dema: 0, completa: 0, fallida: 0 };

  await page.route(URL_RUTA_AVUI, async (route) => {
    const index = Math.min(peticions.avui, avui.length - 1);
    peticions.avui += 1;
    const resposta = avui[index];
    await respon(route, resposta.body ?? resposta, resposta.status ?? 200);
  });
  await page.route(URL_RUTA_DEMA, async (route) => {
    const index = Math.min(peticions.dema, dema.length - 1);
    peticions.dema += 1;
    const resposta = dema[index];
    await respon(route, resposta.body ?? resposta, resposta.status ?? 200);
  });
  await page.route(URL_COMPLETA, async (route) => {
    peticions.completa += 1;
    await respon(route, { id: 18, estat_parada: "completada" });
  });
  await page.route(URL_FALLIDA, async (route) => {
    peticions.fallida += 1;
    await respon(route, { id: 18, estat_parada: "fallida" });
  });
  await interceptaTiles(page);
  return peticions;
}

async function obrirRuta(page) {
  await page.goto("/repartidor/ruta");
  await expect(
    page.getByRole("heading", { name: "La meva ruta d'avui", exact: true }),
  ).toBeVisible();
}

test.describe("ruta de demà del repartidor (US25)", () => {
  test("CP-US25-01 · permet triar demà i tornar a avui", async ({ page }) => {
    await entrarComRepartidor(page);
    const peticions = await interceptaRutes(page);

    await obrirRuta(page);

    const selector = page.getByRole("group", { name: "Dia de la ruta" });
    const avui = selector.getByRole("button", { name: "Avui" });
    const dema = selector.getByRole("button", { name: "Demà" });
    await expect(avui).toHaveAttribute("aria-pressed", "true");
    await expect(dema).toHaveAttribute("aria-pressed", "false");
    expect(peticions).toEqual({ avui: 1, dema: 0, completa: 0, fallida: 0 });

    await dema.click();
    await expect(
      page.getByRole("heading", { name: "La meva ruta de demà", exact: true }),
    ).toBeVisible();
    await expect(dema).toHaveAttribute("aria-pressed", "true");
    await expect(avui).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByText("Biblioteca Central", { exact: true })).toBeVisible();

    await avui.click();
    await expect(
      page.getByRole("heading", { name: "La meva ruta d'avui", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Biblioteca d'avui", { exact: true })).toBeVisible();
    await expect(page.getByText("Biblioteca Central", { exact: true })).toHaveCount(0);
    expect(peticions).toEqual({ avui: 2, dema: 1, completa: 0, fallida: 0 });
  });

  test("CP-US25-02 i CP-US25-04 · mostra la ruta en ordre i no ofereix accions", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    const peticions = await interceptaRutes(page, {
      dema: [[...RUTA_DEMA].reverse()],
    });

    await obrirRuta(page);
    await page.getByRole("button", { name: "Demà" }).click();

    const llista = page.getByRole("list", { name: "Parades de la ruta de demà" });
    const parades = llista.locator(".parada");
    await expect(parades).toHaveCount(3);
    await expect(parades.locator("h2")).toHaveText([
      "Parada 1: Recollida",
      "Parada 2: Lliurament",
      "Parada 3: Lliurament",
    ]);
    await expect(parades.locator(".lloc")).toHaveText([
      "Biblioteca Central",
      "C/ Major 1",
      "C/ Major 1",
    ]);
    await expect(parades.nth(0)).toContainText("Comanda 12");
    await expect(parades.nth(0)).toContainText("La plaça del Diamant");
    await expect(parades.nth(2)).toContainText("Completada");
    await expect(page.getByRole("region", { name: "Mapa amb les parades de la ruta de demà" })).toBeVisible();
    await expect(page.locator(".marcador-parada")).toHaveCount(3);
    await expect(page.locator(".resum")).toHaveText("3 parades");
    await expect(page.getByRole("note")).toHaveText(
      "La ruta de demà és només per consultar: podràs marcar les parades demà. L'ordre encara pot canviar si s'assignen o es cancel·len comandes o devolucions.",
    );
    await expect(
      page.getByRole("button", { name: /Marcar la parada .* com a (completada|fallida)/ }),
    ).toHaveCount(0);
    await expect(page.getByLabel("Motiu de la parada fallida")).toHaveCount(0);
    expect(peticions).toEqual({ avui: 1, dema: 1, completa: 0, fallida: 0 });
  });

  test("CP-US25-07 · informa quan demà no hi ha parades", async ({ page }) => {
    await entrarComRepartidor(page);
    const peticions = await interceptaRutes(page, { dema: [[]] });

    await obrirRuta(page);
    await page.getByRole("button", { name: "Demà" }).click();

    await expect(page.getByText("Demà no tens cap parada.", { exact: true })).toBeVisible();
    await expect(page.getByText("Avui no tens cap parada.", { exact: true })).toHaveCount(0);
    await expect(
      page.getByRole("region", { name: "Mapa amb les parades de la ruta de demà" }),
    ).toHaveCount(0);
    await expect(page.locator(".resum")).toHaveCount(0);
    await expect(page.getByRole("note")).toHaveCount(0);
    expect(peticions).toEqual({ avui: 1, dema: 1, completa: 0, fallida: 0 });
  });

  test("CP-US25-08 · permet reintentar la càrrega després d'un error 5xx", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    const peticions = await interceptaRutes(page, {
      dema: [
        { status: 503, body: { detail: "Servei temporalment no disponible" } },
        RUTA_DEMA,
      ],
    });

    await obrirRuta(page);
    await page.getByRole("button", { name: "Demà" }).click();

    await expect(page.getByRole("alert").locator("p")).toHaveText(
      "No s'ha pogut carregar la teva ruta. Torna-ho a provar més tard.",
    );
    await page.getByRole("button", { name: "Tornar-ho a provar" }).click();
    await expect(
      page.getByRole("list", { name: "Parades de la ruta de demà" }).locator(".parada"),
    ).toHaveCount(3);
    expect(peticions).toEqual({ avui: 1, dema: 2, completa: 0, fallida: 0 });
  });

  test("CP-US25-08 · mostra l'error d'inconsistència de la ruta", async ({ page }) => {
    await entrarComRepartidor(page);
    await interceptaRutes(page, {
      dema: [{ status: 409, body: { detail: "Dades inconsistents" } }],
    });

    await obrirRuta(page);
    await page.getByRole("button", { name: "Demà" }).click();

    await expect(page.getByRole("alert").locator("p")).toHaveText(
      "La teva ruta de demà té dades inconsistents. Avisa l'equip de bookit.",
    );
  });

  test("CP-US25-08 · torna a l'inici quan l'API rebutja el repartidor", async ({ page }) => {
    await entrarComRepartidor(page);
    await interceptaRutes(page, {
      dema: [{ status: 403, body: { detail: "Repartidor no validat" } }],
    });

    await obrirRuta(page);
    await page.getByRole("button", { name: "Demà" }).click();

    await expect(page).toHaveURL("/");
  });

  test("CP-US25-10 · descarta la resposta tardana de demà en tornar a avui", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    let peticionsAvui = 0;
    let peticionsDema = 0;
    let alliberaRespostaDema;

    await page.route(URL_RUTA_AVUI, async (route) => {
      peticionsAvui += 1;
      await respon(route, RUTA_AVUI);
    });
    await page.route(URL_RUTA_DEMA, async (route) => {
      peticionsDema += 1;
      await new Promise((resolve) => {
        alliberaRespostaDema = async () => {
          await respon(route, RUTA_DEMA);
          resolve();
        };
      });
    });
    await page.route(URL_TILES, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "image/png",
        body: TILE_TRANSPARENT,
      });
    });

    await obrirRuta(page);
    await expect(page.getByText("Biblioteca d'avui", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Demà" }).click();
    await expect.poll(() => peticionsDema).toBe(1);

    await page.getByRole("button", { name: "Avui" }).click();
    await expect(page.getByText("Biblioteca d'avui", { exact: true })).toBeVisible();
    await alliberaRespostaDema();

    await expect(
      page.getByRole("heading", { name: "La meva ruta d'avui", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Biblioteca d'avui", { exact: true })).toBeVisible();
    await expect(page.getByText("Biblioteca Central", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("note")).toHaveCount(0);
    expect(peticionsAvui).toBe(2);
    expect(peticionsDema).toBe(1);
  });
});
