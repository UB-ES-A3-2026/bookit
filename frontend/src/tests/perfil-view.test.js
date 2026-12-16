import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import PerfilView from "../views/PerfilView.vue";
import { useSessioStore } from "../stores/sessio.js";
import { rutesCompte } from "./rutesCompte.js";

const servei = vi.hoisted(() => ({
  obtePerfil: vi.fn(),
  editaPerfil: vi.fn(),
  canviaContrasenya: vi.fn(),
  esborraCompte: vi.fn(),
  obteUbicacioBiblioteca: vi.fn(),
  editaUbicacioBiblioteca: vi.fn(),
}));

vi.mock("../services/compte.js", () => servei);
vi.mock("../services/notificacions.js", () => ({
  llistaNotificacions: vi.fn().mockResolvedValue([]),
  marcaLlegida: vi.fn(),
  marcaTotesLlegides: vi.fn(),
}));

const PERFIL = {
  id: 25,
  nom: "Laia Vidal",
  correu: "laia@example.cat",
  rol: "usuari",
  adreca: "C/ Major 1",
  num_carnet: "1234567890",
};

let wrapper;
let router;

function errorApi(status, data) {
  return Object.assign(new Error("Error de l'API"), { response: { status, data } });
}

async function renderitza({ rol = "usuari", usuari = { ...PERFIL } } = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  useSessioStore().iniciarSessio({ accessToken: "token-de-prova", rol, usuari });
  router = createRouter({ history: createMemoryHistory(), routes: rutesCompte });
  await router.push("/perfil");
  await router.isReady();
  wrapper = mount(PerfilView, { global: { plugins: [pinia, router] }, attachTo: document.body });
  await flushPromises();
}

const camp = (id) => wrapper.get(`#${id}`);
const formulariPerfil = () => wrapper.findAll("form")[0];
const formulariContrasenya = () => wrapper.findAll("form").at(-1);

beforeEach(() => {
  vi.clearAllMocks();
  servei.obtePerfil.mockResolvedValue({ ...PERFIL });
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  sessionStorage.clear();
  localStorage.clear();
});

describe("El meu perfil", () => {
  it("carrega les dades de l'usuari i no deixa editar el correu", async () => {
    await renderitza();

    expect(servei.obtePerfil).toHaveBeenCalledTimes(1);
    expect(camp("perfil-correu").element.value).toBe("laia@example.cat");
    expect(camp("perfil-correu").attributes("readonly")).toBeDefined();
    expect(camp("perfil-nom").element.value).toBe("Laia Vidal");
    expect(camp("perfil-adreca").element.value).toBe("C/ Major 1");
    expect(camp("perfil-num_carnet").element.value).toBe("1234567890");
  });

  it("envia només els camps canviats i actualitza el nom de la sessió", async () => {
    servei.editaPerfil.mockResolvedValue({ ...PERFIL, nom: "Laia Vidal Puig" });
    await renderitza();

    await camp("perfil-nom").setValue("  Laia Vidal Puig ");
    await formulariPerfil().trigger("submit");
    await flushPromises();

    expect(servei.editaPerfil).toHaveBeenCalledWith({ nom: "Laia Vidal Puig" });
    expect(wrapper.get(".form-success").text()).toBe("Has desat el perfil.");
    expect(useSessioStore().usuari.nom).toBe("Laia Vidal Puig");
    expect(JSON.parse(sessionStorage.getItem("bookit.sessio")).usuari.nom).toBe(
      "Laia Vidal Puig",
    );
  });

  it("no fa cap petició si no s'ha canviat res", async () => {
    await renderitza();

    await formulariPerfil().trigger("submit");
    await flushPromises();

    expect(servei.editaPerfil).not.toHaveBeenCalled();
    expect(wrapper.get(".form-success").text()).toBe("No has canviat cap dada.");
  });

  it("no envia un camp buit", async () => {
    await renderitza();

    await camp("perfil-adreca").setValue("   ");
    await formulariPerfil().trigger("submit");

    expect(servei.editaPerfil).not.toHaveBeenCalled();
    expect(wrapper.get("#error-perfil-adreca").text()).toBe("Aquest camp és obligatori.");
    expect(camp("perfil-adreca").attributes("aria-invalid")).toBe("true");
  });

  it("mostra al costat de cada camp els errors de l'API", async () => {
    servei.editaPerfil.mockRejectedValue(
      errorApi(400, { num_carnet: ["Aquest usuari ja està registrat"] }),
    );
    await renderitza();

    await camp("perfil-num_carnet").setValue("0987654321");
    await formulariPerfil().trigger("submit");
    await flushPromises();

    expect(wrapper.get("#error-perfil-num_carnet").text()).toBe(
      "Aquest usuari ja està registrat",
    );
    expect(useSessioStore().usuari.num_carnet).toBe("1234567890");
  });

  it("mostra un error general si no es pot desar", async () => {
    servei.editaPerfil.mockRejectedValue(errorApi(500, {}));
    await renderitza();

    await camp("perfil-nom").setValue("Laia");
    await formulariPerfil().trigger("submit");
    await flushPromises();

    expect(wrapper.get(".form-error").text()).toBe(
      "No s'ha pogut desar el perfil. Torna-ho a provar.",
    );
  });

  it("permet tornar a carregar el perfil si falla", async () => {
    servei.obtePerfil.mockRejectedValueOnce(errorApi(500, {}));
    await renderitza();

    expect(wrapper.get("[role='alert']").text()).toContain(
      "No s'ha pogut carregar el perfil. Torna-ho a provar.",
    );
    await wrapper.get("button.secondary-button").trigger("click");
    await flushPromises();

    expect(servei.obtePerfil).toHaveBeenCalledTimes(2);
    expect(camp("perfil-nom").element.value).toBe("Laia Vidal");
  });
});

