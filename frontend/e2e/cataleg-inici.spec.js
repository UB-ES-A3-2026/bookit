import { expect, test } from "@playwright/test";

const URL_CATALEG = /\/api\/cataleg\/llibres\/(?:\?.*)?$/;
const CAPCALERES_CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};

const ELS_JUGADORS = {
  id: 1,
  titol: "Els jugadors de whist",
  autor: "Vicenç Pagès Jordà",
  isbn: "9788497872706",
  portada: "https://exemple.cat/whist.jpg",
  disponible: true,
};

const MIRALL_TRENCAT = {
  id: 2,
  titol: "Mirall trencat",
  autor: "Mercè Rodoreda",
  isbn: "9788429758597",
  portada: "",
  disponible: false,
};

function resposta(results, next = null) {
  return { count: results.length, next, previous: null, results };
}

async function interceptaCataleg(page, respon) {
  const peticions = [];
  await page.route(URL_CATALEG, async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: CAPCALERES_CORS });
      return;
    }

    const url = new URL(route.request().url());
    const pagina = Number(url.searchParams.get("page") ?? "1");
    peticions.push({
      pagina,
      autoritzacio: route.request().headers().authorization,
    });
    const resultat = respon(pagina);
    await route.fulfill({
      status: resultat.status ?? 200,
      headers: CAPCALERES_CORS,
      json: resultat.cos,
    });
  });
  return peticions;
}

