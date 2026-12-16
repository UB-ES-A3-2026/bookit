import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App.vue";
import router from "../router/index.js";
import { useSessioStore } from "../stores/sessio.js";

// Valorar un llibre (US32-T6) amb la fitxa, el router i els serveis de veritat:
// només se simula el client HTTP, com respondria l'API de docs/api-valoracions.md.

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }));

vi.mock("../services/api.js", () => ({ default: api }));

const URL_FITXA = "/cataleg/llibres/12/";
const URL_BIBLIOTEQUES = "/cataleg/llibres/12/biblioteques/";
const URL_VALORACIO = "/cataleg/llibres/12/valoracio/";

let wrapper;
let pinia;
// Fitxes que retornarà l'API, una per petició; l'última es repeteix.
let fitxes;

function fitxa(camps = {}) {
  return {
    id: 12,
    titol: "Solitud",
    autor: "Víctor Català",
    isbn: "9788475882574",
    portada: "",
    disponible: true,
    mitjana_valoracions: null,
    nombre_valoracions: 0,
    la_meva_valoracio: null,
    pot_valorar: false,
    ...camps,
  };
}

async function obre({ rol } = {}) {
  if (rol) {
    useSessioStore().iniciarSessio({
      accessToken: "token-de-prova",
      rol,
      usuari: { nom: "Laia Vidal", address: "C/ Major 1, Girona" },
    });
  }
  await router.push("/llibres/12");
  wrapper = mount(App, { global: { plugins: [pinia, router] } });
  await flushPromises();
}

async function clica(element) {
  await element.trigger("click");
  await flushPromises();
}

const estrella = (n) =>
  wrapper.get(`[aria-label="Valorar amb ${n === 1 ? "1 estrella" : `${n} estrelles`}"]`);
const boto = (text) => wrapper.findAll("button").find((b) => b.text() === text);
const crides = (url) => api.get.mock.calls.filter(([cridada]) => cridada === url).length;

