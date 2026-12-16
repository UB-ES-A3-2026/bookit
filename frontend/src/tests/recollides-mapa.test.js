import { flushPromises, mount } from "@vue/test-utils";
import L from "leaflet";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RutaView from "../views/RutaView.vue";

// US28-T4: les recollides surten al mapa al punt de la biblioteca i, si la
// biblioteca no té coordenades, la parada surt a la llista amb un avís.
const servei = vi.hoisted(() => ({
  llistaRutaAvui: vi.fn(),
  llistaRutaDema: vi.fn(),
  obteRecorregutRutaAvui: vi.fn(),
  completaParada: vi.fn(),
  fallaParada: vi.fn(),
}));

vi.mock("../services/ruta.js", () => servei);

let wrapper;

const AVIS = "Aquesta biblioteca no surt al mapa perquè no en tenim la ubicació.";

function recollida(id, ordre, biblioteca, latitud, longitud) {
  return {
    id,
    ordre,
    tipus: "recollida",
    comanda: id,
    estat: "preparada",
    estat_parada: "pendent",
    motiu: "",
    llibres: [],
    adreca: { biblioteca: { id: id + 100, nom: biblioteca }, text: null, latitud, longitud },
  };
}

function lliurament(id, ordre, latitud, longitud) {
  return {
    id,
    ordre,
    tipus: "lliurament",
    comanda: id,
    estat: "preparada",
    estat_parada: "pendent",
    motiu: "",
    llibres: [],
    adreca: { biblioteca: null, text: "C/ Major 1", latitud, longitud },
  };
}

async function renderitza(parades) {
  servei.llistaRutaAvui.mockResolvedValue(parades);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: { template: "<p />" } },
      { path: "/ruta", name: "ruta", component: { template: "<p />" } },
    ],
  });
  await router.push("/ruta");
  const pinia = createPinia();
  setActivePinia(pinia);
  wrapper = mount(RutaView, { global: { plugins: [pinia, router] }, attachTo: document.body });
  await flushPromises();
}

const parades = () => wrapper.findAll(".parada");
const avisos = () => wrapper.findAll(".avis-sense-ubicacio");

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.restoreAllMocks();
});

describe("recollides al mapa", () => {
  it("situa cada recollida al punt de la seva biblioteca", async () => {
    const marker = vi.spyOn(L, "marker");
    await renderitza([
      recollida(18, 1, "Biblioteca Central", 41.386016, 2.169408),
      lliurament(19, 2, 41.403629, 2.174355),
      recollida(20, 3, "Biblioteca Montbau", "41.43", "2.145"),
    ]);

    expect(marker.mock.calls.map(([punt]) => punt)).toEqual([
      [41.386016, 2.169408],
      [41.403629, 2.174355],
      [41.43, 2.145],
    ]);
    const recollides = [...document.querySelectorAll(".marcador-recollida")];
    expect(recollides.map((element) => element.textContent)).toEqual(["1", "3"]);
    expect(avisos()).toHaveLength(0);
  });

  it("la finestra del marcador d'una recollida mostra el nom de la biblioteca", async () => {
    await renderitza([recollida(18, 1, "Biblioteca Central", 41.386016, 2.169408)]);

    document.querySelector(".marcador-recollida").dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await flushPromises();

    expect(document.querySelector(".leaflet-popup-content").textContent).toContain(
      "Biblioteca Central",
    );
  });
});

