import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ComandaView from "../views/ComandaView.vue";
import PrestecsView from "../views/PrestecsView.vue";
import { useComandaStore } from "../stores/comanda.js";
import { useSessioStore } from "../stores/sessio.js";

// L'adreça predeterminada a la comanda i a la devolució (US33-T2).

const ADRECA_PERFIL = "C/ Major 1, Girona";
const ADRECA_PREDETERMINADA = "C/ de Sants 20, 2n 1a, 08014 Barcelona";

const prestecs = vi.hoisted(() => ({
  obtenirCostosLliurament: vi.fn(),
  confirmaComanda: vi.fn(),
  iniciaPagament: vi.fn(),
  llistaPrestecs: vi.fn(),
  programaDevolucio: vi.fn(),
  cancellaDevolucio: vi.fn(),
}));

const adreces = vi.hoisted(() => ({ adrecaPredeterminada: vi.fn() }));

vi.mock("../services/prestecs.js", () => prestecs);
vi.mock("../services/adreces.js", () => adreces);
vi.mock("../services/biblioteques.js", () => ({ apuntaLlistaEspera: vi.fn() }));
vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn() }),
  RouterLink: { template: "<a><slot /></a>" },
}));

const stubs = { RouterLink: { template: "<a><slot /></a>" } };

function iniciaSessio(usuari = { nom: "Laia", address: ADRECA_PERFIL }) {
  const pinia = createPinia();
  setActivePinia(pinia);
  useSessioStore().iniciarSessio({ accessToken: "token-de-prova", rol: "usuari", usuari });
  return pinia;
}

async function muntaComanda(usuari) {
  const pinia = iniciaSessio(usuari);
  useComandaStore().afegirLlibre({
    id: 7,
    titol: "La plaça del Diamant",
    autor: "Mercè Rodoreda",
    biblioteca: { id: 3, nom: "Biblioteca Montbau" },
  });
  const wrapper = mount(ComandaView, { global: { plugins: [pinia], stubs } });
  await flushPromises();
  return wrapper;
}

async function muntaPrestecs(usuari) {
  const pinia = iniciaSessio(usuari);
  prestecs.llistaPrestecs.mockResolvedValue([
    {
      id: 21,
      llibre: { id: 7, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" },
      biblioteca: { id: 3, nom: "Biblioteca Montbau" },
      data_inici: "2026-11-18",
      data_limit: "2026-12-18",
      termini_superat: false,
      devolucio: null,
    },
  ]);
  const wrapper = mount(PrestecsView, { global: { plugins: [pinia], stubs } });
  await flushPromises();
  return wrapper;
}

async function triaDevolucioACasa(wrapper) {
  await wrapper.get(".return-button").trigger("click");
  await wrapper.get('input[value="domicili"]').setValue(true);
}

beforeEach(() => {
  vi.resetAllMocks();
  sessionStorage.clear();
  prestecs.obtenirCostosLliurament.mockResolvedValue({ domicili: "2.50", recollida: "0.00" });
  prestecs.iniciaPagament.mockResolvedValue({ id: 12, estat: "pendent", url_pagament: "" });
  prestecs.programaDevolucio.mockResolvedValue({ id: 5, tipus: "domicili", estat: "programada" });
});

afterEach(() => {
  sessionStorage.clear();
});

describe("adreça predeterminada a la comanda", () => {
  it("omple l'adreça de lliurament amb la predeterminada", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue(ADRECA_PREDETERMINADA);

    const wrapper = await muntaComanda();

    expect(adreces.adrecaPredeterminada).toHaveBeenCalledOnce();
    expect(wrapper.get(".camp-adreca input").element.value).toBe(ADRECA_PREDETERMINADA);
  });

  it("sense predeterminada, omple l'adreça amb la del perfil", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue("");

    const wrapper = await muntaComanda();

    expect(wrapper.get(".camp-adreca input").element.value).toBe(ADRECA_PERFIL);
  });

  it("envia la predeterminada en confirmar la comanda", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue(ADRECA_PREDETERMINADA);
    const wrapper = await muntaComanda();

    await wrapper.get(".confirm-button").trigger("click");
    await flushPromises();

    expect(prestecs.iniciaPagament).toHaveBeenCalledWith({
      biblioteca: 3,
      llibres: [7],
      tipus_lliurament: "domicili",
      adreca_lliurament: ADRECA_PREDETERMINADA,
    });
  });

  it("es pot canviar la predeterminada per una altra adreça abans de confirmar", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue(ADRECA_PREDETERMINADA);
    const wrapper = await muntaComanda();

    await wrapper.get(".camp-adreca input").setValue("C/ de Provença 123, Barcelona");
    await wrapper.get(".confirm-button").trigger("click");
    await flushPromises();

    expect(prestecs.iniciaPagament.mock.calls[0][0].adreca_lliurament).toBe(
      "C/ de Provença 123, Barcelona",
    );
  });

  it("no sobreescriu l'adreça si l'usuari l'ha canviat abans que arribi la predeterminada", async () => {
    let resol;
    adreces.adrecaPredeterminada.mockReturnValue(
      new Promise((resolve) => {
        resol = resolve;
      }),
    );
    const wrapper = await muntaComanda();

    await wrapper.get(".camp-adreca input").setValue("C/ de Provença 123, Barcelona");
    resol(ADRECA_PREDETERMINADA);
    await flushPromises();

    expect(wrapper.get(".camp-adreca input").element.value).toBe(
      "C/ de Provença 123, Barcelona",
    );
  });

  it("sense predeterminada ni adreça al perfil, no deixa confirmar a domicili", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue("");
    const wrapper = await muntaComanda({ nom: "Laia", address: "" });

    expect(wrapper.get(".camp-adreca input").element.value).toBe("");
    await wrapper.get(".confirm-button").trigger("click");
    await flushPromises();

    expect(prestecs.iniciaPagament).not.toHaveBeenCalled();
    expect(prestecs.confirmaComanda).not.toHaveBeenCalled();
  });
});

