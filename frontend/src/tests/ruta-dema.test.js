import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RutaView from "../views/RutaView.vue";

// US25-T5: selector de dia, ruta de demà sense accions i missatge sense parades.
const servei = vi.hoisted(() => ({
  llistaRutaAvui: vi.fn(),
  llistaRutaDema: vi.fn(),
  obteRecorregutRutaAvui: vi.fn(),
  completaParada: vi.fn(),
  fallaParada: vi.fn(),
}));

vi.mock("../services/ruta.js", () => servei);

let wrapper;
let router;

function parada(id, ordre, tipus, extra = {}) {
  return {
    id,
    ordre,
    tipus,
    comanda: 12,
    estat: "preparada",
    estat_parada: "pendent",
    motiu: "",
    llibres: [{ id: 7, titol: "Solitud", autor: "Víctor Català", portada: "" }],
    adreca:
      tipus === "recollida"
        ? { biblioteca: { id: 3, nom: "Biblioteca Central" }, text: null, latitud: 41.386016, longitud: 2.169408 }
        : { biblioteca: null, text: "C/ Major 1", latitud: 41.403629, longitud: 2.174355 },
    ...extra,
  };
}

const rutaAvui = () => [parada(18, 1, "recollida"), parada(19, 2, "lliurament")];
const rutaDema = () => [
  parada(30, 1, "recollida", { comanda: 40 }),
  parada(31, 2, "lliurament", { comanda: 40 }),
  parada(32, 3, "lliurament", { comanda: 41 }),
];

