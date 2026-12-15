import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSessioStore } from "../stores/sessio.js";
import appRouter from "../router/index.js";
import DevolucionsBibliotecaView from "../views/DevolucionsBibliotecaView.vue";

// Devolucions pendents de la biblioteca (US9-T7).

const servei = vi.hoisted(() => ({
  llistaDevolucionsBiblioteca: vi.fn(),
  marcaDevolucioRebuda: vi.fn(),
}));

vi.mock("../services/devolucionsBiblioteca.js", () => servei);

let wrapper;
let router;

function devolucio(id, tipus = "biblioteca", estat = "programada") {
  return {
    id,
    estat,
    tipus,
    usuari: { id: 8, nom: "Laia Vidal" },
    biblioteca: { id: 3, nom: "Biblioteca Montbau" },
    prestecs: [
      {
        id: 21,
        llibre: { id: 7, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" },
        data_limit: "2026-11-09",
      },
    ],
    adreca_recollida: tipus === "domicili" ? "C/ Major 1" : "",
    creada: "2026-11-05T10:12:00Z",
  };
}

function errorHttp(status, data = {}) {
  return Object.assign(new Error("error"), { response: { status, data } });
}

async function renderitza() {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: { template: "<p />" } },
      { path: "/pagina", name: "pagina", component: { template: "<p />" } },
    ],
  });
  await router.push("/pagina");
  const pinia = createPinia();
  setActivePinia(pinia);
  wrapper = mount(DevolucionsBibliotecaView, { global: { plugins: [pinia, router] } });
  await flushPromises();
}

const devolucions = () => wrapper.findAll(".devolucio");
const botoRebuda = (index) =>
  devolucions()[index].findAll("button").find((boto) => boto.text() === "Rebuda");

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("llista de devolucions", () => {
  it("mostra l'usuari, com arriben els llibres i els llibres de cada devolució", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([
      devolucio(4),
      devolucio(5, "domicili", "recollida"),
    ]);
    await renderitza();

    expect(devolucions()).toHaveLength(2);
    const primera = devolucions()[0].text();
    expect(primera).toContain("Devolució 4");
    expect(primera).toContain("Laia Vidal");
    expect(primera).toContain("L'usuari els porta a la biblioteca");
    expect(primera).toContain("La plaça del Diamant");
    expect(primera).toContain("09/11/2026");
    expect(devolucions()[1].text()).toContain("Els porta un repartidor");
    expect(devolucions()[1].get(".etiqueta").text()).toBe("Recollida pel repartidor");
  });

  it("una recollida a casa encara no recollida no es pot rebre", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([devolucio(5, "domicili", "programada")]);
    await renderitza();

    expect(botoRebuda(0)).toBeUndefined();
    expect(devolucions()[0].get(".avis-repartidor").text()).toBe(
      "Encara no la pots rebre: el repartidor no ha recollit els llibres.",
    );
    expect(devolucions()[0].get(".etiqueta").text()).toBe("Pendent de recollir");
  });

  it("mostra un missatge si no n'hi ha cap", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([]);
    await renderitza();

    expect(wrapper.text()).toContain("No tens cap devolució pendent.");
  });

  it("si falla la càrrega es pot tornar a provar", async () => {
    servei.llistaDevolucionsBiblioteca.mockRejectedValueOnce(new Error("Network Error"));
    servei.llistaDevolucionsBiblioteca.mockResolvedValueOnce([devolucio(4)]);
    await renderitza();

    expect(wrapper.get("[role='alert']").text()).toContain(
      "No s'han pogut carregar les devolucions. Torna-ho a provar més tard.",
    );
    await wrapper.get(".secondary-button").trigger("click");
    await flushPromises();

    expect(devolucions()).toHaveLength(1);
  });

  it("torna a l'inici si el compte no és una biblioteca activa (403)", async () => {
    servei.llistaDevolucionsBiblioteca.mockRejectedValue(errorHttp(403));
    await renderitza();

    expect(router.currentRoute.value.name).toBe("home");
  });
});

describe("marcar una devolució com a rebuda", () => {
  it("la treu de la llista i ho confirma", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([devolucio(4), devolucio(6)]);
    servei.marcaDevolucioRebuda.mockResolvedValue({ ...devolucio(4), estat: "rebuda" });
    await renderitza();

    await botoRebuda(0).trigger("click");
    await flushPromises();

    expect(servei.marcaDevolucioRebuda).toHaveBeenCalledWith(4);
    expect(devolucions()).toHaveLength(1);
    expect(devolucions()[0].text()).toContain("Devolució 6");
    expect(wrapper.get(".missatge-rebuda").text()).toBe(
      "Devolució 4 rebuda: els llibres tornen a estar disponibles.",
    );
  });

  it("mentre s'envia, cap botó es pot tornar a clicar", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([devolucio(4), devolucio(6)]);
    servei.marcaDevolucioRebuda.mockReturnValue(new Promise(() => {}));
    await renderitza();

    await botoRebuda(0).trigger("click");

    expect(devolucions()[0].get("button").text()).toBe("Marcant...");
    expect(devolucions().every((element) => element.get("button").attributes("disabled") !== undefined)).toBe(true);
    await botoRebuda(1).trigger("click");
    expect(servei.marcaDevolucioRebuda).toHaveBeenCalledTimes(1);
  });

  it("amb un 409 mostra el missatge del backend i torna a carregar la llista", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([devolucio(4)]);
    servei.marcaDevolucioRebuda.mockRejectedValue(
      errorHttp(409, { detail: "Aquesta devolució està cancel·lada." }),
    );
    await renderitza();

    await botoRebuda(0).trigger("click");
    await flushPromises();

    expect(wrapper.get(".error-devolucio").text()).toBe("Aquesta devolució està cancel·lada.");
    expect(servei.llistaDevolucionsBiblioteca).toHaveBeenCalledTimes(2);
  });

  it("amb un 404 avisa que ja no existeix", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([devolucio(4)]);
    servei.marcaDevolucioRebuda.mockRejectedValue(errorHttp(404));
    await renderitza();

    await botoRebuda(0).trigger("click");
    await flushPromises();

    expect(wrapper.get(".error-devolucio").text()).toBe("Aquesta devolució ja no existeix.");
  });

  it("si falla la xarxa mostra un error genèric i la devolució es queda", async () => {
    servei.llistaDevolucionsBiblioteca.mockResolvedValue([devolucio(4)]);
    servei.marcaDevolucioRebuda.mockRejectedValue(new Error("Network Error"));
    await renderitza();

    await botoRebuda(0).trigger("click");
    await flushPromises();

    expect(wrapper.get(".error-devolucio").text()).toBe(
      "No s'ha pogut marcar la devolució com a rebuda. Torna-ho a provar més tard.",
    );
    expect(devolucions()).toHaveLength(1);
  });
});

describe("ruta de la pàgina", () => {
  it("només hi entren les biblioteques", async () => {
    setActivePinia(createPinia());
    useSessioStore().iniciarSessio({ accessToken: "token-de-prova", rol: "usuari" });

    await appRouter.push("/biblioteca/devolucions");

    expect(appRouter.currentRoute.value.name).not.toBe("devolucions-biblioteca");
  });
});
