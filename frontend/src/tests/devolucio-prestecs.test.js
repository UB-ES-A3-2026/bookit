import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import PrestecsView from "../views/PrestecsView.vue";
import { useSessioStore } from "../stores/sessio.js";

// Programar i cancel·lar la devolució des d'"Els meus préstecs" (US9-T6).

const servei = vi.hoisted(() => ({
  llistaPrestecs: vi.fn(),
  programaDevolucio: vi.fn(),
  cancellaDevolucio: vi.fn(),
}));

vi.mock("../services/prestecs.js", () => servei);

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn() }),
  RouterLink: { template: "<a><slot /></a>" },
}));

function prestec(dades = {}) {
  return {
    id: 21,
    llibre: { id: 7, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "" },
    biblioteca: { id: 3, nom: "Biblioteca Montbau" },
    data_inici: "2026-11-18",
    data_limit: "2026-12-18",
    termini_superat: false,
    devolucio: null,
    ...dades,
  };
}

function errorApi(dades) {
  return Object.assign(new Error("Error de l'API"), { response: { data: dades } });
}

async function munta(prestecs, usuari = { nom: "Laia", address: "C/ Major 1, Girona" }) {
  const pinia = createPinia();
  setActivePinia(pinia);
  useSessioStore().iniciarSessio({ accessToken: "token-de-prova", rol: "usuari", usuari });
  servei.llistaPrestecs.mockResolvedValue(prestecs);
  const wrapper = mount(PrestecsView, {
    global: { plugins: [pinia], components: { RouterLink: { template: "<a><slot /></a>" } } },
  });
  await flushPromises();
  return wrapper;
}

async function obreFormulari(wrapper) {
  await wrapper.get(".return-button").trigger("click");
}