describe("Canviar la contrasenya", () => {
  async function omple(actual, nova, repeticio = nova) {
    await camp("contrasenya-actual").setValue(actual);
    await camp("contrasenya-nova").setValue(nova);
    await camp("contrasenya-repeticio").setValue(repeticio);
    await formulariContrasenya().trigger("submit");
    await flushPromises();
  }

  it("canvia la contrasenya, mostra el missatge i buida el formulari", async () => {
    servei.canviaContrasenya.mockResolvedValue({ detail: "Has canviat la contrasenya." });
    await renderitza();

    await omple("Antiga.2026", "Nova.Segura.2026");

    expect(servei.canviaContrasenya).toHaveBeenCalledWith("Antiga.2026", "Nova.Segura.2026");
    expect(formulariContrasenya().get(".form-success").text()).toBe(
      "Has canviat la contrasenya.",
    );
    expect(camp("contrasenya-actual").element.value).toBe("");
    expect(camp("contrasenya-nova").element.value).toBe("");
  });

  it("no envia res si la repetició no coincideix", async () => {
    await renderitza();

    await omple("Antiga.2026", "Nova.Segura.2026", "Nova.Altra.2026");

    expect(servei.canviaContrasenya).not.toHaveBeenCalled();
    expect(wrapper.get("#error-contrasenya-repeticio").text()).toBe(
      "Les contrasenyes no coincideixen.",
    );
  });

  it("mostra els errors de la contrasenya actual i de la nova", async () => {
    servei.canviaContrasenya.mockRejectedValue(
      errorApi(400, {
        contrasenya_actual: ["La contrasenya actual no és correcta."],
        contrasenya_nova: ["Aquesta contrasenya és massa curta.", "És massa comuna."],
      }),
    );
    await renderitza();

    await omple("Dolenta", "curta");

    expect(wrapper.get("#error-contrasenya-actual").text()).toBe(
      "La contrasenya actual no és correcta.",
    );
    expect(wrapper.get("#error-contrasenya-nova").text()).toBe(
      "Aquesta contrasenya és massa curta. És massa comuna.",
    );
  });
});

describe("Perfil d'un repartidor", () => {
  it("només hi veu el canvi de contrasenya", async () => {
    const rol = "repartidor";
    await renderitza({ rol, usuari: { id: 3, nom: "Compte", correu: "compte@example.cat", rol } });

    expect(servei.obtePerfil).not.toHaveBeenCalled();
    expect(servei.obteUbicacioBiblioteca).not.toHaveBeenCalled();
    expect(wrapper.find("#perfil-nom").exists()).toBe(false);
    expect(wrapper.find("#ubicacio-carrer").exists()).toBe(false);
    expect(wrapper.find(".account-sidebar").exists()).toBe(false);
    expect(wrapper.findAll("form")).toHaveLength(1);
    expect(wrapper.text()).toContain("compte@example.cat");
  });
});

