import { createPinia, setActivePinia } from "pinia";
import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useComandaStore } from "../stores/comanda.js";
import { useSessioStore } from "../stores/sessio.js";
import LlibreDetallView from "../views/LlibreDetallView.vue";

const mocks = vi.hoisted(() => ({
  carregaBiblioteques: vi.fn(),
  apuntaLlistaEspera: vi.fn(),
  obtenirFitxa: vi.fn(),
  valoraLlibre: vi.fn(),
  treuValoracio: vi.fn(),
}));
const route = {
  params: { id: "12" },
  query: {
    titol: "La plaça del Diamant",
    autor: "Mercè Rodoreda",
    portada: "",
    cerca: "Rodoreda",
    pagina: "2",
  },
};

vi.mock("../services/biblioteques.js", () => ({
  llistaBibliotequesAmbEstoc: mocks.carregaBiblioteques,
  apuntaLlistaEspera: mocks.apuntaLlistaEspera,
}));

vi.mock("../services/valoracions.js", () => ({
  obtenirFitxaLlibre: mocks.obtenirFitxa,
  valoraLlibre: mocks.valoraLlibre,
  treuValoracio: mocks.treuValoracio,
}));

function fitxa(camps = {}) {
  return {
    id: 12,
    titol: "La plaça del Diamant",
    autor: "Mercè Rodoreda",
    isbn: "9788497870214",
    portada: "",
    disponible: true,
    mitjana_valoracions: null,
    nombre_valoracions: 0,
    la_meva_valoracio: null,
    pot_valorar: false,
    ...camps,
  };
}

const push = vi.hoisted(() => vi.fn());

vi.mock("vue-router", () => ({
  useRoute: () => route,
  useRouter: () => ({ push }),
}));

function muntaDetall({ autenticat = false, rol = "usuari" } = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  if (autenticat) {
    useSessioStore().iniciarSessio({ accessToken: "test-token", usuari: { id: 25 }, rol });
  }

  return mount(LlibreDetallView, {
    global: {
      plugins: [pinia],
      stubs: {
        RouterLink: {
          props: ["to"],
          template: "<a><slot /></a>",
        },
      },
    },
  });
}