test.describe("catàleg de llibres a l'inici (US22)", () => {
  test("CP-US22-01 i CP-US22-02 · mostra llibres, portada i disponibilitat sense sessió", async ({
    page,
  }) => {
    const peticions = await interceptaCataleg(page, () => ({
      cos: resposta([ELS_JUGADORS, MIRALL_TRENCAT]),
    }));

    await page.goto("/");

    await expect(
      page.getByRole("heading", { name: "Descobreix llibres" }),
    ).toBeVisible();
    const llista = page.getByRole("list", { name: "Llibres del catàleg" });
    const llibres = llista.getByRole("listitem");
    await expect(llibres).toHaveCount(2);

    const disponible = llibres.nth(0);
    await expect(
      disponible.getByRole("img", {
        name: "Portada de Els jugadors de whist",
      }),
    ).toHaveAttribute("src", ELS_JUGADORS.portada);
    await expect(disponible).toContainText("Els jugadors de whist");
    await expect(disponible).toContainText("Vicenç Pagès Jordà");
    await expect(disponible.getByText("Disponible", { exact: true })).toBeVisible();

    const sensePortada = llibres.nth(1);
    await expect(sensePortada.locator(".llibre-inici__portada--buida")).toHaveText(
      "Mirall trencat",
    );
    await expect(sensePortada).toContainText("Mercè Rodoreda");
    await expect(sensePortada.getByText("No disponible", { exact: true })).toBeVisible();
    await expect(sensePortada.locator("img")).toHaveCount(0);

    expect(peticions).toEqual([{ pagina: 1, autoritzacio: undefined }]);
    await expect(page.getByRole("link", { name: "Inicia sessió" })).toBeVisible();
  });

  test("CP-US22-03 · carrega i afegeix la pàgina següent en desplaçar la llista", async ({
    page,
  }) => {
    const primeraPagina = Array.from({ length: 10 }, (_, index) => ({
      id: index + 1,
      titol: `Llibre ${String(index + 1).padStart(2, "0")}`,
      autor: "Autor E2E",
      isbn: `978000000000${index}`,
      portada: "",
      disponible: true,
    }));
    const segonaPagina = {
      id: 11,
      titol: "Llibre 11",
      autor: "Autor E2E",
      isbn: "9780000000011",
      portada: "",
      disponible: false,
    };
    const peticions = await interceptaCataleg(page, (pagina) => ({
      cos:
        pagina === 1
          ? {
              count: 11,
              next: "http://localhost:8000/api/cataleg/llibres/?page=2",
              previous: null,
              results: primeraPagina,
            }
          : resposta([segonaPagina]),
    }));

    await page.goto("/");
    const llista = page.getByRole("list", { name: "Llibres del catàleg" });
    await expect(llista.getByRole("listitem")).toHaveCount(10);
    await llista.evaluate((element) => {
      element.scrollLeft = element.scrollWidth;
      element.dispatchEvent(new Event("scroll", { bubbles: true }));
    });

    await expect(llista.getByRole("listitem")).toHaveCount(11);
    await expect(llista).toContainText("Llibre 11");
    expect(peticions.map(({ pagina }) => pagina)).toEqual([1, 2]);
  });

  test("CP-US22-04 · no torna a demanar llibres després de l'última pàgina", async ({
    page,
  }) => {
    const peticions = await interceptaCataleg(page, () => ({
      cos: resposta([ELS_JUGADORS]),
    }));

    await page.goto("/");
    const llista = page.getByRole("list", { name: "Llibres del catàleg" });
    await expect(llista.getByRole("listitem")).toHaveCount(1);
    await llista.evaluate((element) => {
      element.dispatchEvent(new Event("scroll", { bubbles: true }));
    });

    await expect(llista.getByRole("listitem")).toHaveCount(1);
    expect(peticions.map(({ pagina }) => pagina)).toEqual([1]);
  });

  test("CP-US22-05 · obre el detall del llibre amb les biblioteques que el tenen", async ({
    page,
  }) => {
    await interceptaCataleg(page, () => ({
      cos: resposta([ELS_JUGADORS]),
    }));
    await page.route(
      "**/api/cataleg/llibres/1/biblioteques/",
      async (route) => {
        await route.fulfill({
          status: 200,
          headers: CAPCALERES_CORS,
          json: {
            biblioteques: [
              {
                id: 3,
                nom: "Biblioteca Montbau",
                carrer: "Carrer 1",
                numero_porta: "10",
                exemplars: 2,
              },
            ],
            ordenada_per_distancia: false,
            missatge: null,
          },
        });
      },
    );

    await page.goto("/");
    await page
      .getByRole("link", { name: /Els jugadors de whist/ })
      .click();

    await expect(page).toHaveURL(/\/llibres\/1\?/);
    await expect(
      page.getByRole("heading", { name: "Els jugadors de whist" }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Biblioteques amb estoc" }),
    ).toBeVisible();
    await expect(page.getByText("Biblioteca Montbau", { exact: true })).toBeVisible();
    await expect(page.getByText("2 exemplars disponibles", { exact: true })).toBeVisible();
  });

  test("CP-US22-06 · informa quan el catàleg no té llibres", async ({ page }) => {
    await interceptaCataleg(page, () => ({ cos: resposta([]) }));

    await page.goto("/");

    await expect(
      page.getByText("Encara no hi ha cap llibre al catàleg.", { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("list", { name: "Llibres del catàleg" }),
    ).toHaveCount(0);
  });

  test("CP-US22-07 · permet reintentar la càrrega inicial després d'un error", async ({
    page,
  }) => {
    let intents = 0;
    const peticions = await interceptaCataleg(page, () => {
      intents += 1;
      return intents === 1
        ? { status: 500, cos: { detail: "error de prova" } }
        : { cos: resposta([ELS_JUGADORS]) };
    });

    await page.goto("/");
    const alerta = page.getByRole("alert");
    await expect(alerta).toContainText(
      "No s'ha pogut carregar el catàleg. Torna-ho a provar més tard.",
    );
    await expect(
      page.getByText("Encara no hi ha cap llibre al catàleg."),
    ).toHaveCount(0);

    await alerta.getByRole("button", { name: "Tornar-ho a provar" }).click();

    await expect(
      page.getByRole("list", { name: "Llibres del catàleg" }).getByRole("listitem"),
    ).toHaveCount(1);
    expect(peticions.map(({ pagina }) => pagina)).toEqual([1, 1]);
  });

  test("CP-US22-08 · conserva els llibres i reintenta una pàgina fallida", async ({
    page,
  }) => {
    const peticions = await interceptaCataleg(page, (pagina) => {
      if (pagina === 1) {
        return {
          cos: {
            count: 2,
            next: "http://localhost:8000/api/cataleg/llibres/?page=2",
            previous: null,
            results: [ELS_JUGADORS],
          },
        };
      }

      const intentsPaginaDos = peticions.filter(
        (peticio) => peticio.pagina === 2,
      ).length;
      return intentsPaginaDos === 1
        ? { status: 500, cos: { detail: "error de prova" } }
        : { cos: resposta([MIRALL_TRENCAT]) };
    });

    await page.goto("/");
    const llista = page.getByRole("list", { name: "Llibres del catàleg" });
    await expect(llista.getByRole("listitem")).toHaveCount(1);
    await llista.evaluate((element) => {
      element.scrollLeft = element.scrollWidth;
      element.dispatchEvent(new Event("scroll", { bubbles: true }));
    });

    const alerta = page.getByRole("alert");
    await expect(alerta).toContainText(
      "No s'ha pogut carregar el catàleg. Torna-ho a provar més tard.",
    );
    await expect(llista.getByRole("listitem")).toHaveCount(1);
    await alerta.getByRole("button", { name: "Tornar-ho a provar" }).click();

    await expect(llista.getByRole("listitem")).toHaveCount(2);
    expect(peticions.map(({ pagina }) => pagina)).toEqual([1, 2, 2]);
  });
});
