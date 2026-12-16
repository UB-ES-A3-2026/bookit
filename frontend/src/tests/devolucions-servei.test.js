import { beforeEach, describe, expect, it, vi } from "vitest";
import { cancellaDevolucio, programaDevolucio } from "../services/prestecs.js";
import {
  llistaDevolucionsBiblioteca,
  marcaDevolucioRebuda,
} from "../services/devolucionsBiblioteca.js";

// Serveis de la devolució (US9, docs/api-prestecs.md).

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));

vi.mock("../services/api.js", () => ({ default: api }));

beforeEach(() => {
  vi.resetAllMocks();
});

const errorApi = (status, data) => ({ response: { status, data } });

describe("programaDevolucio", () => {
  it("envia el POST amb les dades tal com són i retorna la devolució", async () => {
    const dades = { prestecs: [21, 22], tipus: "domicili", adreca_recollida: "C/ Major 1" };
    const devolucio = { id: 4, estat: "programada", tipus: "domicili" };
    api.post.mockResolvedValue({ data: devolucio });

    await expect(programaDevolucio(dades)).resolves.toEqual(devolucio);
    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/devolucions/", dades);
  });

  it("propaga l'error de validació", async () => {
    const error = errorApi(400, { prestecs: ["Algun dels llibres ja té la devolució programada."] });
    api.post.mockRejectedValue(error);

    await expect(programaDevolucio({ prestecs: [21], tipus: "biblioteca" })).rejects.toBe(error);
  });
});

describe("cancellaDevolucio", () => {
  it("envia el POST a la ruta de cancel·lar, sense cos, i retorna la devolució", async () => {
    const devolucio = { id: 4, estat: "cancellada" };
    api.post.mockResolvedValue({ data: devolucio });

    await expect(cancellaDevolucio(4)).resolves.toEqual(devolucio);
    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/devolucions/4/cancellar/");
  });

  it("propaga el 409 quan els llibres ja s'han recollit", async () => {
    const error = errorApi(409, {
      detail: "Els llibres ja s'han recollit i la devolució no es pot cancel·lar.",
    });
    api.post.mockRejectedValue(error);

    await expect(cancellaDevolucio(4)).rejects.toBe(error);
  });
});

describe("llistaDevolucionsBiblioteca", () => {
  it("fa el GET de les devolucions de la biblioteca i en retorna la llista", async () => {
    const devolucions = [{ id: 4 }, { id: 6 }];
    api.get.mockResolvedValue({ data: devolucions });

    await expect(llistaDevolucionsBiblioteca()).resolves.toEqual(devolucions);
    expect(api.get).toHaveBeenCalledExactlyOnceWith("/prestecs/biblioteca/devolucions/");
  });

  it("propaga el 403 d'un compte que no és una biblioteca", async () => {
    const error = errorApi(403, { detail: "No té permisos per realitzar aquesta acció." });
    api.get.mockRejectedValue(error);

    await expect(llistaDevolucionsBiblioteca()).rejects.toBe(error);
  });
});

describe("marcaDevolucioRebuda", () => {
  it("envia el POST a la ruta de rebuda, sense cos, i retorna la devolució", async () => {
    const devolucio = { id: 4, estat: "rebuda" };
    api.post.mockResolvedValue({ data: devolucio });

    await expect(marcaDevolucioRebuda(4)).resolves.toEqual(devolucio);
    expect(api.post).toHaveBeenCalledExactlyOnceWith("/prestecs/biblioteca/devolucions/4/rebuda/");
  });

  it("propaga el 409 si la devolució ja s'ha rebut", async () => {
    const error = errorApi(409, { detail: "Aquesta devolució ja s'ha rebut." });
    api.post.mockRejectedValue(error);

    await expect(marcaDevolucioRebuda(4)).rejects.toBe(error);
  });
});