describe("detall del llibre i disponibilitat", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    sessionStorage.clear();
    route.params.id = "12";
    route.query = {
      titol: "La plaça del Diamant",
      autor: "Mercè Rodoreda",
      portada: "",
      cerca: "Rodoreda",
      pagina: "2",
    };
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [
        {
          id: 3,
          nom: "Biblioteca del Centre",
          carrer: "C/ d'exemple",
          numero_porta: "12",
          exemplars: 2,
          distancia_km: 0.6,
        },
      ],
      ordenada_per_distancia: true,
      missatge: null,
    });
    mocks.obtenirFitxa.mockResolvedValue(fitxa());
  });

  it("consulta l'estoc i mostra les distàncies només si ve ordenat per proximitat", async () => {
    const wrapper = muntaDetall();
    await vi.waitFor(() =>
      expect(mocks.carregaBiblioteques).toHaveBeenCalledWith(12),
    );
    await flushPromises();

    expect(wrapper.get("h1").text()).toBe("La plaça del Diamant");
    expect(wrapper.text()).toContain("Mercè Rodoreda");
    expect(wrapper.text()).toContain("Biblioteca del Centre");
    expect(wrapper.text()).toContain("2 exemplars disponibles");
    expect(wrapper.get(".distance").text()).toBe("0,6 km");
    expect(wrapper.find(".waitlist-panel").exists()).toBe(false);
  });

  it("mostra totes les biblioteques en l'ordre i amb l'estoc retornats", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [
        {
          id: 8,
          nom: "Biblioteca Propera",
          carrer: "C/ Proper",
          numero_porta: "1",
          exemplars: 1,
          distancia_km: 0.6,
        },
        {
          id: 9,
          nom: "Biblioteca Llunyana",
          carrer: "C/ Llunyà",
          numero_porta: "2",
          exemplars: 4,
          distancia_km: 85.1,
        },
      ],
      ordenada_per_distancia: true,
      missatge: null,
    });
    const wrapper = muntaDetall();
    await vi.waitFor(() =>
      expect(wrapper.findAll(".library-card")).toHaveLength(2),
    );

    const targetes = wrapper.findAll(".library-card");
    expect(targetes[0].text()).toContain("Biblioteca Propera");
    expect(targetes[0].text()).toContain("1 exemplar disponible");
    expect(targetes[1].text()).toContain("Biblioteca Llunyana");
    expect(targetes[1].text()).toContain("4 exemplars disponibles");
    expect(wrapper.findAll(".distance").map((distancia) => distancia.text())).toEqual([
      "0,6 km",
      "85,1 km",
    ]);
  });

  it("mostra el missatge per a visitants i oculta les distàncies", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [
        {
          id: 3,
          nom: "Biblioteca del Centre",
          carrer: "C/ d'exemple",
          numero_porta: "12",
          exemplars: 2,
        },
      ],
      ordenada_per_distancia: false,
      missatge: "Registrat per ordenar les biblioteques per distància",
    });
    const wrapper = muntaDetall();
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "Registrat per ordenar les biblioteques per distància",
      ),
    );

    expect(wrapper.find(".distance").exists()).toBe(false);
  });

  it("mostra el missatge per afegir una adreça sense inventar distàncies", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [
        {
          id: 3,
          nom: "Biblioteca del Centre",
          carrer: "C/ d'exemple",
          numero_porta: "12",
          exemplars: 2,
          distancia_km: 0.6,
        },
      ],
      ordenada_per_distancia: false,
      missatge: "Afegeix una adreça per continuar",
    });
    const wrapper = muntaDetall({ autenticat: true });
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain("Afegeix una adreça per continuar"),
    );

    expect(wrapper.find(".distance").exists()).toBe(false);
  });

  it("mostra el missatge literal quan el llibre no té estoc", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [],
      ordenada_per_distancia: false,
      missatge: "Cap biblioteca te aquest llibre en estoc",
    });
    const wrapper = muntaDetall();
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "Cap biblioteca te aquest llibre en estoc",
      ),
    );

    expect(wrapper.find(".library-list").exists()).toBe(false);
    expect(wrapper.find(".waitlist-panel").exists()).toBe(true);
    expect(wrapper.get(".waitlist-panel .primary-button").text()).toBe(
      "Inicia sessió",
    );
    expect(mocks.apuntaLlistaEspera).not.toHaveBeenCalled();
  });

  it.each(["biblioteca", "repartidor"])(
    "no ofereix la llista d'espera a un compte amb el rol %s",
    async (rol) => {
      mocks.carregaBiblioteques.mockResolvedValue({
        biblioteques: [],
        ordenada_per_distancia: false,
        missatge: "Cap biblioteca te aquest llibre en estoc",
      });
      const wrapper = muntaDetall({ autenticat: true, rol });
      await vi.waitFor(() =>
        expect(wrapper.text()).toContain("Cap biblioteca te aquest llibre en estoc"),
      );

      expect(wrapper.find(".waitlist-panel").exists()).toBe(false);
      expect(mocks.apuntaLlistaEspera).not.toHaveBeenCalled();
    },
  );

  it("permet apuntar-se a la llista d'espera i interpreta el codi 201", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [],
      ordenada_per_distancia: false,
      missatge: "Cap biblioteca te aquest llibre en estoc",
    });
    mocks.apuntaLlistaEspera.mockResolvedValue({ status: 201, data: {} });
    const wrapper = muntaDetall({ autenticat: true });
    await vi.waitFor(() =>
      expect(wrapper.find(".waitlist-panel").exists()).toBe(true),
    );
    await wrapper.get(".waitlist-panel button").trigger("click");

    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "T'has apuntat a la llista d'espera d'aquest llibre.",
      ),
    );
    expect(mocks.apuntaLlistaEspera).toHaveBeenCalledWith(12);
    expect(wrapper.get(".waitlist-panel button").element.disabled).toBe(true);
  });

  it("evita peticions duplicades mentre espera la resposta", async () => {
    let resolResolucio;
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [],
      ordenada_per_distancia: false,
      missatge: "Cap biblioteca te aquest llibre en estoc",
    });
    mocks.apuntaLlistaEspera.mockReturnValue(
      new Promise((resolve) => {
        resolResolucio = resolve;
      }),
    );
    const wrapper = muntaDetall({ autenticat: true });
    await vi.waitFor(() =>
      expect(wrapper.find(".waitlist-panel").exists()).toBe(true),
    );
    const boto = wrapper.get(".waitlist-panel button");

    await boto.trigger("click");
    expect(boto.text()).toBe("Apuntant...");
    expect(boto.element.disabled).toBe(true);
    await boto.trigger("click");
    expect(mocks.apuntaLlistaEspera).toHaveBeenCalledTimes(1);

    resolResolucio({ status: 201, data: {} });
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "T'has apuntat a la llista d'espera d'aquest llibre.",
      ),
    );
  });

  it("indica si l'usuari ja era a la llista d'espera", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [],
      ordenada_per_distancia: false,
      missatge: "Cap biblioteca te aquest llibre en estoc",
    });
    mocks.apuntaLlistaEspera.mockResolvedValue({ status: 200, data: {} });
    const wrapper = muntaDetall({ autenticat: true });
    await vi.waitFor(() =>
      expect(wrapper.find(".waitlist-panel").exists()).toBe(true),
    );
    await wrapper.get(".waitlist-panel button").trigger("click");

    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "Ja estaves apuntat a la llista d'espera d'aquest llibre.",
      ),
    );
  });

  it("mostra un error si no es pot apuntar a la llista d'espera", async () => {
    mocks.carregaBiblioteques.mockResolvedValue({
      biblioteques: [],
      ordenada_per_distancia: false,
      missatge: "Cap biblioteca te aquest llibre en estoc",
    });
    mocks.apuntaLlistaEspera.mockRejectedValueOnce({
      response: { data: { detail: "No s'ha trobat." } },
    }).mockResolvedValueOnce({ status: 201, data: {} });
    const wrapper = muntaDetall({ autenticat: true });
    await vi.waitFor(() =>
      expect(wrapper.find(".waitlist-panel").exists()).toBe(true),
    );
    await wrapper.get(".waitlist-panel button").trigger("click");

    await vi.waitFor(() =>
      expect(wrapper.find(".waitlist-error").text()).toBe("No s'ha trobat."),
    );
    expect(wrapper.get(".waitlist-panel button").element.disabled).toBe(false);

    await wrapper.get(".waitlist-panel button").trigger("click");
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "T'has apuntat a la llista d'espera d'aquest llibre.",
      ),
    );
    expect(mocks.apuntaLlistaEspera).toHaveBeenCalledTimes(2);
  });

  it("no consulta l'API si l'identificador del llibre no és vàlid", async () => {
    route.params.id = "id-invalid";
    const wrapper = muntaDetall();
    await vi.waitFor(() => expect(wrapper.find(".page-error").exists()).toBe(true));

    expect(wrapper.text()).toContain("No s'ha pogut trobar aquest llibre.");
    expect(mocks.carregaBiblioteques).not.toHaveBeenCalled();
  });

  it("mostra un error i permet tornar a carregar la disponibilitat", async () => {
    mocks.carregaBiblioteques
      .mockRejectedValueOnce(new Error("servidor aturat"))
      .mockResolvedValueOnce({
        biblioteques: [],
        ordenada_per_distancia: false,
        missatge: "Cap biblioteca te aquest llibre en estoc",
      });
    const wrapper = muntaDetall();
    await vi.waitFor(() => expect(wrapper.find(".page-error").exists()).toBe(true));

    await wrapper.get(".page-error button").trigger("click");
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(
        "Cap biblioteca te aquest llibre en estoc",
      ),
    );
    expect(mocks.carregaBiblioteques).toHaveBeenCalledTimes(2);
  });

  describe("afegir el llibre a la comanda", () => {
    const CENTRE = { id: 3, nom: "Biblioteca del Centre" };

    async function carrega(opcions) {
      const wrapper = muntaDetall(opcions);
      await vi.waitFor(() => expect(wrapper.find(".library-card").exists()).toBe(true));
      await flushPromises();
      return wrapper;
    }

    it("cada biblioteca té el seu botó i afegeix el llibre amb aquella biblioteca", async () => {
      const wrapper = await carrega({ autenticat: true });

      await wrapper.get(".library-card .add-button").trigger("click");

      expect(useComandaStore().llibres).toEqual([
        { id: 12, titol: "La plaça del Diamant", autor: "Mercè Rodoreda", portada: "", biblioteca: CENTRE },
      ]);
      expect(wrapper.get(".library-card .add-button").text()).toBe("Afegit a la comanda");
      expect(wrapper.get(".library-card .add-button").attributes("disabled")).toBeDefined();
      expect(wrapper.get(".en-comanda").text()).toContain("Aquest llibre ja és a la teva comanda.");
    });

    it("no barreja biblioteques i explica per què", async () => {
      const wrapper = await carrega({ autenticat: true });
      useComandaStore().afegirLlibre({
        id: 30,
        titol: "Solitud",
        autor: "Víctor Català",
        biblioteca: { id: 8, nom: "Biblioteca Montbau" },
      });

      await wrapper.get(".library-card .add-button").trigger("click");

      expect(useComandaStore().teLlibre(12)).toBe(false);
      expect(wrapper.get(".avis-comanda").text()).toBe(
        "La comanda només pot tenir llibres d'una biblioteca. Confirma-la o treu-ne els llibres de " +
          "Biblioteca Montbau abans d'afegir-ne d'una altra.",
      );
    });

    it("sense sessió, el botó porta a iniciar-la", async () => {
      const wrapper = await carrega();

      await wrapper.get(".library-card .add-button").trigger("click");

      expect(push).toHaveBeenCalledWith({ name: "inici-sessio" });
      expect(useComandaStore().nombreLlibres).toBe(0);
    });

    it.each(["biblioteca", "repartidor"])("amb el rol %s no hi ha botó", async (rol) => {
      const wrapper = await carrega({ autenticat: true, rol });

      expect(wrapper.find(".library-card .add-button").exists()).toBe(false);
    });
  });

  describe("valoracions (US32)", () => {
    async function carrega(opcions) {
      const wrapper = muntaDetall(opcions);
      await flushPromises();
      return wrapper;
    }

    const estrella = (wrapper, n) =>
      wrapper.get(`[aria-label="Valorar amb ${n === 1 ? "1 estrella" : `${n} estrelles`}"]`);

    it("mostra la mitjana i el nombre de valoracions a tothom", async () => {
      mocks.obtenirFitxa.mockResolvedValue(
        fitxa({ mitjana_valoracions: 3.5, nombre_valoracions: 2 }),
      );

      const wrapper = await carrega();

      expect(mocks.obtenirFitxa).toHaveBeenCalledWith(12);
      expect(wrapper.get(".rating-average").text()).toBe("3,5 de 5 · 2 valoracions");
      expect(wrapper.find(".stars").exists()).toBe(false);
      expect(wrapper.text()).not.toContain("Podràs valorar");
    });

    it("sense valoracions ho diu", async () => {
      const wrapper = await carrega();

      expect(wrapper.get(".rating-average").text()).toBe("Sense valoracions");
    });

    it("un lector que no l'ha tornat veu per què no el pot valorar", async () => {
      const wrapper = await carrega({ autenticat: true });

      expect(wrapper.find(".stars").exists()).toBe(false);
      expect(wrapper.text()).toContain("Podràs valorar aquest llibre quan l'hagis tornat.");
    });

    it.each(["biblioteca", "repartidor"])("amb el rol %s no s'ofereix valorar", async (rol) => {
      const wrapper = await carrega({ autenticat: true, rol });

      expect(wrapper.find(".stars").exists()).toBe(false);
      expect(wrapper.text()).not.toContain("Podràs valorar");
    });

    it("qui l'ha tornat el valora i la fitxa es torna a carregar", async () => {
      mocks.obtenirFitxa
        .mockResolvedValueOnce(fitxa({ pot_valorar: true }))
        .mockResolvedValueOnce(
          fitxa({ pot_valorar: true, la_meva_valoracio: 4, mitjana_valoracions: 4, nombre_valoracions: 1 }),
        );
      mocks.valoraLlibre.mockResolvedValue({ status: 201, data: { llibre: 12, puntuacio: 4 } });
      const wrapper = await carrega({ autenticat: true });

      expect(wrapper.text()).toContain("Ja l'has llegit. Quantes estrelles li poses?");
      expect(wrapper.findAll(".star")).toHaveLength(5);
      await estrella(wrapper, 4).trigger("click");
      await flushPromises();

      expect(mocks.valoraLlibre).toHaveBeenCalledWith(12, 4);
      expect(mocks.obtenirFitxa).toHaveBeenCalledTimes(2);
      expect(wrapper.get('[role="status"]').text()).toBe("Has valorat el llibre amb 4 estrelles.");
      expect(wrapper.get(".rating-average").text()).toBe("4 de 5 · 1 valoració");
      expect(wrapper.text()).toContain("La teva valoració: 4 estrelles.");
      expect(wrapper.findAll(".star--on")).toHaveLength(4);
      expect(estrella(wrapper, 4).attributes("aria-pressed")).toBe("true");
    });

    it("canvia la valoració que ja tenia", async () => {
      mocks.obtenirFitxa
        .mockResolvedValueOnce(fitxa({ pot_valorar: true, la_meva_valoracio: 2 }))
        .mockResolvedValueOnce(fitxa({ pot_valorar: true, la_meva_valoracio: 1 }));
      mocks.valoraLlibre.mockResolvedValue({ status: 200, data: { llibre: 12, puntuacio: 1 } });
      const wrapper = await carrega({ autenticat: true });

      expect(wrapper.text()).toContain("La teva valoració: 2 estrelles.");
      await estrella(wrapper, 1).trigger("click");
      await flushPromises();

      expect(wrapper.get('[role="status"]').text()).toBe("Has canviat la teva valoració a 1 estrella.");
      expect(wrapper.text()).toContain("La teva valoració: 1 estrella.");
    });

    it("treu la valoració", async () => {
      mocks.obtenirFitxa
        .mockResolvedValueOnce(fitxa({ pot_valorar: true, la_meva_valoracio: 3 }))
        .mockResolvedValueOnce(fitxa({ pot_valorar: true }));
      mocks.treuValoracio.mockResolvedValue();
      const wrapper = await carrega({ autenticat: true });

      await wrapper.get("button.secondary-button").trigger("click");
      await flushPromises();

      expect(mocks.treuValoracio).toHaveBeenCalledWith(12);
      expect(wrapper.get('[role="status"]').text()).toBe("Has tret la teva valoració.");
      expect(wrapper.findAll(".star--on")).toHaveLength(0);
      expect(wrapper.text()).not.toContain("Treure la meva valoració");
    });

    it("sense valoració pròpia no hi ha botó per treure-la", async () => {
      mocks.obtenirFitxa.mockResolvedValue(fitxa({ pot_valorar: true }));

      const wrapper = await carrega({ autenticat: true });

      expect(wrapper.text()).not.toContain("Treure la meva valoració");
    });

    it("si l'API rebutja la valoració, mostra el motiu i no canvia les estrelles", async () => {
      mocks.obtenirFitxa.mockResolvedValue(fitxa({ pot_valorar: true, la_meva_valoracio: 2 }));
      mocks.valoraLlibre.mockRejectedValue({
        response: {
          status: 403,
          data: { detail: "Només pots valorar els llibres que has tingut en préstec i ja has tornat." },
        },
      });
      const wrapper = await carrega({ autenticat: true });

      await estrella(wrapper, 5).trigger("click");
      await flushPromises();

      expect(wrapper.get('[role="alert"]').text()).toBe(
        "Només pots valorar els llibres que has tingut en préstec i ja has tornat.",
      );
      expect(mocks.obtenirFitxa).toHaveBeenCalledTimes(1);
      expect(wrapper.findAll(".star--on")).toHaveLength(2);
    });

    it("mostra l'error de la puntuació i un missatge genèric si no n'hi ha", async () => {
      mocks.obtenirFitxa.mockResolvedValue(fitxa({ pot_valorar: true, la_meva_valoracio: 2 }));
      mocks.valoraLlibre.mockRejectedValueOnce({
        response: { status: 400, data: { puntuacio: ["La puntuació ha de ser un nombre enter de l'1 al 5."] } },
      });
      mocks.treuValoracio.mockRejectedValueOnce(new Error("Network Error"));
      const wrapper = await carrega({ autenticat: true });

      await estrella(wrapper, 3).trigger("click");
      await flushPromises();
      expect(wrapper.get('[role="alert"]').text()).toBe(
        "La puntuació ha de ser un nombre enter de l'1 al 5.",
      );

      await wrapper.get("button.secondary-button").trigger("click");
      await flushPromises();
      expect(wrapper.get('[role="alert"]').text()).toBe(
        "No s'ha pogut treure la valoració. Torna-ho a provar.",
      );
    });

    it("mentre desa, les estrelles estan desactivades i no s'envia res més", async () => {
      mocks.obtenirFitxa.mockResolvedValue(fitxa({ pot_valorar: true }));
      let resol;
      mocks.valoraLlibre.mockReturnValue(new Promise((r) => (resol = r)));
      const wrapper = await carrega({ autenticat: true });

      await estrella(wrapper, 4).trigger("click");
      expect(estrella(wrapper, 2).attributes("disabled")).toBeDefined();
      await estrella(wrapper, 2).trigger("click");
      resol({ status: 201, data: {} });
      await flushPromises();

      expect(mocks.valoraLlibre).toHaveBeenCalledTimes(1);
      expect(estrella(wrapper, 2).attributes("disabled")).toBeUndefined();
    });

    it("si la fitxa no es pot carregar, ho diu i la disponibilitat es mostra igual", async () => {
      mocks.obtenirFitxa.mockRejectedValue(new Error("Network Error"));

      const wrapper = await carrega();

      expect(wrapper.text()).toContain("No s'han pogut carregar les valoracions.");
      expect(wrapper.text()).toContain("Biblioteca del Centre");
    });

    it("sense dades a l'adreça, agafa el títol i l'autor de la fitxa", async () => {
      route.query = {};
      mocks.obtenirFitxa.mockResolvedValue(fitxa({ titol: "Solitud", autor: "Víctor Català" }));

      const wrapper = await carrega();

      expect(wrapper.get("h1").text()).toBe("Solitud");
      expect(wrapper.text()).toContain("Víctor Català");
    });
  });
});
