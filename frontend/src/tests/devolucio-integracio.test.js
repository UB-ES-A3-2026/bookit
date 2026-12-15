import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App.vue";
import router from "../router/index.js";
import { useSessioStore } from "../stores/sessio.js";

// Devolució (US9-T8) amb les vistes, el router i els serveis de veritat: només se
// simula el client HTTP, com respondria l'API de docs/api-prestecs.md.

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));

vi.mock("../services/api.js", () => ({ default: api }));

let wrapper;
let pinia;

const URL_PRESTECS = "/prestecs/prestecs/";
const URL_NOTIFICACIONS = "/prestecs/notificacions/";
const URL_BIBLIOTECA = "/prestecs/biblioteca/devolucions/";
const URL_RUTA = "/prestecs/repartidor/ruta-avui/";

// Respostes dels GET per URL; la resta de pantalles reben una llista buida.
let respostes;

function respon(url, dades) {
  respostes[url] = dades;
}

async function obre(ruta, rol, usuari = { nom: "Laia Vidal", address: "C/ Major 1, Girona" }) {
  useSessioStore().iniciarSessio({ accessToken: "token-de-prova", rol, usuari });
  await router.push(ruta);
  wrapper = mount(App, { global: { plugins: [pinia, router] } });
  await flushPromises();
}

async function clica(element) {
  await element.trigger("click");
  await flushPromises();
}

const boto = (text, dins = wrapper) => dins.findAll("button").find((b) => b.text() === text);

beforeEach(() => {
  vi.resetAllMocks();
  respostes = {};
  api.get.mockImplementation(async (url) => ({
    data: typeof respostes[url] === "function" ? respostes[url]() : (respostes[url] ?? []),
  }));
  pinia = createPinia();
  setActivePinia(pinia);
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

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

describe("l'usuari programa i cancel·la la devolució", () => {
  it("programa la recollida a casa amb l'adreça del perfil", async () => {
    respon(URL_PRESTECS, [prestec(21, "La plaça del Diamant")]);
    api.post.mockResolvedValue({ data: { id: 4, tipus: "domicili", estat: "programada" } });
    await obre("/prestecs", "usuari");

    await clica(boto("Programar la devolució"));
    await wrapper.get("input[value='domicili']").setValue();
    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/devolucions/", {
      prestecs: [21],
      tipus: "domicili",
      adreca_recollida: "C/ Major 1, Girona",
    });
    expect(wrapper.get(".estat-devolucio").text()).toBe(
      "Devolució programada: un repartidor passarà a recollir el llibre per casa teva.",
    );
  });

  it("mostra l'error de l'API quan el llibre ja té una devolució", async () => {
    respon(URL_PRESTECS, [prestec(21, "La plaça del Diamant")]);
    api.post.mockRejectedValue({
      response: {
        status: 400,
        data: { prestecs: ["Algun dels llibres ja té la devolució programada."], ja_programats: [21] },
      },
    });
    await obre("/prestecs", "usuari");

    await clica(boto("Programar la devolució"));
    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(wrapper.get(".error-devolucio").text()).toBe(
      "Algun dels llibres ja té la devolució programada.",
    );
  });

  it("cancel·la una devolució programada i el llibre torna a oferir programar-la", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    respon(URL_PRESTECS, [
      prestec(21, "La plaça del Diamant", { id: 4, tipus: "biblioteca", estat: "programada" }),
    ]);
    api.post.mockResolvedValue({ data: { id: 4, estat: "cancellada" } });
    await obre("/prestecs", "usuari");

    await clica(boto("Cancel·lar la devolució"));

    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/devolucions/4/cancellar/");
    expect(boto("Programar la devolució")).toBeDefined();
    window.confirm.mockRestore();
  });

  it("les notificacions de devolució diuen de quina devolució són", async () => {
    respon(URL_NOTIFICACIONS, [
      {
        id: 50,
        comanda: null,
        devolucio: 4,
        text: "Has programat la devolució. Porta els llibres a Biblioteca Montbau.",
        llegida: false,
        creada: "2026-11-17T09:05:00Z",
      },
    ]);
    await obre("/prestecs", "usuari");

    await clica(wrapper.get(".notificacions-boto"));

    expect(wrapper.get(".notificacio .detall").text()).toContain("Devolució 4");
    expect(wrapper.text()).not.toContain("Comanda null");
  });
});

describe("la biblioteca rep la devolució", () => {
  function devolucio(id, tipus, estat) {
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
          data_limit: "2026-12-18",
        },
      ],
      adreca_recollida: "",
      creada: "2026-11-05T10:12:00Z",
    };
  }

  it("hi arriba des del menú i la marca com a rebuda", async () => {
    respon(URL_BIBLIOTECA, [devolucio(4, "biblioteca", "programada")]);
    api.post.mockResolvedValue({ data: { ...devolucio(4, "biblioteca", "rebuda") } });
    await obre("/cataleg", "biblioteca", { nom: "Biblioteca Montbau" });

    await clica(wrapper.get(".menu-usuari__boto"));
    const enllac = wrapper
      .findAll(".menu-usuari__enllac")
      .find((element) => element.text() === "Devolucions pendents");
    await clica(enllac);
    expect(router.currentRoute.value.name).toBe("devolucions-biblioteca");

    await clica(boto("Rebuda"));

    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/biblioteca/devolucions/4/rebuda/");
    expect(wrapper.text()).toContain("No tens cap devolució pendent.");
  });

  it("un usuari no hi pot entrar", async () => {
    await obre("/biblioteca/devolucions", "usuari");

    expect(router.currentRoute.value.name).not.toBe("devolucions-biblioteca");
    expect(api.get).not.toHaveBeenCalledWith(URL_BIBLIOTECA);
  });
});

describe("el repartidor fa les parades de la devolució", () => {
  function parada(id, ordre, tipus, estatParada = "pendent", estat = "programada") {
    return {
      id,
      ordre,
      tipus,
      comanda: null,
      devolucio: 4,
      estat,
      estat_parada: estatParada,
      motiu: "",
      llibres: [{ id: 7, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" }],
      adreca:
        tipus === "recollida"
          ? { biblioteca: null, text: "C/ Major 1, Girona", latitud: null, longitud: null }
          : { biblioteca: { id: 3, nom: "Biblioteca Montbau" }, text: null, latitud: null, longitud: null },
    };
  }

  it("recull els llibres i després ja els pot portar a la biblioteca", async () => {
    let recollits = false;
    respon(URL_RUTA, () =>
      recollits
        ? [parada(30, 1, "recollida", "completada", "recollida"), parada(31, 2, "lliurament", "pendent", "recollida")]
        : [parada(30, 1, "recollida"), parada(31, 2, "lliurament")],
    );
    api.post.mockImplementation(async () => {
      recollits = true;
      return { data: { id: 30, estat_parada: "completada" } };
    });
    await obre("/repartidor/ruta", "repartidor", { nom: "Jordi" });

    const [recollida, lliurament] = wrapper.findAll(".parada");
    expect(recollida.get(".lloc").text()).toBe("C/ Major 1, Girona");
    expect(lliurament.get(".lloc").text()).toBe("Biblioteca Montbau");
    expect(boto("Completada", lliurament).attributes("disabled")).toBeDefined();

    await clica(boto("Completada", recollida));

    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/repartidor/parades/30/completar/");
    const despres = wrapper.findAll(".parada")[1];
    expect(despres.get(".comanda").text()).toBe("Devolució 4 · Recollida");
    expect(boto("Completada", despres).attributes("disabled")).toBeUndefined();
  });
});
