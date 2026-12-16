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

function errorApi(status, data) {
  return Object.assign(new Error("Error de l'API"), { response: { status, data } });
}

async function renderitza({ rol = "usuari", usuari = { ...PERFIL } } = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  useSessioStore().iniciarSessio({ accessToken: "token-de-prova", rol, usuari });
  const router = createRouter({ history: createMemoryHistory(), routes: rutesCompte });
  await router.push("/perfil");
  await router.isReady();
  wrapper = mount(PerfilView, { global: { plugins: [pinia, router] } });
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

describe("Perfil d'una biblioteca o un repartidor", () => {
  it.each(["biblioteca", "repartidor"])(
    "%s només hi veu el canvi de contrasenya",
    async (rol) => {
      await renderitza({ rol, usuari: { id: 3, nom: "Compte", correu: "compte@example.cat", rol } });

      expect(servei.obtePerfil).not.toHaveBeenCalled();
      expect(wrapper.find("#perfil-nom").exists()).toBe(false);
      expect(wrapper.find(".account-sidebar").exists()).toBe(false);
      expect(wrapper.findAll("form")).toHaveLength(1);
      expect(wrapper.text()).toContain("compte@example.cat");
    },
  );
});