beforeEach(() => {
  vi.resetAllMocks();
  fitxes = [fitxa()];
  api.get.mockImplementation(async (url) => {
    if (url === URL_FITXA) {
      return { data: fitxes.length > 1 ? fitxes.shift() : fitxes[0] };
    }
    if (url === URL_BIBLIOTEQUES) {
      return {
        data: {
          biblioteques: [
            { id: 3, nom: "Biblioteca Montbau", carrer: "C/ Major", numero_porta: "1", exemplars: 2 },
          ],
          ordenada_per_distancia: false,
          missatge: null,
        },
      };
    }
    return { data: [] };
  });
  pinia = createPinia();
  setActivePinia(pinia);
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("la fitxa d'un llibre amb les valoracions", () => {
  it("un visitant veu el llibre i la mitjana, però no pot valorar", async () => {
    fitxes = [fitxa({ mitjana_valoracions: 3.5, nombre_valoracions: 2 })];

    await obre();

    expect(wrapper.get("h1").text()).toBe("Solitud");
    expect(wrapper.text()).toContain("Víctor Català");
    expect(wrapper.get(".rating-average").text()).toBe("3,5 de 5 · 2 valoracions");
    expect(wrapper.find(".stars").exists()).toBe(false);
    expect(wrapper.text()).toContain("Biblioteca Montbau");
  });

  it("un lector que encara no l'ha tornat veu per què no el pot valorar", async () => {
    await obre({ rol: "usuari" });

    expect(wrapper.find(".stars").exists()).toBe(false);
    expect(wrapper.text()).toContain("Podràs valorar aquest llibre quan l'hagis tornat.");
  });

  it.each(["biblioteca", "repartidor"])("amb el rol %s no hi ha res per valorar", async (rol) => {
    await obre({ rol });

    expect(wrapper.find(".stars").exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Podràs valorar");
  });
});

describe("el lector que ha tornat el llibre", () => {
  it("el valora, en canvia la puntuació i la treu", async () => {
    fitxes = [
      fitxa({ pot_valorar: true, mitjana_valoracions: 2, nombre_valoracions: 1 }),
      fitxa({ pot_valorar: true, la_meva_valoracio: 4, mitjana_valoracions: 3, nombre_valoracions: 2 }),
      fitxa({ pot_valorar: true, la_meva_valoracio: 5, mitjana_valoracions: 3.5, nombre_valoracions: 2 }),
      fitxa({ pot_valorar: true, mitjana_valoracions: 2, nombre_valoracions: 1 }),
    ];
    api.put
      .mockResolvedValueOnce({ status: 201, data: { llibre: 12, puntuacio: 4 } })
      .mockResolvedValueOnce({ status: 200, data: { llibre: 12, puntuacio: 5 } });
    api.delete.mockResolvedValue({ status: 204, data: "" });
    await obre({ rol: "usuari" });

    expect(wrapper.get(".rating-average").text()).toBe("2 de 5 · 1 valoració");
    expect(boto("Treure la meva valoració")).toBeUndefined();

    await clica(estrella(4));
    expect(api.put).toHaveBeenLastCalledWith(URL_VALORACIO, { puntuacio: 4 });
    expect(wrapper.get('[role="status"]').text()).toBe("Has valorat el llibre amb 4 estrelles.");
    expect(wrapper.get(".rating-average").text()).toBe("3 de 5 · 2 valoracions");
    expect(wrapper.findAll(".star--on")).toHaveLength(4);

    await clica(estrella(5));
    expect(api.put).toHaveBeenLastCalledWith(URL_VALORACIO, { puntuacio: 5 });
    expect(wrapper.get('[role="status"]').text()).toBe("Has canviat la teva valoració a 5 estrelles.");
    expect(wrapper.get(".rating-average").text()).toBe("3,5 de 5 · 2 valoracions");

    await clica(boto("Treure la meva valoració"));
    expect(api.delete).toHaveBeenCalledExactlyOnceWith(URL_VALORACIO);
    expect(wrapper.get('[role="status"]').text()).toBe("Has tret la teva valoració.");
    expect(wrapper.get(".rating-average").text()).toBe("2 de 5 · 1 valoració");
    expect(wrapper.findAll(".star--on")).toHaveLength(0);
    expect(crides(URL_FITXA)).toBe(4);
  });

  it("si l'API la rebutja, mostra el motiu i la fitxa no canvia", async () => {
    fitxes = [fitxa({ pot_valorar: true, la_meva_valoracio: 2 })];
    api.put.mockRejectedValue({
      response: {
        status: 403,
        data: { detail: "Només pots valorar els llibres que has tingut en préstec i ja has tornat." },
      },
    });
    await obre({ rol: "usuari" });

    await clica(estrella(5));

    expect(wrapper.get('[role="alert"]').text()).toBe(
      "Només pots valorar els llibres que has tingut en préstec i ja has tornat.",
    );
    expect(wrapper.findAll(".star--on")).toHaveLength(2);
    expect(crides(URL_FITXA)).toBe(1);
  });

  it("si la fitxa no es pot carregar, la disponibilitat es mostra igual", async () => {
    api.get.mockImplementation(async (url) => {
      if (url === URL_FITXA) {
        throw new Error("Network Error");
      }
      if (url === URL_BIBLIOTEQUES) {
        return {
          data: {
            biblioteques: [
              { id: 3, nom: "Biblioteca Montbau", carrer: "C/ Major", numero_porta: "1", exemplars: 2 },
            ],
            ordenada_per_distancia: false,
            missatge: null,
          },
        };
      }
      return { data: [] };
    });

    await obre({ rol: "usuari" });

    expect(wrapper.text()).toContain("No s'han pogut carregar les valoracions.");
    expect(wrapper.text()).toContain("Biblioteca Montbau");
    expect(wrapper.find(".stars").exists()).toBe(false);
  });
});
