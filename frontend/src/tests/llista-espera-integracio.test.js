import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App.vue";
import router from "../router/index.js";
import { useComandaStore } from "../stores/comanda.js";
import { useSessioStore } from "../stores/sessio.js";

// Llista d'espera (US30-T7) amb les vistes, el router i els serveis de veritat:
// només se simula el client HTTP, com respondria l'API de docs/api-us5.md.

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), delete: vi.fn() }));

vi.mock("../services/api.js", () => ({ default: api }));

let wrapper;
let pinia;

const URL_LLISTA = "/cataleg/llista-espera/";
const URL_NOTIFICACIONS = "/prestecs/notificacions/";
const URL_COSTOS = "/prestecs/comandes/cost-enviament/";

let respostes;

function respon(url, dades) {
  respostes[url] = dades;
}

async function obre(ruta, rol = "usuari") {
  useSessioStore().iniciarSessio({
    accessToken: "token-de-prova",
    rol,
    usuari: { id: 25, nom: "Laia Vidal", address: "C/ Major 1, Girona" },
  });
  await router.push(ruta);
  wrapper = mount(App, { global: { plugins: [pinia, router] } });
  await flushPromises();
}

async function clica(element) {
  await element.trigger("click");
  await flushPromises();
}

const boto = (text, dins = wrapper) => dins.findAll("button").find((b) => b.text() === text);

function entrada(id, titol, data_alta = "2026-12-15T10:00:00Z") {
  return { llibre: { id, titol, autor: "Víctor Català", portada: "" }, data_alta };
}

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  respostes = { [URL_COSTOS]: { domicili: "2.50", recollida: "0.00" } };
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

describe("la pàgina de la meva llista d'espera", () => {
  it("s'hi arriba des del menú de l'usuari i en mostra els llibres", async () => {
    respon(URL_LLISTA, [entrada(12, "Solitud"), entrada(7, "Mirall trencat")]);
    await obre("/");

    await clica(wrapper.get(".menu-usuari__boto"));
    await clica(wrapper.findAll("a").find((a) => a.text() === "La meva llista d'espera"));

    expect(router.currentRoute.value.name).toBe("llista-espera");
    expect(api.get).toHaveBeenCalledWith(URL_LLISTA);
    expect(wrapper.findAll(".entrada h2").map((titol) => titol.text())).toEqual(["Solitud", "Mirall trencat"]);
  });

  it("en sortir d'un llibre, el DELETE arriba a l'API i el llibre desapareix", async () => {
    respon(URL_LLISTA, [entrada(12, "Solitud"), entrada(7, "Mirall trencat")]);
    api.delete.mockResolvedValue({ status: 204, data: "" });
    await obre("/llista-espera");

    await clica(wrapper.get('button[aria-label="Sortir de la llista d\'espera de Solitud"]'));

    expect(api.delete).toHaveBeenCalledExactlyOnceWith("/cataleg/llibres/12/llista-espera/");
    expect(wrapper.findAll(".entrada h2").map((titol) => titol.text())).toEqual(["Mirall trencat"]);
  });

  it("el títol porta al detall del llibre", async () => {
    respon(URL_LLISTA, [entrada(12, "Solitud")]);
    respon("/cataleg/llibres/12/biblioteques/", { biblioteques: [], ordenada_per_distancia: false, missatge: null });
    await obre("/llista-espera");

    await clica(wrapper.get(".entrada h2 a"));

    expect(router.currentRoute.value.fullPath).toBe("/llibres/12");
  });

  it.each(["biblioteca", "repartidor"])("un compte amb el rol %s no hi pot entrar", async (rol) => {
    await obre("/llista-espera", rol);

    expect(router.currentRoute.value.name).toBe("home");
    expect(api.get).not.toHaveBeenCalledWith(URL_LLISTA);
  });
});

describe("apuntar-se des de la cistella", () => {
  it("el llibre sense estoc s'apunta a l'API i després surt a la llista d'espera", async () => {
    api.post.mockImplementation(async (url) => {
      if (url === "/prestecs/comandes/") {
        throw {
          response: {
            status: 400,
            data: {
              llibres: ["Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera"],
              sense_estoc: [12],
            },
          },
        };
      }
      return { status: 201, data: { llibre: 12, data_alta: "2026-12-15T10:00:00Z" } };
    });
    await obre("/comanda");
    useComandaStore().afegirLlibre({
      id: 12,
      titol: "Solitud",
      autor: "Víctor Català",
      biblioteca: { id: 3, nom: "Biblioteca Montbau" },
    });
    await flushPromises();

    await wrapper.get("input[value='recollida']").setValue();
    await clica(wrapper.get(".resum-comanda .primary-button"));
    await clica(boto("Apuntar-me a la llista d'espera"));

    expect(api.post).toHaveBeenCalledWith("/cataleg/llibres/12/llista-espera/");
    expect(wrapper.get(".espera-confirmacio").text()).toBe(
      "T'has apuntat a la llista d'espera d'aquest llibre. T'avisarem quan torni a estar disponible.",
    );

    respon(URL_LLISTA, [entrada(12, "Solitud")]);
    await router.push("/llista-espera");
    await flushPromises();
    expect(wrapper.findAll(".entrada h2").map((titol) => titol.text())).toEqual(["Solitud"]);
  });
});

describe("l'avís a la capçalera", () => {
  it("mostra la notificació d'un llibre com a llista d'espera i la marca com a llegida", async () => {
    const avis = {
      id: 41,
      comanda: null,
      devolucio: null,
      llibre: 12,
      text: 'El llibre "Solitud" ja està disponible a Biblioteca Montbau. Ja el pots demanar.',
      llegida: false,
      creada: "2026-12-15T11:00:00Z",
    };
    respon(URL_NOTIFICACIONS, [avis]);
    api.post.mockResolvedValue({ data: { ...avis, llegida: true } });
    await obre("/llista-espera");

    await clica(wrapper.get(".notificacions-boto"));
    const notificacio = wrapper.get(".notificacio");
    expect(notificacio.get(".text").text()).toBe(avis.text);
    expect(notificacio.get(".detall").text()).toContain("Llista d'espera");
    expect(notificacio.get(".detall").text()).not.toContain("null");

    await clica(notificacio.get(".llegeix"));
    expect(api.post).toHaveBeenCalledWith("/prestecs/notificacions/41/llegida/");
  });
});
