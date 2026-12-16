import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RutaView from "../views/RutaView.vue";

// US23-T6: la pantalla de la ruta amb recorregut, sense recorregut i amb l'avís.
const servei = vi.hoisted(() => ({
  llistaRutaAvui: vi.fn(),
  llistaRutaDema: vi.fn(),
  completaParada: vi.fn(),
  fallaParada: vi.fn(),
  obteRecorregutRutaAvui: vi.fn(),
}));

vi.mock("../services/ruta.js", () => servei);

let wrapper;
let router;

function parada(id, ordre, tipus, latitud, longitud, extra = {}) {
  return {
    id,
    ordre,
    tipus,
    comanda: 12,
    estat: "preparada",
    estat_parada: "pendent",
    motiu: "",
    llibres: [],
    adreca:
      tipus === "recollida"
        ? { biblioteca: { id: 3, nom: "Biblioteca Central" }, text: null, latitud, longitud }
        : { biblioteca: null, text: "C/ Major 1", latitud, longitud },
    ...extra,
  };
}

const ruta = () => [
  parada(18, 1, "recollida", 41.386016, 2.169408),
  parada(19, 2, "lliurament", 41.403629, 2.174355),
];

const RECORREGUT = {
  geometria: [
    [2.169408, 41.386016],
    [2.17, 41.395],
    [2.174355, 41.403629],
  ],
  distancia_m: 2400,
  durada_s: 600,
};
const SENSE_RECORREGUT = { geometria: null, distancia_m: null, durada_s: null };

function promesaPendent() {
  let resol;
  const promesa = new Promise((resolucio) => {
    resol = resolucio;
  });
  return { promesa, resol };
}

async function renderitza() {
  router = createRouter({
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

const linies = () => [...document.querySelectorAll(".leaflet-overlay-pane path")];
const resum = () => wrapper.find('[data-testid="resum-recorregut"]');
const avisRecorregut = () => wrapper.find(".avis-recorregut");

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("ruta amb recorregut", () => {
  it("dibuixa el recorregut i en mostra la distància i el temps", async () => {
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui.mockResolvedValue(RECORREGUT);
    await renderitza();

    expect(servei.obteRecorregutRutaAvui).toHaveBeenCalledTimes(1);
    expect(linies()).toHaveLength(1);
    expect(resum().text()).toContain("Distància: 2,4 km");
    expect(resum().text()).toContain("Temps estimat: 10 min");
    expect(avisRecorregut().exists()).toBe(false);
  });

  it("no avisa mentre el recorregut es carrega", async () => {
    const pendent = promesaPendent();
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui.mockReturnValue(pendent.promesa);
    await renderitza();

    expect(wrapper.findAll(".parada")).toHaveLength(2);
    expect(linies()).toHaveLength(0);
    expect(avisRecorregut().exists()).toBe(false);

    pendent.resol(RECORREGUT);
    await flushPromises();
    expect(linies()).toHaveLength(1);
  });

  it("torna a demanar el recorregut després de completar una parada", async () => {
    const nou = { ...RECORREGUT, distancia_m: 900, durada_s: 240 };
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui.mockResolvedValueOnce(RECORREGUT).mockResolvedValueOnce(nou);
    servei.completaParada.mockResolvedValue({ id: 18, estat_parada: "completada" });
    await renderitza();

    await wrapper.find(".boto-completada").trigger("click");
    await flushPromises();

    expect(servei.obteRecorregutRutaAvui).toHaveBeenCalledTimes(2);
    expect(resum().text()).toContain("Distància: 900 m");
    expect(resum().text()).toContain("Temps estimat: 4 min");
  });

  it("descarta una resposta antiga que arriba després d'una de més nova", async () => {
    const antic = promesaPendent();
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui
      .mockReturnValueOnce(antic.promesa)
      .mockResolvedValueOnce({ ...RECORREGUT, distancia_m: 900 });
    servei.completaParada.mockResolvedValue({ id: 18, estat_parada: "completada" });
    await renderitza();

    await wrapper.find(".boto-completada").trigger("click");
    await flushPromises();
    antic.resol(SENSE_RECORREGUT);
    await flushPromises();

    expect(resum().text()).toContain("Distància: 900 m");
    expect(avisRecorregut().exists()).toBe(false);
  });
});

describe("ruta sense recorregut", () => {
  it("mostra les parades sense línies i l'avís quan l'API no en té", async () => {
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui.mockResolvedValue(SENSE_RECORREGUT);
    await renderitza();

    expect(wrapper.findAll(".marcador-parada")).toHaveLength(2);
    expect(linies()).toHaveLength(0);
    expect(resum().exists()).toBe(false);
    expect(avisRecorregut().text()).toContain("No s'ha pogut calcular el recorregut pels carrers.");
  });

  it.each([
    ["sense connexió", new Error("Network Error")],
    ["amb dades inconsistents (409)", { response: { status: 409 } }],
    ["amb un error del servidor (500)", { response: { status: 500 } }],
    ["amb un permís denegat (403)", { response: { status: 403 } }],
  ])("%s, manté la ruta i avisa sense error general", async (_cas, error) => {
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui.mockRejectedValue(error);
    await renderitza();

    expect(router.currentRoute.value.name).toBe("ruta");
    expect(wrapper.findAll(".parada")).toHaveLength(2);
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    expect(avisRecorregut().exists()).toBe(true);
  });

  it("si la resposta és buida, la tracta com a sense recorregut", async () => {
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui.mockResolvedValue(undefined);
    await renderitza();

    expect(linies()).toHaveLength(0);
    expect(avisRecorregut().exists()).toBe(true);
  });

  it("recupera el recorregut si una acció posterior el pot calcular", async () => {
    servei.llistaRutaAvui.mockResolvedValue(ruta());
    servei.obteRecorregutRutaAvui
      .mockRejectedValueOnce(new Error("Network Error"))
      .mockResolvedValueOnce(RECORREGUT);
    servei.completaParada.mockResolvedValue({ id: 18, estat_parada: "completada" });
    await renderitza();
    expect(avisRecorregut().exists()).toBe(true);

    await wrapper.find(".boto-completada").trigger("click");
    await flushPromises();

    expect(avisRecorregut().exists()).toBe(false);
    expect(linies()).toHaveLength(1);
  });
});

describe("quan no es demana el recorregut", () => {
  it("si avui no hi ha parades", async () => {
    servei.llistaRutaAvui.mockResolvedValue([]);
    await renderitza();

    expect(servei.obteRecorregutRutaAvui).not.toHaveBeenCalled();
  });

  it("si no es pot carregar la ruta", async () => {
    servei.llistaRutaAvui.mockRejectedValue({ response: { status: 409 } });
    await renderitza();

    expect(servei.obteRecorregutRutaAvui).not.toHaveBeenCalled();
  });

  it("si l'usuari no és repartidor", async () => {
    servei.llistaRutaAvui.mockRejectedValue({ response: { status: 403 } });
    await renderitza();

    expect(router.currentRoute.value.name).toBe("home");
    expect(servei.obteRecorregutRutaAvui).not.toHaveBeenCalled();
  });
});
