import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "../services/api.js";
import { llistaLlibresInici } from "../services/cataleg.js";

vi.mock("../services/api.js", () => ({
  default: {
    get: vi.fn(),
  },
}));

describe("servei del catàleg de la pantalla d'inici", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("demana la pàgina indicada del catàleg públic", async () => {
    const dades = { count: 0, next: null, previous: null, results: [] };
    api.get.mockResolvedValue({ data: dades });

    await expect(llistaLlibresInici(3)).resolves.toEqual(dades);
    expect(api.get).toHaveBeenCalledWith("/cataleg/llibres/", { params: { page: 3 } });
  });

  it("demana la primera pàgina si no se n'indica cap", async () => {
    api.get.mockResolvedValue({ data: { results: [] } });

    await llistaLlibresInici();

    expect(api.get).toHaveBeenCalledWith("/cataleg/llibres/", { params: { page: 1 } });
  });

  it("propaga l'error de l'API", async () => {
    api.get.mockRejectedValue(new Error("Error de xarxa"));

    await expect(llistaLlibresInici()).rejects.toThrow("Error de xarxa");
  });
});
