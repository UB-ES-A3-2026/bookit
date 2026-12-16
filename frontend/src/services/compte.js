import api from "./api.js";

// Gestió del compte de l'usuari (US31). Contracte a docs/api-compte.md.

export async function obtePerfil() {
  const resposta = await api.get("/auth/me/");
  return resposta.data;
}

// Envia només els camps que han canviat; la resposta és el perfil complet.
export async function editaPerfil(canvis) {
  const resposta = await api.patch("/auth/me/", canvis);
  return resposta.data;
}

export async function canviaContrasenya(contrasenyaActual, contrasenyaNova) {
  const resposta = await api.post("/auth/contrasenya/", {
    contrasenya_actual: contrasenyaActual,
    contrasenya_nova: contrasenyaNova,
  });
  return resposta.data;
}

// Esborra el compte de l'usuari (US31-T7). Respon 204 sense cos.
export async function esborraCompte(contrasenya) {
  await api.post("/auth/me/esborrar/", { contrasenya });
}

// Ubicació de la biblioteca autenticada: nom, carrer, número i coordenades.
export async function obteUbicacioBiblioteca() {
  const resposta = await api.get("/auth/me/biblioteca/");
  return resposta.data;
}

// Canvia el carrer o el número; el backend hi torna a calcular les coordenades.
export async function editaUbicacioBiblioteca(canvis) {
  const resposta = await api.patch("/auth/me/biblioteca/", canvis);
  return resposta.data;
}
