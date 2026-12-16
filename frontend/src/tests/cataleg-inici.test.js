import { flushPromises, mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import HomeView from "../views/HomeView.vue";
import { llistaLlibresInici } from "../services/cataleg.js";

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("../services/cataleg.js", () => ({
  llistaLlibresInici: vi.fn(),
}));

// Enllaç de prova que deixa veure a quina ruta porta cada llibre.
const RouterLinkProva = {
  props: ["to"],
  template: '<a :data-to="JSON.stringify(to)"><slot /></a>',
};

const ELS_JUGADORS = {
  id: 1,
  titol: "Els jugadors de whist",
  autor: "Vicenç Pagès Jordà",
  isbn: "9788497872706",
  portada: "https://exemple.cat/whist.jpg",
  disponible: true,
};

const MIRALL_TRENCAT = {
  id: 2,
  titol: "Mirall trencat",
  autor: "Mercè Rodoreda",
  isbn: "9788429758597",
  portada: "",
  disponible: false,
};

const SOLITUD = {
  id: 3,
  titol: "Solitud",
  autor: "Víctor Català",
  isbn: "9788419615220",
  portada: "",
  disponible: true,
};

function pagina(results, next = null) {
  return { count: results.length, next, previous: null, results };
}

async function muntaInici() {
  const wrapper = mount(HomeView, {
    global: {
      plugins: [createPinia()],
      components: { RouterLink: RouterLinkProva },
    },
  });
  await flushPromises();
  return wrapper;
}

// Simula que la fila s'ha desplaçat fins a deixar `restant` píxels per arribar al final.
async function desplacaFila(wrapper, restant) {
  const llista = wrapper.get(".cataleg-inici__llista");
  Object.defineProperty(llista.element, "scrollWidth", { value: 2000, configurable: true });
  Object.defineProperty(llista.element, "clientWidth", { value: 800, configurable: true });
  llista.element.scrollLeft = 2000 - 800 - restant;
  await llista.trigger("scroll");
  await flushPromises();
}

describe("catàleg de la pantalla d'inici", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("demana la primera pàgina del catàleg en carregar-se", async () => {
    llistaLlibresInici.mockResolvedValue(pagina([ELS_JUGADORS]));

    await muntaInici();

    expect(llistaLlibresInici).toHaveBeenCalledTimes(1);
    expect(llistaLlibresInici).toHaveBeenCalledWith(1);
  });

  it("mostra la portada, el títol, l'autor i la disponibilitat de cada llibre", async () => {
    llistaLlibresInici.mockResolvedValue(pagina([ELS_JUGADORS, MIRALL_TRENCAT]));

    const wrapper = await muntaInici();
    const llibres = wrapper.findAll(".llibre-inici");

    expect(llibres).toHaveLength(2);

    const portada = llibres[0].get("img");
    expect(portada.attributes("src")).toBe(ELS_JUGADORS.portada);
    expect(portada.attributes("alt")).toBe("Portada de Els jugadors de whist");
    expect(llibres[0].get(".llibre-inici__titol").text()).toBe(ELS_JUGADORS.titol);
    expect(llibres[0].get(".llibre-inici__autor").text()).toBe(ELS_JUGADORS.autor);
    expect(llibres[0].get(".llibre-inici__disponibilitat").text()).toBe("Disponible");

    expect(llibres[1].find("img").exists()).toBe(false);
    expect(llibres[1].get(".llibre-inici__portada--buida").text()).toBe("Mirall trencat");
    const noDisponible = llibres[1].get(".llibre-inici__disponibilitat");
    expect(noDisponible.text()).toBe("No disponible");
    expect(noDisponible.classes()).toContain("llibre-inici__disponibilitat--no");
  });

  it("enllaça cada llibre al seu detall", async () => {
    llistaLlibresInici.mockResolvedValue(pagina([ELS_JUGADORS, MIRALL_TRENCAT]));

    const wrapper = await muntaInici();
    const enllacos = wrapper.findAll(".llibre-inici a");

    expect(JSON.parse(enllacos[0].attributes("data-to"))).toEqual({
      name: "detall-llibre",
      params: { id: 1 },
      query: {
        titol: "Els jugadors de whist",
        autor: "Vicenç Pagès Jordà",
        portada: "https://exemple.cat/whist.jpg",
      },
    });
    // Sense portada, la ruta porta una portada buida i no `null`.
    expect(JSON.parse(enllacos[1].attributes("data-to")).query.portada).toBe("");
  });

  it("carrega la pàgina següent en arribar prop del final de la fila", async () => {
    llistaLlibresInici
      .mockResolvedValueOnce(pagina([ELS_JUGADORS, MIRALL_TRENCAT], "pagina-2"))
      .mockResolvedValueOnce(pagina([SOLITUD]));

    const wrapper = await muntaInici();
    await desplacaFila(wrapper, 100);

    expect(llistaLlibresInici).toHaveBeenNthCalledWith(2, 2);
    expect(wrapper.findAll(".llibre-inici__titol").map((t) => t.text())).toEqual([
      "Els jugadors de whist",
      "Mirall trencat",
      "Solitud",
    ]);
  });

  it("no carrega més llibres si la fila encara és lluny del final", async () => {
    llistaLlibresInici.mockResolvedValue(pagina([ELS_JUGADORS], "pagina-2"));

    const wrapper = await muntaInici();
    await desplacaFila(wrapper, 600);

    expect(llistaLlibresInici).toHaveBeenCalledTimes(1);
  });

  it("no demana més pàgines quan ja s'ha arribat a l'última", async () => {
    llistaLlibresInici.mockResolvedValue(pagina([ELS_JUGADORS]));

    const wrapper = await muntaInici();
    await desplacaFila(wrapper, 0);

    expect(llistaLlibresInici).toHaveBeenCalledTimes(1);
  });

  it("no repeteix la petició mentre la pàgina següent encara es carrega", async () => {
    let resol;
    llistaLlibresInici
      .mockResolvedValueOnce(pagina([ELS_JUGADORS], "pagina-2"))
      .mockReturnValueOnce(new Promise((r) => { resol = r; }));

    const wrapper = await muntaInici();
    await desplacaFila(wrapper, 50);
    await desplacaFila(wrapper, 0);

    expect(llistaLlibresInici).toHaveBeenCalledTimes(2);
    expect(wrapper.get(".cataleg-inici__estat").text()).toBe("Carregant llibres...");

    resol(pagina([SOLITUD]));
    await flushPromises();
    expect(wrapper.findAll(".llibre-inici")).toHaveLength(2);
  });

  it("mostra un missatge informatiu si el catàleg no té cap llibre", async () => {
    llistaLlibresInici.mockResolvedValue(pagina([]));

    const wrapper = await muntaInici();

    expect(wrapper.find(".cataleg-inici__llista").exists()).toBe(false);
    expect(wrapper.text()).toContain("Encara no hi ha cap llibre al catàleg.");
  });

  it("mostra un error si l'API falla i permet tornar-ho a provar", async () => {
    llistaLlibresInici
      .mockRejectedValueOnce(new Error("Error de xarxa"))
      .mockResolvedValueOnce(pagina([ELS_JUGADORS]));

    const wrapper = await muntaInici();
    const alerta = wrapper.get('.cataleg-inici [role="alert"]');

    expect(alerta.text()).toContain(
      "No s'ha pogut carregar el catàleg. Torna-ho a provar més tard.",
    );
    expect(wrapper.text()).not.toContain("Encara no hi ha cap llibre al catàleg.");

    await alerta.get("button").trigger("click");
    await flushPromises();

    expect(llistaLlibresInici).toHaveBeenNthCalledWith(2, 1);
    expect(wrapper.find('.cataleg-inici [role="alert"]').exists()).toBe(false);
    expect(wrapper.findAll(".llibre-inici")).toHaveLength(1);
  });

  it("conserva els llibres ja carregats si falla la pàgina següent", async () => {
    llistaLlibresInici
      .mockResolvedValueOnce(pagina([ELS_JUGADORS], "pagina-2"))
      .mockRejectedValueOnce(new Error("Error de xarxa"));

    const wrapper = await muntaInici();
    await desplacaFila(wrapper, 0);

    expect(wrapper.findAll(".llibre-inici")).toHaveLength(1);
    expect(wrapper.find('.cataleg-inici [role="alert"]').exists()).toBe(true);
  });
});