describe("recollides sense coordenades", () => {
  it("no surten al mapa però sí a la llista, amb un avís a la seva parada", async () => {
    await renderitza([
      recollida(18, 1, "Biblioteca Central", 41.386016, 2.169408),
      lliurament(19, 2, 41.403629, 2.174355),
      recollida(20, 3, "Biblioteca Montbau", null, null),
    ]);

    expect([...document.querySelectorAll(".marcador-parada")].map((e) => e.textContent)).toEqual([
      "1",
      "2",
    ]);
    expect(parades()).toHaveLength(3);
    expect(avisos()).toHaveLength(1);
    expect(parades()[2].find(".lloc").text()).toBe("Biblioteca Montbau");
    expect(parades()[2].find(".avis-sense-ubicacio").text()).toBe(AVIS);
    expect(parades()[2].find(".avis-sense-ubicacio").attributes("role")).toBe("note");
    expect(parades()[0].find(".avis-sense-ubicacio").exists()).toBe(false);
  });

  it("també avisa sota el mapa que una parada no hi surt", async () => {
    await renderitza([
      recollida(18, 1, "Biblioteca Central", 41.386016, 2.169408),
      recollida(20, 2, "Biblioteca Montbau", null, null),
    ]);

    expect(wrapper.find(".avis-mapa").text()).toBe(
      "1 parada no surt al mapa perquè no en tenim la ubicació. La tens a la llista.",
    );
  });

  it.each([
    ["sense latitud", null, 2.17],
    ["sense longitud", 41.38, null],
    ["amb coordenades buides", "", ""],
    ["amb coordenades que no són números", "nord", "est"],
    ["sense camps de coordenades", undefined, undefined],
  ])("avisa d'una recollida %s", async (_cas, latitud, longitud) => {
    await renderitza([recollida(20, 1, "Biblioteca Montbau", latitud, longitud)]);

    expect(avisos()).toHaveLength(1);
    expect(avisos()[0].text()).toBe(AVIS);
  });

  it("avisa a cada recollida sense coordenades", async () => {
    await renderitza([
      recollida(18, 1, "Biblioteca Central", null, null),
      lliurament(19, 2, 41.403629, 2.174355),
      recollida(20, 3, "Biblioteca Montbau", null, null),
    ]);

    expect(avisos()).toHaveLength(2);
    expect(parades()[0].find(".avis-sense-ubicacio").exists()).toBe(true);
    expect(parades()[2].find(".avis-sense-ubicacio").exists()).toBe(true);
  });

  it("no posa l'avís de biblioteca als lliuraments sense coordenades", async () => {
    await renderitza([
      recollida(18, 1, "Biblioteca Central", 41.386016, 2.169408),
      lliurament(19, 2, null, null),
    ]);

    expect(avisos()).toHaveLength(0);
  });

  it("manté les accions de la recollida encara que no surti al mapa", async () => {
    await renderitza([recollida(20, 1, "Biblioteca Montbau", null, null)]);

    expect(parades()[0].find(".boto-completada").exists()).toBe(true);
    expect(parades()[0].find(".boto-fallida").exists()).toBe(true);
  });
});

// En una devolució (US9) les parades van al revés que en una comanda: es recull a
// casa de l'usuari i es lliura a la biblioteca. L'avís és per a la parada que es
// fa a la biblioteca.
function paradaDevolucio(id, ordre, tipus, adreca) {
  return {
    id,
    ordre,
    tipus,
    comanda: null,
    devolucio: 7,
    estat: "recollida",
    estat_parada: "pendent",
    motiu: "",
    llibres: [],
    adreca,
  };
}

describe("parades de devolució sense coordenades", () => {
  it("avisa al lliurament a una biblioteca sense ubicació", async () => {
    await renderitza([
      paradaDevolucio(30, 1, "recollida", {
        biblioteca: null,
        text: "C/ Major 1",
        latitud: 41.4,
        longitud: 2.15,
      }),
      paradaDevolucio(31, 2, "lliurament", {
        biblioteca: { id: 3, nom: "Biblioteca Montbau" },
        text: null,
        latitud: null,
        longitud: null,
      }),
    ]);

    expect(avisos()).toHaveLength(1);
    expect(parades()[1].find(".avis-sense-ubicacio").text()).toBe(AVIS);
  });

  it("no avisa a la recollida a casa sense coordenades", async () => {
    await renderitza([
      paradaDevolucio(30, 1, "recollida", {
        biblioteca: null,
        text: "C/ Major 1",
        latitud: null,
        longitud: null,
      }),
    ]);

    expect(avisos()).toHaveLength(0);
  });
});