function promesaPendent() {
  let resol;
  let rebutja;
  const promesa = new Promise((resolucio, rebuig) => {
    resol = resolucio;
    rebutja = rebuig;
  });
  return { promesa, resol, rebutja };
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

const selector = () => wrapper.find('[role="group"][aria-label="Dia de la ruta"]');
const opcio = (text) => wrapper.findAll(".opcio-dia").find((element) => element.text() === text);
const titol = () => wrapper.find("h1").text();
const parades = () => wrapper.findAll(".parada");

async function triaDia(text) {
  await opcio(text).trigger("click");
  await flushPromises();
}

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("selector de dia", () => {
  it("és un grup accessible amb les opcions Avui i Demà", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    await renderitza();

    expect(selector().exists()).toBe(true);
    expect(selector().findAll("button").map((element) => element.text())).toEqual(["Avui", "Demà"]);
    for (const boto of selector().findAll("button")) {
      expect(boto.attributes("type")).toBe("button");
    }
  });

  it("es mostra també quan avui no hi ha parades, per poder consultar demà", async () => {
    servei.llistaRutaAvui.mockResolvedValue([]);
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();

    expect(selector().exists()).toBe(true);
    await triaDia("Demà");

    expect(parades()).toHaveLength(3);
  });

  it("comença a avui i només demana la ruta d'avui", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    await renderitza();

    expect(opcio("Avui").attributes("aria-pressed")).toBe("true");
    expect(opcio("Avui").classes()).toContain("opcio-dia-activa");
    expect(opcio("Demà").attributes("aria-pressed")).toBe("false");
    expect(titol()).toBe("La meva ruta d'avui");
    expect(servei.llistaRutaAvui).toHaveBeenCalledTimes(1);
    expect(servei.llistaRutaDema).not.toHaveBeenCalled();
  });

  it("en triar Demà marca l'opció i demana la ruta de demà", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();

    await triaDia("Demà");

    expect(servei.llistaRutaDema).toHaveBeenCalledTimes(1);
    expect(opcio("Demà").attributes("aria-pressed")).toBe("true");
    expect(opcio("Avui").attributes("aria-pressed")).toBe("false");
    expect(titol()).toBe("La meva ruta de demà");
    expect(wrapper.findAll(".ordre").map((element) => element.text())).toEqual(["1", "2", "3"]);
  });

  it("no torna a demanar la ruta si es clica el dia que ja està triat", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();

    await triaDia("Avui");
    expect(servei.llistaRutaAvui).toHaveBeenCalledTimes(1);

    await triaDia("Demà");
    await triaDia("Demà");
    expect(servei.llistaRutaDema).toHaveBeenCalledTimes(1);
  });

  it("mostra que carrega mentre arriba la ruta de demà, sense les parades d'avui", async () => {
    const pendent = promesaPendent();
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockReturnValue(pendent.promesa);
    await renderitza();

    await opcio("Demà").trigger("click");

    expect(wrapper.find('[role="status"]').text()).toBe("Carregant la ruta...");
    expect(parades()).toHaveLength(0);

    pendent.resol(rutaDema());
    await flushPromises();
    expect(parades()).toHaveLength(3);
  });

  it("descarta la ruta d'avui si arriba després d'haver triat demà", async () => {
    const avui = promesaPendent();
    servei.llistaRutaAvui.mockReturnValue(avui.promesa);
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();

    await triaDia("Demà");
    avui.resol(rutaAvui());
    await flushPromises();

    expect(titol()).toBe("La meva ruta de demà");
    expect(parades()).toHaveLength(3);
    expect(wrapper.find(".boto-completada").exists()).toBe(false);
  });

  it("descarta l'error d'avui si arriba després d'haver triat demà", async () => {
    const avui = promesaPendent();
    servei.llistaRutaAvui.mockReturnValue(avui.promesa);
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();

    await triaDia("Demà");
    avui.rebutja({ response: { status: 403 } });
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("ruta");
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    expect(parades()).toHaveLength(3);
  });

  it("en tornar a Avui recupera la ruta d'avui amb les accions", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();

    await triaDia("Demà");
    await triaDia("Avui");

    expect(servei.llistaRutaAvui).toHaveBeenCalledTimes(2);
    expect(titol()).toBe("La meva ruta d'avui");
    expect(parades()).toHaveLength(2);
    expect(wrapper.findAll(".boto-completada")).toHaveLength(2);
    expect(wrapper.find(".nota-dema").exists()).toBe(false);
  });

  it("en canviar de dia tanca el formulari de fallida i esborra la confirmació", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    servei.completaParada.mockResolvedValue({ id: 18, estat_parada: "completada" });
    await renderitza();

    await wrapper.find(".boto-completada").trigger("click");
    await flushPromises();
    expect(wrapper.find(".missatge-exit").exists()).toBe(true);
    await wrapper.findAll(".boto-fallida")[0].trigger("click");
    await wrapper.find("textarea").setValue("No hi havia ningú");

    await triaDia("Demà");
    await triaDia("Avui");

    expect(wrapper.find(".missatge-exit").exists()).toBe(false);
    expect(wrapper.find(".form-fallida").exists()).toBe(false);
  });
});