describe("adreça predeterminada a la devolució", () => {
  it("omple l'adreça de recollida amb la predeterminada", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue(ADRECA_PREDETERMINADA);
    const wrapper = await muntaPrestecs();

    await triaDevolucioACasa(wrapper);

    expect(wrapper.get(".camp-adreca input").element.value).toBe(ADRECA_PREDETERMINADA);
  });

  it("sense predeterminada, omple l'adreça amb la del perfil", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue("");
    const wrapper = await muntaPrestecs();

    await triaDevolucioACasa(wrapper);

    expect(wrapper.get(".camp-adreca input").element.value).toBe(ADRECA_PERFIL);
  });

  it("envia la predeterminada en programar la recollida a casa", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue(ADRECA_PREDETERMINADA);
    const wrapper = await muntaPrestecs();

    await triaDevolucioACasa(wrapper);
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(prestecs.programaDevolucio).toHaveBeenCalledWith({
      prestecs: [21],
      tipus: "domicili",
      adreca_recollida: ADRECA_PREDETERMINADA,
    });
  });

  it("si la predeterminada arriba amb el formulari obert, la posa", async () => {
    let resol;
    adreces.adrecaPredeterminada.mockReturnValue(
      new Promise((resolve) => {
        resol = resolve;
      }),
    );
    const wrapper = await muntaPrestecs();

    await triaDevolucioACasa(wrapper);
    expect(wrapper.get(".camp-adreca input").element.value).toBe(ADRECA_PERFIL);
    resol(ADRECA_PREDETERMINADA);
    await flushPromises();

    expect(wrapper.get(".camp-adreca input").element.value).toBe(ADRECA_PREDETERMINADA);
  });

  it("sense predeterminada ni adreça al perfil, demana l'adreça", async () => {
    adreces.adrecaPredeterminada.mockResolvedValue("");
    const wrapper = await muntaPrestecs({ nom: "Laia", address: "" });

    await triaDevolucioACasa(wrapper);
    await wrapper.get("form").trigger("submit");
    await flushPromises();

    expect(prestecs.programaDevolucio).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Indica l'adreça on s'han de recollir els llibres.");
  });
});