describe("Ubicació de la biblioteca", () => {
  const UBICACIO = {
    nom: "Biblioteca Central",
    carrer: "Plaça de Catalunya",
    numero_porta: "1",
    latitud: "41.387000",
    longitud: "2.170000",
  };
  const BIBLIOTECA = { id: 3, nom: "Biblioteca Central", correu: "central@example.cat", rol: "biblioteca" };
  const formulariUbicacio = () => wrapper.findAll("form")[0];

  async function renderitzaBiblioteca() {
    await renderitza({ rol: "biblioteca", usuari: { ...BIBLIOTECA } });
  }

  beforeEach(() => {
    servei.obteUbicacioBiblioteca.mockResolvedValue({ ...UBICACIO });
  });

  it("carrega la ubicació i manté el canvi de contrasenya", async () => {
    await renderitzaBiblioteca();

    expect(servei.obtePerfil).not.toHaveBeenCalled();
    expect(servei.obteUbicacioBiblioteca).toHaveBeenCalledTimes(1);
    expect(camp("ubicacio-carrer").element.value).toBe("Plaça de Catalunya");
    expect(camp("ubicacio-numero_porta").element.value).toBe("1");
    expect(wrapper.findAll("form")).toHaveLength(2);
    expect(wrapper.find("#contrasenya-actual").exists()).toBe(true);
    expect(wrapper.find(".targeta-perill").exists()).toBe(false);
  });

  it("envia només els camps canviats i mostra que s'ha desat", async () => {
    servei.editaUbicacioBiblioteca.mockResolvedValue({
      ...UBICACIO,
      carrer: "Carrer de Sants",
      latitud: "41.379000",
      longitud: "2.140000",
    });
    await renderitzaBiblioteca();

    await camp("ubicacio-carrer").setValue("  Carrer de Sants ");
    await formulariUbicacio().trigger("submit");
    await flushPromises();

    expect(servei.editaUbicacioBiblioteca).toHaveBeenCalledExactlyOnceWith({
      carrer: "Carrer de Sants",
    });
    expect(camp("ubicacio-carrer").element.value).toBe("Carrer de Sants");
    expect(wrapper.text()).toContain("Has desat la ubicació de la biblioteca.");
  });

  it("avisa si l'adreça desada no s'ha trobat al mapa", async () => {
    servei.editaUbicacioBiblioteca.mockResolvedValue({
      ...UBICACIO,
      carrer: "Carrer inventat",
      latitud: null,
      longitud: null,
    });
    await renderitzaBiblioteca();

    await camp("ubicacio-carrer").setValue("Carrer inventat");
    await formulariUbicacio().trigger("submit");
    await flushPromises();

    expect(formulariUbicacio().get("[role='alert']").text()).toContain(
      "no l'hem trobat al mapa",
    );
    expect(wrapper.text()).not.toContain("Has desat la ubicació de la biblioteca.");
  });

  it("no envia res si el carrer és buit", async () => {
    await renderitzaBiblioteca();

    await camp("ubicacio-carrer").setValue("   ");
    await formulariUbicacio().trigger("submit");
    await flushPromises();

    expect(servei.editaUbicacioBiblioteca).not.toHaveBeenCalled();
    expect(wrapper.get("#error-ubicacio-carrer").text()).toBe("Aquest camp és obligatori.");
    expect(camp("ubicacio-carrer").attributes("aria-invalid")).toBe("true");
  });

  it("no fa cap petició si no s'ha canviat res", async () => {
    await renderitzaBiblioteca();

    await formulariUbicacio().trigger("submit");
    await flushPromises();

    expect(servei.editaUbicacioBiblioteca).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("No has canviat cap dada.");
  });

  it("mostra al costat del camp els errors de l'API", async () => {
    servei.editaUbicacioBiblioteca.mockRejectedValue(
      errorApi(400, { numero_porta: ["Massa llarg."] }),
    );
    await renderitzaBiblioteca();

    await camp("ubicacio-numero_porta").setValue("123456789012345678901");
    await formulariUbicacio().trigger("submit");
    await flushPromises();

    expect(wrapper.get("#error-ubicacio-numero_porta").text()).toBe("Massa llarg.");
  });

  it("mostra un error general si no es pot desar", async () => {
    servei.editaUbicacioBiblioteca.mockRejectedValue(errorApi(500, {}));
    await renderitzaBiblioteca();

    await camp("ubicacio-numero_porta").setValue("3");
    await formulariUbicacio().trigger("submit");
    await flushPromises();

    expect(wrapper.text()).toContain("No s'ha pogut desar la ubicació. Torna-ho a provar.");
  });

  it("permet tornar a carregar la ubicació si falla", async () => {
    servei.obteUbicacioBiblioteca.mockRejectedValueOnce(errorApi(500, {}));
    await renderitzaBiblioteca();

    expect(wrapper.text()).toContain("No s'ha pogut carregar la ubicació.");
    await wrapper.get("[role='alert'] .secondary-button").trigger("click");
    await flushPromises();

    expect(servei.obteUbicacioBiblioteca).toHaveBeenCalledTimes(2);
    expect(camp("ubicacio-carrer").element.value).toBe("Plaça de Catalunya");
  });
});