describe("ruta de demà sense accions", () => {
  async function obreDema(paradesDema = rutaDema()) {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockResolvedValue(paradesDema);
    await renderitza();
    await triaDia("Demà");
  }

  it("no mostra els botons Completada ni Fallida a les parades pendents", async () => {
    await obreDema();

    expect(parades()).toHaveLength(3);
    expect(wrapper.find(".accions-parada").exists()).toBe(false);
    expect(wrapper.find(".boto-completada").exists()).toBe(false);
    expect(wrapper.find(".boto-fallida").exists()).toBe(false);
    expect(wrapper.find(".form-fallida").exists()).toBe(false);
  });

  it("no mostra l'avís de marcar primer la recollida", async () => {
    await obreDema();

    expect(wrapper.find(".avis-recollida").exists()).toBe(false);
  });

  it("no mostra cap estat a les parades pendents", async () => {
    await obreDema();

    expect(wrapper.find(".estat-parada").exists()).toBe(false);
  });

  it("mostra l'estat d'una parada que ja no està pendent", async () => {
    await obreDema([
      ...rutaDema().slice(0, 2),
      parada(32, 3, "lliurament", { comanda: 41, estat_parada: "cancellada" }),
    ]);

    expect(wrapper.find(".estat-parada").text()).toBe("Cancel·lada");
  });

  it("explica que la ruta és només per consultar", async () => {
    await obreDema();

    const nota = wrapper.find(".nota-dema");
    expect(nota.attributes("role")).toBe("note");
    expect(nota.text()).toContain("La ruta de demà és només per consultar");
    expect(nota.text()).toContain("L'ordre encara pot canviar");
  });

  it("mostra les dades de cada parada com la ruta d'avui", async () => {
    await obreDema();

    expect(wrapper.findAll(".lloc").map((element) => element.text())).toEqual([
      "Biblioteca Central",
      "C/ Major 1",
      "C/ Major 1",
    ]);
    expect(wrapper.find(".resum").text()).toBe("3 parades");
    expect(wrapper.find(".llibres").text()).toContain("Solitud");
  });

  it("anomena la llista i el mapa com a ruta de demà", async () => {
    await obreDema();

    expect(wrapper.find(".llista-parades").attributes("aria-label")).toBe(
      "Parades de la ruta de demà",
    );
    expect(wrapper.find('[data-testid="mapa-parades"]').attributes("aria-label")).toBe(
      "Mapa amb les parades de la ruta de demà",
    );
    expect(wrapper.findAll(".marcador-parada")).toHaveLength(3);
  });
});

describe("errors de la ruta de demà", () => {
  it("explica el 409 de dades inconsistents de la ruta de demà", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockRejectedValue({ response: { status: 409 } });
    await renderitza();

    await triaDia("Demà");

    expect(wrapper.find('[role="alert"]').text()).toContain(
      "La teva ruta de demà té dades inconsistents.",
    );
  });

  it("si falla la xarxa, Tornar-ho a provar torna a demanar la ruta de demà", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema
      .mockRejectedValueOnce(new Error("Network Error"))
      .mockResolvedValueOnce(rutaDema());
    await renderitza();

    await triaDia("Demà");
    expect(wrapper.find('[role="alert"]').text()).toContain("No s'ha pogut carregar la teva ruta.");

    await wrapper.find('[role="alert"] button').trigger("click");
    await flushPromises();

    expect(servei.llistaRutaDema).toHaveBeenCalledTimes(2);
    expect(servei.llistaRutaAvui).toHaveBeenCalledTimes(1);
    expect(parades()).toHaveLength(3);
  });

  it("torna a l'inici si l'API de demà respon 403", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockRejectedValue({ response: { status: 403 } });
    await renderitza();

    await triaDia("Demà");

    expect(router.currentRoute.value.name).toBe("home");
  });
});

describe("missatge quan no hi ha parades", () => {
  it("diu que demà no hi ha cap parada, sense mapa ni nota", async () => {
    servei.llistaRutaAvui.mockResolvedValue(rutaAvui());
    servei.llistaRutaDema.mockResolvedValue([]);
    await renderitza();

    await triaDia("Demà");

    expect(wrapper.find(".estat").text()).toBe("Demà no tens cap parada.");
    expect(wrapper.text()).not.toContain("Avui no tens cap parada.");
    expect(wrapper.find('[data-testid="mapa-parades"]').exists()).toBe(false);
    expect(wrapper.find(".nota-dema").exists()).toBe(false);
    expect(wrapper.find(".resum").exists()).toBe(false);
  });

  it("diu que avui no hi ha cap parada quan s'hi torna", async () => {
    servei.llistaRutaAvui.mockResolvedValue([]);
    servei.llistaRutaDema.mockResolvedValue(rutaDema());
    await renderitza();
    expect(wrapper.find(".estat").text()).toBe("Avui no tens cap parada.");

    await triaDia("Demà");
    await triaDia("Avui");

    expect(wrapper.find(".estat").text()).toBe("Avui no tens cap parada.");
  });
});
