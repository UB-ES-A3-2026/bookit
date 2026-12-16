import { expect, test } from "@playwright/test";

const URL_RUTA = "**/api/prestecs/repartidor/ruta-avui/";
const URL_TILES = "**/geoserveis.icgc.cat/**";
const TILE_TRANSPARENT = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jN8sAAAAASUVORK5CYII=",
  "base64",
);
const AVIS_RECOLLIDA =
  "Aquesta biblioteca no surt al mapa perquè no en tenim la ubicació.";
const AVIS_MAPA =
  "1 parada no surt al mapa perquè no en tenim la ubicació. La tens a la llista.";

function parada({
  id,
  ordre,
  tipus,
  latitud,
  longitud,
  nomBiblioteca = "Biblioteca Central",
}) {
  const esRecollida = tipus === "recollida";
  return {
    id,
    ordre,
    tipus,
    comanda: 12,
    estat: esRecollida ? "preparada" : "en_cami",
    estat_parada: "pendent",
    motiu: "",
    llibres: [{ id: 7, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" }],
    adreca: {
      biblioteca: esRecollida ? { id: 3, nom: nomBiblioteca } : null,
      text: esRecollida ? null : "C/ Major 1",
      latitud,
      longitud,
    },
  };
}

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

async function simularRuta(page, parades) {
  await page.route(URL_RUTA, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(parades),
    });
  });
  await page.route(URL_TILES, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body: TILE_TRANSPARENT,
    });
  });
}

async function obrirRuta(page) {
  await page.goto("/repartidor/ruta");
  await expect(
    page.getByRole("heading", { name: "La meva ruta d'avui", exact: true }),
  ).toBeVisible();
}

test.describe("recollides de la ruta al mapa (US28)", () => {
  test("CP-US28-06 · situa cada recollida a les coordenades de la seva biblioteca", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    await simularRuta(page, [
      parada({
        id: 18,
        ordre: 1,
        tipus: "recollida",
        latitud: 41.387,
        longitud: 2.17,
      }),
      parada({
        id: 19,
        ordre: 2,
        tipus: "lliurament",
        latitud: 41.38,
        longitud: 2.18,
      }),
    ]);

    await obrirRuta(page);
    await expect(
      page.getByRole("region", { name: "Mapa amb les parades de la ruta d'avui" }),
    ).toBeVisible();

    const marcadorRecollida = page.locator(".marcador-recollida");
    const marcadorLliurament = page.locator(".marcador-lliurament");
    await expect(marcadorRecollida).toHaveCount(1);
    await expect(marcadorLliurament).toHaveCount(1);
    await expect(marcadorRecollida).toHaveAttribute("title", "Parada 1: Recollida");
    await expect(marcadorLliurament).toHaveAttribute("title", "Parada 2: Lliurament");

    const posicioRecollida = await marcadorRecollida.boundingBox();
    const posicioLliurament = await marcadorLliurament.boundingBox();
    expect(posicioRecollida.x + posicioRecollida.width / 2).toBeLessThan(
      posicioLliurament.x + posicioLliurament.width / 2,
    );
    expect(posicioRecollida.y + posicioRecollida.height / 2).toBeLessThan(
      posicioLliurament.y + posicioLliurament.height / 2,
    );

    await marcadorRecollida.click();
    await expect(page.locator(".leaflet-popup-content")).toContainText(
      "Biblioteca Central",
    );
  });

  test("CP-US28-07 · conserva a la llista una recollida sense coordenades i n'avisa", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    await simularRuta(page, [
      parada({
        id: 18,
        ordre: 1,
        tipus: "recollida",
        latitud: null,
        longitud: null,
        nomBiblioteca: "Biblioteca sense coordenades",
      }),
      parada({
        id: 19,
        ordre: 2,
        tipus: "lliurament",
        latitud: 41.38,
        longitud: 2.18,
      }),
    ]);

    await obrirRuta(page);

    const paradaSenseCoordenades = page
      .getByRole("list", { name: "Parades de la ruta d'avui" })
      .locator(".parada")
      .filter({ hasText: "Biblioteca sense coordenades" });
    await expect(paradaSenseCoordenades).toBeVisible();
    await expect(paradaSenseCoordenades.locator(".avis-sense-ubicacio")).toHaveText(
      AVIS_RECOLLIDA,
    );
    await expect(page.locator(".marcador-parada")).toHaveCount(1);
    await expect(page.locator(".avis-mapa")).toHaveText(AVIS_MAPA);
  });

  test("CP-US28-09 · no atribueix a la biblioteca la manca de coordenades del lliurament", async ({
    page,
  }) => {
    await entrarComRepartidor(page);
    await simularRuta(page, [
      parada({
        id: 18,
        ordre: 1,
        tipus: "recollida",
        latitud: 41.387,
        longitud: 2.17,
      }),
      parada({
        id: 19,
        ordre: 2,
        tipus: "lliurament",
        latitud: null,
        longitud: null,
      }),
    ]);

    await obrirRuta(page);

    const llista = page.getByRole("list", { name: "Parades de la ruta d'avui" });
    const paradaLliurament = llista.locator(".parada-lliurament");
    await expect(paradaLliurament).toBeVisible();
    await expect(paradaLliurament.locator(".avis-sense-ubicacio")).toHaveCount(0);
    await expect(page.locator(".marcador-recollida")).toHaveCount(1);
    await expect(page.locator(".avis-mapa")).toHaveText(AVIS_MAPA);
  });
});
