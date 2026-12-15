import { createPinia, setActivePinia } from "pinia";
import { mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import PaymentResultView from "../views/PaymentResultView.vue";
import { useComandaStore } from "../stores/comanda.js";
import { useSessioStore } from "../stores/sessio.js";
import { ambRutesCompte } from "./rutesCompte.js";
import { consultarPagament } from "../services/prestecs.js";

vi.mock("../services/prestecs.js", () => ({
  consultarPagament: vi.fn(),
}));

const push = vi.fn();

vi.mock("vue-router", async (importOriginal) => {
  const original = await importOriginal();
  return {
    ...original,
    useRouter: () => ({ push }),
  };
});

async function muntaResultat(ruta) {
  const pinia = createPinia();
  setActivePinia(pinia);
  useSessioStore().iniciarSessio({
    accessToken: "access",
    usuari: { id: 25, nom: "Anna", rol: "usuari" },
    rol: "usuari",
  });

  const router = createRouter({
    history: createMemoryHistory(),
    routes: ambRutesCompte([
      {
        path: "/pagament/correcte",
        name: "pagament-correcte",
        component: PaymentResultView,
      },
      {
        path: "/pagament/cancellat",
        name: "pagament-cancellat",
        component: PaymentResultView,
      },
    ]),
  });
  await router.push(ruta);
  await router.isReady();

  const wrapper = mount(PaymentResultView, {
    global: {
      plugins: [pinia, router],
      stubs: {
        LayoutCompte: {
          props: ["titol"],
          template: "<main><h1>{{ titol }}</h1><slot /></main>",
        },
      },
    },
  });
  await new Promise((resolve) => setTimeout(resolve));
  return wrapper;
}

describe("resultat del pagament", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("mostra el pagament correcte i buida la cistella", async () => {
    consultarPagament.mockResolvedValue({
      estat: "pagat",
      motiu: "",
      comanda: 42,
    });
    const wrapper = await muntaResultat("/pagament/correcte?pagament=15");

    expect(consultarPagament).toHaveBeenCalledWith("15");
    expect(wrapper.text()).toContain("Pagament completat");
    expect(wrapper.text()).toContain("#42");
  });

  it("mostra el motiu quan el pagament falla", async () => {
    consultarPagament.mockResolvedValue({
      estat: "fallit",
      motiu: "El pagament no s'ha pogut fer.",
      comanda: null,
    });
    const wrapper = await muntaResultat("/pagament/correcte?pagament=16");

    expect(wrapper.text()).toContain("Pagament fallit");
    expect(wrapper.text()).toContain("El pagament no s'ha pogut fer.");
  });

  it("mostra la cancel·lació i permet tornar-ho a provar", async () => {
    consultarPagament.mockResolvedValue({
      estat: "cancellat",
      motiu: "El pagament no s'ha completat a temps i s'ha cancel·lat.",
      comanda: null,
    });
    const wrapper = await muntaResultat("/pagament/cancellat?pagament=17");

    expect(wrapper.text()).toContain("Pagament cancel·lat");
    expect(wrapper.text()).toContain("Tornar-ho a provar");
  });

  it("mostra un error si falta l'identificador del pagament", async () => {
    const wrapper = await muntaResultat("/pagament/correcte");

    expect(consultarPagament).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("No s'ha pogut identificar el pagament");
  });
});