beforeEach(() => {
  vi.resetAllMocks();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("programar la devolució", () => {
  it("el botó està actiu i obre el formulari amb la biblioteca triada", async () => {
    const wrapper = await munta([prestec()]);

    expect(wrapper.get(".return-button").attributes("disabled")).toBeUndefined();
    await obreFormulari(wrapper);

    expect(wrapper.find(".formulari-devolucio").exists()).toBe(true);
    expect(wrapper.get("input[value='biblioteca']").element.checked).toBe(true);
    expect(wrapper.find(".camp-adreca").exists()).toBe(false);
  });

  it("programa la devolució a la biblioteca", async () => {
    servei.programaDevolucio.mockResolvedValue({ id: 4, tipus: "biblioteca", estat: "programada" });
    const wrapper = await munta([prestec()]);
    await obreFormulari(wrapper);

    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(servei.programaDevolucio).toHaveBeenCalledWith({
      prestecs: [21],
      tipus: "biblioteca",
      adreca_recollida: "",
    });
    expect(wrapper.find(".formulari-devolucio").exists()).toBe(false);
    expect(wrapper.get(".estat-devolucio").text()).toBe(
      "Devolució programada: porta el llibre a Biblioteca Montbau.",
    );
    expect(wrapper.find(".return-button").exists()).toBe(false);
  });

  it("programa la recollida a casa amb l'adreça del perfil", async () => {
    servei.programaDevolucio.mockResolvedValue({ id: 4, tipus: "domicili", estat: "programada" });
    const wrapper = await munta([prestec()]);
    await obreFormulari(wrapper);

    await wrapper.get("input[value='domicili']").setValue();
    expect(wrapper.get(".camp-adreca input").element.value).toBe("C/ Major 1, Girona");
    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(servei.programaDevolucio).toHaveBeenCalledWith({
      prestecs: [21],
      tipus: "domicili",
      adreca_recollida: "C/ Major 1, Girona",
    });
    expect(wrapper.get(".estat-devolucio").text()).toBe(
      "Devolució programada: un repartidor passarà a recollir el llibre per casa teva.",
    );
  });

  it("envia l'adreça que escriu l'usuari", async () => {
    servei.programaDevolucio.mockResolvedValue({ id: 4, tipus: "domicili", estat: "programada" });
    const wrapper = await munta([prestec()]);
    await obreFormulari(wrapper);

    await wrapper.get("input[value='domicili']").setValue();
    await wrapper.get(".camp-adreca input").setValue("  C/ Nova 5, Vic  ");
    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(servei.programaDevolucio.mock.calls[0][0].adreca_recollida).toBe("C/ Nova 5, Vic");
  });

  it("sense cap adreça no envia la petició", async () => {
    const wrapper = await munta([prestec()], { nom: "Laia", address: "" });
    await obreFormulari(wrapper);

    await wrapper.get("input[value='domicili']").setValue();
    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(servei.programaDevolucio).not.toHaveBeenCalled();
    expect(wrapper.get(".error-devolucio").text()).toBe(
      "Indica l'adreça on s'han de recollir els llibres.",
    );
  });

  it.each([
    [
      { prestecs: ["Algun dels llibres ja té la devolució programada."], ja_programats: [21] },
      "Algun dels llibres ja té la devolució programada.",
    ],
    [
      { adreca_recollida: ["Indica l'adreça on s'han de recollir els llibres."] },
      "Indica l'adreça on s'han de recollir els llibres.",
    ],
  ])("mostra l'error que retorna l'API", async (dades, missatge) => {
    servei.programaDevolucio.mockRejectedValue(errorApi(dades));
    const wrapper = await munta([prestec()]);
    await obreFormulari(wrapper);

    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(wrapper.find(".formulari-devolucio").exists()).toBe(true);
    expect(wrapper.get(".error-devolucio").text()).toBe(missatge);
  });

  it("si falla la connexió mostra un missatge genèric", async () => {
    servei.programaDevolucio.mockRejectedValue(new Error("Network Error"));
    const wrapper = await munta([prestec()]);
    await obreFormulari(wrapper);

    await wrapper.get(".formulari-devolucio").trigger("submit");
    await flushPromises();

    expect(wrapper.get(".error-devolucio").text()).toBe(
      "No s'ha pogut programar la devolució. Torna-ho a provar.",
    );
  });

  it("es pot tancar el formulari sense programar res", async () => {
    const wrapper = await munta([prestec()]);
    await obreFormulari(wrapper);

    await wrapper.get(".accions-formulari .secondary-button").trigger("click");

    expect(wrapper.find(".formulari-devolucio").exists()).toBe(false);
    expect(wrapper.find(".return-button").exists()).toBe(true);
    expect(servei.programaDevolucio).not.toHaveBeenCalled();
  });

  it("només hi ha un formulari obert alhora", async () => {
    const wrapper = await munta([prestec(), prestec({ id: 22 })]);

    await wrapper.findAll(".return-button")[0].trigger("click");
    await wrapper.findAll(".return-button")[0].trigger("click");

    expect(wrapper.findAll(".formulari-devolucio")).toHaveLength(1);
  });
});

describe("devolució en curs", () => {
  it("un préstec amb la devolució programada no ofereix programar-ne una altra", async () => {
    const wrapper = await munta([
      prestec({ devolucio: { id: 4, tipus: "domicili", estat: "programada" } }),
    ]);

    expect(wrapper.find(".return-button").exists()).toBe(false);
    expect(wrapper.find(".cancel-devolucio").exists()).toBe(true);
  });

  it("quan el repartidor ja l'ha recollida no es pot cancel·lar", async () => {
    const wrapper = await munta([
      prestec({ devolucio: { id: 4, tipus: "domicili", estat: "recollida" } }),
    ]);

    expect(wrapper.get(".estat-devolucio").text()).toBe(
      "El repartidor ja ha recollit el llibre i el porta a la biblioteca.",
    );
    expect(wrapper.find(".cancel-devolucio").exists()).toBe(false);
  });

  it("cancel·la la devolució de tots els llibres que hi van", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    servei.cancellaDevolucio.mockResolvedValue({ id: 4, estat: "cancellada" });
    const devolucio = { id: 4, tipus: "biblioteca", estat: "programada" };
    const wrapper = await munta([
      prestec({ devolucio: { ...devolucio } }),
      prestec({ id: 22, devolucio: { ...devolucio } }),
    ]);

    await wrapper.get(".cancel-devolucio").trigger("click");
    await flushPromises();

    expect(window.confirm).toHaveBeenCalledWith("Segur que vols cancel·lar la devolució?");
    expect(servei.cancellaDevolucio).toHaveBeenCalledWith(4);
    expect(wrapper.find(".estat-devolucio").exists()).toBe(false);
    expect(wrapper.findAll(".return-button")).toHaveLength(2);
  });

  it("si l'usuari no ho confirma, no cancel·la res", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(false);
    const wrapper = await munta([
      prestec({ devolucio: { id: 4, tipus: "biblioteca", estat: "programada" } }),
    ]);

    await wrapper.get(".cancel-devolucio").trigger("click");
    await flushPromises();

    expect(servei.cancellaDevolucio).not.toHaveBeenCalled();
    expect(wrapper.find(".estat-devolucio").exists()).toBe(true);
  });

  it("mostra l'error si ja no es pot cancel·lar", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    servei.cancellaDevolucio.mockRejectedValue(
      errorApi({ detail: "Els llibres ja s'han recollit i la devolució no es pot cancel·lar." }),
    );
    const wrapper = await munta([
      prestec({ devolucio: { id: 4, tipus: "domicili", estat: "programada" } }),
    ]);

    await wrapper.get(".cancel-devolucio").trigger("click");
    await flushPromises();

    expect(wrapper.get(".error-devolucio").text()).toBe(
      "Els llibres ja s'han recollit i la devolució no es pot cancel·lar.",
    );
    expect(wrapper.find(".estat-devolucio").exists()).toBe(true);
  });
});
