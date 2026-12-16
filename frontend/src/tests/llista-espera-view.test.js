import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LlistaEsperaView from "../views/LlistaEsperaView.vue";
import { rutesCompte } from "./rutesCompte.js";

const servei = vi.hoisted(() => ({
  llistaMevaLlistaEspera: vi.fn(),
  surtLlistaEspera: vi.fn(),
}));

vi.mock("../services/biblioteques.js", () => servei);
// La capçalera té els seus tests: aquí no fa falta el client de les notificacions.
vi.mock("../services/notificacions.js", () => ({
  llistaNotificacions: vi.fn().mockResolvedValue([]),
}));

const SOLITUD = {
  llibre: { id: 12, titol: "Solitud", autor: "Víctor Català", portada: "https://example.com/solitud.jpg" },
  data_alta: "2026-12-15T10:00:00Z",
};
const MIRALL = {
  llibre: { id: 7, titol: "Mirall trencat", autor: "Mercè Rodoreda", portada: "" },
  data_alta: "2026-12-12T18:30:00Z",
};

async function munta() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      ...rutesCompte,
      { path: "/llibres/:id", name: "detall-llibre", component: { template: "<p />" } },
    ],
  });
  router.push("/llista-espera");
  await router.isReady();
  const wrapper = mount(LlistaEsperaView, { global: { plugins: [createPinia(), router] } });
  await flushPromises();
  return wrapper;
}

describe("La meva llista d'espera (US30-T6)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setActivePinia(createPinia());
  });

  it("mostra els llibres amb la portada, l'autor i la data", async () => {
    servei.llistaMevaLlistaEspera.mockResolvedValue([SOLITUD, MIRALL]);

    const wrapper = await munta();

    const entrades = wrapper.findAll(".entrada");
    expect(entrades).toHaveLength(2);
    expect(entrades[0].get("h2").text()).toBe("Solitud");
    expect(entrades[0].text()).toContain("Víctor Català");
    expect(entrades[0].text()).toContain("Apuntat el 15/12/2026");
    expect(entrades[0].get("img").attributes("src")).toBe("https://example.com/solitud.jpg");
    expect(entrades[0].get("h2 a").attributes("href")).toBe("/llibres/12");
    expect(entrades[1].find("img").exists()).toBe(false);
    expect(entrades[1].get(".portada-buida").text()).toBe("M");
  });

  it("mostra un missatge quan la llista és buida", async () => {
    servei.llistaMevaLlistaEspera.mockResolvedValue([]);

    const wrapper = await munta();

    expect(wrapper.text()).toContain("No estàs apuntat a la llista d'espera de cap llibre.");
    expect(wrapper.find(".entrada").exists()).toBe(false);
  });

  it("mostra l'error de càrrega i ho deixa tornar a provar", async () => {
    servei.llistaMevaLlistaEspera.mockRejectedValueOnce(new Error("Network Error"));
    servei.llistaMevaLlistaEspera.mockResolvedValueOnce([SOLITUD]);

    const wrapper = await munta();
    expect(wrapper.get(".estat-error").text()).toContain("No s'ha pogut carregar la llista d'espera.");

    await wrapper.get(".estat-error button").trigger("click");
    await flushPromises();

    expect(wrapper.findAll(".entrada")).toHaveLength(1);
    expect(servei.llistaMevaLlistaEspera).toHaveBeenCalledTimes(2);
  });

  it("treu el llibre de la llista quan l'usuari en surt", async () => {
    servei.llistaMevaLlistaEspera.mockResolvedValue([SOLITUD, MIRALL]);
    servei.surtLlistaEspera.mockResolvedValue();
    const wrapper = await munta();

    await wrapper.get('button[aria-label="Sortir de la llista d\'espera de Solitud"]').trigger("click");
    await flushPromises();

    expect(servei.surtLlistaEspera).toHaveBeenCalledWith(12);
    expect(wrapper.findAll(".entrada h2").map((titol) => titol.text())).toEqual(["Mirall trencat"]);
  });

  it("en sortir de l'últim llibre mostra el missatge de llista buida", async () => {
    servei.llistaMevaLlistaEspera.mockResolvedValue([SOLITUD]);
    servei.surtLlistaEspera.mockResolvedValue();
    const wrapper = await munta();

    await wrapper.get(".entrada button").trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("No estàs apuntat a la llista d'espera de cap llibre.");
  });

  it("si no pot sortir-ne, manté el llibre i mostra l'error", async () => {
    servei.llistaMevaLlistaEspera.mockResolvedValue([SOLITUD]);
    servei.surtLlistaEspera.mockRejectedValue({ response: { data: { detail: "No s'ha trobat." } } });
    const wrapper = await munta();

    await wrapper.get(".entrada button").trigger("click");
    await flushPromises();

    expect(wrapper.findAll(".entrada")).toHaveLength(1);
    expect(wrapper.get(".entrada .error").text()).toBe("No s'ha trobat.");
    expect(wrapper.get(".entrada button").attributes("disabled")).toBeUndefined();
  });

  it("no fa dues peticions si es clica dues vegades seguides", async () => {
    servei.llistaMevaLlistaEspera.mockResolvedValue([SOLITUD]);
    let resol;
    servei.surtLlistaEspera.mockReturnValue(new Promise((r) => { resol = r; }));
    const wrapper = await munta();
    const boto = wrapper.get(".entrada button");

    await boto.trigger("click");
    expect(boto.text()).toBe("Sortint...");
    expect(boto.attributes("disabled")).toBeDefined();
    await boto.trigger("click");
    resol();
    await flushPromises();

    expect(servei.surtLlistaEspera).toHaveBeenCalledTimes(1);
  });
});
