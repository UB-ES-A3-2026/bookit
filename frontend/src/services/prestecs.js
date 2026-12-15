import api from "./api.js";

export async function obtenirCostosLliurament() {
  const resposta = await api.get("/prestecs/comandes/cost-enviament/");
  return resposta.data;
}

export async function confirmaComanda(dades) {
  const resposta = await api.post("/prestecs/comandes/", dades);
  return resposta.data;
}

export async function iniciaPagament(dades) {
  const resposta = await api.post("/prestecs/pagaments/", dades);
  return resposta.data;
}

export async function consultarPagament(id) {
  const resposta = await api.get(`/prestecs/pagaments/${id}/`);
  return resposta.data;
}

export async function llistaPrestecs() {
  const resposta = await api.get("/prestecs/prestecs/");
  return resposta.data;
}
