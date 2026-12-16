import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "../services/api.js";
import {
  canviaContrasenya,
  editaPerfil,
  editaUbicacioBiblioteca,
  esborraCompte,
  obtePerfil,
  obteUbicacioBiblioteca,
} from "../services/compte.js";

vi.mock("../services/api.js", () => ({
  default: {
    get: vi.fn(),
    patch: vi.fn(),
    post: vi.fn(),
  },
}));

describe("servei del compte", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("consulta el perfil i retorna les dades", async () => {
    const perfil = { id: 25, nom: "Laia Vidal", correu: "laia@example.cat" };
    api.get.mockResolvedValue({ data: perfil });

    await expect(obtePerfil()).resolves.toEqual(perfil);
    expect(api.get).toHaveBeenCalledExactlyOnceWith("/auth/me/");
  });

  it("actualitza el perfil amb els canvis indicats", async () => {
    const canvis = { nom: "Laia Vidal Puig" };
    const perfil = { id: 25, ...canvis };
    api.patch.mockResolvedValue({ data: perfil });

    await expect(editaPerfil(canvis)).resolves.toEqual(perfil);
    expect(api.patch).toHaveBeenCalledExactlyOnceWith("/auth/me/", canvis);
  });

  it("envia les dues contrasenyes a la ruta de canvi", async () => {
    const resposta = { detail: "Has canviat la contrasenya." };
    api.post.mockResolvedValue({ data: resposta });

    await expect(canviaContrasenya("Antiga.2026", "Nova.Segura.2026")).resolves.toEqual(
      resposta,
    );
    expect(api.post).toHaveBeenCalledExactlyOnceWith("/auth/contrasenya/", {
      contrasenya_actual: "Antiga.2026",
      contrasenya_nova: "Nova.Segura.2026",
    });
  });

  it("demana l'esborrat amb la contrasenya i no espera cap cos de resposta", async () => {
    api.post.mockResolvedValue({ status: 204 });

    await expect(esborraCompte("La.Meva.2026")).resolves.toBeUndefined();
    expect(api.post).toHaveBeenCalledExactlyOnceWith("/auth/me/esborrar/", {
      contrasenya: "La.Meva.2026",
    });
  });

  it("propaga els errors de l'API", async () => {
    const error = {
      response: { status: 409, data: { detail: "No es pot esborrar el compte." } },
    };
    api.post.mockRejectedValue(error);

    await expect(esborraCompte("La.Meva.2026")).rejects.toBe(error);
  });

  it("consulta la ubicació de la biblioteca", async () => {
    const ubicacio = { nom: "Biblioteca Central", carrer: "Plaça de Catalunya" };
    api.get.mockResolvedValue({ data: ubicacio });

    await expect(obteUbicacioBiblioteca()).resolves.toEqual(ubicacio);
    expect(api.get).toHaveBeenCalledExactlyOnceWith("/auth/me/biblioteca/");
  });

  it("actualitza la ubicació de la biblioteca amb els canvis indicats", async () => {
    const canvis = { carrer: "Carrer de Sants", numero_porta: "79" };
    api.patch.mockResolvedValue({ data: { nom: "Biblioteca Central", ...canvis } });

    await expect(editaUbicacioBiblioteca(canvis)).resolves.toMatchObject(canvis);
    expect(api.patch).toHaveBeenCalledExactlyOnceWith("/auth/me/biblioteca/", canvis);
  });

  it("propaga l'error si no es pot desar la ubicació", async () => {
    const error = new Error("Error de l'API");
    api.patch.mockRejectedValue(error);

    await expect(editaUbicacioBiblioteca({ carrer: "" })).rejects.toBe(error);
  });
});
