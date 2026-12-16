import { test, expect } from "@playwright/test";

// Tests E2E de la devolució (US9-T10). Cada test correspon a un cas de
// docs/casos-prova-us9.md marcat per automatitzar amb Playwright. L'API se
// simula amb page.route, com als E2E de la US19 i la US12, perquè el projecte
// no té cap fixture E2E que creï préstecs amb dates controlades.

const API = "**/api/prestecs";
const URL_TILES = "**/geoserveis.icgc.cat/**";
const URL_ADRECES = "**/api/usuaris/adreces/";
const TILE_TRANSPARENT = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jN8sAAAAASUVORK5CYII=",
  "base64",
);
const ADRECA_PERFIL = "C/ de la Muntanya 12, Barcelona";

async function entrarCom(page, rol, nom) {
  await page.addInitScript(
    ({ rol, nom, adreca }) => {
      sessionStorage.setItem(
        "bookit.sessio",
        JSON.stringify({
          accessToken: `token-e2e-${rol}`,
          refreshToken: `refresh-e2e-${rol}`,
          usuari: { id: 1, nom, rol, address: adreca },
          rol,
        }),
      );
    },
    { rol, nom, adreca: ADRECA_PERFIL },
  );
}

function json(ruta, dades, status = 200) {
  return ruta.fulfill({ status, contentType: "application/json", body: JSON.stringify(dades) });
}

// Respon un GET amb el que retorni `dades()` en aquell moment, i desa el cos de
// cada POST que arriba a les rutes indicades.
async function simula(page, gets, posts = {}) {
  const peticions = [];
  await page.route(`${API}/**`, async (ruta) => {
    const peticio = ruta.request();
    const cami = new URL(peticio.url()).pathname.replace(/^\/api\/prestecs/, "");
    if (peticio.method() === "GET") {
      return json(ruta, gets[cami] ? gets[cami]() : []);
    }
    peticions.push({ cami, cos: peticio.postDataJSON() });
    const resposta = posts[cami];
    if (!resposta) {
      return json(ruta, { detail: "No trobat." }, 404);
    }
    const { status = 200, dades } = resposta();
    return json(ruta, dades, status);
  });
  await page.route(URL_TILES, (ruta) =>
    ruta.fulfill({ status: 200, contentType: "image/png", body: TILE_TRANSPARENT }),
  );
  // Els préstecs busquen l'adreça predeterminada (US33): sense cap, fan servir la del perfil.
  await page.route(URL_ADRECES, (ruta) => json(ruta, []));
  return peticions;
}

function prestec(id, titol, devolucio = null) {
  return {
    id,
    llibre: { id: id + 100, titol, autor: "Mercè Rodoreda", portada: "" },
    biblioteca: { id: 3, nom: "Biblioteca Montbau" },
    data_inici: "2026-11-18",
    data_limit: "2026-12-18",
    termini_superat: false,
    devolucio,
  };
}