describe("Esborrar el compte", () => {
  async function obreConfirmacio() {
    await wrapper.get(".targeta-perill .danger-button").trigger("click");
  }

  async function confirma(contrasenya) {
    await camp("contrasenya-esborrat").setValue(contrasenya);
    await wrapper.get(".confirmacio-esborrat").trigger("submit");
    await flushPromises();
  }

  it("demana la contrasenya abans d'esborrar-lo i posa el focus al camp", async () => {
    await renderitza();

    expect(wrapper.find("#contrasenya-esborrat").exists()).toBe(false);
    await obreConfirmacio();
    await flushPromises();

    expect(document.activeElement).toBe(camp("contrasenya-esborrat").element);
    expect(servei.esborraCompte).not.toHaveBeenCalled();
  });

  it("no envia res sense contrasenya", async () => {
    await renderitza();
    await obreConfirmacio();

    await confirma("");

    expect(servei.esborraCompte).not.toHaveBeenCalled();
    expect(wrapper.get("#error-contrasenya-esborrat").text()).toBe("Aquest camp és obligatori.");
  });

  it("esborra el compte, buida la cistella, tanca la sessió i torna a l'inici", async () => {
    servei.esborraCompte.mockResolvedValue(undefined);
    localStorage.setItem("bookit.comanda.25", JSON.stringify([{ id: 7 }]));
    await renderitza();
    await obreConfirmacio();

    await confirma("La.Meva.2026");

    expect(servei.esborraCompte).toHaveBeenCalledWith("La.Meva.2026");
    expect(useSessioStore().autenticat).toBe(false);
    expect(sessionStorage.getItem("bookit.sessio")).toBeNull();
    expect(localStorage.getItem("bookit.comanda.25")).toBeNull();
    expect(router.currentRoute.value.name).toBe("home");
  });

  it("mostra l'error de la contrasenya i manté la sessió", async () => {
    servei.esborraCompte.mockRejectedValue(
      errorApi(400, { contrasenya: ["La contrasenya no és correcta."] }),
    );
    await renderitza();
    await obreConfirmacio();

    await confirma("Dolenta");

    expect(wrapper.get("#error-contrasenya-esborrat").text()).toBe(
      "La contrasenya no és correcta.",
    );
    expect(useSessioStore().autenticat).toBe(true);
    expect(router.currentRoute.value.name).toBe("perfil");
  });

  it("mostra el motiu quan té préstecs o comandes en curs", async () => {
    const motiu = "No pots esborrar el compte mentre tinguis llibres en préstec. Torna'ls primer.";
    servei.esborraCompte.mockRejectedValue(errorApi(409, { detail: motiu }));
    await renderitza();
    await obreConfirmacio();

    await confirma("La.Meva.2026");

    expect(wrapper.get(".confirmacio-esborrat .form-error").text()).toBe(motiu);
    expect(useSessioStore().autenticat).toBe(true);
    expect(wrapper.get(".danger-button--fort").attributes("disabled")).toBeUndefined();
  });

  it("mostra un error general si falla per un altre motiu", async () => {
    servei.esborraCompte.mockRejectedValue(errorApi(500, {}));
    await renderitza();
    await obreConfirmacio();

    await confirma("La.Meva.2026");

    expect(wrapper.get(".confirmacio-esborrat .form-error").text()).toBe(
      "No s'ha pogut esborrar el compte. Torna-ho a provar.",
    );
  });

  it("cancel·lar amaga la confirmació i n'esborra la contrasenya", async () => {
    await renderitza();
    await obreConfirmacio();
    await camp("contrasenya-esborrat").setValue("La.Meva.2026");

    await wrapper.get(".confirmacio-esborrat .secondary-button").trigger("click");
    expect(wrapper.find("#contrasenya-esborrat").exists()).toBe(false);

    await obreConfirmacio();
    expect(camp("contrasenya-esborrat").element.value).toBe("");
  });

  it.each(["biblioteca", "repartidor"])("%s no hi veu l'opció d'esborrar el compte", async (rol) => {
    await renderitza({ rol, usuari: { id: 3, nom: "Compte", correu: "compte@example.cat", rol } });

    expect(wrapper.find(".targeta-perill").exists()).toBe(false);
  });
});