function devolucio(id, tipus, estat, usuari = "Laia Vidal") {
  return {
    id,
    estat,
    tipus,
    usuari: { id: 8, nom: usuari },
    biblioteca: { id: 3, nom: "Biblioteca Montbau" },
    prestecs: [
      {
        id: 21,
        llibre: { id: 121, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" },
        data_limit: "2026-12-18",
      },
    ],
    adreca_recollida: tipus === "domicili" ? ADRECA_PERFIL : "",
    creada: "2026-11-05T10:12:00Z",
  };
}

async function obrirPrestecs(page) {
  await page.goto("/prestecs");
  await expect(page.getByRole("heading", { name: "Els meus préstecs", exact: true })).toBeVisible();
}

const llibre = (page, titol) =>
  page.getByRole("list", { name: "Llibres en préstec" }).getByRole("listitem").filter({
    has: page.getByRole("heading", { name: titol, exact: true }),
  });

test.describe("l'usuari programa la devolució (US9)", () => {
  test("CP-US9-01 · programar la devolució a la biblioteca", async ({ page }) => {
    await entrarCom(page, "usuari", "Laia Vidal");
    const peticions = await simula(
      page,
      { "/prestecs/": () => [prestec(21, "La plaça del Diamant")] },
      { "/devolucions/": () => ({ status: 201, dades: devolucio(4, "biblioteca", "programada") }) },
    );
    await obrirPrestecs(page);

    const targeta = llibre(page, "La plaça del Diamant");
    await targeta.getByRole("button", { name: "Programar la devolució", exact: true }).click();
    await expect(targeta.getByRole("radio", { name: /El porto a la biblioteca/ })).toBeChecked();
    await targeta.getByRole("button", { name: "Confirmar la devolució", exact: true }).click();

    await expect(
      targeta.getByText("Devolució programada: porta el llibre a Biblioteca Montbau.", { exact: true }),
    ).toBeVisible();
    await expect(targeta.getByRole("button", { name: "Programar la devolució", exact: true })).toHaveCount(0);
    expect(peticions).toEqual([
      { cami: "/devolucions/", cos: { prestecs: [21], tipus: "biblioteca", adreca_recollida: "" } },
    ]);
  });

  test("CP-US9-02 · programar la recollida a casa amb una adreça o amb la del perfil", async ({ page }) => {
    await entrarCom(page, "usuari", "Laia Vidal");
    const peticions = await simula(
      page,
      { "/prestecs/": () => [prestec(21, "La plaça del Diamant"), prestec(22, "Mirall trencat")] },
      { "/devolucions/": () => ({ status: 201, dades: devolucio(4, "domicili", "programada") }) },
    );
    await obrirPrestecs(page);

    const primer = llibre(page, "La plaça del Diamant");
    await primer.getByRole("button", { name: "Programar la devolució", exact: true }).click();
    await primer.getByRole("radio", { name: /Que me'l vinguin a recollir a casa/ }).check();
    const adreca = primer.getByRole("textbox", { name: "Adreça de recollida" });
    await expect(adreca).toHaveValue(ADRECA_PERFIL);
    await adreca.fill("  C/ Nova 5, Vic  ");
    await primer.getByRole("button", { name: "Confirmar la devolució", exact: true }).click();
    await expect(
      primer.getByText(
        "Devolució programada: un repartidor passarà a recollir el llibre per casa teva.",
        { exact: true },
      ),
    ).toBeVisible();

    const segon = llibre(page, "Mirall trencat");
    await segon.getByRole("button", { name: "Programar la devolució", exact: true }).click();
    await segon.getByRole("radio", { name: /Que me'l vinguin a recollir a casa/ }).check();
    await segon.getByRole("button", { name: "Confirmar la devolució", exact: true }).click();
    await expect(segon.locator(".estat-devolucio")).toBeVisible();

    expect(peticions.map((peticio) => peticio.cos)).toEqual([
      { prestecs: [21], tipus: "domicili", adreca_recollida: "C/ Nova 5, Vic" },
      { prestecs: [22], tipus: "domicili", adreca_recollida: ADRECA_PERFIL },
    ]);
  });

  test("CP-US9-07 · no es pot tornar a programar un llibre", async ({ page }) => {
    await entrarCom(page, "usuari", "Laia Vidal");
    await simula(
      page,
      {
        "/prestecs/": () => [
          prestec(21, "La plaça del Diamant", { id: 4, tipus: "biblioteca", estat: "programada" }),
          prestec(22, "Mirall trencat"),
        ],
      },
      {
        // Mentrestant l'usuari l'ha programada des d'una altra pestanya.
        "/devolucions/": () => ({
          status: 400,
          dades: { prestecs: ["Algun dels llibres ja té la devolució programada."], ja_programats: [22] },
        }),
      },
    );
    await obrirPrestecs(page);

    const programat = llibre(page, "La plaça del Diamant");
    await expect(programat.getByText(/Devolució programada/)).toBeVisible();
    await expect(programat.getByRole("button", { name: "Programar la devolució", exact: true })).toHaveCount(0);

    const altre = llibre(page, "Mirall trencat");
    await altre.getByRole("button", { name: "Programar la devolució", exact: true }).click();
    await altre.getByRole("button", { name: "Confirmar la devolució", exact: true }).click();
    await expect(altre.getByRole("alert")).toHaveText("Algun dels llibres ja té la devolució programada.");
    await expect(altre.locator(".estat-devolucio")).toHaveCount(0);
  });

  test("CP-US9-08 · cancel·lar una devolució programada i tornar-la a programar", async ({ page }) => {
    await entrarCom(page, "usuari", "Laia Vidal");
    const peticions = await simula(
      page,
      {
        "/prestecs/": () => [
          prestec(21, "La plaça del Diamant", { id: 4, tipus: "domicili", estat: "programada" }),
        ],
      },
      {
        "/devolucions/4/cancellar/": () => ({ dades: devolucio(4, "domicili", "cancellada") }),
        "/devolucions/": () => ({ status: 201, dades: devolucio(5, "biblioteca", "programada") }),
      },
    );
    await obrirPrestecs(page);

    const targeta = llibre(page, "La plaça del Diamant");
    page.once("dialog", (dialeg) => {
      expect(dialeg.message()).toBe("Segur que vols cancel·lar la devolució?");
      return dialeg.accept();
    });
    await targeta.getByRole("button", { name: "Cancel·lar la devolució", exact: true }).click();

    await expect(targeta.locator(".estat-devolucio")).toHaveCount(0);
    await targeta.getByRole("button", { name: "Programar la devolució", exact: true }).click();
    await targeta.getByRole("button", { name: "Confirmar la devolució", exact: true }).click();
    await expect(
      targeta.getByText("Devolució programada: porta el llibre a Biblioteca Montbau.", { exact: true }),
    ).toBeVisible();
    expect(peticions.map((peticio) => peticio.cami)).toEqual(["/devolucions/4/cancellar/", "/devolucions/"]);
  });

  test("CP-US9-15 · les notificacions de la devolució no parlen de cap comanda", async ({ page }) => {
    await entrarCom(page, "usuari", "Laia Vidal");
    const textos = [
      "La biblioteca ha rebut els llibres que has tornat.",
      "El repartidor ha recollit els llibres i els porta a la biblioteca.",
      "Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva.",
    ];
    await simula(page, {
      "/notificacions/": () =>
        textos.map((text, index) => ({
          id: 60 - index,
          comanda: null,
          devolucio: 4,
          text,
          llegida: false,
          creada: "2026-11-17T09:05:00Z",
        })),
    });
    await obrirPrestecs(page);

    await page.locator(".notificacions-boto").click();

    const llista = page.getByRole("region", { name: "Llista de notificacions" });
    await expect(llista.locator(".text")).toHaveText(textos);
    await expect(llista.locator(".detall").first()).toContainText("Devolució 4");
    await expect(llista).not.toContainText("Comanda");
  });
});

test.describe("la biblioteca rep les devolucions (US9)", () => {
  test("CP-US9-10 · veu les devolucions que li han d'arribar", async ({ page }) => {
    await entrarCom(page, "biblioteca", "Biblioteca Montbau");
    await simula(page, {
      "/biblioteca/devolucions/": () => [
        devolucio(4, "biblioteca", "programada", "Laia Vidal"),
        devolucio(5, "domicili", "recollida", "Pau Serra"),
      ],
    });
    await page.goto("/biblioteca/devolucions");

    const llista = page.getByRole("list", { name: "Devolucions pendents" });
    await expect(llista.getByRole("heading", { level: 2 })).toHaveText(["Devolució 4", "Devolució 5"]);
    const [primera, segona] = [llista.locator(":scope > li").nth(0), llista.locator(":scope > li").nth(1)];
    await expect(primera).toContainText("Laia Vidal");
    await expect(primera).toContainText("L'usuari els porta a la biblioteca");
    await expect(primera).toContainText("La plaça del Diamant");
    await expect(segona).toContainText("Pau Serra");
    await expect(segona).toContainText("Els porta un repartidor");
    await expect(segona).toContainText("Recollida pel repartidor");
  });

  test("CP-US9-11 · marca la devolució com a rebuda i l'usuari ja no té el préstec", async ({ page }) => {
    let rebuda = false;
    await entrarCom(page, "biblioteca", "Biblioteca Montbau");
    const peticions = await simula(
      page,
      {
        "/biblioteca/devolucions/": () => (rebuda ? [] : [devolucio(4, "domicili", "recollida")]),
      },
      {
        "/biblioteca/devolucions/4/rebuda/": () => {
          rebuda = true;
          return { dades: devolucio(4, "domicili", "rebuda") };
        },
      },
    );
    await page.goto("/biblioteca/devolucions");

    await page.getByRole("button", { name: "Rebuda", exact: true }).click();

    await expect(page.getByRole("status")).toHaveText(
      "Devolució 4 rebuda: els llibres tornen a estar disponibles.",
    );
    await expect(page.getByText("No tens cap devolució pendent.", { exact: true })).toBeVisible();
    expect(peticions.map((peticio) => peticio.cami)).toEqual(["/biblioteca/devolucions/4/rebuda/"]);
  });

  test("una recollida a casa encara no recollida no es pot rebre", async ({ page }) => {
    await entrarCom(page, "biblioteca", "Biblioteca Montbau");
    await simula(page, { "/biblioteca/devolucions/": () => [devolucio(4, "domicili", "programada")] });
    await page.goto("/biblioteca/devolucions");

    await expect(
      page.getByText("Encara no la pots rebre: el repartidor no ha recollit els llibres.", { exact: true }),
    ).toBeVisible();
    await expect(page.getByRole("button", { name: "Rebuda", exact: true })).toHaveCount(0);
  });
});

test.describe("el repartidor recull la devolució (US9)", () => {
  function parada(id, ordre, tipus, { devolucio = null, comanda = null, estatParada = "pendent", estat } = {}) {
    const deDevolucio = devolucio !== null;
    const aLaBiblioteca = deDevolucio ? tipus === "lliurament" : tipus === "recollida";
    return {
      id,
      ordre,
      tipus,
      comanda,
      devolucio,
      estat: estat ?? (deDevolucio ? "programada" : "preparada"),
      estat_parada: estatParada,
      motiu: "",
      llibres: [{ id: 121, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" }],
      adreca: aLaBiblioteca
        ? { biblioteca: { id: 3, nom: "Biblioteca Montbau" }, text: null, latitud: 41.43, longitud: 2.14 }
        : { biblioteca: null, text: ADRECA_PERFIL, latitud: 41.4, longitud: 2.16 },
    };
  }

  test("CP-US9-13 · la recollida a casa surt a la ruta i al mapa", async ({ page }) => {
    let recollida = false;
    await entrarCom(page, "repartidor", "Jordi");
    await simula(
      page,
      {
        "/repartidor/ruta-avui/": () => [
          parada(18, 1, "recollida", { comanda: 4 }),
          parada(19, 2, "lliurament", { comanda: 4 }),
          parada(30, 3, "recollida", {
            devolucio: 4,
            estatParada: recollida ? "completada" : "pendent",
            estat: recollida ? "recollida" : "programada",
          }),
          parada(31, 4, "lliurament", { devolucio: 4, estat: recollida ? "recollida" : "programada" }),
        ],
      },
      {
        "/repartidor/parades/30/completar/": () => {
          recollida = true;
          return { dades: { id: 30, estat_parada: "completada" } };
        },
      },
    );
    await page.goto("/repartidor/ruta");

    const parades = page.getByRole("list", { name: "Parades de la ruta d'avui" }).locator(":scope > li");
    await expect(parades).toHaveCount(4);
    await expect(page.locator(".marcador-parada")).toHaveCount(4);

    const recollidaACasa = parades.nth(2);
    await expect(recollidaACasa.locator(".tipus")).toHaveText("Recollida a casa");
    await expect(recollidaACasa.locator(".comanda")).toHaveText("Devolució 4 · Programada");
    await expect(recollidaACasa.locator(".lloc")).toHaveText(ADRECA_PERFIL);
    const lliurament = parades.nth(3);
    await expect(lliurament.locator(".tipus")).toHaveText("Lliurament a la biblioteca");
    await expect(lliurament.locator(".lloc")).toHaveText("Biblioteca Montbau");
    await expect(page.getByText("Comanda null")).toHaveCount(0);

    // La comanda 4 i la devolució 4 no es barregen: el lliurament de la devolució
    // espera la seva recollida, no la de la comanda.
    const completarLliurament = page.getByRole("button", { name: "Marcar la parada 4 com a completada" });
    await expect(completarLliurament).toBeDisabled();
    await expect(lliurament).toContainText("Primer marca la recollida d'aquesta devolució a casa de l'usuari.");

    await page.getByRole("button", { name: "Marcar la parada 3 com a completada" }).click();

    await expect(lliurament.locator(".comanda")).toHaveText("Devolució 4 · Recollida");
    await expect(completarLliurament).toBeEnabled();
  });
});
